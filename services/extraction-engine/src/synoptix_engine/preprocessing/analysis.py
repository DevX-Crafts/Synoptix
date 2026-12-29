"""Image characteristic analysis used to drive preprocessing decisions.

Every metric is computed from the actual pixels of the page. Preprocessing is
only applied when a metric crosses a documented threshold (or when the caller
explicitly enables an operation *and* the corresponding characteristic is
present). Nothing is applied blindly.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Optional

import cv2
import numpy as np


@dataclass
class ImageMetrics:
    width: int
    height: int
    channels: int
    luminance_mean: float
    luminance_std: float
    contrast_range: float  # p95 - p5 luminance
    background_luminance: float
    dark_background: bool
    blur_score: float  # variance of Laplacian (higher = sharper)
    noise_sigma: float  # robust high-pass noise estimate (8-bit luminance units)
    illumination_range: float  # p95 - p5 of a heavily blurred background estimate
    median_text_height: Optional[float]
    estimated_text_lines: int
    skew_angle_deg: float  # correction angle; positive = rotate image CCW to straighten
    skew_confidence: float  # relative projection-profile improvement (0..1+)
    colorfulness: float  # fraction of pixels with saturation > 40 and value > 40
    saturated_fraction: float

    def as_dict(self) -> dict[str, object]:
        data = asdict(self)
        for key, value in list(data.items()):
            if isinstance(value, float):
                data[key] = round(value, 4)
        return data


def _to_gray(image: np.ndarray) -> np.ndarray:
    if image.ndim == 2:
        return image
    if image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def _sample_for_metrics(gray: np.ndarray, max_dim: int = 900) -> tuple[np.ndarray, float]:
    height, width = gray.shape[:2]
    scale = min(1.0, max_dim / float(max(height, width)))
    if scale < 1.0:
        sample = cv2.resize(gray, (max(1, int(width * scale)), max(1, int(height * scale))), interpolation=cv2.INTER_AREA)
        return sample, scale
    return gray, 1.0


def _estimate_text_mask(gray: np.ndarray) -> np.ndarray:
    """Return a binary ink mask (ink = 255) using Otsu thresholding."""
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    _, mask = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return mask


def _median_text_height(gray: np.ndarray, ink_mask: np.ndarray, scale: float) -> tuple[Optional[float], int]:
    height, width = gray.shape[:2]
    # Work on the (possibly downscaled) sample for speed; scale result back.
    num, labels, stats, _ = cv2.connectedComponentsWithStats(ink_mask, connectivity=8)
    if num <= 1:
        return None, 0
    heights: list[float] = []
    line_components = 0
    max_h = max(8.0, height * 0.25)
    for idx in range(1, num):
        x, y, w, h, area = stats[idx]
        if area < 4:
            continue
        if h < 4 * scale and h < 4:
            continue
        if h > max_h or w > width * 0.8:
            continue
        if h < 3:
            continue
        # Skip very thin long lines (rules/borders).
        if w > 12 * max(h, 1) and h <= 4 * max(scale, 1.0):
            continue
        heights.append(h / scale if scale > 0 else float(h))
        line_components += 1
    if len(heights) < 4:
        return None, 0
    arr = np.asarray(heights, dtype=np.float32)
    # Drop obvious outliers (dots, huge graphics) using quartiles.
    q1, q3 = np.percentile(arr, [25, 75])
    filter_lo = max(2.0, q1 * 0.5)
    filter_hi = max(filter_lo + 1.0, q3 * 2.5)
    kept = arr[(arr >= filter_lo) & (arr <= filter_hi)]
    if kept.size < 4:
        kept = arr
    return float(np.median(kept)), int(kept.size)


def _projection_score(binary: np.ndarray) -> float:
    rows = binary.sum(axis=1, dtype=np.float64)
    if rows.size < 2:
        return 0.0
    diffs = np.diff(rows)
    return float(np.dot(diffs, diffs) + 0.25 * np.var(rows))


def _rotate_bound(binary: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate binary image by ``angle_deg`` (CCW for positive values) without cropping."""
    height, width = binary.shape[:2]
    center = (width / 2.0, height / 2.0)
    matrix = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    cos = abs(matrix[0, 0])
    sin = abs(matrix[0, 1])
    new_w = int(round(height * sin + width * cos))
    new_h = int(round(height * cos + width * sin))
    matrix[0, 2] += (new_w / 2.0) - center[0]
    matrix[1, 2] += (new_h / 2.0) - center[1]
    return cv2.warpAffine(
        binary,
        matrix,
        (new_w, new_h),
        flags=cv2.INTER_NEAREST,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )


def estimate_skew_angle(gray: np.ndarray, *, max_angle: float = 8.0) -> tuple[float, float]:
    """Estimate text skew via projection-profile sharpness.

    Returns ``(correction_angle_deg, confidence)``. ``correction_angle_deg`` is
    the angle to pass to OpenCV's counter-clockwise rotation helper to
    straighten the image. ``confidence`` is the relative improvement of the
    row-projection score versus the unrotated image (0 when no skew is found).
    """
    height, width = gray.shape[:2]
    if height < 40 or width < 40:
        return 0.0, 0.0
    # Downscale for speed.
    scale = min(1.0, 760.0 / float(max(height, width)))
    if scale < 1.0:
        small = cv2.resize(gray, (max(1, int(width * scale)), max(1, int(height * scale))), interpolation=cv2.INTER_AREA)
    else:
        small = gray
    ink = _estimate_text_mask(small)
    ink_ratio = float((ink > 0).mean())
    if ink_ratio < 0.003 or ink_ratio > 0.6:
        return 0.0, 0.0
    # Light dilation joins character fragments into lines.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 1))
    dilated = cv2.dilate(ink, kernel, iterations=1)
    base_score = _projection_score(dilated)
    if base_score <= 0:
        return 0.0, 0.0

    best_angle = 0.0
    best_score = base_score
    # Coarse search.
    coarse = np.arange(-max_angle, max_angle + 1e-6, 0.5)
    for angle in coarse:
        if abs(angle) < 1e-6:
            continue
        rotated = _rotate_bound(dilated, float(angle))
        score = _projection_score(rotated)
        if score > best_score:
            best_score = score
            best_angle = float(angle)
    if abs(best_angle) < 1e-6:
        return 0.0, 0.0
    # Fine search around the coarse optimum.
    fine = np.arange(best_angle - 0.4, best_angle + 0.41, 0.1)
    for angle in fine:
        rotated = _rotate_bound(dilated, float(angle))
        score = _projection_score(rotated)
        if score > best_score:
            best_score = score
            best_angle = float(angle)
    improvement = (best_score - base_score) / max(base_score, 1e-9)
    if improvement < 0.03 or abs(best_angle) < 0.2:
        return 0.0, 0.0
    return round(float(best_angle), 2), round(float(min(1.0, improvement)), 4)


def analyze_image(image_bgr: np.ndarray) -> ImageMetrics:
    """Compute image characteristics on a BGR (or grayscale) uint8 array."""
    if image_bgr.ndim == 2:
        color = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
        channels = 1
    else:
        color = image_bgr
        channels = int(image_bgr.shape[2])
    gray = _to_gray(color)
    height, width = gray.shape[:2]
    sample, scale = _sample_for_metrics(gray)
    values = sample.astype(np.float32)
    p5, p50, p95 = np.percentile(values, [5, 50, 95])
    mean = float(values.mean())
    std = float(values.std())

    # Contrast: separation between the Otsu foreground (ink) and background
    # class means. Whole-image percentiles fail on text pages where ink covers
    # only a few percent of pixels.
    otsu_threshold, _ = cv2.threshold(sample, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    low_mask = values <= float(otsu_threshold)
    high_mask = values > float(otsu_threshold)
    if low_mask.any() and high_mask.any() and low_mask.mean() < 0.9 and high_mask.mean() > 0.05:
        contrast_range = float(values[high_mask].mean() - values[low_mask].mean())
    else:
        contrast_range = float(p95 - p5)

    # Blur: variance of the Laplacian on the full-resolution grayscale image.
    if max(height, width) > 2600:
        metric_gray = cv2.resize(gray, (int(width * 0.5), int(height * 0.5)), interpolation=cv2.INTER_AREA)
    else:
        metric_gray = gray
    lap = cv2.Laplacian(metric_gray, cv2.CV_64F, ksize=3)
    blur_score = float(lap.var())

    # Noise: robust MAD of the high-pass residual on the sample.
    low = cv2.GaussianBlur(sample, (0, 0), 1.4).astype(np.float32)
    residual = sample.astype(np.float32) - low
    noise_sigma = float(1.4826 * np.median(np.abs(residual - np.median(residual))))

    # Illumination evenness: variation of a heavily blurred background estimate,
    # measured only on background-like pixels (so dark text does not inflate it).
    work = values if p50 >= 127.0 else 255.0 - values
    bg_small = cv2.resize(work.astype(np.uint8), (max(4, sample.shape[1] // 16), max(4, sample.shape[0] // 16)), interpolation=cv2.INTER_AREA)
    bg_blur = cv2.GaussianBlur(bg_small, (0, 0), 4)
    bg_full = cv2.resize(bg_blur, (sample.shape[1], sample.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    bg_mask = work >= np.percentile(work, 35)
    if int(bg_mask.sum()) >= 16:
        bg_p5, bg_p95 = np.percentile(bg_full[bg_mask], [5, 95])
        illumination_range = float(bg_p95 - bg_p5)
    else:
        illumination_range = 0.0

    # Colorfulness / saturation (for chart/table heuristics).
    if channels >= 3:
        hsv = cv2.cvtColor(cv2.resize(color, (max(1, width // 4), max(1, height // 4)), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV)
        sat_mask = (hsv[:, :, 1] > 40) & (hsv[:, :, 2] > 40)
        saturated_fraction = float(sat_mask.mean())
        colorfulness = saturated_fraction
    else:
        saturated_fraction = 0.0
        colorfulness = 0.0

    # Text geometry & skew (on the sample grayscale).
    ink = _estimate_text_mask(sample)
    median_height, _component_count = _median_text_height(sample, ink, scale)
    skew_angle, skew_conf = estimate_skew_angle(sample)
    estimated_lines = 0
    try:
        row_sums = (ink > 0).sum(axis=1)
        threshold = max(2, int(sample.shape[1] * 0.01))
        in_line = False
        for value in row_sums:
            if value >= threshold and not in_line:
                estimated_lines += 1
                in_line = True
            elif value < threshold:
                in_line = False
    except Exception:
        estimated_lines = 0

    dark_background = bool(mean < 115.0 and p50 < 110.0)
    return ImageMetrics(
        width=int(width),
        height=int(height),
        channels=channels,
        luminance_mean=round(mean, 3),
        luminance_std=round(std, 3),
        contrast_range=round(float(p95 - p5), 3),
        background_luminance=round(float(p50), 3),
        dark_background=dark_background,
        blur_score=round(blur_score, 3),
        noise_sigma=round(noise_sigma, 3),
        illumination_range=round(illumination_range, 3),
        median_text_height=round(median_height, 2) if median_height is not None else None,
        estimated_text_lines=int(estimated_lines),
        skew_angle_deg=float(skew_angle),
        skew_confidence=float(skew_conf),
        colorfulness=round(colorfulness, 4),
        saturated_fraction=round(saturated_fraction, 4),
    )
