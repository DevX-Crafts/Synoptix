"""Image preprocessing operations with coordinate transforms back to the reference page.

Preprocessing is characteristic-driven. Each operation is recorded with whether
it was applied, why, and the measured metric that triggered (or skipped) it.
OCR runs on the processed image; bounding boxes are mapped back through an
affine transform into the page's upright reference pixel space.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional

import cv2
import numpy as np

from synoptix_engine.preprocessing.analysis import ImageMetrics, analyze_image, estimate_skew_angle
from synoptix_engine.utilities.geometry import Box

# Decision thresholds (tuned on real scanned/rendered fixtures; documented in README).
LOW_TEXT_HEIGHT_PX = 15.0
TARGET_TEXT_HEIGHT_PX = 26.0
MAX_UPSCALE_FACTOR = 2.5
UPSCALE_PIXEL_BUDGET = 30_000_000
DESKEW_MIN_ANGLE_DEG = 0.35
DESKEW_MIN_CONFIDENCE = 0.03
DESKEW_MAX_ANGLE_DEG = 10.0
DEFAULT_NOISE_THRESHOLD = 6.5
REQUESTED_NOISE_THRESHOLD = 5.0
DEFAULT_CONTRAST_RANGE = 130.0
REQUESTED_CONTRAST_RANGE = 165.0
ILLUMINATION_UNEVEN_RANGE = 45.0
ILLUMINATION_BINARIZE_RANGE = 70.0


@dataclass
class AffineTransform:
    """3x3 homogeneous matrix mapping processed-image coordinates to reference coordinates."""

    matrix: np.ndarray = field(default_factory=lambda: np.eye(3, dtype=np.float64))

    @classmethod
    def identity(cls) -> "AffineTransform":
        return cls(np.eye(3, dtype=np.float64))

    @classmethod
    def from_matrix(cls, matrix: np.ndarray) -> "AffineTransform":
        return cls(np.asarray(matrix, dtype=np.float64).reshape(3, 3))

    def compose(self, operation: np.ndarray) -> "AffineTransform":
        """Compose with an operation mapping new coordinates -> current coordinates."""
        return AffineTransform(self.matrix @ np.asarray(operation, dtype=np.float64).reshape(3, 3))

    def apply_point(self, x: float, y: float) -> tuple[float, float]:
        vec = self.matrix @ np.array([x, y, 1.0], dtype=np.float64)
        return float(vec[0]), float(vec[1])

    def apply_box(self, box: Box) -> Box:
        corners = [
            self.apply_point(box.x, box.y),
            self.apply_point(box.x2, box.y),
            self.apply_point(box.x, box.y2),
            self.apply_point(box.x2, box.y2),
        ]
        return Box.from_points(corners)


def rotation_clockwise_op_matrix(height: int, width: int, quarter_turns: int) -> np.ndarray:
    """Matrix mapping coordinates in the clockwise-rotated image back to the original image."""
    k = quarter_turns % 4
    matrix = np.eye(3, dtype=np.float64)
    cur_h, cur_w = float(height), float(width)
    for _ in range(k):
        # For a clockwise quarter turn: x_new = cur_h - y_old ; y_new = x_old
        # Inverse: x_old = y_new ; y_old = cur_h - x_new
        step = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, cur_h], [0.0, 0.0, 1.0]], dtype=np.float64)
        matrix = matrix @ step
        cur_h, cur_w = cur_w, cur_h
    return matrix


def rotate_image_clockwise(image: np.ndarray, quarter_turns: int) -> tuple[np.ndarray, np.ndarray]:
    """Rotate an image by 0/90/180/270 degrees clockwise; returns (image, op_matrix)."""
    k = quarter_turns % 4
    if k == 0:
        return image, np.eye(3, dtype=np.float64)
    height, width = image.shape[:2]
    rotated = np.ascontiguousarray(np.rot90(image, k=-k))
    return rotated, rotation_clockwise_op_matrix(height, width, k)


def rotate_bound(image: np.ndarray, angle_deg: float) -> tuple[np.ndarray, np.ndarray]:
    """Rotate an image around its center without cropping (positive = counter-clockwise).

    Returns the rotated image and the 3x3 matrix mapping rotated coordinates back
    to the input image coordinates.
    """
    height, width = image.shape[:2]
    center = (width / 2.0, height / 2.0)
    forward = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    cos = abs(forward[0, 0])
    sin = abs(forward[0, 1])
    new_w = int(round(height * sin + width * cos))
    new_h = int(round(height * cos + width * sin))
    forward[0, 2] += (new_w / 2.0) - center[0]
    forward[1, 2] += (new_h / 2.0) - center[1]
    border = 255 if image.ndim == 2 else (255, 255, 255)
    rotated = cv2.warpAffine(
        image,
        forward,
        (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=border,
    )
    forward_3x3 = np.vstack([forward, [0.0, 0.0, 1.0]])
    inverse = np.linalg.inv(forward_3x3)
    return rotated, inverse


@dataclass
class PreprocessRequest:
    """User-facing preprocessing options.

    ``mode`` controls how flags interact with automatic, characteristic-driven preprocessing:

    * ``auto`` (default): every operation is enabled and applied only when its
      measured trigger fires. Explicit ``True`` flags only relax thresholds.
    * ``explicit``: only operations whose flag is ``True`` may run (still gated
      by measured characteristics — never applied blindly).
    * ``off``: no geometric or photometric preprocessing is performed.
    """

    deskew: Optional[bool] = None
    denoise: Optional[bool] = None
    contrast_enhance: Optional[bool] = None
    binarize: Optional[bool] = None
    upscale: Optional[bool] = None
    mode: str = "auto"


@dataclass
class PreprocessedImage:
    image: np.ndarray  # 8-bit grayscale (H, W) ready for OCR
    transform: AffineTransform  # processed pixels -> reference page pixels
    steps: list[dict[str, Any]]
    metrics: dict[str, Any]
    output_width: int
    output_height: int


def _to_gray(image: np.ndarray) -> np.ndarray:
    if image.ndim == 2:
        return np.ascontiguousarray(image)
    if image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def _op_allowed(mode: str, flag: Optional[bool], *, auto_default: bool = True) -> bool:
    """Return True when an operation may be considered under the given mode."""
    if mode == "off":
        return False
    if mode == "explicit":
        return flag is True
    # auto mode: automatic operations always allowed; explicit False in auto mode
    # does not disable characteristic-driven safety preprocessing.
    return auto_default or flag is True


def prepare_for_ocr(
    image_bgr: np.ndarray,
    request: Optional[PreprocessRequest] = None,
    *,
    pixel_budget: Optional[int] = None,
) -> PreprocessedImage:
    """Analyze an upright BGR/gray reference image and prepare it for OCR.

    The returned transform maps processed coordinates to the input image's
    reference pixel coordinates. Every decision is recorded in ``steps``.
    """
    request = request or PreprocessRequest()
    mode = request.mode if request.mode in {"auto", "explicit", "off"} else "auto"
    metrics: ImageMetrics = analyze_image(image_bgr)
    steps: list[dict[str, Any]] = []
    transform = AffineTransform.identity()

    gray = _to_gray(image_bgr)
    if mode == "off":
        steps.append({"step": "preprocessing", "applied": False, "reason": "disabled by configuration"})
        return PreprocessedImage(
            image=gray,
            transform=transform,
            steps=steps,
            metrics=metrics.as_dict(),
            output_width=int(gray.shape[1]),
            output_height=int(gray.shape[0]),
        )

    # 1) Photometric inversion for light-on-dark pages.
    if metrics.dark_background:
        gray = 255 - gray
        steps.append(
            {
                "step": "invert",
                "applied": True,
                "reason": f"dark background detected (mean luminance {metrics.luminance_mean:.1f})",
                "params": {},
            }
        )
    else:
        steps.append(
            {"step": "invert", "applied": False, "reason": "background is already light"}
        )

    # 2) Upscale low-resolution text (geometric; transform scales back).
    upscale_enabled = _op_allowed(mode, request.upscale) and request.upscale is not False
    if mode == "explicit" and request.upscale is not True:
        upscale_enabled = False
    if mode == "auto" and request.upscale is False:
        upscale_enabled = False
    factor = 1.0
    if upscale_enabled and metrics.median_text_height is not None and metrics.median_text_height < LOW_TEXT_HEIGHT_PX:
        budget = int(pixel_budget or UPSCALE_PIXEL_BUDGET)
        height, width = gray.shape[:2]
        desired = min(MAX_UPSCALE_FACTOR, TARGET_TEXT_HEIGHT_PX / max(metrics.median_text_height, 1.0))
        if desired >= 1.15:
            budget_factor = math.sqrt(budget / max(1.0, float(width * height)))
            factor = min(desired, max(1.0, budget_factor), 3.0)
            factor = math.floor(factor * 20.0) / 20.0
            if factor < 1.15:
                factor = 1.0
    if factor > 1.0:
        height, width = gray.shape[:2]
        new_w = int(round(width * factor))
        new_h = int(round(height * factor))
        gray = cv2.resize(gray, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
        op = np.array([[1.0 / factor, 0.0, 0.0], [0.0, 1.0 / factor, 0.0], [0.0, 0.0, 1.0]])
        transform = transform.compose(op)
        steps.append(
            {
                "step": "upscale",
                "applied": True,
                "reason": (
                    f"estimated median glyph height {metrics.median_text_height:.1f}px is below "
                    f"{LOW_TEXT_HEIGHT_PX:.0f}px; upscaled {factor:.2f}x for recognition"
                ),
                "params": {"factor": factor, "output_size": [new_w, new_h]},
            }
        )
    else:
        steps.append(
            {
                "step": "upscale",
                "applied": False,
                "reason": (
                    "disabled"
                    if not upscale_enabled
                    else "estimated text height is sufficient or unavailable"
                ),
            }
        )

    # 3) Deskew (small-angle rotation, expanded canvas).
    deskew_flag = request.deskew
    deskew_allowed = True
    if mode == "explicit" and deskew_flag is not True:
        deskew_allowed = False
    if mode == "auto" and deskew_flag is False:
        deskew_allowed = False
    angle, skew_conf = estimate_skew_angle(gray if factor == 1.0 else _to_gray(image_bgr))
    if (
        deskew_allowed
        and abs(angle) >= DESKEW_MIN_ANGLE_DEG
        and abs(angle) <= DESKEW_MAX_ANGLE_DEG
        and skew_conf >= DESKEW_MIN_CONFIDENCE
    ):
        gray, op = rotate_bound(gray, angle)
        transform = transform.compose(op)
        steps.append(
            {
                "step": "deskew",
                "applied": True,
                "reason": f"skew estimated at {angle:+.2f} degrees (projection improvement {skew_conf:.3f})",
                "params": {"correction_angle_deg": angle, "skew_confidence": skew_conf},
            }
        )
    else:
        reason = "disabled" if not deskew_allowed else (
            f"skew angle {angle:+.2f} degrees below action threshold"
            if abs(angle) >= 0.01
            else "no measurable skew detected"
        )
        steps.append({"step": "deskew", "applied": False, "reason": reason})

    # 4) Denoise (only for measurably noisy scans).
    denoise_allowed = _op_allowed(mode, request.denoise)
    if mode == "auto" and request.denoise is False:
        denoise_allowed = False
    noise_threshold = REQUESTED_NOISE_THRESHOLD if request.denoise else DEFAULT_NOISE_THRESHOLD
    if denoise_allowed and metrics.noise_sigma >= noise_threshold:
        h_value = float(min(12.0, max(5.0, metrics.noise_sigma * 0.7)))
        gray = cv2.fastNlMeansDenoising(gray, None, h=h_value, templateWindowSize=7, searchWindowSize=21)
        steps.append(
            {
                "step": "denoise",
                "applied": True,
                "reason": f"high-frequency noise sigma {metrics.noise_sigma:.2f} exceeds {noise_threshold:.1f}",
                "params": {"method": "fastNlMeansDenoising", "h": round(h_value, 2)},
            }
        )
    else:
        steps.append(
            {
                "step": "denoise",
                "applied": False,
                "reason": (
                    "disabled"
                    if not denoise_allowed
                    else f"noise sigma {metrics.noise_sigma:.2f} below threshold {noise_threshold:.1f}"
                ),
            }
        )

    # 5) Contrast / uneven illumination correction.
    contrast_allowed = _op_allowed(mode, request.contrast_enhance)
    if mode == "auto" and request.contrast_enhance is False:
        contrast_allowed = False
    contrast_threshold = REQUESTED_CONTRAST_RANGE if request.contrast_enhance else DEFAULT_CONTRAST_RANGE
    is_uniform = metrics.luminance_std < 2.5
    low_contrast = metrics.contrast_range < contrast_threshold
    uneven = metrics.illumination_range > ILLUMINATION_UNEVEN_RANGE
    contrast_applied = False
    if contrast_allowed and not is_uniform and (low_contrast or uneven):
        params: dict[str, Any] = {}
        reason_parts: list[str] = []
        if metrics.illumination_range > ILLUMINATION_BINARIZE_RANGE:
            h_img, w_img = gray.shape[:2]
            sigma = max(15.0, min(h_img, w_img) / 20.0)
            background = cv2.GaussianBlur(gray, (0, 0), sigma)
            background = np.maximum(background, 1)
            target = float(np.median(gray))
            gray = np.clip(gray.astype(np.float32) / background.astype(np.float32) * target, 0, 255).astype(np.uint8)
            params["background_division"] = True
            reason_parts.append(f"uneven illumination range {metrics.illumination_range:.1f}")
        if low_contrast:
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            gray = clahe.apply(gray)
            params["clahe"] = {"clipLimit": 2.0, "tileGridSize": [8, 8]}
            reason_parts.append(f"low contrast range {metrics.contrast_range:.1f}")
        contrast_applied = True
        steps.append(
            {
                "step": "contrast_enhance",
                "applied": True,
                "reason": "; ".join(reason_parts),
                "params": params,
            }
        )
    else:
        steps.append(
            {
                "step": "contrast_enhance",
                "applied": False,
                "reason": (
                    "disabled"
                    if not contrast_allowed
                    else "image is uniform (blank)"
                    if is_uniform
                    else f"contrast range {metrics.contrast_range:.1f} and illumination range "
                    f"{metrics.illumination_range:.1f} are within normal bounds"
                ),
            }
        )

    # 6) Adaptive binarization only when the background is strongly uneven or
    #    explicitly requested for low-contrast input.
    binarize_allowed = _op_allowed(mode, request.binarize)
    if mode == "auto" and request.binarize is False:
        binarize_allowed = False
    need_binarize = not is_uniform and (
        metrics.illumination_range > ILLUMINATION_BINARIZE_RANGE
        or (bool(request.binarize) and metrics.contrast_range < DEFAULT_CONTRAST_RANGE)
    )
    if binarize_allowed and need_binarize:
        text_h = metrics.median_text_height or 16.0
        block = int(max(15, min(99, round(text_h * 2.1))))
        if block % 2 == 0:
            block += 1
        gray = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block, 10
        )
        steps.append(
            {
                "step": "binarize",
                "applied": True,
                "reason": (
                    f"illumination range {metrics.illumination_range:.1f} exceeds "
                    f"{ILLUMINATION_BINARIZE_RANGE:.0f}"
                    if metrics.illumination_range > ILLUMINATION_BINARIZE_RANGE
                    else f"adaptive threshold requested for low contrast range {metrics.contrast_range:.1f}"
                ),
                "params": {"method": "adaptive_gaussian", "block_size": block, "C": 10},
            }
        )
    else:
        steps.append(
            {
                "step": "binarize",
                "applied": False,
                "reason": "not needed: background is adequately even and grayscale preserves stroke detail",
            }
        )

    gray = np.ascontiguousarray(gray, dtype=np.uint8)
    return PreprocessedImage(
        image=gray,
        transform=transform,
        steps=steps,
        metrics=metrics.as_dict(),
        output_width=int(gray.shape[1]),
        output_height=int(gray.shape[0]),
    )
