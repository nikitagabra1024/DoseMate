
import re

from sqlalchemy.orm import Session

from models import ReportTestResult, ReportExtraction


def parse_test_results(extracted_text: str):

    results = []

    for line in extracted_text.splitlines():

        line = line.strip()

        if not line:
            continue

        # Match lines containing:
        # Test name, numeric value, optional unit, optional reference range

        pattern = (
            r"^([A-Za-z][A-Za-z\s()/%-]*?)\s+"
            r"([-+]?\d+(?:\.\d+)?)\s*"
            r"([A-Za-z/%µμ0-9.^-]*)"
            r"(?:\s+([-+]?\d+(?:\.\d+)?\s*[-–to]+\s*[-+]?\d+(?:\.\d+)?))?$"
        )

        match = re.match(pattern, line, re.IGNORECASE)

        if not match:
            continue

        test_name = match.group(1).strip()
        test_value = match.group(2).strip()
        unit = match.group(3).strip() or None
        reference_range = match.group(4)

        results.append({
            "test_name": test_name,
            "test_value": test_value,
            "numeric_value": float(test_value),
            "unit": unit,
            "reference_range": reference_range.strip() if reference_range else None
        })

    return results


def save_test_results(report_id: int, db: Session):

    extraction = db.query(ReportExtraction).filter(
        ReportExtraction.report_id == report_id
    ).first()

    if not extraction:
        return {
            "status": "error",
            "message": "OCR extraction not found for this report"
        }

    parsed_results = parse_test_results(extraction.extracted_text or "")

    if not parsed_results:
        return {
            "status": "success",
            "report_id": report_id,
            "total_results": 0,
            "message": "No structured test results could be identified. Manual review is required."
        }

    try:
        for result in parsed_results:

            new_result = ReportTestResult(
                report_id=report_id,
                test_name=result["test_name"],
                test_value=result["test_value"],
                numeric_value=result["numeric_value"],
                unit=result["unit"],
                reference_range=result["reference_range"],
                verification_status="PENDING"
            )

            db.add(new_result)

        db.commit()

        return {
            "status": "success",
            "report_id": report_id,
            "total_results": len(parsed_results),
            "message": "Test results extracted and saved for verification"
        }

    except Exception:
        db.rollback()
        raise
