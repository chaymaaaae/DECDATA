"""Local PaddleOCR adapter for document photos and rendered PDF pages."""

import sys
import warnings
from contextlib import redirect_stdout
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps


@lru_cache(maxsize=1)
def _engine():
    from paddleocr import PaddleOCR

    return PaddleOCR(device="cpu", enable_mkldnn=False,
                     text_detection_model_name="PP-OCRv5_mobile_det",
                     text_recognition_model_name="latin_PP-OCRv5_mobile_rec",
                     use_doc_orientation_classify=True, use_doc_unwarping=False,
                     use_textline_orientation=True)


def _recognize(image: Image.Image) -> list[tuple[str, float]]:
    import numpy as np

    image.thumbnail((3000, 3000))
    bgr = np.ascontiguousarray(np.asarray(image)[:, :, ::-1])
    # Paddle may print model initialization messages; reserve stdout for CLI JSON.
    with redirect_stdout(sys.stderr):
        results = _engine().predict(bgr, text_rec_score_thresh=0.0)
    return [(str(text), float(score)) for result in results
            for text, score in zip(result["rec_texts"], result["rec_scores"], strict=True)]


def photo_lines(path: Path) -> list[tuple[str, float]]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    return _recognize(image)


def pdf_lines(path: Path, page_number: int) -> list[tuple[str, float]]:
    import pypdfium2 as pdfium

    with pdfium.PdfDocument(path) as document:
        page = document[page_number - 1]
        try:
            scale = min(3, 3000 / max(page.get_size()))
            bitmap = page.render(scale=scale)
            try:
                image = bitmap.to_pil().convert("RGB")
            finally:
                bitmap.close()
        finally:
            page.close()
    return _recognize(image)
