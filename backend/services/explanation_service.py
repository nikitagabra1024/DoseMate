import json
import os
import re
import urllib.request
from datetime import datetime

from sqlalchemy.orm import Session

from models import MedicalReport, ReportExplanation, ReportTestResult

SAFETY_NOTES = {
    "EN": "This is a simplified description of recorded report values — NOT a medical diagnosis. Never start, stop, or change any medicine dose without consulting your doctor.",
    "HI": "यह आपकी रिपोर्ट में दर्ज मानों का केवल सरल विवरण है — यह बीमारी का निदान नहीं है। डॉक्टर से पूछे बिना किसी भी दवाई की खुराक न बदलें और न ही बंद करें।",
    "MR": "हे तुमच्या अहवालातील नोंदींचे केवळ सोपे स्पष्टीकरण आहे — हे आजाराचे निदान नाही. डॉक्टरांना विचारल्याशिवाय कोणत्याही औषधाचे प्रमाण बदलू नका किंवा थांबवू नका.",
}


def _classify_result(r: ReportTestResult) -> str:
    try:
        val = float(r.numeric_value if r.numeric_value is not None else r.test_value)
    except (TypeError, ValueError):
        return "unclear"
    m = re.search(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)", str(r.reference_range or ""), re.IGNORECASE)
    if m:
        low, high = float(m.group(1)), float(m.group(2))
        if val > high:
            return "above"
        if val < low:
            return "below"
    return "normal"


def _build_rule_based_explanation(results: list[ReportTestResult], lang: str):
    flagged = [r.test_name for r in results if _classify_result(r) in ("above", "below")]
    count = len(results)
    lines = []
    for r in results:
        status = _classify_result(r)
        lines.append(f"{r.test_name}: {r.test_value or '?'} {r.unit or ''} (ref: {r.reference_range or 'N/A'}) [{status}]")
    details = "; ".join(lines) if lines else "No structured test results recorded yet."

    if lang == "HI":
        if flagged:
            summary = f"इस रिपोर्ट में {count} जाँच परिणाम दर्ज हैं। सामान्य संदर्भ सीमा से बाहर दिखने वाले मान: {', '.join(flagged)}। कृपया अपने डॉक्टर से परामर्श लें।"
        else:
            summary = f"इस रिपोर्ट में {count} जाँच परिणाम दर्ज हैं। सभी मान दी गई संदर्भ सीमा के भीतर प्रतीत होते हैं।"
    elif lang == "MR":
        if flagged:
            summary = f"या अहवालात {count} तपासणी निकाल आहेत। संदर्भ मर्यादेबाहेर दिसणारी मूल्ये: {', '.join(flagged)}। कृपया डॉक्टरांचा सल्ला घ्या।"
        else:
            summary = f"या अहवालात {count} तपासणी निकाल आहेत। सर्व मूल्ये दिलेल्या संदर्भ मर्यादेत दिसतात।"
    else:
        if flagged:
            summary = f"This report lists {count} test result(s). Values outside the listed reference range include: {', '.join(flagged)}. Please consult your doctor."
        else:
            summary = f"This report lists {count} test result(s), and all recorded values appear within the listed reference ranges."

    return summary, details, SAFETY_NOTES.get(lang, SAFETY_NOTES["EN"])


def _try_gemini_explanation(results: list[ReportTestResult], lang: str):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not results:
        return None

    lang_name = {"EN": "simple English", "HI": "simple Hindi (Devanagari)", "MR": "simple Marathi (Devanagari)"}[lang]
    items = "\n".join(
        f"- {r.test_name}: {r.test_value} {r.unit or ''} (reference range: {r.reference_range or 'not listed'})"
        for r in results
    )
    prompt = (
        f"Explain the following synthetic lab report values in {lang_name} for an elderly patient.\n"
        f"STRICT RULES: Do NOT diagnose any disease. Do NOT suggest changing medicine doses. "
        f"Simply explain what is listed and gently advise consulting a doctor for any out-of-range values.\n"
        f"Return strict JSON with keys: summary, explanation, safety_note.\n\nValues:\n{items}"
    )

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
        parsed = json.loads(text)
        return (
            parsed.get("summary") or "",
            parsed.get("explanation") or "",
            parsed.get("safety_note") or SAFETY_NOTES[lang],
        )
    except Exception:
        return None


def get_or_generate_explanation(report_id: int, language_code: str, db: Session, force_regenerate: bool = False):
    lang = language_code.upper()
    if lang not in ("EN", "HI", "MR"):
        lang = "EN"

    report = db.query(MedicalReport).filter(MedicalReport.report_id == report_id).first()
    if not report:
        return {"status": "error", "message": "Medical report not found"}

    if not force_regenerate:
        existing = (
            db.query(ReportExplanation)
            .filter(ReportExplanation.report_id == report_id, ReportExplanation.language_code == lang)
            .order_by(ReportExplanation.explanation_id.desc())
            .first()
        )
        if existing:
            return {
                "status": "success",
                "source": "database",
                "explanation_id": existing.explanation_id,
                "report_id": existing.report_id,
                "language_code": existing.language_code,
                "summary": existing.summary,
                "explanation": existing.explanation,
                "safety_note": existing.safety_note,
            }

    results = db.query(ReportTestResult).filter(ReportTestResult.report_id == report_id).all()
    gemini_out = _try_gemini_explanation(results, lang)
    if gemini_out:
        summary, explanation, safety_note = gemini_out
        source = "gemini-2.5-flash"
    else:
        summary, explanation, safety_note = _build_rule_based_explanation(results, lang)
        source = "rule-based-safe-fallback"

    record = ReportExplanation(
        report_id=report_id,
        language_code=lang,
        summary=summary,
        explanation=explanation,
        safety_note=safety_note,
    )
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        raise

    return {
        "status": "success",
        "source": source,
        "explanation_id": record.explanation_id,
        "report_id": record.report_id,
        "language_code": record.language_code,
        "summary": record.summary,
        "explanation": record.explanation,
        "safety_note": record.safety_note,
    }
