
from datetime import datetime, timedelta, date

from sqlalchemy.orm import Session

from models import MedicineSchedule, Reminder


def generate_reminders(
    schedule_id: int,
    start_date: date,
    end_date: date,
    db: Session
):

    # 1. Find the medicine schedule
    schedule = db.query(MedicineSchedule).filter(
        MedicineSchedule.schedule_id == schedule_id
    ).first()

    if not schedule:
        return {
            "status": "error",
            "message": "Medicine schedule not found"
        }

    # 2. Check whether the schedule is enabled
    if not schedule.is_enabled:
        return {
            "status": "error",
            "message": "This medicine schedule is disabled"
        }

    # 3. Validate the requested dates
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

    # 4. Generate one reminder for each scheduled day
    created_count = 0

    try:
        current_date = start_date

        while current_date <= end_date:

            due_at = datetime.combine(
                current_date,
                schedule.scheduled_time
            )

            # 5. Avoid duplicate reminders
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
