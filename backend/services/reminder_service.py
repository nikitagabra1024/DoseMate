
from datetime import datetime, timedelta, date, time

from sqlalchemy.orm import Session

from models import (
    Medicine,
    MedicineSchedule,
    Reminder,
    ReminderEvent
)


# 1. Generate reminders for a medicine schedule

def generate_reminders(
    schedule_id: int,
    start_date: date,
    end_date: date,
    db: Session
):

    # Find the medicine schedule
    schedule = db.query(MedicineSchedule).filter(
        MedicineSchedule.schedule_id == schedule_id
    ).first()

    if not schedule:
        return {
            "status": "error",
            "message": "Medicine schedule not found"
        }

    # Check whether the schedule is enabled
    if not schedule.is_enabled:
        return {
            "status": "error",
            "message": "This medicine schedule is disabled"
        }

    # Validate dates
    if end_date < start_date:
        return {
            "status": "error",
            "message": "End date cannot be before start date"
        }

    if start_date < schedule.start_date:
        return {
            "status": "error",
            "message": "Start date is before the medicine schedule start date"
        }

    if schedule.end_date and end_date > schedule.end_date:
        return {
            "status": "error",
            "message": "End date exceeds the medicine schedule end date"
        }

    if (end_date - start_date).days > 365:
        return {
            "status": "error",
            "message": "Cannot generate reminders for more than 366 days at a time"
        }

    created_count = 0

    try:
        current_date = start_date

        while current_date <= end_date:

            due_at = datetime.combine(
                current_date,
                schedule.scheduled_time
            )

            # Avoid duplicate reminders
            existing_reminder = db.query(Reminder).filter(
                Reminder.schedule_id == schedule_id,
                Reminder.due_at == due_at
            ).first()

            if not existing_reminder:

                new_reminder = Reminder(
                    schedule_id=schedule_id,
                    due_at=due_at,
                    status="PENDING"
                )

                db.add(new_reminder)
                created_count += 1

            current_date += timedelta(days=1)

        db.commit()

        return {
            "status": "success",
            "schedule_id": schedule_id,
            "reminders_created": created_count,
            "message": "Reminders generated successfully"
        }

    except Exception:
        db.rollback()
        raise


# 2. Get today's reminders for a patient

def get_todays_reminders(patient_id: int, db: Session):

    today = date.today()

    start_time = datetime.combine(today, time.min)
    end_time = datetime.combine(
        today + timedelta(days=1),
        time.min
    )

    reminders = (
        db.query(Reminder, MedicineSchedule, Medicine)
        .join(
            MedicineSchedule,
            Reminder.schedule_id == MedicineSchedule.schedule_id
        )
        .join(
            Medicine,
            MedicineSchedule.medicine_id == Medicine.medicine_id
        )
        .filter(
            Medicine.patient_id == patient_id,
            Medicine.status == "ACTIVE",
            MedicineSchedule.is_enabled == True,
            Reminder.due_at >= start_time,
            Reminder.due_at < end_time
        )
        .order_by(Reminder.due_at)
        .all()
    )

    result = []

    for reminder, schedule, medicine in reminders:

        result.append({
            "reminder_id": reminder.reminder_id,
            "medicine_id": medicine.medicine_id,
            "medicine_name": medicine.medicine_name,
            "dosage": schedule.dosage,
            "scheduled_time": schedule.scheduled_time,
            "due_at": reminder.due_at,
            "status": reminder.status,
            "time_of_day": schedule.time_of_day
        })

    return {
        "status": "success",
        "patient_id": patient_id,
        "total_reminders": len(result),
        "reminders": result
    }


# 3. Update reminder status (Taken / Snoozed / Skipped)

def update_reminder_status(
    reminder_id: int,
    action: str,
    action_by: int,
    db: Session,
    notes: str | None = None
):

    reminder = db.query(Reminder).filter(
        Reminder.reminder_id == reminder_id
    ).first()

    if not reminder:
        return {
            "status": "error",
            "error_code": "not_found",
            "message": "Reminder not found"
        }

    if action not in ["TAKEN", "SNOOZED", "SKIPPED"]:
        return {
            "status": "error",
            "error_code": "invalid",
            "message": "Invalid reminder action"
        }

    if reminder.status in ["TAKEN", "SKIPPED", "MISSED"]:
        return {
            "status": "error",
            "error_code": "conflict",
            "message": "This reminder has already been completed"
        }

    try:

        current_time = datetime.now()

        reminder.status = action
        reminder.action_at = current_time

        if action == "SNOOZED":
            reminder.snoozed_until = (
                current_time + timedelta(minutes=15)
            )
        else:
            reminder.snoozed_until = None

        # Save action in reminder history
        event = ReminderEvent(
            reminder_id=reminder_id,
            action=action,
            action_by=action_by,
            notes=notes
        )

        db.add(event)

        db.commit()
        db.refresh(reminder)

        return {
            "status": "success",
            "message": "Reminder updated successfully",
            "reminder_id": reminder.reminder_id,
            "reminder_status": reminder.status,
            "snoozed_until": reminder.snoozed_until
        }

    except Exception:
        db.rollback()
        raise


# 4. Get reminder history for a patient

def get_reminder_history(
    patient_id: int,
    db: Session,
    limit: int = 100,
    action_filter: str | None = None
):

    query = (
        db.query(ReminderEvent, Reminder, MedicineSchedule, Medicine)
        .join(
            Reminder,
            ReminderEvent.reminder_id == Reminder.reminder_id
        )
        .join(
            MedicineSchedule,
            Reminder.schedule_id == MedicineSchedule.schedule_id
        )
        .join(
            Medicine,
            MedicineSchedule.medicine_id == Medicine.medicine_id
        )
        .filter(
            Medicine.patient_id == patient_id
        )
    )

    if action_filter:
        query = query.filter(ReminderEvent.action == action_filter)

    history = (
        query.order_by(ReminderEvent.action_at.desc())
        .limit(max(1, min(limit, 500)))
        .all()
    )

    result = []

    for event, reminder, schedule, medicine in history:

        result.append({
            "event_id": event.event_id,
            "reminder_id": reminder.reminder_id,
            "medicine_name": medicine.medicine_name,
            "dosage": schedule.dosage,
            "due_at": reminder.due_at,
            "action": event.action,
            "action_by": event.action_by,
            "action_at": event.action_at,
            "notes": event.notes
        })

    return {
        "status": "success",
        "patient_id": patient_id,
        "total_records": len(result),
        "history": result
    }
