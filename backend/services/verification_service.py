
from sqlalchemy.orm import Session

from models import MedicalReport, ReportTestResult, ExtractedMedicine


def _maybe_mark_report_verified(report_id: int, db: Session):
    pending_tests = db.query(ReportTestResult).filter(
        ReportTestResult.report_id == report_id,
        ReportTestResult.verification_status != "CONFIRMED"
    ).count()
    pending_meds = db.query(ExtractedMedicine).filter(
        ExtractedMedicine.report_id == report_id,
        ExtractedMedicine.verification_status.in_(["PENDING", "NEEDS_REVIEW"])
    ).count()
    total_tests = db.query(ReportTestResult).filter(
        ReportTestResult.report_id == report_id
    ).count()
    total_meds = db.query(ExtractedMedicine).filter(
        ExtractedMedicine.report_id == report_id
    ).count()
    if (total_tests + total_meds) > 0 and pending_tests == 0 and pending_meds == 0:
        report = db.query(MedicalReport).filter(
            MedicalReport.report_id == report_id
        ).first()
        if report and report.processing_status != "VERIFIED":
            report.processing_status = "VERIFIED"


def verify_test_result(
    result_id: int,
    verified_by: int,
    db: Session,
    test_name: str = None,
    test_value: str = None,
    numeric_value: float = None,
    unit: str = None,
    reference_range: str = None,
    verification_status: str = "CONFIRMED"
):

    # Find the test result
    result = db.query(ReportTestResult).filter(
        ReportTestResult.result_id == result_id
    ).first()

    if not result:
        return {
            "status": "error",
            "error_code": "not_found",
            "message": "Test result not found"
        }

    if verification_status not in ["CONFIRMED", "NEEDS_REVIEW"]:
        return {
            "status": "error",
            "error_code": "invalid",
            "message": "Invalid verification status"
        }

    try:
        # Update only fields supplied by the user
        if test_name is not None:
            result.test_name = test_name

        if test_value is not None:
            result.test_value = test_value
            if numeric_value is None:
                try:
                    result.numeric_value = float(test_value.strip())
                except (ValueError, AttributeError):
                    pass

        if numeric_value is not None:
            result.numeric_value = numeric_value

        if unit is not None:
            result.unit = unit

        if reference_range is not None:
            result.reference_range = reference_range

        # Update verification information
        result.verification_status = verification_status
        result.verified_by = verified_by

        if verification_status == "CONFIRMED":
            from datetime import datetime
            result.verified_at = datetime.now()

        else:
            result.verified_at = None

        db.flush()
        _maybe_mark_report_verified(result.report_id, db)

        db.commit()
        db.refresh(result)

        return {
            "status": "success",
            "message": "Test result verification updated successfully",
            "result_id": result.result_id,
            "test_name": result.test_name,
            "test_value": result.test_value,
            "numeric_value": float(result.numeric_value) if result.numeric_value is not None else None,
            "unit": result.unit,
            "reference_range": result.reference_range,
            "verification_status": result.verification_status
        }

    except Exception:
        db.rollback()
        raise
