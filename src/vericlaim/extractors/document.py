"""Local text/OCR extraction for policy, accident, and supporting documents."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

from ..evidence import Issue, item
from ..intake import Attachment
from . import ocr


def _normalized(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


def read_lines(attachment: Attachment) -> tuple[list[tuple[str, str, float, bool]], list[Issue]]:
    """Read every page locally, falling back to OCR when text is unavailable."""
    path, ref = attachment.path, attachment.source_ref
    lines: list[tuple[str, str, float, bool]] = []
    issues: list[Issue] = []

    def ocr_lines(location: str, reader, *args) -> None:
        try:
            recognized = reader(*args)
        except ImportError:
            issues.append(Issue("extraction_failed", f"{ref}#{location}", "OCR unavailable; install VeriClaim with the ocr extra"))
        except (OSError, ValueError) as exc:
            issues.append(Issue("low_quality", f"{ref}#{location}", f"cannot read document with OCR ({type(exc).__name__})"))
        except Exception as exc:
            issues.append(Issue("extraction_failed", f"{ref}#{location}", f"OCR failed ({type(exc).__name__})"))
        else:
            lines.extend((f"{location}&ocr_line={n}", text, confidence, True)
                         for n, (text, confidence) in enumerate(recognized, 1))

    try:
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            from pypdf import PdfReader
            with path.open("rb") as handle:
                for page_number, page in enumerate(PdfReader(handle).pages, 1):
                    page_lines = (page.extract_text() or "").splitlines()
                    lines.extend((f"page={page_number}&line={n}", line, 1.0, False)
                                 for n, line in enumerate(page_lines, 1))
                    # A PDF can contain a tiny amount of selectable metadata while
                    # the actual page remains a scan. Treat that as unusable text
                    # and give the local OCR path a chance.
                    selectable_chars = sum(len(line.strip()) for line in page_lines)
                    if selectable_chars < 20:
                        ocr_lines(f"page={page_number}", ocr.pdf_lines, path, page_number)
        elif suffix in {".jpg", ".jpeg", ".png", ".webp"}:
            ocr_lines("page=1", ocr.photo_lines, path)
        else:
            lines.extend((f"L{n}", line, 1.0, False)
                         for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1))
    except Exception as exc:
        issues.append(Issue("low_quality", ref, f"cannot read document ({type(exc).__name__})"))
    if not any(text.strip() for _, text, _, _ in lines):
        issues.append(Issue("low_quality", ref, "no readable document text"))
    return lines, issues


def _first(lines: list[tuple[str, str, float, bool]], pattern: str) -> tuple[str, str, float, bool] | None:
    regex = re.compile(pattern, re.I)
    for location, line, confidence, from_ocr in lines:
        match = regex.search(line.strip())
        if match:
            return location, match.group(1).strip(), confidence, from_ocr
    return None


def _number(raw: str) -> float | None:
    value = raw.strip().replace("\u202f", "").replace(" ", "")
    if "," in value and "." in value:
        value = value.replace(".", "").replace(",", ".")
    elif "," in value:
        value = value.replace(",", ".")
    try:
        return float(value)
    except ValueError:
        return None


def extract(attachment: Attachment, category: str, id_suffix: str = "") -> tuple[list[dict], list[Issue]]:
    lines, issues = read_lines(attachment)
    text = "\n".join(line for _, line, _, _ in lines)
    source_type = "pdf" if attachment.path.suffix.lower() == ".pdf" else "image"
    entries: list[dict] = []
    evidence_category = category.replace("_", "-")

    def add(field: str, result, claim: str, *, value=None) -> None:
        if result is None:
            return
        location, raw, confidence, from_ocr = result
        extracted = raw if value is None else value
        attrs = {field: extracted, "document_category": category}
        if from_ocr:
            attrs["extraction_method"] = "paddleocr"
            if confidence < 0.85:
                attrs["uncertain"] = True
                issues.append(Issue("low_quality", f"{attachment.source_ref}#{location}",
                                    f"OCR confidence for {field} is below 0.85", category))
        evidence_field = field.replace("_", "-")
        entries.append(item(f"ev-doc-{evidence_category}-{evidence_field}{id_suffix}", source_type,
                            f"{attachment.source_ref}#{location}", claim.format(extracted), attrs, confidence=confidence))

    policy = _first(lines, r"(?:num[ée]ro de police|policy\s+(?:number|id)|police)\s*[:#-]?\s*([A-Z0-9-]+)")
    add("policy_id", policy, "The document states policy {}.")
    incident_date = _first(lines, r"(?:date du sinistre|date accident|date de l'incident|incident date|accident date)\s*[:#-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})")
    if incident_date:
        raw_date = incident_date[1]
        try:
            normalized = date.fromisoformat(raw_date).isoformat() if "-" in raw_date else datetime.strptime(raw_date, "%d/%m/%Y").date().isoformat()
            add("incident_date", incident_date, "The document states incident date {}.", value=normalized)
        except ValueError:
            issues.append(Issue("extraction_failed", attachment.source_ref, "invalid incident date format", category))
    event = _first(lines, r"(?:type de sinistre|incident type|event type)\s*[:#-]?\s*(.+)")
    if event:
        normalized = "mechanical_failure" if any(term in _normalized(event[1]) for term in ("mechanical", "panne mecanique")) else "collision" if "collision" in _normalized(event[1]) else None
        if normalized:
            add("incident_type", event, "The document states incident type {}.", value=normalized)
    location = _first(lines, r"(?:lieu|location)\s*[:#-]?\s*(.+)")
    add("location", location, "The document states location {}.")
    amount = _first(lines, r"(?:montant des r[ée]parations d[ée]clar[ée]|declared amount|montant d[ée]clar[ée])\s*[:#-]?\s*([0-9 .,,\u202f]+)\s*(?:EUR|€)")
    if amount:
        numeric = _number(amount[1])
        if numeric is not None:
            add("declared_amount_eur", amount, "The document states a declared amount of {} EUR.", value=numeric)
    if category == "accident_report":
        description = re.search(r"(?:description des faits|incident description)\s*\n(.+?)(?:\n(?:montant d[ée]clar[ée]|declared amount)|\Z)", text, re.I | re.S)
        if description:
            value = " ".join(description.group(1).split())
            add("description", ("document", value, 1.0, False), "The report describes: {}")

    if category == "policy":
        effective_from = _first(lines, r"(?:date d'effet|effective from|start date)\s*[:#-]?\s*(\d{4}-\d{2}-\d{2})")
        effective_to = _first(lines, r"(?:date d'échéance|date d'echeance|effective to|end date)\s*[:#-]?\s*(\d{4}-\d{2}-\d{2})")
        add("effective_from", effective_from, "The policy is effective from {}.")
        add("effective_to", effective_to, "The policy is effective to {}.")
        coverage = _first(lines, r"(?:garantie(?:s)?|coverage)\b\s*[:#-]?\s*(.+)")
        if coverage:
            coverage_value = ["collision_damage"] if "collision" in _normalized(coverage[1]) else [coverage[1]]
            add("coverage", coverage, "The policy states coverage {}.", value=coverage_value)
        deductible = _first(lines, r"(?:franchise|deductible)\s*[:#-]?\s*([0-9 .,,\u202f]+)\s*(?:EUR|€)")
        if deductible:
            numeric = _number(deductible[1])
            if numeric is not None:
                add("deductible_eur", deductible, "The policy states a deductible of {} EUR.", value=numeric)
    return entries, issues
