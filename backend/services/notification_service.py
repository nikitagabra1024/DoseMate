import base64
import json
import os
import re
import smtplib
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from email.message import EmailMessage

from sqlalchemy.orm import Session

from models import ConsentRecord, Medicine, MedicineSchedule, PatientProfile, Reminder, User


def normalize_phone_e164(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"\D+", "", str(phone))
    if not digits:
        return None
    if len(digits) == 10:
        return f"+91{digits}"
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    if str(phone).strip().startswith("+") and 10 <= len(digits) <= 15:
        return f"+{digits}"
    return f"+{digits}" if 10 <= len(digits) <= 15 else None


def _digits_only(phone: str | None) -> str:
    return re.sub(r"\D+", "", str(phone or ""))


def build_reminder_message(
    medicine_name: str,
    dosage: str,
    scheduled_time: str,
    instructions: str | None = None,
    lang: str = "EN",
    minutes_before: int = 10,
) -> str:
    code = (lang or "EN").upper()
    time_display = str(scheduled_time)[:5]
    inst_part = f" ({instructions})" if instructions else ""

    if code in ("HI", "HINDI"):
        lead = f"{minutes_before} मिनट में दवाई लेने का समय है" if minutes_before > 0 else "दवाई लेने का समय हो गया है"
        return f"DoseMate रिमाइंडर: {lead} — {medicine_name}, खुराक: {dosage}, समय: {time_display}{inst_part}।"
    if code in ("MR", "MARATHI"):
        lead = f"{minutes_before} मिनिटांत औषध घेण्याची वेळ आहे" if minutes_before > 0 else "औषध घेण्याची वेळ झाली आहे"
        return f"DoseMate स्मरणपत्र: {lead} — {medicine_name}, प्रमाण: {dosage}, वेळ: {time_display}{inst_part}."
    lead = f"In {minutes_before} minutes, it is time to take" if minutes_before > 0 else "Time to take"
    return f"DoseMate Reminder: {lead} {medicine_name} — {dosage} at {time_display}{inst_part}."


def build_whatsapp_link(phone_e164: str, message: str) -> str:
    return f"https://wa.me/{_digits_only(phone_e164)}?text={urllib.parse.quote(message)}"


def build_sms_link(phone_e164: str, message: str) -> str:
    return f"sms:{phone_e164}?body={urllib.parse.quote(message)}"


def get_provider_status() -> dict:
    smtp_ok = bool(os.getenv("SMTP_USER") and os.getenv("SMTP_APP_PASSWORD"))
    callmebot_ok = bool(os.getenv("CALLMEBOT_API_KEY"))
    textbee_ok = bool(os.getenv("TEXTBEE_API_KEY") and os.getenv("TEXTBEE_DEVICE_ID"))
    twilio_sid = bool(os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN"))
    twilio_sms = twilio_sid and bool(os.getenv("TWILIO_SMS_FROM"))
    twilio_wa = twilio_sid and bool(os.getenv("TWILIO_WHATSAPP_FROM"))
    return {
        "email_configured": smtp_ok,
        "whatsapp_callmebot_configured": callmebot_ok,
        "whatsapp_configured": callmebot_ok or twilio_wa,
        "sms_textbee_configured": textbee_ok,
        "sms_configured": textbee_ok or twilio_sms,
    }


def _send_via_textbee_sms(to_phone_e164: str, message: str) -> dict:
    """Sends a real SMS from your OWN Android phone SIM using TextBee (free Android SMS Gateway)."""
    api_key = os.getenv("TEXTBEE_API_KEY")
    device_id = os.getenv("TEXTBEE_DEVICE_ID")
    if not (api_key and device_id):
        return {"delivered": False, "reason": "provider_not_configured", "message": "TextBee SMS not configured yet."}

    url = f"https://api.textbee.dev/api/v1/gateway/devices/{device_id}/send-sms"
    payload = json.dumps({"recipients": [to_phone_e164], "message": message}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "x-api-key": api_key,
            "Content-Type": "application/json",
            "User-Agent": "DoseMate/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return {"delivered": True, "status": "sent", "data": body}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return {"delivered": False, "reason": "provider_error", "message": f"HTTP {e.code}: {err_body[:200]}"}
    except Exception as e:
        return {"delivered": False, "reason": "provider_error", "message": str(e)}


def send_email_reminder(to_email: str, subject: str, message_text: str) -> dict:
    smtp_user = os.getenv("SMTP_USER")
    smtp_pass = os.getenv("SMTP_APP_PASSWORD")
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "465"))

    if not (smtp_user and smtp_pass):
        return {
            "delivered": False,
            "reason": "provider_not_configured",
            "message": "Email notifications are not configured yet.",
        }

    msg = EmailMessage()
    msg["From"] = f"DoseMate Reminders <{smtp_user}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(message_text)
    msg.add_alternative(
        f"""
        <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;border:1px solid #d4e3dc;border-radius:16px;background:#f7fbf9;">
          <h2 style="margin:0 0 12px;color:#0f6853;">&#9200; DoseMate Medicine Reminder</h2>
          <div style="background:#ffffff;padding:18px;border-radius:12px;border:1px solid #dce9e3;font-size:17px;line-height:1.6;color:#0d221c;">
            {message_text}
          </div>
          <p style="font-size:12px;color:#526962;margin:14px 0 0;">
            Sent automatically by DoseMate. Please consult your doctor before changing any prescribed dose.
          </p>
        </div>
        """,
        subtype="html",
    )

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        return {"delivered": True, "status": "sent"}
    except Exception as e:
        return {"delivered": False, "reason": "provider_error", "message": str(e)}


def _send_via_callmebot_whatsapp(to_phone_e164: str, message: str) -> dict:
    api_key = os.getenv("CALLMEBOT_API_KEY")
    allowed_phone = normalize_phone_e164(os.getenv("CALLMEBOT_PHONE")) if os.getenv("CALLMEBOT_PHONE") else None
    if not api_key:
        return {"delivered": False, "reason": "provider_not_configured", "message": "CallMeBot not configured."}

    target_phone = allowed_phone or to_phone_e164
    phone_param = _digits_only(target_phone)
    url = (
        f"https://api.callmebot.com/whatsapp.php?"
        f"phone={urllib.parse.quote(phone_param)}"
        f"&text={urllib.parse.quote(message)}"
        f"&apikey={urllib.parse.quote(api_key)}"
    )
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
        if resp.status == 200 and "ERROR" not in body.upper():
            return {"delivered": True, "status": "sent", "phone": target_phone}
        return {"delivered": False, "reason": "provider_error", "message": body[:200]}
    except Exception as e:
        return {"delivered": False, "reason": "provider_error", "message": str(e)}


def _send_via_twilio(to_phone_e164: str, message: str, channel: str) -> dict:
    sid = os.getenv("TWILIO_ACCOUNT_SID")
    token = os.getenv("TWILIO_AUTH_TOKEN")
    from_number = os.getenv("TWILIO_WHATSAPP_FROM") if channel == "WHATSAPP" else os.getenv("TWILIO_SMS_FROM")
    if not (sid and token and from_number):
        return {
            "delivered": False,
            "reason": "provider_not_configured",
            "message": f"Automated {channel} provider is not configured yet.",
        }

    to_addr = f"whatsapp:{to_phone_e164}" if channel == "WHATSAPP" else to_phone_e164
    from_addr = (
        from_number if (channel != "WHATSAPP" or from_number.startswith("whatsapp:")) else f"whatsapp:{from_number}"
    )
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    data = urllib.parse.urlencode({"To": to_addr, "From": from_addr, "Body": message}).encode("utf-8")
    auth_header = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Authorization": f"Basic {auth_header}", "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return {"delivered": True, "provider_sid": body.get("sid"), "status": body.get("status", "queued")}
    except urllib.error.HTTPError as e:
        return {"delivered": False, "reason": "provider_error", "message": f"HTTP {e.code}"}
    except Exception as e:
        return {"delivered": False, "reason": "provider_error", "message": str(e)}


def send_reminder_notification(
    reminder_id: int,
    channel: str,
    db: Session,
    phone_override: str | None = None,
    lang: str = "EN",
) -> dict:
    chan = (channel or "WHATSAPP").upper()
    if chan not in ("SMS", "WHATSAPP", "EMAIL"):
        return {"status": "error", "message": "Channel must be EMAIL, SMS, or WHATSAPP"}

    row = (
        db.query(Reminder, MedicineSchedule, Medicine, User)
        .join(MedicineSchedule, Reminder.schedule_id == MedicineSchedule.schedule_id)
        .join(Medicine, MedicineSchedule.medicine_id == Medicine.medicine_id)
        .join(User, Medicine.patient_id == User.user_id)
        .filter(Reminder.reminder_id == reminder_id)
        .first()
    )
    if not row:
        return {"status": "error", "message": "Reminder not found"}

    rem, sch, med, user = row
    msg = build_reminder_message(med.medicine_name, sch.dosage, str(sch.scheduled_time), med.instructions, lang)

    if chan == "EMAIL":
        res = send_email_reminder(user.email, f"DoseMate Reminder: {med.medicine_name} ({sch.dosage})", msg)
        if res.get("delivered"):
            rem.notification_sent_at = datetime.now()
            db.commit()
            return {"status": "sent", "channel": "EMAIL", "email": user.email, "message_preview": msg}
        return {"status": res.get("reason", "provider_not_configured"), "channel": "EMAIL", "detail": res.get("message")}

    phone = normalize_phone_e164(phone_override or user.phone or os.getenv("CALLMEBOT_PHONE"))
    if not phone:
        return {"status": "error", "message": "Please save a valid mobile phone number first."}
    wa_link = build_whatsapp_link(phone, msg)
    sms_link = build_sms_link(phone, msg)

    if chan == "SMS" and os.getenv("TEXTBEE_API_KEY") and os.getenv("TEXTBEE_DEVICE_ID"):
        tb_res = _send_via_textbee_sms(phone, msg)
        if tb_res.get("delivered"):
            rem.notification_sent_at = datetime.now()
            db.commit()
            return {"status": "sent", "channel": "SMS", "phone": phone, "message_preview": msg, "sms_link": sms_link}
        return {"status": tb_res.get("reason", "provider_error"), "channel": "SMS", "phone": phone, "sms_link": sms_link, "detail": tb_res.get("message")}

    if chan == "WHATSAPP" and os.getenv("CALLMEBOT_API_KEY"):
        cb_res = _send_via_callmebot_whatsapp(phone, msg)
        if cb_res.get("delivered"):
            rem.notification_sent_at = datetime.now()
            db.commit()
            return {"status": "sent", "channel": "WHATSAPP", "phone": cb_res.get("phone", phone), "message_preview": msg, "whatsapp_link": wa_link}

    send_res = _send_via_twilio(phone, msg, chan)
    if send_res.get("delivered"):
        rem.notification_sent_at = datetime.now()
        db.commit()
        return {"status": "sent", "channel": chan, "phone": phone, "message_preview": msg, "whatsapp_link": wa_link, "sms_link": sms_link}

    return {
        "status": send_res.get("reason", "provider_not_configured"),
        "channel": chan,
        "phone": phone,
        "message_preview": msg,
        "whatsapp_link": wa_link,
        "sms_link": sms_link,
        "detail": send_res.get("message"),
    }


def _user_has_channel_consent(db: Session, user_id: int, channel: str) -> bool:
    """Checks consent_records for GRANTED status on EMAIL or SMS notifications."""
    rec = (
        db.query(ConsentRecord)
        .filter(
            ConsentRecord.user_id == user_id,
            ConsentRecord.channel == channel,
        )
        .order_by(ConsentRecord.consent_id.desc())
        .first()
    )
    return bool(rec and rec.status == "GRANTED")


def process_due_reminders_once(session_factory) -> int:
    """Background task: checks every 30s and sends reminders 10 minutes PRIOR to scheduled time
    for each user who enabled Email and/or SMS notifications."""
    status = get_provider_status()
    if not (status["email_configured"] or status["whatsapp_configured"] or status["sms_textbee_configured"]):
        return 0

    db = session_factory()
    sent_count = 0
    try:
        now = datetime.now()
        # Trigger window: 10 minutes BEFORE due_at (with a small grace window up to due_at + 2 min)
        lead_time = timedelta(minutes=10)
        grace_after = timedelta(minutes=2)

        rows = (
            db.query(Reminder, MedicineSchedule, Medicine, User)
            .join(MedicineSchedule, Reminder.schedule_id == MedicineSchedule.schedule_id)
            .join(Medicine, MedicineSchedule.medicine_id == Medicine.medicine_id)
            .join(User, Medicine.patient_id == User.user_id)
            .filter(
                Reminder.status.in_(["PENDING", "SNOOZED"]),
                Reminder.notification_sent_at.is_(None),
            )
            .all()
        )

        for rem, sch, med, user in rows:
            is_due = False
            minutes_before = 10
            if rem.status == "PENDING":
                notify_at = rem.due_at - lead_time
                if notify_at <= now <= (rem.due_at + grace_after):
                    is_due = True
                    remaining = int(round((rem.due_at - now).total_seconds() / 60))
                    minutes_before = max(0, remaining)
            elif rem.status == "SNOOZED" and rem.snoozed_until:
                if rem.snoozed_until <= now <= (rem.snoozed_until + grace_after):
                    is_due = True
                    minutes_before = 0

            if not is_due:
                continue

            email_enabled = _user_has_channel_consent(db, user.user_id, "EMAIL")
            sms_enabled = _user_has_channel_consent(db, user.user_id, "SMS")
            if not (email_enabled or sms_enabled):
                continue

            prof = db.query(PatientProfile).filter(PatientProfile.user_id == user.user_id).first()
            lang = prof.preferred_language if prof else "ENGLISH"
            msg = build_reminder_message(
                med.medicine_name,
                sch.dosage,
                str(sch.scheduled_time),
                med.instructions,
                lang,
                minutes_before=minutes_before,
            )

            delivered_any = False
            if email_enabled and status["email_configured"] and user.email:
                r_email = send_email_reminder(
                    user.email,
                    f"DoseMate Reminder: {med.medicine_name} ({sch.dosage})",
                    msg,
                )
                if r_email.get("delivered"):
                    delivered_any = True

            if sms_enabled and status["sms_textbee_configured"] and user.phone:
                phone = normalize_phone_e164(user.phone)
                if phone:
                    r_sms = _send_via_textbee_sms(phone, msg)
                    if r_sms.get("delivered"):
                        delivered_any = True

            if delivered_any:
                rem.notification_sent_at = now
                sent_count += 1

        if sent_count > 0:
            db.commit()
    except Exception as e:
        db.rollback()
        print(f"[DoseMate Scheduler] Warning: {e}")
    finally:
        db.close()

    return sent_count
