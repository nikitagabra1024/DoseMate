
import re
from datetime import date

from sqlalchemy.orm import Session

from models import MedicalReport, ReportTestResult


def _compare_with_reference(value: float, reference_range: str | None) -> str:
    if not reference_range:
        return "UNKNOWN"
    match = re.search(
        r"([-+]?\d+(?:\.\d+)?)\s*(?:[-–]|to)\s*([-+]?\d+(?:\.\d+)?)",
        reference_range,
        re.IGNORECASE,
    )
    if not match:
        return "UNKNOWN"
    low = float(match.group(1))
    high = float(match.group(2))
    if value < low:
        return "LOW"
    if value > high:
        return "HIGH"
    return "NORMAL"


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
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
):

    query = (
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
    )

    if start_date:
        query = query.filter(MedicalReport.report_date >= start_date)
    if end_date:
        query = query.filter(MedicalReport.report_date <= end_date)

    results = query.order_by(MedicalReport.report_date.asc()).all()

    trend_data = []
    numeric_values = []

    for result, report in results:
        num_val = float(result.numeric_value)
        numeric_values.append(num_val)
        trend_data.append({
            "result_id": result.result_id,
            "report_id": report.report_id,
            "test_name": result.test_name,
            "test_value": result.test_value,
            "numeric_value": num_val,
            "unit": result.unit,
            "reference_range": result.reference_range,
            "reference_status": _compare_with_reference(num_val, result.reference_range),
            "report_date": report.report_date
        })

    # Missing-data accounting for transparency
    all_for_test = (
        db.query(ReportTestResult, MedicalReport)
        .join(MedicalReport, ReportTestResult.report_id == MedicalReport.report_id)
        .filter(
            MedicalReport.patient_id == patient_id,
            ReportTestResult.test_name == test_name,
        )
        .all()
    )
    missing_date_count = sum(
        1 for res, rep in all_for_test
        if res.verification_status == "CONFIRMED" and res.numeric_value is not None and rep.report_date is None
    )
    unverified_count = sum(
        1 for res, _ in all_for_test if res.verification_status != "CONFIRMED"
    )
    non_numeric_count = sum(
        1 for res, _ in all_for_test
        if res.verification_status == "CONFIRMED" and res.numeric_value is None
    )

    # Comparison summary
    if not numeric_values:
        comparison = {
            "latest_value": None,
            "previous_value": None,
            "change": None,
            "percent_change": None,
            "trend_direction": "INSUFFICIENT_DATA",
            "min_value": None,
            "max_value": None,
            "average_value": None,
            "latest_reference_status": "UNKNOWN",
        }
        message = "No confirmed dated numeric results available for this test."
    elif len(numeric_values) == 1:
        latest = numeric_values[-1]
        comparison = {
            "latest_value": latest,
            "previous_value": None,
            "change": None,
            "percent_change": None,
            "trend_direction": "INSUFFICIENT_DATA",
            "min_value": latest,
            "max_value": latest,
            "average_value": latest,
            "latest_reference_status": trend_data[-1]["reference_status"],
        }
        message = "Only one confirmed data point is available; at least two are needed for trend comparison."
    else:
        latest = numeric_values[-1]
        previous = numeric_values[-2]
        change = round(latest - previous, 4)
        percent_change = round((change / previous) * 100, 2) if previous != 0 else None
        if change > 0:
            direction = "INCREASED"
        elif change < 0:
            direction = "DECREASED"
        else:
            direction = "STABLE"
        comparison = {
            "latest_value": latest,
            "previous_value": previous,
            "change": change,
            "percent_change": percent_change,
            "trend_direction": direction,
            "min_value": min(numeric_values),
            "max_value": max(numeric_values),
            "average_value": round(sum(numeric_values) / len(numeric_values), 4),
            "latest_reference_status": trend_data[-1]["reference_status"],
        }
        message = "Trend comparison computed successfully."

    return {
        "status": "success",
        "patient_id": patient_id,
        "test_name": test_name,
        "total_records": len(trend_data),
        "message": message,
        "comparison": comparison,
        "missing_data": {
            "missing_date_count": missing_date_count,
            "unverified_count": unverified_count,
            "non_numeric_count": non_numeric_count,
        },
        "trend": trend_data
    }
