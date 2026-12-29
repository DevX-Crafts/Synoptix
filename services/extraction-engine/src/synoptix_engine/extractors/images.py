"""Raster image inspection, preview generation and incremental frame streaming."""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator, Optional

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from synoptix_engine.core.errors import CorruptedFileError

IMAGE_EXTENSIONS = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}

MULTI_PAGE_FORMATS = {"TIFF", "MPO"}


@dataclass
class ImagePageInfo:
    page: int
    width: int
    height: int
    rotation: int = 0


@dataclass
class ImageInspection:
    format: str
    mime_type: str
    page_count: int
    pages: list[ImagePageInfo] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def flatten_to_rgb(image: Image.Image) -> Image.Image:
    """Convert any PIL mode to RGB, compositing transparency onto white."""
    if image.mode == "RGB":
        return image
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[3])
        return background
    if image.mode in ("I;16", "I;16B", "I;16L", "I"):
        array = np.asarray(image, dtype=np.float32)
        max_value = float(array.max()) if array.size else 1.0
        if max_value > 255:
            array = array / max_value * 255.0
        return Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), mode="L").convert("RGB")
    return image.convert("RGB")


def _exif_orientation(im: Image.Image) -> int:
    try:
        exif = im.getexif()
        value = exif.get(274) if exif else None
        if value is None and hasattr(im, "info"):
            exif_bytes = im.info.get("exif")
            if exif_bytes:
                import io

                loaded = Image.Exif()
                loaded.load(exif_bytes)
                value = loaded.get(274)
        return int(value) if value else 1
    except Exception:
        return 1


def _oriented_size(width: int, height: int, orientation: int) -> tuple[int, int]:
    if orientation in (5, 6, 7, 8):
        return height, width
    return width, height


def inspect_image_file(path: Path, max_pixels: int) -> ImageInspection:
    """Validate an image file and return page/dimension metadata without decoding every frame."""
    warnings_list: list[str] = []
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as im:
                fmt = (im.format or "").upper()
                mime = Image.MIME.get(fmt) or "application/octet-stream"
                try:
                    im.verify()
                except Exception as exc:
                    raise CorruptedFileError(f"Image failed integrity verification: {exc}") from exc
            with Image.open(path) as im:
                frame_count = int(getattr(im, "n_frames", 1) or 1)
                pages: list[ImagePageInfo] = []
                orientation = _exif_orientation(im)
                for index in range(frame_count):
                    if index > 0:
                        try:
                            im.seek(index)
                        except EOFError:
                            break
                    width, height = im.size
                    oriented_w, oriented_h = _oriented_size(width, height, orientation)
                    if oriented_w * oriented_h > max_pixels:
                        raise CorruptedFileError(
                            f"Image page {index + 1} is {oriented_w}x{oriented_h} pixels, which exceeds the "
                            f"configured limit of {max_pixels:,} pixels."
                        )
                    pages.append(ImagePageInfo(page=index + 1, width=int(oriented_w), height=int(oriented_h), rotation=0))
                if not pages:
                    raise CorruptedFileError("No image frames could be read from the file.")
                if frame_count > 1:
                    warnings_list.append(f"Multi-page image with {len(pages)} frames detected.")
                return ImageInspection(
                    format=fmt,
                    mime_type=mime,
                    page_count=len(pages),
                    pages=pages,
                    warnings=warnings_list,
                )
    except CorruptedFileError:
        raise
    except Image.DecompressionBombError as exc:
        raise CorruptedFileError(f"Image is too large to decode safely: {exc}") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise CorruptedFileError(f"Image could not be decoded: {exc}") from exc


def iter_reference_images(path: Path, max_pixels: int) -> Iterator[tuple[int, np.ndarray]]:
    """Yield ``(page_number, BGR uint8 array)`` upright reference images one frame at a time.

    Memory stays bounded for multi-page TIFFs: each frame is decoded, oriented,
    converted and yielded before the next frame is loaded.
    """
    try:
        with Image.open(path) as im:
            frame_count = int(getattr(im, "n_frames", 1) or 1)
            for index in range(frame_count):
                if index > 0:
                    im.seek(index)
                try:
                    frame = im.copy()
                except Exception as exc:
                    raise CorruptedFileError(f"Image page {index + 1} could not be decoded: {exc}") from exc
                upright = ImageOps.exif_transpose(frame)
                rgb = flatten_to_rgb(upright)
                width, height = rgb.size
                if width * height > max_pixels:
                    raise CorruptedFileError(
                        f"Image page {index + 1} is {width}x{height} pixels, exceeding the configured limit."
                    )
                array = np.asarray(rgb, dtype=np.uint8)
                bgr = np.ascontiguousarray(array[:, :, ::-1])
                del array, rgb, upright, frame
                yield index + 1, bgr
                del bgr
    except CorruptedFileError:
        raise
    except Image.DecompressionBombError as exc:
        raise CorruptedFileError(f"Image is too large to decode safely: {exc}") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise CorruptedFileError(f"Image could not be decoded: {exc}") from exc


def create_image_preview(path: Path, output_path: Path, max_side: int = 1600) -> None:
    """Write an upright PNG preview of the first frame (EXIF orientation applied)."""
    try:
        with Image.open(path) as im:
            im.seek(0)
            frame = im.copy()
        upright = ImageOps.exif_transpose(frame)
        rgb = flatten_to_rgb(upright)
        rgb.thumbnail((max_side, max_side), Image.LANCZOS)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rgb.save(output_path, format="PNG", optimize=True)
    except Exception as exc:
        raise CorruptedFileError(f"Could not render image preview: {exc}") from exc


def image_rotation_from_orientation(orientation: int) -> int:
    """Convert EXIF orientation to clockwise rotation applied during normalization."""
    return {1: 0, 2: 0, 3: 180, 4: 180, 5: 90, 6: 90, 7: 270, 8: 270}.get(orientation, 0)
