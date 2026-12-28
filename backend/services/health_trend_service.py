
from sqlalchemy.orm import Session

from models import MedicalReport, ReportTestResult


# 1. Get available laboratory tests for a patient

def get_available_trend_tests(patient_id: int, db: Session):

    tests = (
        db.query(ReportTestResult.test_name)
        .join(
            MedicalReport,
            ReportTestResult.report_id == MedicalReport.report_id
        )
        .filter(
            MedicalReport.patient_id == patient_id,
            ReportTestResult.verification_status == "CONFIRMED",
            ReportTestResult.numeric_value.isnot(None),
            MedicalReport.report_date.isnot(None)
        )
        .distinct()
        .order_by(ReportTestResult.test_name)
        .all()
    )

    test_names = [test[0] for test in tests]

    return {
        "status": "success",
        "patient_id": patient_id,
        "total_tests": len(test_names),
        "tests": test_names
    }


# 2. Get historical values for a selected laboratory test

def get_health_trend(
    patient_id: int,
    test_name: str,
    db: Session
):

    results = (
        db.query(ReportTestResult, MedicalReport)
        .join(
            MedicalReport,
            ReportTestResult.report_id == MedicalReport.report_id
        )
        .filter(
            MedicalReport.patient_id == patient_id,
            ReportTestResult.test_name == test_name,
            ReportTestResult.verification_status == "CONFIRMED",
            ReportTestResult.numeric_value.isnot(None),
            MedicalReport.report_date.isnot(None)
        )
        .order_by(MedicalReport.report_date.asc())
        .all()
    )

    trend_data = []

    for result, report in results:

        trend_data.append({
            "result_id": result.result_id,
            "report_id": report.report_id,
            "test_name": result.test_name,
            "test_value": result.test_value,
            "numeric_value": result.numeric_value,
            "unit": result.unit,
            "reference_range": result.reference_range,
            "report_date": report.report_date
        })

    return {
        "status": "success",
        "patient_id": patient_id,
        "test_name": test_name,
        "total_records": len(trend_data),
        "trend": trend_data
    }
