"""OCR + language detection pipeline (PRD Component D, Block 6)."""

from modules.ocr.engine import (
    BaseOcrEngine,
    EasyOcrEngine,
    OcrEngineResult,
    OcrError,
    TesseractOcrEngine,
    available_engines,
    create_default_engines,
    run_ocr_on_image,
)
from modules.ocr.language import SUPPORTED_LANGUAGES, detect_language
from modules.ocr.processor import OcrMemeResult, process_meme_ocr

__all__ = [
    "BaseOcrEngine",
    "EasyOcrEngine",
    "OcrEngineResult",
    "OcrError",
    "OcrMemeResult",
    "SUPPORTED_LANGUAGES",
    "TesseractOcrEngine",
    "available_engines",
    "create_default_engines",
    "detect_language",
    "process_meme_ocr",
    "run_ocr_on_image",
]
