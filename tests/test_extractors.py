from pathlib import Path

import pytest
from PIL import Image

from vericlaim.extractors import estimate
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
