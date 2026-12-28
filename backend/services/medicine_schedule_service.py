
from datetime import date, time

from sqlalchemy.orm import Session

from models import Medicine, MedicineSchedule


def create_medicine_schedule(
    medicine_id: int,
    dosage: str,
    frequency: str,
    time_of_day: str,
    scheduled_time: time,
    start_date: date,
    end_date: date = None,
    db: Session = None
):

    # 1. Find the medicine
    medicine = db.query(Medicine).filter(
        Medicine.medicine_id == medicine_id
    ).first()

    if not medicine:
        return {
            "status": "error",
            "message": "Medicine not found"
        }

    # 2. Check whether the medicine is active
    if medicine.status != "ACTIVE":
        return {
            "status": "error",
            "message": "Schedule can only be created for active medicines"
        }

    # 3. Validate time of day
    if time_of_day not in ["MORNING", "AFTERNOON", "NIGHT"]:
        return {
            "status": "error",
            "message": "Invalid time of day"
        }

    # 4. Validate dates
    if end_date and end_date < start_date:
        return {
            "status": "error",
            "message": "End date cannot be before start date"
        }

    # 5. Save the schedule
    try:
        new_schedule = MedicineSchedule(
            medicine_id=medicine_id,
            dosage=dosage,
            frequency=frequency,
            time_of_day=time_of_day,
            scheduled_time=scheduled_time,
            start_date=start_date,
            end_date=end_date,
            is_enabled=True
        )

        db.add(new_schedule)
        db.commit()
        db.refresh(new_schedule)

        return {
            "status": "success",
            "message": "Medicine schedule created successfully",
            "schedule_id": new_schedule.schedule_id,
            "medicine_id": new_schedule.medicine_id,
            "dosage": new_schedule.dosage,
            "frequency": new_schedule.frequency,
            "time_of_day": new_schedule.time_of_day,
            "scheduled_time": str(new_schedule.scheduled_time),
            "start_date": str(new_schedule.start_date),
            "end_date": str(new_schedule.end_date) if new_schedule.end_date else None,
            "is_enabled": new_schedule.is_enabled
        }

    except Exception:
        db.rollback()
        raise


def get_medicine_schedules(medicine_id: int, db: Session):

    # Check whether the medicine exists
    medicine = db.query(Medicine).filter(
        Medicine.medicine_id == medicine_id
    ).first()

    if not medicine:
        return {
            "status": "error",
            "message": "Medicine not found"
        }

    # Fetch all schedules for this medicine
    schedules = (
        db.query(MedicineSchedule)
        .filter(MedicineSchedule.medicine_id == medicine_id)
        .order_by(MedicineSchedule.scheduled_time)
        .all()
    )

    return [
        {
            "schedule_id": schedule.schedule_id,
            "medicine_id": schedule.medicine_id,
            "dosage": schedule.dosage,
            "frequency": schedule.frequency,
            "time_of_day": schedule.time_of_day,
            "scheduled_time": str(schedule.scheduled_time),
            "start_date": str(schedule.start_date),
            "end_date": str(schedule.end_date) if schedule.end_date else None,
            "is_enabled": schedule.is_enabled
        }
        for schedule in schedules
    ]
