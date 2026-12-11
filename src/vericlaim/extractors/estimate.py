"""Extract labeled estimate fields from text, PDFs, or local OCR."""

import math
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from ..evidence import Issue, item
from ..intake import Attachment, PHOTO_EXTENSIONS
from . import ocr

ZONES = {"aile avant gauche": "front_left_fender", "portiere avant gauche": "front_left_door",
         "front left fender": "front_left_fender", "front left door": "front_left_door"}
OCR_MIN_CONFIDENCE = 0.85


def normalize(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


def parse_field(line: str) -> tuple[str, dict] | None:
    match = re.fullmatch(
        r"(r[ée]f[ée]rence(?: du devis)?|date du devis|estimate date|zone|repair zones?|"
        r"montant total ttc|total ttc|total incl\.? tax)(?:\s*:\s*|\s+)(.+)",
        unicodedata.normalize("NFC", line.strip()), re.I)
    if not match:
        return None
    key = normalize(match[1])
    value = match[2].strip()
    if not value or value.startswith(":"):
        return None
    if key.startswith("reference"):
        return "reference", {"estimate_reference": value}
    if key in {"date du devis", "estimate date"}:
        try:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                normalized = date.fromisoformat(value).isoformat()
            elif key == "date du devis" and re.fullmatch(r"\d{2}/\d{2}/\d{4}", value):
                normalized = datetime.strptime(value, "%d/%m/%Y").date().isoformat()
            else:
                return None
        except ValueError:
            return None
        return "date", {"estimate_date": normalized}
    if key in {"zone", "repair zone", "repair zones"}:
        text = normalize(value).replace("-", " ")
        zones = list(dict.fromkeys(code for phrase, code in ZONES.items() if phrase in text))
        return "zones", {"zones": zones, "zone_text": value}
    amount = re.fullmatch(r"(\d+(?:[ ,.\u202f\u00a0]\d{3})*(?:[,.]\d{2})?)\s*(?:EUR|€)", value, re.I)
    if amount:
        digits = re.sub(r"\D", "", amount[1])
        numeric = float(Decimal(digits).scaleb(-2 if re.search(r"[,.]\d{2}$", amount[1]) else 0))
        if math.isfinite(numeric):
            return "amount", {"amount_eur": numeric, "tax_included": True}
    return None


def extract(attachment: Attachment, id_suffix: str = "") -> tuple[list[dict], list[Issue]]:
    ref = attachment.source_ref
    entries, issues, lines = {}, [], []

    def read_ocr(location, reader, *args):
        try:
            recognized = reader(*args)
        except ImportError:
            issues.append(Issue("extraction_failed", f"{ref}#{location}", "OCR unavailable; install VeriClaim with the ocr extra"))
        except (OSError, ValueError) as exc:
            issues.append(Issue("low_quality", f"{ref}#{location}", f"cannot read document with OCR ({type(exc).__name__})"))
        except Exception as exc:  # An OCR runtime failure must preserve text and other attachments.
            issues.append(Issue("extraction_failed", f"{ref}#{location}", f"OCR failed ({type(exc).__name__})"))
        else:
            if not any(text.strip() for text, _ in recognized):
                issues.append(Issue("low_quality", f"{ref}#{location}", "OCR found no readable text"))
            lines.extend((f"{location}&ocr_line={n}", text, confidence, True)
                         for n, (text, confidence) in enumerate(recognized, 1))

    try:
        suffix = attachment.path.suffix.lower()
        if suffix == ".pdf":
            with attachment.path.open("rb") as handle:
                for number, page in enumerate(PdfReader(handle).pages, 1):
                    text = (page.extract_text() or "").splitlines()
                    lines.extend((f"page={number}&line={n}", line, 1.0, False) for n, line in enumerate(text, 1))
                    if not any(line.strip() for line in text) or (not any(map(parse_field, text)) and page.images):
                        read_ocr(f"page={number}", ocr.pdf_lines, attachment.path, number)
        elif suffix in PHOTO_EXTENSIONS:
            read_ocr("page=1", ocr.photo_lines, attachment.path)
        else:
            text = attachment.path.read_text(encoding="utf-8").splitlines()
            lines.extend((f"L{n}", line, 1.0, False) for n, line in enumerate(text, 1))
    except (OSError, UnicodeError, PyPdfError, ValueError) as exc:
        issues.append(Issue("low_quality", ref, f"cannot read estimate ({type(exc).__name__})"))
    if not any(line.strip() for _, line, _, _ in lines):
        return [], issues or [Issue("low_quality", ref, "no readable estimate text")]

    ambiguous = set()
    uncertain = set()
    for location, line, confidence, from_ocr in lines:
        parsed = parse_field(line)
        if parsed is None:
            continue
        field, attrs = parsed
        previous = entries.get(field)
        if from_ocr and not OCR_MIN_CONFIDENCE <= confidence <= 1:
            # Keep the candidate and its provenance visible, but mark it
            # uncertain so arbitration cannot use it for an automatic result.
            if previous is None or confidence > previous["confidence"]:
                attrs["extraction_method"] = "paddleocr"
                attrs["uncertain"] = True
                entries[field] = item(f"ev-pdf-estimate-{field}{id_suffix}", "pdf", f"{ref}#{location}",
                                      f"The estimate states: {line.strip()}", attrs, confidence=confidence)
                uncertain.add(field)
            continue
        if previous and {k: v for k, v in previous["attributes"].items() if k != "extraction_method"} != attrs:
            ambiguous.add(field)
        if not previous or confidence > previous["confidence"]:
            if from_ocr:
                attrs["extraction_method"] = "paddleocr"
            entries[field] = item(f"ev-pdf-estimate-{field}{id_suffix}", "pdf", f"{ref}#{location}",
                                  f"The estimate states: {line.strip()}", attrs, confidence=confidence)
            uncertain.discard(field)
    for field in ambiguous:
        del entries[field]
    missing = {"reference", "date", "zones", "amount"} - entries.keys()
    if uncertain:
        issues.append(Issue("low_quality", ref, "low-confidence OCR fields: " + ", ".join(sorted(uncertain))))
    if missing:
        issues.append(Issue("extraction_failed", ref, "missing or conflicting fields: " + ", ".join(sorted(missing))))
    return list(entries.values()), issues
