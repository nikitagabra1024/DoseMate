import re

from sqlalchemy.orm import Session

from models import ReportExtraction, ReportTestResult

# Noise / metadata phrases that should never be parsed as lab test names
IGNORED_PREFIXES = (
    "less than",
    "greater than",
    "more than",
    "below",
    "above",
    "up to",
    "patient name",
    "patient id",
    "age",
    "sex",
    "report date",
    "report type",
    "referring doctor",
    "doctor",
    "test name",
    "medicine name",
    "frequency",
    "timing",
    "dose",
    "laboratory results",
    "prescription",
    "important",
    "end of report",
    "synthetic",
    "page ",
    "dm-",
)

# Medicine dosage units — rows with these units belong in the medicine parser, not lab tests
MED_UNITS = {"mg", "mcg", "iu", "tab", "tablet", "tablets", "cap", "capsule", "ml", "drop", "drops"}


def _clean_ref(ref: str | None) -> str | None:
    if not ref:
        return None
    cleaned = re.sub(r"\s+", " ", ref).strip(" :|-")
    return cleaned or None


def _is_ignored_name(name: str) -> bool:
    low = name.strip().lower()
    if not low or len(low) < 2:
        return True
    return any(low.startswith(prefix) for prefix in IGNORED_PREFIXES)


def _confidence_for(unit: str | None, ref: str | None, val: str) -> float:
    if "?" in val or not val.strip():
        return 45.0
    score = 72.0
    if unit:
        score += 12.0
    if ref:
        score += 11.0
    return min(score, 96.0)


def _normalize_ocr_line(line: str) -> str:
    """Fix common EasyOCR slash/letter confusions in known medical units only. Never guesses numbers."""
    norm = re.sub(r"[:|]+", " ", line)
    norm = re.sub(r"\s+", " ", norm).strip()
    unit_fixes = [
        (r"\bmg[lI1|]?d[lL]\b", "mg/dL"),
        (r"\bg[lI1|]?d[lL]\b", "g/dL"),
        (r"\bng[lI1|]?m[lL]\b", "ng/mL"),
        (r"\bpg[lI1|]?m[lL]\b", "pg/mL"),
        (r"\bmm[o0]l[lI1|]?[lL]\b", "mmol/L"),
        (r"\bm[eE]q[lI1|]?[lL]\b", "mEq/L"),
        (r"\bm[lI1]u[lI1|]?[lL]\b", "mIU/L"),
        (r"\bu[lI1]u[lI1|]?m?[lL]\b", "uIU/mL"),
        (r"\b[lI1]u[lI1|]?[lL]\b", "IU/L"),
        (r"\bmcg[lI1|]?d[lL]\b", "mcg/dL"),
    ]
    for pattern, repl in unit_fixes:
        norm = re.sub(pattern, repl, norm, flags=re.IGNORECASE)
    # Fix OCR comma inside decimals like "4,0" -> "4.0"
    norm = re.sub(r"(\d),(\d)", r"\1.\2", norm)
    # Common label OCR slip "HbAic" -> "HbA1c"
    norm = re.sub(r"\bHbA[il]c\b", "HbA1c", norm, flags=re.IGNORECASE)
    return norm


def parse_test_results(extracted_text: str):
    results = []
    raw_lines = [ln.strip() for ln in (extracted_text or "").splitlines() if ln.strip()]

    # Stop parsing lab results once we enter the PRESCRIPTION section
    in_prescription = False

    # Pass 1: Single-line row matching (works with our row-grouped PDF & image extractors)
    row_pattern = re.compile(
        r"^([A-Za-z][A-Za-z0-9\s()/%-]{1,60}?)\s+"
        r"([-+]?\d+(?:\.\d+)?)\s*"
        r"(g/dL|mg/dL|mmol/L|mEq/L|ng/mL|pg/mL|mIU/L|uIU/mL|IU/L|U/L|%|cells/uL|K/uL|M/uL|fL|g/L|mg/L|mcg/dL)"
        r"(?:\s+((?:Less than|More than|Below|Above|<|>|<=|>=)?\s*[-+]?\d+(?:\.\d+)?(?:(?:\s*[-–to]+\s*|\s+)[-+]?\d+(?:\.\d+)?)?))?$",
        re.IGNORECASE,
    )

    for line in raw_lines:
        low = line.lower()
        if "prescription" in low and "test" not in low:
            in_prescription = True
            continue
        if in_prescription:
            continue

        # Normalize separators & common OCR unit slash confusions
        norm = _normalize_ocr_line(line)

        m = row_pattern.match(norm)
        if m:
            test_name = m.group(1).strip(" -:")
            test_value = m.group(2).strip()
            unit = m.group(3).strip()
            ref = _clean_ref(m.group(4))
            if _is_ignored_name(test_name):
                continue
            results.append(
                {
                    "test_name": test_name,
                    "test_value": test_value,
                    "numeric_value": float(test_value),
                    "unit": unit,
                    "reference_range": ref,
                    "confidence_score": _confidence_for(unit, ref, test_value),
                }
            )

    # Pass 2: Fallback for cell-per-line PDF/OCR text (e.g. old raw extraction)
    if not results:
        lab_section = []
        in_lab = False
        for ln in raw_lines:
            l = ln.lower()
            if "laboratory" in l or "test name" in l:
                in_lab = True
                continue
            if "prescription" in l or "medicine name" in l:
                break
            if in_lab:
                if l in ("result", "unit", "reference range", "value", "normal range"):
                    continue
                lab_section.append(ln)

        unit_re = re.compile(
            r"^(g/dL|mg/dL|mmol/L|mEq/L|ng/mL|pg/mL|mIU/L|uIU/mL|IU/L|U/L|%|g/L|mg/L|mcg/dL)$",
            re.IGNORECASE,
        )
        num_re = re.compile(r"^[-+]?\d+(?:\.\d+)?$")
        i = 0
        while i + 2 < len(lab_section):
            name = lab_section[i]
            val = lab_section[i + 1]
            unit = lab_section[i + 2]
            if not _is_ignored_name(name) and num_re.match(val) and unit_re.match(unit):
                ref = None
                step = 3
                if i + 3 < len(lab_section):
                    nxt = lab_section[i + 3]
                    if re.search(r"\d", nxt) and not unit_re.match(nxt):
                        ref = _clean_ref(nxt)
                        step = 4
                results.append(
                    {
                        "test_name": name,
                        "test_value": val,
                        "numeric_value": float(val),
                        "unit": unit,
                        "reference_range": ref,
                        "confidence_score": _confidence_for(unit, ref, val),
                    }
                )
                i += step
            else:
                i += 1

    # Filter out any accidental medicine rows
    results = [r for r in results if (r["unit"] or "").lower() not in MED_UNITS]
    return results


def save_test_results(report_id: int, db: Session):
    extraction = db.query(ReportExtraction).filter(ReportExtraction.report_id == report_id).first()
    if not extraction:
        return {"status": "error", "message": "OCR extraction not found for this report"}

    parsed_results = parse_test_results(extraction.extracted_text or "")

    try:
        # Remove previous unconfirmed/pending rows on re-extract so junk rows like "Less than 200" clear cleanly
        db.query(ReportTestResult).filter(
            ReportTestResult.report_id == report_id,
            ReportTestResult.verification_status.in_(["PENDING", "NEEDS_REVIEW"]),
        ).delete(synchronize_session=False)

        if not parsed_results:
            db.commit()
            return {
                "status": "success",
                "report_id": report_id,
                "total_results": 0,
                "message": "No structured test results could be identified. Manual review is required.",
            }

        for result in parsed_results:
            db.add(
                ReportTestResult(
                    report_id=report_id,
                    test_name=result["test_name"],
                    test_value=result["test_value"],
                    numeric_value=result["numeric_value"],
                    unit=result["unit"],
                    reference_range=result["reference_range"],
                    confidence_score=result.get("confidence_score", 90.0),
                    verification_status="PENDING",
                )
            )

        db.commit()
        return {
            "status": "success",
            "report_id": report_id,
            "total_results": len(parsed_results),
            "message": f"{len(parsed_results)} test result(s) extracted and saved for verification",
        }
    except Exception:
        db.rollback()
        raise
