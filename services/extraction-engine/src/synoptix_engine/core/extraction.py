"""Extraction pipeline for Synoptix visual data extraction engine."""

import asyncio
import base64
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pymupdf  # PyMuPDF
import cv2
from PIL import Image

from ...core.models import (
    ElementId,
    ElementType,
    BoundingBox,
    Provenance,
    ExtractionRequest,
    ExtractionResult,
    ExtractionJobManager,
)


class ImagePreprocessor:
    """Image preprocessing utilities for OCR and extraction."""

    @staticmethod
    def resize_image(
        image: np.ndarray,
        max_width: int = 2048,
        max_height: int = 2048,
    ) -> np.ndarray:
        """Resize image while maintaining aspect ratio."""
        h, w = image.shape[:2]
        if w > max_width or h > max_height:
            ratio = min(max_width / w, max_height / h)
            new_w = int(w * ratio)
            new_h = int(h * ratio)
            image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
        return image

    @staticmethod
    def convert_to_grayscale(image: np.ndarray) -> np.ndarray:
        """Convert BGR image to grayscale."""
        if len(image.shape) == 3:
            return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        return image

    @staticmethod
    def apply_adaptive_threshold(
        image: np.ndarray,
        block_size: int = 11,
        c_value: int = 2,
    ) -> np.ndarray:
        """Apply adaptive thresholding for binarization."""
        return cv2.adaptiveThreshold(
            image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block_size, c_value
        )

    @staticmethod
    def deskew(image: np.ndarray) -> np.ndarray:
        """Deskew image using moment-based approach."""
        moments = cv2.moments(image)
        if moments["mu02"] == 0:
            return image
        angle = moments["mu11"] / moments["mu02"]
        (h, w) = image.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, -angle * 180 / np.pi, 1)
        rotated = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        return rotated

    @staticmethod
    def denoise(image: np.ndarray) -> np.ndarray:
        """Apply non-local means denoising."""
        if len(image.shape) == 3:
            return cv2.fastNlDenoiseColored(image, h=10, hColor=10, templateWindowSize=7)
        return cv2.fastNlDenoise(image, h=10)


class OCREngine:
    """OCR engine using PaddleOCR."""

    def __init__(self, lang: str = "en"):
        self.lang = lang
        self._model = None
        self._initialized = False

    def _ensure_loaded(self):
        """Lazy-load PaddleOCR model."""
        if not self._initialized:
            from paddleocr import PaddleOCR
            self._model = PaddleOCR(lang=self.lang, use_angle_cls=True, show_log=False)
            self._initialized = True

    async def extract_text(
        self,
        image: np.ndarray,
        lang: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Extract text with bounding boxes and confidence scores."""
        self._ensure_loaded()
        lang = lang or self.lang

        # Run OCR
        results = self._model.ocr(image, lang=lang)

        elements = []
        if results and results[0]:
            for line in results[0]:
                # line: [bbox, (text, confidence)]
                bbox = line[0]
                text = line[1][0]
                confidence = line[1][1]

                # Convert to our bounding box format
                xs = [p[0] for p in bbox]
                ys = [p[1] for p in bbox]
                x_min, x_max = min(xs), max(xs)
                y_min, y_max = min(ys), max(ys)
                bbox_obj = BoundingBox(x=x_min, y=y_min, width=x_max - x_min, height=y_max - y_min)

                elements.append({
                    "text": text,
                    "confidence": confidence,
                    "bounding_box": bbox_obj,
                    "provenance": "extracted",
                })

        return elements

    async def extract_formatted(
        self,
        image: np.ndarray,
    ) -> Dict[str, Any]:
        """Extract text with formatting information."""
        self._ensure_loaded()

        results = self._model.ocr(image, lang=self.lang)

        formatted_text = ""
        all_elements = []

        if results and results[0]:
            for line in results[0]:
                bbox = line[0]
                text = line[1][0]
                confidence = line[1][1]

                xs = [p[0] for p in bbox]
                ys = [p[1] for p in bbox]
                x_min, x_max = min(xs), max(xs)
                y_min, y_max = min(ys), max(ys)

                bbox_obj = BoundingBox(x=x_min, y=y_min, width=x_max - x_min, height=y_max - y_min)

                formatted_text += text + " "
                all_elements.append({
                    "text": text,
                    "confidence": confidence,
                    "bounding_box": bbox_obj,
                })

        return {
            "full_text": formatted_text.strip(),
            "elements": all_elements,
        }


class ExtractionPipeline:
    """Main extraction pipeline for documents and images."""

    def __init__(
        self,
        job_manager: Optional[ExtractionJobManager] = None,
        ocr_lang: str = "en",
        enable_ocr: bool = True,
        enable_preprocessing: bool = True,
    ):
        self.job_manager = job_manager or ExtractionJobManager()
        self.ocr_engine = OCREngine(lang=ocr_lang)
        self.enable_ocr = enable_ocr
        self.enable_preprocessing = enable_preprocessing

    async def extract_from_image(
        self,
        image_path: str,
        document_id: str,
        job_id: str,
    ) -> ExtractionResult:
        """Extract data from an image file."""
        from ..api.schemas import ExtractionConfig

        result = self.job_manager.get_job(job_id)
        if not result:
            result = ExtractionResult(
                request_id=job_id,
                document_id=document_id,
                status="queued",
            )
            self.job_manager.create_job.__self__.job_manager._jobs[job_id] = result

        self.job_manager.update_job(job_id, "processing")

        try:
            # Load image
            pil_image = Image.open(image_path)
            image_array = np.array(pil_image)

            # Convert RGB to BGR for OpenCV
            if image_array.shape[2] == 3:
                image_array = cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)

            # Apply preprocessing if enabled
            if self.enable_preprocessing:
                image_array = ImagePreprocessor.resize_image(image_array)
                image_array = ImagePreprocessor.convert_to_grayscale(image_array)
                image_array = ImagePreprocessor.deskew(image_array)
                image_array = ImagePreprocessor.denoise(image_array)
                # Adaptive threshold for binarization
                image_array = ImagePreprocessor.apply_adaptive_threshold(image_array)

            # Extract text using OCR
            if self.enable_ocr:
                ocr_elements = await self.ocr_engine.extract_text(image_array)
            else:
                ocr_elements = []

            # Build element results
            elements = []
            for ocr_elem in ocr_elements:
                element = ElementId(
                    id=f"elem_{ocr_elem['text'][:20]}_{id(image_array)}",
                    element_type="text",
                    source_document_id=document_id,
                    page_number=1,
                    bounding_box=ocr_elem["bounding_box"],
                    original_value=ocr_elem["text"],
                    normalized_value=ocr_elem["text"].strip(),
                    extraction_method="paddleocr",
                    confidence=ocr_elem["confidence"],
                    provenance="extracted",
                    supporting_evidence=[{"method": "paddleocr", "detail": "line-level"}],
                )
                elements.append(element)

            result.elements = elements
            result.status = "completed"
            result.completed_at = datetime.utcnow()

        except Exception as e:
            result.status = "failed"
            result.errors = [str(e)]
            result.completed_at = datetime.utcnow()

        return result

    async def extract_from_pdf(
        self,
        pdf_path: str,
        document_id: str,
        job_id: str,
        pages: Optional[List[int]] = None,
    ) -> ExtractionResult:
        """Extract data from a PDF document."""
        result = self.job_manager.get_job(job_id)
        if not result:
            result = ExtractionResult(
                request_id=job_id,
                document_id=document_id,
                status="queued",
            )
            self.job_manager.create_job.__self__.job_manager._jobs[job_id] = result

        self.job_manager.update_job(job_id, "processing")

        try:
            pdf_document = pymupdf.open(pdf_path)
            total_pages = len(pdf_document)

            # Determine which pages to process
            page_numbers = pages or list(range(1, total_pages + 1))

            all_elements = []

            for page_num in page_numbers:
                if page_num < 1 or page_num > total_pages:
                    continue

                # Get page content
                page = pdf_document[page_num - 1]  # 0-indexed

                # Try native text extraction first
                text_dict = page.get_text("dict")

                page_elements = []

                # Extract blocks
                for block in text_dict.get("blocks", []):
                    if block["type"] == 0:  # Text block
                        block_text = block.get("text", "").strip()
                        if not block_text:
                            continue

                        # Get block bounding box
                        bbox_data = block.get("bbox", [])
                        if len(bbox_data) >= 4:
                            x_min, y_min, x_max, y_max = bbox_data[:4]
                            bbox = BoundingBox(x=x_min, y=y_min, width=x_max - x_min, height=y_max - y_min)
                        else:
                            continue

                        # Extract lines within block
                        lines_text = []
                        for line in block.get("lines", []):
                            line_text_parts = []
                            for span in line.get("spans", []):
                                line_text_parts.append(span.get("text", ""))
                                # Extract size info for confidence approximation
                            lines_text.append(" ".join(line_text_parts))

                        if lines_text:
                            page_elements.append({
                                "text": block_text,
                                "bounding_box": bbox,
                                "provenance": "extracted",
                                "method": "pymupdf_native",
                            })

                    elif block["type"] == 1:  # Image block
                        # Handle images - extract if possible
                        pass

                # If no native text found or OCR should be used for this page
                # Check if page has meaningful text
                has_significant_text = any(
                    len(el.get("text", "").strip()) > 0
                    for el in page_elements
                )

                if not has_significant_text:
                    # OCR fallback for scanned pages
                    # Render page to image at high DPI
                    mat = pymupdf.Matrix(2.0, 2.0)  # 2x zoom for better quality
                    pix = page.get_pixmap(matrix=mat)
                    pix_data = pix.tobytes("png")

                    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                        tmp.write(pix_data)
                        tmp_path = tmp.name

                    try:
                        ocr_result = await self.ocr_engine.extract_text(
                            cv2.imread(tmp_path)
                        )
                        for ocr_elem in ocr_result:
                            element = ElementId(
                                id=f"ocr_page{page_num}_{ocr_elem['text'][:15]}",
                                element_type="text",
                                source_document_id=document_id,
                                page_number=page_num,
                                bounding_box=ocr_elem["bounding_box"],
                                original_value=ocr_elem["text"],
                                normalized_value=ocr_elem["text"].strip(),
                                extraction_method="paddleocr_ocr_fallback",
                                confidence=ocr_elem["confidence"],
                                provenance="extracted",
                                supporting_evidence=[{"method": "paddleocr", "detail": f"scanned_page_{page_num}"}],
                            )
                            page_elements.append(element)
                    finally:
                        os.unlink(tmp_path)

                all_elements.extend(page_elements)

            # Also extract tables if configured
            # TODO: table extraction

            result.elements = all_elements
            result.status = "completed"
            result.completed_at = datetime.utcnow()

            pdf_document.close()

        except Exception as e:
            result.status = "failed"
            result.errors = [str(e)]
            result.completed_at = datetime.utcnow()

        return result

    async def extract_from_document(
        self,
        file_path: str,
        document_id: str,
        job_id: str,
        pages: Optional[List[int]] = None,
    ) -> ExtractionResult:
        """Extract data from a document (image or PDF)."""
        file_path = Path(file_path)
        ext = file_path.suffix.lower()

        if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff"):
            return await self.extract_from_image(file_path, document_id, job_id)
        elif ext == ".pdf":
            return await self.extract_from_pdf(file_path, document_id, job_id, pages)
        else:
            raise ValueError(f"Unsupported file format: {ext}")