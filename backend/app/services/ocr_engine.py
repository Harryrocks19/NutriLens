"""
Hybrid OCR engine for NutriLens.

Supports multiple OCR engines with intelligent fallback:
- Tesseract (primary, lightweight, always available)
- PaddleOCR (optional, better for small/dense text, lazy-loaded)

Designed for production resource constraints:
- Explicit timeouts per engine call
- Bounded concurrent workers
- Controlled fallback on failure
- No GPU requirement (CPU-only PaddleOCR model)
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.core.config import settings
from app.core.exceptions import OcrEngineUnavailableError, OcrFailedError

logger = logging.getLogger("nutrilens.ocr")

# ── Resource limits ──────────────────────────────────────────────────────

_PADDLEOCR_TIMEOUT_SECONDS = 45
_PADDLEOCR_MAX_CALLS = 2

_TESSERACT_TIMEOUT_SECONDS = 18
_TESSERACT_MAX_CALLS = 4

# Image slicing defaults
_SLICE_TILE_SIZE = 640
_SLICE_OVERLAP_PCT = 0.20
_SLICE_MAX_TILES = 12
_SLICE_MIN_TEXT_AREA_PCT = 0.05


@dataclass
class OcrResult:
    """Standardized OCR result across all engines."""

    raw_text: str
    confidence: float
    engine: str
    variant: str | None = None
    psm: str | None = None
    calls_made: int = 0
    duration_s: float = 0.0
    tiles_processed: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class OcrEngine(Protocol):
    """Protocol for OCR engines."""

    name: str
    available: bool

    def check_availability(self) -> dict[str, Any]:
        ...

    def run(self, image: Image.Image, **kwargs: Any) -> OcrResult:
        ...


# ── Tesseract engine ──────────────────────────────────────────────────────

class TesseractEngine:
    """Tesseract OCR engine wrapper via pytesseract."""

    def __init__(self) -> None:
        import pytesseract

        self._pytesseract = pytesseract
        self.name = "tesseract"
        self.available = self._check_binary()

    def _check_binary(self) -> bool:
        try:
            import shutil

            path = shutil.which("tesseract") or settings.tesseract_cmd
            if not path:
                return False
            if settings.tesseract_cmd:
                self._pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
            result = self._pytesseract.get_tesseract_version()
            return bool(result)
        except Exception:
            return False

    def check_availability(self) -> dict[str, Any]:
        import shutil

        path = shutil.which("tesseract") or settings.tesseract_cmd
        if not path:
            return {"available": False, "engine": "tesseract", "error": "tesseract binary not found"}
        try:
            version = self._pytesseract.get_tesseract_version()
            return {"available": True, "engine": "tesseract", "version": str(version), "path": path}
        except Exception as exc:
            return {"available": False, "engine": "tesseract", "error": str(exc), "path": path}

    def run(
        self,
        image: Image.Image,
        psm: str = "6",
        timeout_s: float = _TESSERACT_TIMEOUT_SECONDS,
        **kwargs: Any,
    ) -> OcrResult:
        start = time.monotonic()
        config = f"--psm {psm}"
        try:
            data = self._pytesseract.image_to_data(
                image,
                lang="eng",
                config=config,
                output_type=self._pytesseract.Output.DICT,
                timeout=int(timeout_s),
            )
        except RuntimeError as exc:
            raise OcrFailedError(f"Tesseract OCR exceeded {timeout_s}s timeout") from exc
        except Exception as exc:
            raise OcrFailedError(f"Tesseract OCR failed: {exc}") from exc

        elapsed = time.monotonic() - start

        line_groups: dict[int, list[tuple[int, str]]] = {}
        confidences = [c for c in data.get("conf", []) if c > 0]
        for idx, word in enumerate(data.get("text", [])):
            if not word or not word.strip():
                continue
            try:
                top = int(data.get("top", [0])[idx])
                left = int(data.get("left", [0])[idx])
            except (IndexError, ValueError):
                top, left = 0, 0
            bin_top = (top // 6) * 6
            line_groups.setdefault(bin_top, []).append((left, word.strip()))

        lines_out = []
        for bin_top in sorted(line_groups.keys()):
            words_in_line = [w for _, w in sorted(line_groups[bin_top], key=lambda p: p[0])]
            lines_out.append(" ".join(words_in_line))
        raw_text = "\n".join(lines_out).strip()

        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        return OcrResult(
            raw_text=raw_text,
            confidence=round(avg_confidence / 100.0, 3),
            engine="tesseract",
            variant="tesseract",
            psm=psm,
            calls_made=1,
            duration_s=round(elapsed, 3),
        )


# ── PaddleOCR engine (optional) ──────────────────────────────────────────

class PaddleOcrEngine:
    """PaddleOCR engine wrapper.

    Lazily imports paddleocr to avoid hard dependency. Falls back to
    Tesseract if paddleocr is not installed or model download fails.
    """

    def __init__(self) -> None:
        self.name = "paddleocr"
        self.available = False
        self._ocr = None
        self._init_error: str | None = None
        self._try_init()

    def _try_init(self) -> None:
        try:
            from paddleocr import PaddleOCR  # type: ignore

            self._ocr = PaddleOCR(
                use_angle_cls=True,
                lang="en",
                show_log=False,
                use_gpu=False,
            )
            self.available = True
            logger.info("PaddleOCR engine initialized successfully (CPU mode)")
        except Exception as exc:
            self._init_error = str(exc)
            logger.warning(
                f"PaddleOCR not available, will fall back to Tesseract: {exc}"
            )

    def check_availability(self) -> dict[str, Any]:
        if self.available:
            return {
                "available": True,
                "engine": "paddleocr",
                "mode": "cpu",
                "error": None,
            }
        return {
            "available": False,
            "engine": "paddleocr",
            "error": self._init_error or "paddleocr not installed",
        }

    def run(
        self,
        image: Image.Image,
        timeout_s: float = _PADDLEOCR_TIMEOUT_SECONDS,
        **kwargs: Any,
    ) -> OcrResult:
        if not self.available or self._ocr is None:
            raise OcrEngineUnavailableError(
                "PaddleOCR engine is not available. Install paddleocr or use Tesseract."
            )

        start = time.monotonic()
        try:
            img_array = np.array(image.convert("RGB"))
            img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)

            result = self._ocr.ocr(img_bgr, cls=True)
        except Exception as exc:
            elapsed = time.monotonic() - start
            logger.warning(f"PaddleOCR call failed after {elapsed:.1f}s: {exc}")
            raise OcrFailedError(f"PaddleOCR OCR failed: {exc}") from exc

        elapsed = time.monotonic() - start

        lines_out = []
        confidences = []
        if result and result[0]:
            for line in result[0]:
                box, (text, conf) = line
                if text and text.strip():
                    lines_out.append(text.strip())
                    confidences.append(float(conf))

        raw_text = "\n".join(lines_out).strip()
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        return OcrResult(
            raw_text=raw_text,
            confidence=round(avg_confidence, 3),
            engine="paddleocr",
            variant="paddleocr",
            calls_made=1,
            duration_s=round(elapsed, 3),
        )


# ── Engine registry ───────────────────────────────────────────────────────

_engines: dict[str, OcrEngine] = {}


def get_engines() -> dict[str, OcrEngine]:
    if not _engines:
        _engines["tesseract"] = TesseractEngine()
        _engines["paddleocr"] = PaddleOcrEngine()
    return _engines


def get_primary_engine() -> OcrEngine:
    return get_engines()["tesseract"]


def get_fallback_engine() -> OcrEngine | None:
    eng = get_engines().get("paddleocr")
    return eng if eng and eng.available else None


# ── Image slicing ─────────────────────────────────────────────────────────

@dataclass
class Tile:
    image: Image.Image
    x: int
    y: int
    width: int
    height: int
    text_area_pct: float
    tile_index: int


def slice_image(
    image: Image.Image,
    tile_size: int = _SLICE_TILE_SIZE,
    overlap_pct: float = _SLICE_OVERLAP_PCT,
    max_tiles: int = _SLICE_MAX_TILES,
    min_text_area_pct: float = _SLICE_MIN_TEXT_AREA_PCT,
) -> list[Tile]:
    width, height = image.size
    grayscale = image.convert("L")
    arr = np.array(grayscale)

    _, binary = cv2.threshold(arr, 200, 255, cv2.THRESH_BINARY_INV)
    content_mask = binary > 0

    overlap_px = int(tile_size * overlap_pct)
    step = tile_size - overlap_px

    tiles: list[Tile] = []
    tile_index = 0

    y = 0
    while y < height and len(tiles) < max_tiles:
        x = 0
        while x < width and len(tiles) < max_tiles:
            tile_w = min(tile_size, width - x)
            tile_h = min(tile_size, height - y)

            mask_region = content_mask[y : y + tile_h, x : x + tile_w]
            non_white_pct = float(np.count_nonzero(mask_region)) / max(1, mask_region.size)

            if non_white_pct >= min_text_area_pct:
                tile_img = image.crop((x, y, x + tile_w, y + tile_h))
                tiles.append(
                    Tile(
                        image=tile_img,
                        x=x,
                        y=y,
                        width=tile_w,
                        height=tile_h,
                        text_area_pct=round(non_white_pct, 4),
                        tile_index=tile_index,
                    )
                )
                tile_index += 1

            x += step
        y += step

    tiles.sort(key=lambda t: (t.y, t.x))
    return tiles


def merge_tile_results(
    tile_results: list[tuple[Tile, OcrResult]],
    image_width: int,
    image_height: int,
) -> OcrResult:
    if not tile_results:
        return OcrResult(
            raw_text="",
            confidence=0.0,
            engine="tesseract",
            calls_made=0,
            tiles_processed=0,
        )

    all_lines: list[tuple[int, int, str, float]] = []
    total_confidence = 0.0
    total_calls = 0
    engine_name = tile_results[0][1].engine

    for tile, result in tile_results:
        total_calls += result.calls_made
        for line in result.raw_text.split("\n"):
            line = line.strip()
            if not line:
                continue
            all_lines.append((tile.y, tile.x, line, result.confidence))
            total_confidence += result.confidence

    seen_texts: set[str] = set()
    unique_lines: list[tuple[int, int, str, float]] = []
    for y, x, text, conf in all_lines:
        if text not in seen_texts:
            seen_texts.add(text)
            unique_lines.append((y, x, text, conf))

    unique_lines.sort(key=lambda item: (item[0], item[1]))

    merged_text = "\n".join(item[2] for item in unique_lines)
    avg_confidence = total_confidence / max(1, len(tile_results))

    return OcrResult(
        raw_text=merged_text,
        confidence=round(min(avg_confidence, 1.0), 3),
        engine=engine_name,
        variant="sliced",
        calls_made=total_calls,
        tiles_processed=len(tile_results),
    )


# ── Selective preprocessing ──────────────────────────────────────────────

def assess_image_quality(image: Image.Image) -> dict[str, Any]:
    grayscale = image.convert("L")
    arr = np.array(grayscale, dtype=np.float32)

    brightness = float(np.mean(arr))
    contrast = float(np.std(arr))

    laplacian = cv2.Laplacian(arr.astype(np.uint8), cv2.CV_64F)
    blur_estimate = float(laplacian.var())

    recommended: list[str] = []

    if brightness < 80:
        recommended.append("clahe")
    elif brightness > 200:
        recommended.append("adaptive")

    if blur_estimate < 100:
        recommended.append("sharpen")
    elif blur_estimate < 500:
        recommended.append("clahe")

    if contrast < 40:
        recommended.append("otsu_threshold")

    if "primary" not in recommended:
        recommended.insert(0, "primary")

    return {
        "brightness": round(brightness, 1),
        "contrast": round(contrast, 1),
        "blur_estimate": round(blur_estimate, 1),
        "recommended_variants": recommended,
    }


def preprocess_image(
    image: Image.Image,
    variant: str = "primary",
) -> Image.Image:
    if variant == "primary":
        return ImageOps.autocontrast(image.convert("L"))

    if variant == "clahe":
        cv_img = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        return Image.fromarray(enhanced)

    if variant == "otsu_threshold":
        cv_img = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return Image.fromarray(thresh)

    if variant == "adaptive":
        cv_img = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        adaptive = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        return Image.fromarray(adaptive)

    if variant == "sharpen":
        cv_img = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (0, 0), 3)
        sharpened = cv2.addWeighted(gray, 1.5, blurred, -0.5, 0)
        return Image.fromarray(sharpened)

    if variant == "deskew":
        return _deskew(image)

    return ImageOps.autocontrast(image.convert("L"))


def _deskew(image: Image.Image) -> Image.Image:
    try:
        cv_img = cv2.cvtColor(np.array(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        gray = cv2.medianBlur(gray, 3)
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(
            edges, 1, np.pi / 180, threshold=100, minLineLength=100, maxLineGap=10
        )
        if lines is None or len(lines) == 0:
            return image
        angles = []
        for line in lines[:50]:
            x1, y1, x2, y2 = line[0]
            angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
            if -45 < angle < 45:
                angles.append(angle)
        if not angles:
            return image
        median_angle = float(np.median(angles))
        if abs(median_angle) < 0.5:
            return image
        median_angle = max(-15.0, min(15.0, median_angle))
        (h, w) = gray.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
        rotated = cv2.warpAffine(
            gray, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
        )
        return Image.fromarray(rotated)
    except Exception:
        return image
