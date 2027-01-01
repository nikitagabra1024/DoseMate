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


def _group_results(results: list[ReportTestResult]):
    low_items, high_items, normal_items, unclear_items = [], [], [], []
    for r in results:
        status = _classify_result(r)
        val_txt = f"{r.test_value or '?'} {r.unit or ''}".strip()
        label = f"{r.test_name} ({val_txt})" if r.test_value else r.test_name
        if status == "below":
            low_items.append(label)
        elif status == "above":
            high_items.append(label)
        elif status == "unclear":
            unclear_items.append(r.test_name)
        else:
            normal_items.append(r.test_name)
    return low_items, high_items, normal_items, unclear_items


def _report_type_label(report_type: str | None, lang: str) -> str:
    rt = (report_type or "LAB_REPORT").upper()
    mapping = {
        "EN": {"LAB_REPORT": "lab test report", "PRESCRIPTION": "prescription", "OTHER": "medical report"},
        "HI": {"LAB_REPORT": "लैब जाँच रिपोर्ट", "PRESCRIPTION": "डॉक्टर का पर्चा (प्रिस्क्रिप्शन)", "OTHER": "मेडिकल रिपोर्ट"},
        "MR": {"LAB_REPORT": "लॅब तपासणी अहवाल", "PRESCRIPTION": "डॉक्टरांची चिठ्ठी (प्रिस्क्रिप्शन)", "OTHER": "वैद्यकीय अहवाल"},
    }
    return mapping.get(lang, mapping["EN"]).get(rt, mapping.get(lang, mapping["EN"])["OTHER"])


def _build_rule_based_explanation(results: list[ReportTestResult], lang: str, report_type: str | None = None):
    count = len(results)
    low_items, high_items, normal_items, unclear_items = _group_results(results)
    rt_label = _report_type_label(report_type, lang)

    if count == 0:
        empty_map = {
            "HI": ("इस रिपोर्ट में अभी तक कोई जाँच परिणाम दर्ज नहीं हुए हैं। कृपया पहले रिपोर्ट के मान निकालें और सत्यापित करें।", "", SAFETY_NOTES["HI"]),
            "MR": ("या अहवालात अद्याप कोणतेही चाचणी निकाल नोंदवलेले नाहीत. कृपया आधी अहवालातील मूल्ये काढून पडताळा.", "", SAFETY_NOTES["MR"]),
            "EN": ("No structured test results are available for this report yet. Please extract and verify the report values first.", "", SAFETY_NOTES["EN"]),
        }
        return empty_map.get(lang, empty_map["EN"])

    all_names = [r.test_name for r in results if r.test_name]
    preview_names = ", ".join(all_names[:6]) + ("..." if len(all_names) > 6 else "")

    lines = []
    for r in results:
        status = _classify_result(r)
        val_txt = f"{r.test_value or '?'} {r.unit or ''}".strip()
        ref_txt = r.reference_range or ("दर्ज नहीं" if lang == "HI" else "नोंदवलेले नाही" if lang == "MR" else "not listed")
        if lang == "HI":
            st_lbl = {"below": "सामान्य सीमा से कम", "above": "सामान्य सीमा से अधिक", "normal": "सीमा के भीतर", "unclear": "जाँच आवश्यक"}[status]
            lines.append(f"• {r.test_name}: {val_txt} (सामान्य सीमा: {ref_txt}) — {st_lbl}।")
        elif lang == "MR":
            st_lbl = {"below": "मर्यादेपेक्षा कमी", "above": "मर्यादेपेक्षा जास्त", "normal": "मर्यादेच्या आत", "unclear": "पडताळणी आवश्यक"}[status]
            lines.append(f"• {r.test_name}: {val_txt} (संदर्भ मर्यादा: {ref_txt}) — {st_lbl}.")
        else:
            st_lbl = {"below": "below the listed range (low)", "above": "above the listed range (high)", "normal": "within the listed range", "unclear": "needs manual checking"}[status]
            lines.append(f"• {r.test_name}: {val_txt} (reference: {ref_txt}) — {st_lbl}.")
    details = "\n".join(lines)

    if lang == "HI":
        parts = [f"यह आपकी {rt_label} है, जिसमें कुल {count} जाँच परिणाम शामिल हैं ({preview_names})।"]
        if low_items:
            parts.append(f"ये मान सामान्य सीमा से कम (कमी) हैं: {', '.join(low_items)}।")
        if high_items:
            parts.append(f"ये मान सामान्य सीमा से अधिक हैं: {', '.join(high_items)}।")
        if normal_items:
            parts.append(f"सामान्य सीमा के भीतर दिखने वाली जाँचें: {', '.join(normal_items)}।")
        if unclear_items:
            parts.append(f"कृपया इन मानों की दोबारा जाँच करें: {', '.join(unclear_items)}।")
        parts.append("यदि कोई मान सीमा से बाहर है, तो अपनी अगली मुलाकात में इस बारे में डॉक्टर से सलाह लें।")
        summary = " ".join(parts)
    elif lang == "MR":
        parts = [f"हा तुमचा {rt_label} आहे, ज्यामध्ये एकूण {count} तपासणी निकाल समाविष्ट आहेत ({preview_names})."]
        if low_items:
            parts.append(f"ही मूल्ये संदर्भ मर्यादेपेक्षा कमी आहेत: {', '.join(low_items)}.")
        if high_items:
            parts.append(f"ही मूल्ये संदर्भ मर्यादेपेक्षा जास्त आहेत: {', '.join(high_items)}.")
        if normal_items:
            parts.append(f"संदर्भ मर्यादेच्या आत दिसणाऱ्या चाचण्या: {', '.join(normal_items)}.")
        if unclear_items:
            parts.append(f"कृपया या नोंदी पुन्हा तपासा: {', '.join(unclear_items)}.")
        parts.append("कोणतेही मूल्य मर्यादेबाहेर असल्यास, कृपया पुढील भेटीत डॉक्टरांचा सल्ला घ्या.")
        summary = " ".join(parts)
    else:
        parts = [f"This {rt_label} covers {count} test(s): {preview_names}."]
        if low_items:
            parts.append(f"Values lower than the listed range include: {', '.join(low_items)}.")
        if high_items:
            parts.append(f"Values higher than the listed range include: {', '.join(high_items)}.")
        if normal_items:
            parts.append(f"Values within the listed range include: {', '.join(normal_items)}.")
        if unclear_items:
            parts.append(f"Please double-check these unclear entries: {', '.join(unclear_items)}.")
        if low_items or high_items:
            parts.append("Please discuss any low or high values with your doctor for proper guidance.")
        else:
            parts.append("Everything recorded looks within the listed ranges, and you can still review this with your doctor at your next visit.")
        summary = " ".join(parts)

    return summary, details, SAFETY_NOTES.get(lang, SAFETY_NOTES["EN"])


def _try_gemini_explanation(results: list[ReportTestResult], lang: str, report_type: str | None = None):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not results:
        return None

    lang_name = {"EN": "simple, warm English", "HI": "simple, warm Hindi (Devanagari script only)", "MR": "simple, warm Marathi (Devanagari script only)"}[lang]
    rt_label = _report_type_label(report_type, "EN")
    low_items, high_items, normal_items, unclear_items = _group_results(results)

    items = "\n".join(
        f"- {r.test_name}: {r.test_value} {r.unit or ''} (reference range: {r.reference_range or 'not listed'})"
        for r in results
    )
    grouped_hint = (
        f"Low / below range: {', '.join(low_items) or 'None'}\n"
        f"High / above range: {', '.join(high_items) or 'None'}\n"
        f"Within range: {', '.join(normal_items) or 'None'}\n"
        f"Unclear / needs check: {', '.join(unclear_items) or 'None'}"
    )
    prompt = (
        f"You are helping an elderly patient understand a synthetic {rt_label}. Write in {lang_name}.\n"
        f"STRICT SAFETY RULES:\n"
        f"- Do NOT diagnose any disease or condition.\n"
        f"- Do NOT suggest starting, stopping, or changing any medicine dose.\n"
        f"- Do NOT invent missing numbers or tests.\n"
        f"- Simply explain what the report is about, which values are low (below range / lacking), which are high (above range), and which are within range.\n\n"
        f"FORMAT REQUIREMENTS (return strict JSON with keys: summary, explanation, safety_note):\n"
        f"- summary: 4 to 5 clear, easy-to-read sentences (roughly 65-110 words — NOT too short and NOT too long). "
        f"Start by telling what this report is about (e.g. blood health, sugar, cholesterol, vitamins — based only on the listed tests). "
        f"Then clearly mention what appears low/lacking, what appears high, and what looks within the listed range. "
        f"Finish with one calm sentence encouraging a chat with their doctor for any out-of-range values.\n"
        f"- explanation: One short plain-language bullet line per listed test (starting with '• '), separated by newline characters, "
        f"explaining in everyday words what the test generally checks and whether this patient's recorded value is low, high, within range, or needs checking.\n"
        f"- safety_note: One concise reassuring reminder that this is not a diagnosis and not to change medicines without a doctor.\n\n"
        f"Values:\n{items}\n\nRange Check:\n{grouped_hint}"
    )

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
        parsed = json.loads(text)
        summary = (parsed.get("summary") or "").strip()
        explanation = (parsed.get("explanation") or "").strip()
        if isinstance(parsed.get("explanation"), list):
            explanation = "\n".join(str(x).strip() for x in parsed["explanation"] if str(x).strip())
        if not summary:
            return None
        return (
            summary,
            explanation,
            (parsed.get("safety_note") or SAFETY_NOTES[lang]).strip(),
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
            old_summary = (existing.summary or "").strip()
            old_expl = (existing.explanation or "").strip()
            is_legacy = (
                bool(re.search(r"\[(above|below|normal|unclear)\]", old_expl))
                or old_summary.startswith("This report contains ")
                or old_summary.startswith("This report lists ")
                or "No structured test results" in old_summary
                or "कोई जाँच परिणाम दर्ज नहीं" in old_summary
                or "कोणतेही चाचणी निकाल नोंदवलेले नाहीत" in old_summary
            )
            if not is_legacy:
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
    if not results:
        summary, explanation, safety_note = _build_rule_based_explanation([], lang, report_type=report.report_type)
        return {
            "status": "success",
            "source": "pending-extraction",
            "explanation_id": None,
            "report_id": report_id,
            "language_code": lang,
            "summary": summary,
            "explanation": explanation,
            "safety_note": safety_note,
        }
    gemini_out = _try_gemini_explanation(results, lang, report_type=report.report_type)
    if gemini_out:
        summary, explanation, safety_note = gemini_out
        source = "gemini-2.5-flash"
    else:
        summary, explanation, safety_note = _build_rule_based_explanation(results, lang, report_type=report.report_type)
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
