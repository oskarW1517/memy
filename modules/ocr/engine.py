from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

logger = logging.getLogger(__name__)

class OcrError(RuntimeError):
    pass

@dataclass(frozen=True)
class OcrEngineResult:

    text: str
    confidence: float | None
    engine: str

class BaseOcrEngine:

    name: str = "base"

    def read_image(self, image_path: Path) -> OcrEngineResult:
        raise NotImplementedError

class EasyOcrEngine(BaseOcrEngine):

    name = "easyocr"

    def __init__(self, lang_list: Sequence[str] = ("en", "pl"), gpu: bool = False) -> None:
        self._lang_list = list(lang_list)
        self._gpu = gpu
        self._reader = None

    def _get_reader(self):
        if self._reader is None:
            import easyocr

            self._reader = easyocr.Reader(self._lang_list, gpu=self._gpu)
        return self._reader

    def read_image(self, image_path: Path) -> OcrEngineResult:
        try:
            reader = self._get_reader()
            raw = reader.readtext(str(image_path))
        except Exception as exc:
            raise OcrError(f"easyocr failed on {image_path.name}: {exc}") from exc

        texts: list[str] = []
        confidences: list[float] = []
        for item in raw:
            if len(item) < 3:
                continue
            text = str(item[1]).strip()
            if text:
                texts.append(text)
            try:
                confidences.append(float(item[2]))
            except (TypeError, ValueError):
                pass

        text = " ".join(texts).strip()
        confidence = round(sum(confidences) / len(confidences), 4) if confidences else None
        return OcrEngineResult(text=text, confidence=confidence, engine=self.name)

class TesseractOcrEngine(BaseOcrEngine):

    name = "tesseract"

    def __init__(self, lang: str = "pol+eng") -> None:
        self._lang = lang

    def read_image(self, image_path: Path) -> OcrEngineResult:
        try:
            import pytesseract
            from PIL import Image
        except ImportError as exc:
            raise OcrError("pytesseract is not installed") from exc

        try:
            with Image.open(image_path) as img:
                data = pytesseract.image_to_data(
                    img, lang=self._lang, output_type=pytesseract.Output.DICT
                )
        except Exception as exc:
            raise OcrError(f"tesseract failed on {image_path.name}: {exc}") from exc

        words: list[str] = []
        confidences: list[float] = []
        for word, conf in zip(data.get("text", []), data.get("conf", [])):
            word = str(word or "").strip()
            if not word:
                continue
            words.append(word)
            try:
                value = float(conf)
            except (TypeError, ValueError):
                continue
            if 0 <= value <= 100:
                confidences.append(value / 100.0)

        text = " ".join(words).strip()
        confidence = round(sum(confidences) / len(confidences), 4) if confidences else None
        return OcrEngineResult(text=text, confidence=confidence, engine=self.name)

def create_default_engines() -> list[BaseOcrEngine]:
    return [EasyOcrEngine(), TesseractOcrEngine()]

def available_engines() -> list[str]:
    names: list[str] = []
    try:
        import easyocr

        names.append("easyocr")
    except ImportError:
        pass
    try:
        import pytesseract

        names.append("tesseract")
    except ImportError:
        pass
    return names

def run_ocr_on_image(
    image_path: Path,
    engines: Sequence[BaseOcrEngine] | None = None,
) -> OcrEngineResult:
    if not image_path.is_file():
        raise OcrError(f"image not found: {image_path}")

    chain = list(engines) if engines is not None else create_default_engines()
    errors: list[str] = []
    for engine in chain:
        try:
            return engine.read_image(image_path)
        except OcrError as exc:
            errors.append(f"{engine.name}: {exc}")
        except Exception as exc:
            errors.append(f"{engine.name}: {exc!r}")
    raise OcrError("all OCR engines failed — " + "; ".join(errors))
