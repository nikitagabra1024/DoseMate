
import os
import json
import re
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from sqlalchemy.orm import Session
from fastapi import HTTPException

from models import (
    MedicalReport,
    ReportTestResult,
    ReportExplanation
)

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_explanation_json(raw_text: str) -> dict:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    data = json.loads(cleaned)
    for key in ("summary", "explanation", "safety_note"):
        if key not in data or not isinstance(data[key], str) or not data[key].strip():
            raise ValueError(f"Gemini response missing valid '{key}' field")
    return data


def generate_report_explanation(
    report_id: int,
    language_code: str,
    db: Session
):

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # 1. Validate the requested language
    if language_code not in ["EN", "HI", "MR"]:
        raise HTTPException(
            status_code=400,
            detail="Supported languages are EN, HI and MR"
        )

    # 2. Find the medical report
    report = db.query(MedicalReport).filter(
        MedicalReport.report_id == report_id
    ).first()

    if not report:
        raise HTTPException(
            status_code=404,
            detail="Medical report not found"
        )

    # 3. Fetch only confirmed test results
    test_results = db.query(ReportTestResult).filter(
        ReportTestResult.report_id == report_id,
        ReportTestResult.verification_status == "CONFIRMED"
    ).all()

    if not test_results:
        raise HTTPException(
            status_code=400,
            detail="No confirmed test results available for explanation"
        )

    # 4. Prepare the confirmed results
    results_data = []

    for result in test_results:
        results_data.append({
            "test_name": result.test_name,
            "test_value": result.test_value,
            "numeric_value": float(result.numeric_value) if result.numeric_value is not None else None,
            "unit": result.unit,
            "reference_range": result.reference_range
        })

    # 5. Select the explanation language
    languages = {
        "EN": "Simple English",
        "HI": "Simple Hindi",
        "MR": "Simple Marathi"
    }

    selected_language = languages[language_code]

    # 6. Create the prompt for Gemini
    prompt = f"""
    You are a medical report explanation assistant.

    Explain the following confirmed medical test results
    in {selected_language}.

    TEST RESULTS:
    {json.dumps(results_data, ensure_ascii=False, default=str)}

    RULES:
    1. Explain each test in simple language.
    2. Explain what each test generally measures.
    3. Compare values with the supplied reference ranges only.
    4. Mention if a value is below, within or above the
       supplied reference range, when comparison is possible.
    5. If a reference range is missing, say that comparison
       cannot be made.
    6. Never invent values, units or reference ranges.
    7. Do not diagnose any disease.
    8. Do not recommend starting, stopping or changing medicine.
    9. If something appears concerning, advise consulting
       a qualified doctor.
    10. Keep the explanation understandable for elderly users.

    Return ONLY valid JSON with these three string fields:
    summary, explanation, safety_note.
    """

    if not gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="Gemini API key is not configured"
        )

    try:

        # 7. Connect to Gemini
        client = genai.Client(
            api_key=gemini_api_key
        )

        # 8. Generate the explanation
        response = client.models.generate_content(
            model=gemini_model,
            contents=prompt,
            config={
                "temperature": 0.2,
                "response_mime_type": "application/json"
            }
        )

        generated_data = _parse_explanation_json(response.text)

        summary = generated_data["summary"]
        explanation = generated_data["explanation"]
        safety_note = generated_data["safety_note"]

        # 9. Save the explanation in MySQL
        new_explanation = ReportExplanation(
            report_id=report_id,
            language_code=language_code,
            summary=summary,
            explanation=explanation,
            safety_note=safety_note
        )

        db.add(new_explanation)
        db.commit()
        db.refresh(new_explanation)

        # 10. Return the saved explanation
        return {
            "status": "success",
            "explanation_id": new_explanation.explanation_id,
            "report_id": report_id,
            "language_code": language_code,
            "summary": summary,
            "explanation": explanation,
            "safety_note": safety_note
        }

    except HTTPException:
        raise

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail=f"Could not generate report explanation: {type(e).__name__}"
        )


def get_report_explanations(
    report_id: int,
    db: Session,
    language_code: str | None = None
):
    query = db.query(ReportExplanation).filter(
        ReportExplanation.report_id == report_id
    )
    if language_code:
        if language_code not in ["EN", "HI", "MR"]:
            raise HTTPException(
                status_code=400,
                detail="Supported languages are EN, HI and MR"
            )
        query = query.filter(ReportExplanation.language_code == language_code)

    rows = query.order_by(ReportExplanation.created_at.desc()).all()
    return {
        "status": "success",
        "report_id": report_id,
        "total_explanations": len(rows),
        "explanations": [
            {
                "explanation_id": r.explanation_id,
                "report_id": r.report_id,
                "language_code": r.language_code,
                "summary": r.summary,
                "explanation": r.explanation,
                "safety_note": r.safety_note,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }
