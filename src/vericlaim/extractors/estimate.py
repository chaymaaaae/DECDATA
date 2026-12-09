"""Parse the labeled synthetic estimate layout from TXT or a text-based PDF."""

import re
import unicodedata
from datetime import date
from decimal import Decimal

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from ..evidence import Issue, item
from ..intake import Attachment

ZONES = {"aile avant gauche": "front_left_fender", "portiere avant gauche": "front_left_door"}


def normalize(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


def extract(attachment: Attachment, id_suffix: str = "") -> tuple[list[dict], list[Issue]]:
    ref = attachment.source_ref
    entries = {}
    try:
        if attachment.path.suffix.lower() == ".pdf":
            with attachment.path.open("rb") as handle:
                pages = [page.extract_text() or "" for page in PdfReader(handle).pages]
            lines = [(f"page={p}&line={n}", line) for p, text in enumerate(pages, 1)
                     for n, line in enumerate(text.splitlines(), 1)]
        else:
            lines = [(f"L{n}", line) for n, line in enumerate(attachment.path.read_text(encoding="utf-8").splitlines(), 1)]
    except (OSError, UnicodeError, PyPdfError, ValueError) as exc:
        return [], [Issue("low_quality", ref, f"cannot read estimate ({type(exc).__name__})")]
    if not any(line.strip() for _, line in lines):
        return [], [Issue("low_quality", ref, "no readable estimate text; OCR is not enabled")]
    ambiguous = set()
    for location, line in lines:
        heading, sep, value = line.partition(":")
        value = value.strip()
        if not sep or not value:
            continue
        key = normalize(heading.strip())
        if key == "reference":
            field, attrs = "reference", {"estimate_reference": value}
        elif key == "date du devis":
            try:
                if date.fromisoformat(value).isoformat() != value:
                    continue
            except ValueError:
                continue
            field, attrs = "date", {"estimate_date": value}
        elif key == "zone":
            zones = [code for phrase, code in ZONES.items() if phrase in normalize(value)]
            field, attrs = "zones", {"zones": zones, "zone_text": value}
        elif key == "montant total ttc":
            match = re.fullmatch(r"(\d+(?:[ ,.\u202f\u00a0]\d{3})*(?:[,.]\d{2})?)\s*(?:EUR|€)", value, re.I)
            if not match:
                continue
            amount = re.sub(r"\D", "", match[1])
            numeric = Decimal(amount).scaleb(-2 if re.search(r"[,.]\d{2}$", match[1]) else 0)
            field, attrs = "amount", {"amount_eur": float(numeric), "tax_included": True}
        else:
            continue
        if field in entries and entries[field]["attributes"] != attrs:
            ambiguous.add(field)
        entries.setdefault(field, item(f"ev-pdf-estimate-{field}{id_suffix}", "pdf", f"{ref}#{location}",
                                       f"The estimate states: {line.strip()}", attrs))
    for field in ambiguous:
        del entries[field]
    missing = {"reference", "date", "zones", "amount"} - entries.keys()
    issues = [Issue("extraction_failed", ref, "missing or conflicting fields: " + ", ".join(sorted(missing)))] if missing else []
    return list(entries.values()), issues
