import re
from datetime import datetime

from sqlalchemy.orm import Session

from models import ExtractedMedicine, ReportExtraction

DOSAGE_RE = re.compile(r"\b(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|units|%))\b", re.IGNORECASE)

FREQ_RE = re.compile(
    r"(once daily|twice daily|thrice daily|once weekly|twice weekly|"
    r"once a day|twice a day|three times a day|every \d+ hours|every night)",
    re.IGNORECASE,
)

LAB_NOISE_RE = re.compile(
    r"(hemoglobin|glucose|cholesterol|vitamin d\s+\d|creatinine|triglycerides|hba1c|tsh|urea|potassium|reference range|mg/dl|g/dl|ng/ml|pg/ml)",
    re.IGNORECASE,
)

IGNORED_MED_NAMES = {
    "medicine name", "dose", "dosage", "frequency", "timing", "instructions",
    "prescription", "important", "end of report",
}


def _confidence_for_med(name: str, dosage: str | None, frequency: str | None) -> float:
    if not name or not dosage or "?" in name or "?" in dosage:
        return 48.0
    score = 80.0
    if frequency:
        score += 12.0
    return min(score, 95.0)


def parse_medicines(extracted_text: str):
    medicines = []
    raw_lines = [ln.strip() for ln in (extracted_text or "").splitlines() if ln.strip()]

    # Focus on the prescription section if present
    start_idx = 0
    for idx, ln in enumerate(raw_lines):
        if "prescription" in ln.lower():
            start_idx = idx + 1
            break
    lines = raw_lines[start_idx:]

    # Pass 1: Single-line medicine rows (e.g. "Metformin 500 mg Once daily After dinner")
    for line in lines:
        low = line.lower()
        if low.startswith("important:") or low.startswith("end of report"):
            break
        if low.startswith("medicine name"):
            continue
        if LAB_NOISE_RE.search(line) and "iu" not in low:
            continue

        cleaned = re.sub(r"^\s*\d+[\.)]\s*", "", line)
        dm = DOSAGE_RE.search(cleaned)
        if not dm:
            continue

        dosage = dm.group(1).strip()
        medicine_name = cleaned[: dm.start()].strip(" :-,")
        if not medicine_name or medicine_name.lower() in IGNORED_MED_NAMES:
            continue

        tail = cleaned[dm.end() :].strip(" :-,")
        fm = FREQ_RE.search(tail)
        frequency = fm.group(1).strip() if fm else None
        if fm:
            instructions = (tail[: fm.start()] + " " + tail[fm.end() :]).strip(" :-,") or None
        else:
            instructions = tail or None

        medicines.append(
            {
                "medicine_name": medicine_name,
                "dosage": dosage,
                "frequency": frequency,
                "instructions": instructions,
                "confidence_score": _confidence_for_med(medicine_name, dosage, frequency),
            }
        )

    # Pass 2: Fallback for cell-per-line OCR output
    if not medicines:
        med_cells = []
        for ln in lines:
            low = ln.lower()
            if low.startswith("important:") or low.startswith("end of report"):
                break
            if low in IGNORED_MED_NAMES:
                continue
            med_cells.append(ln)

        i = 0
        while i + 1 < len(med_cells):
            name = med_cells[i]
            maybe_dose = med_cells[i + 1]
            if name.lower() not in IGNORED_MED_NAMES and DOSAGE_RE.fullmatch(maybe_dose):
                freq = None
                inst = None
                step = 2
                if i + 2 < len(med_cells):
                    fm = FREQ_RE.search(med_cells[i + 2])
                    if fm:
                        freq = fm.group(1).strip()
                        step = 3
                        if i + 3 < len(med_cells) and not DOSAGE_RE.fullmatch(med_cells[i + 3]):
                            inst = med_cells[i + 3]
                            step = 4
                    else:
                        inst = med_cells[i + 2]
                        step = 3
                medicines.append(
                    {
                        "medicine_name": name,
                        "dosage": maybe_dose,
                        "frequency": freq,
                        "instructions": inst,
                        "confidence_score": _confidence_for_med(name, maybe_dose, freq),
                    }
                )
                i += step
            else:
                i += 1

    return medicines


def save_extracted_medicines(report_id: int, db: Session):
    extraction = db.query(ReportExtraction).filter(ReportExtraction.report_id == report_id).first()
    if not extraction:
        return {"status": "error", "message": "OCR extraction not found for this report"}

    parsed_medicines = parse_medicines(extraction.extracted_text or "")

    try:
        # Clear previous PENDING/NEEDS_REVIEW rows on re-extract so results stay clean
        db.query(ExtractedMedicine).filter(
            ExtractedMedicine.report_id == report_id,
            ExtractedMedicine.verification_status.in_(["PENDING", "NEEDS_REVIEW"]),
        ).delete(synchronize_session=False)

        if not parsed_medicines:
            db.commit()
            return {
                "status": "success",
                "report_id": report_id,
                "total_medicines": 0,
                "message": "No medicines identified. Manual review is required.",
            }

        for medicine in parsed_medicines:
            db.add(
                ExtractedMedicine(
                    report_id=report_id,
                    medicine_name=medicine["medicine_name"],
                    dosage=medicine["dosage"],
                    frequency=medicine["frequency"],
                    instructions=medicine["instructions"],
                    confidence_score=medicine.get("confidence_score", 90.0),
                    verification_status="PENDING",
                )
            )

        db.commit()
        return {
            "status": "success",
            "report_id": report_id,
            "total_medicines": len(parsed_medicines),
            "message": f"{len(parsed_medicines)} medicine(s) extracted and saved for verification",
        }
    except Exception:
        db.rollback()
        raise


def get_extracted_medicines(report_id: int, db: Session):
    medicines = db.query(ExtractedMedicine).filter(ExtractedMedicine.report_id == report_id).all()
    return [
        {
            "extracted_medicine_id": m.extracted_medicine_id,
            "report_id": m.report_id,
            "medicine_name": m.medicine_name,
            "dosage": m.dosage,
            "frequency": m.frequency,
            "instructions": m.instructions,
            "confidence_score": m.confidence_score,
            "verification_status": m.verification_status,
        }
        for m in medicines
    ]


def verify_extracted_medicine(
    extracted_medicine_id: int,
    confirmed_by: int,
    db: Session,
    medicine_name: str = None,
    dosage: str = None,
    frequency: str = None,
    instructions: str = None,
    verification_status: str = "CONFIRMED",
):
    medicine = db.query(ExtractedMedicine).filter(ExtractedMedicine.extracted_medicine_id == extracted_medicine_id).first()
    if not medicine:
        return {"status": "error", "message": "Extracted medicine not found"}
    if medicine.verification_status != "PENDING":
        return {"status": "error", "message": "Medicine has already been reviewed"}
    if verification_status not in ["CONFIRMED", "NEEDS_REVIEW", "REJECTED"]:
        return {"status": "error", "message": "Invalid verification status"}

    try:
        if medicine_name is not None:
            medicine.medicine_name = medicine_name
        if dosage is not None:
            medicine.dosage = dosage
        if frequency is not None:
            medicine.frequency = frequency
        if instructions is not None:
            medicine.instructions = instructions
        medicine.verification_status = verification_status
        if verification_status == "CONFIRMED":
            medicine.confirmed_by = confirmed_by
            medicine.confirmed_at = datetime.now()
        else:
            medicine.confirmed_by = None
            medicine.confirmed_at = None

        db.commit()
        db.refresh(medicine)
        return {
            "status": "success",
            "message": "Medicine verification updated",
            "extracted_medicine_id": medicine.extracted_medicine_id,
            "medicine_name": medicine.medicine_name,
            "dosage": medicine.dosage,
            "frequency": medicine.frequency,
            "verification_status": medicine.verification_status,
        }
    except Exception:
        db.rollback()
        raise
