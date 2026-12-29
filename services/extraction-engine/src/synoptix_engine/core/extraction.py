"""Extraction pipeline for Synoptix visual data extraction engine."""

import asyncio
import base64
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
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


class PyMuPDFWrapper:
    """Wrapper for PDF text extraction using available PDF libraries.

    Falls back to PIL-based rendering when PyMuPDF is not available.
    """

    @staticmethod
    def extract_text_native(pdf_path: str, page_num: int = 1) -> Optional[str]:
        """Extract text from a specific PDF page using native methods."""
        try:
            import fitz  # Try PyMuPDF alternative
            doc = fitz.open(pdf_path)
            if page_num > len(doc):
                return None
            page = doc[page_num - 1]
            text = page.get_text("text")
            doc.close()
            return text.strip() if text else None
        except ImportError:
            pass

        try:
            import pymupdf
            doc = pymupdf.open(pdf_path)
            if page_num > len(doc):
                return None
            page = doc[page_num - 1]
            text = page.get_text("text")
            doc.close()
            return text.strip() if text else None
        except ImportError:
            pass

        # Fallback: render page as image and use OCR later
        return None

    @staticmethod
    def render_page_as_image(
        pdf_path: str,
        page_num: int = 1,
        scale: float = 2.0,
    ) -> Optional[np.ndarray]:
        """Render a PDF page as a numpy array image."""
        try:
            import fitz
            doc = fitz.open(pdf_path)
            if page_num > len(doc):
                doc.close()
                return None
            page = doc[page_num - 1]
            mat = fitz.Matrix(scale, scale)  # zoom factor
            pix = page.get_pixmap(matrix=mat)
            img_data = pix.tobytes("png")
            doc.close()
            img = Image.open(io.BytesIO(img_data))
            return np.array(img)
        except ImportError:
            pass

        try:
            import pymupdf
            doc = pymupdf.open(pdf_path)
            if page_num > len(doc):
                doc.close()
                return None
            page = doc[page_num - 1]
            mat = pymupdf.Matrix(scale, scale)
            pix = page.get_pixmap(matrix=mat)
            img_data = pix.tobytes("png")
            doc.close()
            img = Image.open(io.BytesIO(img_data))
            return np.array(img)
        except ImportError:
            pass

        return None


class OCREngine:
    """OCR engine using PaddleOCR (lazy-loaded)."""

    def __init__(self, lang: str = "en"):
        self.lang = lang
        self._model = None
        self._initialized = False
        self._executor = ThreadPoolExecutor(max_workers=2)

    def _ensure_loaded(self):
        """Lazy-load PaddleOCR model."""
        if not self._initialized:
            try:
                from paddleocr import PaddleOCR
                self._model = PaddleOCR(lang=self.lang, use_angle_cls=True, show_log=False)
                self._initialized = True
            except ImportError:
                self._model = None
                self._initialized = True  # Mark as initialized but unavailable

    async def extract_text(
        self,
        image: np.ndarray,
        lang: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Extract text with bounding boxes and confidence scores."""
        self._ensure_loaded()

        if self._model is None:
            return []

        # Run OCR in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(
            self._executor,
            lambda: self._model.ocr(image, lang=lang or self.lang)
        )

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
                bbox_obj = BoundingBox(x=round(x_min, 2), y=round(y_min, 2), width=round(x_max - x_min, 2), height=round(y_max - y_min, 2))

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

        if self._model is None:
            return {"full_text": "", "elements": []}

        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(
            self._executor,
            lambda: self._model.ocr(image, lang=self.lang)
        )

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

                bbox_obj = BoundingBox(x=round(x_min, 2), y=round(y_min, 2), width=round(x_max - x_min, 2), height=round(y_max - y_min, 2))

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
        result = self.job_manager.get_job(job_id)
        if not result:
            result = ExtractionResult(
                request_id=job_id,
                document_id=document_id,
                status="queued",
            )
            self.job_manager._jobs[job_id] = result

        self.job_manager.update_job(job_id, "processing")

        try:
            # Load image using PIL
            pil_image = Image.open(image_path)
            image_array = np.array(pil_image)

            # Convert RGBA to RGB if needed
            if image_array.shape[2] == 4:
                image_array = cv2.cvtColor(image_array, cv2.COLOR_RGBA2BGR)
            elif image_array.shape[2] == 1:
                image_array = cv2.cvtColor(image_array, cv2.COLOR_GRAY2BGR)
            elif image_array.shape[2] == 3:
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
            if self.enable_ocr and self.ocr_engine._model is not None:
                ocr_elements = await self.ocr_engine.extract_text(image_array)
            else:
                ocr_elements = []

            # Build element results
            elements = []
            for ocr_elem in ocr_elements:
                element = ElementId(
                    id=f"elem_{hash(ocr_elem['text']) % 10000}_{id(ocr_elem)}",
                    element_type="text",
                    source_document_id=document_id,
                    page_number=1,
                    bounding_box=ocr_elem["bounding_box"],
                    original_value=ocr_elem["text"],
                    normalized_value=ocr_elem["text"].strip() if ocr_elem["text"] else "",
                    extraction_method="paddleocr" if self.ocr_engine._model else "none",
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
            self.job_manager._jobs[job_id] = result

        self.job_manager.update_job(job_id, "processing")

        try:
            # Try native text extraction first
            pdf_document = None
            try:
                import fitz
                pdf_document = fitz.open(pdf_path)
            except ImportError:
                try:
                    import pymupdf
                    pdf_document = pymupdf.open(pdf_path)
                except ImportError:
                    pass

            total_pages = len(pdf_document) if pdf_document else 0

            # Determine which pages to process
            page_numbers = pages or list(range(1, max(total_pages, 1) + 1))

            all_elements = []

            for page_num in page_numbers:
                if page_num < 1 or page_num > max(total_pages, 1):
                    continue

                page_elements = []

                if pdf_document:
                    # Try native text extraction
                    page = pdf_document[page_num - 1]
                    native_text = page.get_text("text").strip()

                    if native_text:
                        # Extract blocks from native text
                        # Simple extraction: just the full page text as one element
                        bbox = BoundingBox(x=0, y=0, width=1, height=1)  # placeholder
                        element = ElementId(
                            id=f"native_page{page_num}",
                            element_type="text",
                            source_document_id=document_id,
                            page_number=page_num,
                            bounding_box=bbox,
                            original_value=native_text,
                            normalized_value=native_text,
                            extraction_method="pymupdf_native",
                            confidence=None,
                            provenance="extracted",
                            supporting_evidence=[{"method": "pymupdf", "detail": "native_text_extraction"}],
                        )
                        page_elements.append(element)

                    # If no significant native text, OCR fallback
                    if not native_text or len(native_text) < 20:
                        # Render page to image at high DPI
                        try:
                            mat = fitz.Matrix(2.0, 2.0) if 'fitz' in dir() else pymupdf.Matrix(2.0, 2.0)
                            pix = page.get_pixmap(matrix=mat)
                            pix_data = pix.tobytes("png")

                            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                                tmp.write(pix_data)
                                tmp_path = tmp.name

                            try:
                                img = np.array(Image.open(tmp_path))
                                ocr_result = await self.ocr_engine.extract_text(img)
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
                        except Exception:
                            pass

                    pdf_document.close()

                all_elements.extend(page_elements)

            result.elements = all_elements
            result.status = "completed"
            result.completed_at = datetime.utcnow()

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