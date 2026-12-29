"""Real local extraction orchestration for image and PDF documents."""

from __future__ import annotations

import time
from pathlib import Path
from threading import Event
from typing import Any, Callable, Optional

import numpy as np

from synoptix_engine import ENGINE_VERSION
from synoptix_engine.charts import detect_charts
from synoptix_engine.config import Settings
from synoptix_engine.core.errors import (
    ExtractionError,
    JobCancelledError,
    OCRUnavailableError,
    UnsupportedFormatError,
)
from synoptix_engine.core.models import TextLine, Word
from synoptix_engine.extractors.images import inspect_image_file, iter_reference_images
from synoptix_engine.extractors.lines import group_words_into_lines, sort_lines_reading_order
from synoptix_engine.extractors.pdf import (
    extract_native_tables,
    extract_native_text,
    inspect_pdf_file,
    open_pdf,
    render_pdf_page_bgr,
)
from synoptix_engine.ocr.base import OcrAvailability, OcrEngine
from synoptix_engine.ocr.tesseract import get_default_ocr_engine
from synoptix_engine.preprocessing.operations import (
    AffineTransform,
    PreprocessRequest,
    prepare_for_ocr,
    rotate_image_clockwise,
)
from synoptix_engine.schemas.common import BBox
from synoptix_engine.schemas.result import (
    EvidenceRecord,
    ExtractionResult,
    PageResult,
    PreprocessingReport,
    TextLineResult,
    TextWordResult,
)
from synoptix_engine.utilities.geometry import Box
from synoptix_engine.utilities.ids import new_id
from synoptix_engine.utilities.timing import current_rss_bytes

ProgressCallback = Callable[[float, str], None]


class ExtractionPipeline:
    """Page-at-a-time document processing; all OCR runs through local Tesseract."""

    def __init__(self, settings: Optional[Settings] = None, ocr_engine: Optional[OcrEngine] = None) -> None:
        self.settings = settings or Settings.from_env()
        self.ocr = ocr_engine or get_default_ocr_engine(
            self.settings.tesseract_cmd,
            list(self.settings.ocr_default_languages),
        )

    def inspect(self, path: Path) -> dict[str, Any]:
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            info = inspect_pdf_file(path, self.settings.pdf_dpi, self.settings.max_pdf_pages)
            return {
                "kind": "pdf",
                "page_count": info.page_count,
                "pages": [page.__dict__ for page in info.pages],
                "warnings": info.warnings,
                "metadata": info.metadata,
            }
        if suffix in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}:
            info = inspect_image_file(path, self.settings.max_image_pixels)
            return {
                "kind": "image",
                "format": info.format,
                "mime_type": info.mime_type,
                "page_count": info.page_count,
                "pages": [page.__dict__ for page in info.pages],
                "warnings": info.warnings,
            }
        raise UnsupportedFormatError(f"Unsupported document format: {suffix or 'unknown'}.")

    def availability(self) -> OcrAvailability:
        if not self.settings.ocr_enabled:
            return OcrAvailability(
                available=False,
                error="OCR is disabled by SYNOPTIX_OCR_ENABLED.",
                executable=self.settings.tesseract_cmd,
            )
        return self.ocr.availability()

    def extract(
        self,
        path: Path,
        *,
        document_id: str,
        job_id: str,
        config: Optional[dict[str, Any]] = None,
        progress: Optional[ProgressCallback] = None,
        cancel_event: Optional[Event] = None,
    ) -> ExtractionResult:
        started = time.perf_counter()
        before_memory = current_rss_bytes()
        config = config or {}
        options = config.get("options", config)
        if not isinstance(options, dict):
            raise ExtractionError("Extraction options must be a JSON object.")
        inspection = self.inspect(path)
        selected_pages = self._selected_pages(options.get("pages"), inspection["page_count"])
        language_request = options.get("languages")
        languages = language_request if isinstance(language_request, list) else None
        extract_text = options.get("extract_text", True) is not False
        extract_tables = options.get("extract_tables", True) is not False
        extract_charts = options.get("extract_charts", True) is not False
        if not any((extract_text, extract_tables, extract_charts)):
            raise ExtractionError("At least one extraction output must be enabled.")

        text_results: list[TextLineResult] = []
        evidence: list[EvidenceRecord] = []
        page_results: list[PageResult] = []
        table_results = []
        chart_results = []
        warnings = list(inspection.get("warnings", []))
        metadata = dict(inspection.get("metadata", {}))
        metadata.update(
            {
                "kind": inspection["kind"],
                "coordinate_space": "normalized",
                "requested_extraction_type": config.get("extraction_type", "auto"),
                "selected_pages": selected_pages,
            }
        )
        selected = set(selected_pages)
        total = len(selected_pages)

        if inspection["kind"] == "image":
            frames = iter_reference_images(path, self.settings.max_image_pixels)
            for page_number, image in frames:
                if page_number not in selected:
                    continue
                self._check_cancel(cancel_event)
                page_lines, page, page_warnings = self._extract_raster_page(
                    image,
                    page_number=page_number,
                    document_id=document_id,
                    languages=languages,
                    options=options,
                    source="image",
                    extract_text=extract_text,
                )
                page_results.append(page)
                warnings.extend(page_warnings)
                if extract_text:
                    text_results.extend(page_lines)
                    evidence.extend(self._evidence_from_lines(page_lines, document_id))
                if extract_tables:
                    raw_tables = self._detect_image_tables(image, page_lines, page_number)
                    built_tables = self._build_tables(
                        raw_tables, document_id, page.width, page.height
                    )
                    table_results.extend(built_tables)
                if extract_charts:
                    page_charts = detect_charts(
                        image, page_lines, page=page_number, document_id=document_id
                    )
                    chart_results.extend(page_charts)
                    page.chart_count = len(page_charts)
                    evidence.extend(self._evidence_from_chart(chart) for chart in page_charts)
                    warnings.extend(warning for chart in page_charts for warning in chart.warnings)
                if progress:
                    progress(len(page_results) / total * 100, f"Processed page {page_number}")
        else:
            pdf = open_pdf(path)
            try:
                metadata.setdefault("pdf_page_count", int(pdf.page_count))
                for ordinal, page_number in enumerate(selected_pages, 1):
                    self._check_cancel(cancel_event)
                    pdf_page = pdf[page_number - 1]
                    dimensions = inspection["pages"][page_number - 1]
                    page_w, page_h = int(dimensions["width"]), int(dimensions["height"])
                    native = extract_native_text(
                        pdf_page, page_number, self.settings.pdf_dpi, page_w, page_h
                    )
                    use_native = native.alnum_chars >= 8
                    page_warnings: list[str] = []
                    if use_native:
                        lines = sort_lines_reading_order(native.lines)
                        for line in lines:
                            line.id = line.id or new_id("txt")
                        source = "digital"
                        text_source = "native"
                        if extract_tables:
                            raw_tables = extract_native_tables(
                                pdf_page,
                                page_number,
                                self.settings.pdf_dpi,
                                page_w,
                                page_h,
                                native.words,
                            )
                            table_results.extend(self._build_tables(raw_tables, document_id, page_w, page_h))
                    else:
                        raster = render_pdf_page_bgr(pdf_page, self.settings.pdf_dpi)
                        lines, page, page_warnings = self._extract_raster_page(
                            raster,
                            page_number=page_number,
                            document_id=document_id,
                            languages=languages,
                            options=options,
                            source="scanned",
                            extract_text=extract_text,
                        )
                        page_results.append(page)
                        if extract_text:
                            text_results.extend(lines)
                            evidence.extend(self._evidence_from_lines(lines, document_id))
                        page.warnings.extend(page_warnings)
                        if extract_tables:
                            raw_tables = self._detect_image_tables(raster, lines, page_number)
                            table_results.extend(self._build_tables(raw_tables, document_id, page_w, page_h))
                        if extract_charts:
                            page_charts = detect_charts(
                                raster, lines, page=page_number, document_id=document_id
                            )
                            chart_results.extend(page_charts)
                            page.chart_count = len(page_charts)
                            evidence.extend(self._evidence_from_chart(chart) for chart in page_charts)
                            warnings.extend(warning for chart in page_charts for warning in chart.warnings)
                        warnings.extend(page_warnings)
                        if progress:
                            progress(ordinal / total * 100, f"Processed page {page_number}")
                        continue

                    page_lines = [self._line_result(line, document_id, page_w, page_h) for line in lines]
                    page_charts = []
                    if extract_charts:
                        raster = render_pdf_page_bgr(pdf_page, self.settings.pdf_dpi)
                        page_charts = detect_charts(
                            raster, page_lines, page=page_number, document_id=document_id
                        )
                        chart_results.extend(page_charts)
                        evidence.extend(self._evidence_from_chart(chart) for chart in page_charts)
                        warnings.extend(warning for chart in page_charts for warning in chart.warnings)
                    if extract_text:
                        text_results.extend(page_lines)
                        evidence.extend(self._evidence_from_lines(page_lines, document_id))
                    page_results.append(
                        PageResult(
                            page=page_number,
                            width=page_w,
                            height=page_h,
                            dpi=self.settings.pdf_dpi,
                            width_pt=dimensions.get("width_pt"),
                            height_pt=dimensions.get("height_pt"),
                            rotation=int(dimensions.get("rotation", 0)),
                            source=source,
                            text_source=text_source if extract_text else "none",
                            native_text_chars=native.alnum_chars if use_native else 0,
                            word_count=sum(len(line.words) for line in lines),
                            line_count=len(page_lines) if extract_text else 0,
                            table_count=sum(1 for table in table_results if table.page == page_number),
                            chart_count=len(page_charts),
                            warnings=page_warnings,
                        )
                    )
                    if progress:
                        progress(ordinal / total * 100, f"Processed page {page_number}")
            finally:
                pdf.close()

        evidence.extend(self._evidence_from_table(table) for table in table_results)
        self._check_cancel(cancel_event)
        duration_ms = (time.perf_counter() - started) * 1000
        after_memory = current_rss_bytes()
        metadata["memory_rss_before_bytes"] = before_memory
        metadata["memory_rss_after_bytes"] = after_memory
        availability = self.availability()
        metadata["ocr"] = {
            "available": availability.available,
            "engine": availability.engine,
            "version": availability.version,
        }
        widths = [page.width for page in page_results]
        heights = [page.height for page in page_results]
        return ExtractionResult(
            job_id=job_id,
            document_id=document_id,
            engine_version=ENGINE_VERSION,
            coordinate_space="normalized",
            page_width=max(widths, default=0),
            page_height=max(heights, default=0),
            pages=page_results,
            duration_ms=round(duration_ms, 3),
            warnings=warnings,
            metadata=metadata,
            text=text_results,
            tables=table_results,
            charts=chart_results,
            evidence=evidence,
            elements=evidence,
        )

    @staticmethod
    def _selected_pages(requested: Any, page_count: int) -> list[int]:
        if requested is None:
            return list(range(1, page_count + 1))
        if not isinstance(requested, list) or any(not isinstance(page, int) for page in requested):
            raise ExtractionError("The pages option must be a list of 1-based page numbers.")
        pages = sorted(set(requested))
        if not pages or pages[0] < 1 or pages[-1] > page_count:
            raise ExtractionError(f"Page selection must be between 1 and {page_count}.")
        return pages

    @staticmethod
    def _check_cancel(cancel_event: Optional[Event]) -> None:
        if cancel_event and cancel_event.is_set():
            raise JobCancelledError("Extraction was cancelled.")

    def _extract_raster_page(
        self,
        image: np.ndarray,
        *,
        page_number: int,
        document_id: str,
        languages: Optional[list[str]],
        options: dict[str, Any],
        source: str,
        extract_text: bool,
    ) -> tuple[list[TextLineResult], PageResult, list[str]]:
        availability = self.availability()
        if not availability.available:
            raise OCRUnavailableError(availability.error or OCRUnavailableError.default_message)
        preprocessing = options.get("preprocessing", {})
        if not isinstance(preprocessing, dict):
            raise ExtractionError("Preprocessing options must be a JSON object.")
        requested = PreprocessRequest(
            deskew=preprocessing.get("deskew"),
            denoise=preprocessing.get("denoise"),
            contrast_enhance=preprocessing.get("contrast_enhance"),
            binarize=preprocessing.get("binarize"),
            upscale=preprocessing.get("upscale"),
            mode="explicit" if preprocessing else "auto",
        )

        warnings: list[str] = []
        orientation_transform = AffineTransform.identity()
        oriented = image
        if self.settings.auto_rotate:
            orientation = self.ocr.detect_orientation(image, timeout=self.settings.ocr_timeout_seconds)
            if orientation and orientation.confidence >= 10 and orientation.rotate_clockwise_degrees:
                turns = orientation.rotate_clockwise_degrees // 90
                oriented, matrix = rotate_image_clockwise(image, turns)
                orientation_transform = AffineTransform.from_matrix(matrix)
                warnings.append(
                    f"Page orientation corrected by {orientation.rotate_clockwise_degrees} degrees "
                    f"(OSD confidence {orientation.confidence:.1f})."
                )

        prepared = prepare_for_ocr(oriented, requested)
        full_transform = orientation_transform.compose(prepared.transform.matrix)
        ocr_result = self.ocr.recognize(
            prepared.image,
            languages=languages,
            psm=self.settings.ocr_psm,
            timeout=self.settings.ocr_timeout_seconds,
        )
        height, width = image.shape[:2]
        words: list[Word] = []
        for order, item in enumerate(ocr_result.words):
            box = Box(item.x, item.y, item.width, item.height)
            mapped = full_transform.apply_box(box).clamp(width, height)
            if mapped.width <= 0 or mapped.height <= 0:
                continue
            words.append(
                Word(
                    text=item.text,
                    box=mapped,
                    confidence=item.confidence,
                    source="ocr",
                    method="tesseract",
                    block=item.block,
                    paragraph=item.paragraph,
                    line=item.line,
                    order=order,
                )
            )
        lines = group_words_into_lines(page_number, words, id_factory=lambda _page: new_id("txt"))
        page_lines = [self._line_result(line, document_id, width, height) for line in sort_lines_reading_order(lines)]
        report = PreprocessingReport(steps=prepared.steps, metrics=prepared.metrics)
        page = PageResult(
            page=page_number,
            width=width,
            height=height,
            dpi=72.0,
            source=source,
            text_source="ocr" if extract_text else "none",
            ocr_word_count=len(words),
            word_count=len(words),
            line_count=len(page_lines) if extract_text else 0,
            preprocessing=report,
            warnings=warnings,
        )
        return page_lines, page, warnings

    @staticmethod
    def _line_result(line: TextLine, document_id: str, width: int, height: int) -> TextLineResult:
        box = line.box.clamp(width, height)
        words = []
        for index, word in enumerate(line.words):
            word_box = word.box.clamp(width, height)
            words.append(
                TextWordResult(
                    index=index,
                    text=word.text,
                    original_text=word.text,
                    bbox=BBox(**word_box.normalize(width, height)),
                    bbox_pixels=BBox(**word_box.to_dict(2)),
                    confidence=word.confidence,
                    source=word.source,
                    method=word.method,
                )
            )
        return TextLineResult(
            id=line.id or new_id("txt"),
            element_type="text",
            type="text",
            source_document_id=document_id,
            page=line.page,
            bbox=BBox(**box.normalize(width, height)),
            bbox_pixels=BBox(**box.to_dict(2)),
            original_value=line.text,
            normalized_value=line.text,
            extraction_method=line.method,
            method=line.method,
            confidence=line.confidence,
            provenance="extracted",
            supporting_evidence=[
                {"type": "ocr", "source": line.source, "word_count": len(line.words)}
            ],
            reading_order=line.order,
            text=line.text,
            source=line.source,
            words=words,
            font_size_px=line.font_size,
            is_bold=line.is_bold,
        )

    @staticmethod
    def _evidence_from_lines(lines: list[TextLineResult], document_id: str) -> list[EvidenceRecord]:
        return [
            EvidenceRecord(
                id=line.id,
                element_id=line.id,
                element_type="text",
                type="text",
                source_document_id=document_id,
                page=line.page,
                bbox=line.bbox,
                bbox_pixels=line.bbox_pixels,
                original_value=line.original_value,
                normalized_value=line.normalized_value,
                method=line.method,
                extraction_method=line.extraction_method,
                confidence=line.confidence,
                provenance=line.provenance,
                warnings=line.warnings,
                supporting_evidence=line.supporting_evidence,
            )
            for line in lines
        ]

    @staticmethod
    def _build_tables(raw_tables, document_id: str, page_width: int, page_height: int):
        from synoptix_engine.tables.reconstruct import build_table_result

        built = []
        for raw in raw_tables:
            table = build_table_result(
                raw,
                element_id=new_id("tbl"),
                document_id=document_id,
                page_width=page_width,
                page_height=page_height,
            )
            if table is not None:
                built.append(table)
        return built

    @staticmethod
    def _detect_image_tables(image: np.ndarray, lines: list[TextLineResult], page_number: int):
        from synoptix_engine.tables.detect import detect_image_tables

        return detect_image_tables(image, lines, page_number)

    @staticmethod
    def _evidence_from_table(table) -> EvidenceRecord:
        return EvidenceRecord(
            id=table.id,
            element_id=table.id,
            element_type="table",
            type="table",
            source_document_id=table.source_document_id,
            page=table.page,
            bbox=table.bbox,
            bbox_pixels=table.bbox_pixels,
            original_value=table.original_value,
            normalized_value=table.normalized_value,
            method=table.method,
            extraction_method=table.extraction_method,
            confidence=table.confidence,
            provenance=table.provenance,
            warnings=table.warnings,
            supporting_evidence=table.supporting_evidence,
        )

    @staticmethod
    def _evidence_from_chart(chart) -> EvidenceRecord:
        return EvidenceRecord(
            id=chart.id,
            element_id=chart.id,
            element_type="chart",
            type="chart",
            source_document_id=chart.source_document_id,
            page=chart.page,
            bbox=chart.bbox,
            bbox_pixels=chart.bbox_pixels,
            original_value=chart.original_value,
            normalized_value=chart.normalized_value,
            method=chart.method,
            extraction_method=chart.extraction_method,
            confidence=chart.confidence,
            provenance=chart.provenance,
            warnings=chart.warnings,
            supporting_evidence=chart.supporting_evidence,
        )

