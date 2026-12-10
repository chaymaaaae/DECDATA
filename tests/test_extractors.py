from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from vericlaim.extractors import estimate, ocr
from vericlaim.extractors.image import ImageExtractor
from vericlaim.intake import Attachment

FIXTURES = Path(__file__).resolve().parents[1] / "data/sample-claim"


@pytest.mark.parametrize("contents, code", [(b"\xff\xfe", "low_quality"), (b"\n", "low_quality"),
                                            (b"Reference: DEV-TEST\n", "extraction_failed")])
def test_bad_estimate(tmp_path, contents, code):
    path = tmp_path / "estimate.txt"
    path.write_bytes(contents)
    entries, issues = estimate.extract(Attachment(1, path, path.name, "pdf"))
    assert issues[0].code == code
    if code == "extraction_failed":
        assert entries[0]["attributes"]["estimate_reference"] == "DEV-TEST"


def test_conflicting_totals_are_not_used(tmp_path):
    path = tmp_path / "estimate.txt"
    path.write_text("Reference: DEV-X\nMontant total TTC: 1850 EUR\nMontant total TTC: 2150 EUR\n")
    entries, issues = estimate.extract(Attachment(1, path, path.name, "pdf"))
    assert [entry["evidence_id"] for entry in entries] == ["ev-pdf-estimate-reference"]
    assert "amount" in issues[0].detail


def test_selectable_pdf_does_not_invoke_ocr(tmp_path, monkeypatch):
    def unexpected_ocr(*args):
        pytest.fail("PDF with selectable estimate fields must not invoke OCR")

    monkeypatch.setattr(ocr, "pdf_lines", unexpected_ocr)
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=400)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({
        NameObject("/F1"): DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                             NameObject("/Subtype"): NameObject("/Type1"),
                                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    })})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 350 Td (Reference: DEV-1) Tj "
                    b"0 -20 Td (Date du devis: 2026-11-18) Tj "
                    b"0 -20 Td (Zone: portiere avant gauche) Tj "
                    b"0 -20 Td (Montant total TTC: 1850 EUR) Tj ET")
    page[NameObject("/Contents")] = stream
    path = tmp_path / "estimate.pdf"
    writer.write(path)
    entries, issues = estimate.extract(Attachment(1, path, path.name, "pdf"))
    assert not issues
    amount = next(entry for entry in entries if entry["evidence_id"] == "ev-pdf-estimate-amount")
    assert amount["source_ref"] == "estimate.pdf#page=1&line=4"
    assert amount["attributes"]["amount_eur"] == 1850


def test_svg_filename_alone_cannot_emit_fixture_fact(tmp_path):
    path = tmp_path / "damage-left-side.svg"
    path.write_text("<svg/>")
    entries, issues = ImageExtractor(FIXTURES).extract(Attachment(1, path, path.name, "image"))
    assert not entries
    assert issues[0].code == "invalid_input"


def test_photo_without_model_is_not_evidence_of_no_damage(tmp_path):
    path = tmp_path / "photo.jpg"
    Image.new("RGB", (100, 100)).save(path)
    entries, issues = ImageExtractor(FIXTURES).extract(Attachment(1, path, path.name, "image"))
    assert not entries
    assert issues[0].code == "extraction_failed"


def test_corrupt_photo_recorded_as_low_quality(tmp_path):
    path = tmp_path / "photo.png"
    path.write_bytes(b"not an image")
    entries, issues = ImageExtractor(FIXTURES).extract(Attachment(1, path, path.name, "image"))
    assert not entries
    assert issues[0].code == "low_quality"
