from datetime import datetime, time
from sqlalchemy.orm import Session
from sqlalchemy import select
from models import TrainerAvailability, PTSession, Trainer, Member, HealthMetric, FitnessGoal
from models.PTSession import PTStatus
from models.TrainerAvailability import WeekDay


#Set Availibility for Trainer
def set_availability(db: Session, trainer_id: int, day: WeekDay, start: time, end: time):
    #Prevents overlapping time slots for the same trainer
    existing_slots = db.scalars(
        select(TrainerAvailability).where(
            TrainerAvailability.trainer_id == trainer_id,
            TrainerAvailability.week_day == day
        )
    ).all()

    for slot in existing_slots:
        if (start < slot.end_time) and (end > slot.start_time):
            raise ValueError(f"Overlap detected: Trainer is already available from {slot.start_time} to {slot.end_time} on {day.value}")

    new_availability = TrainerAvailability(
        trainer_id=trainer_id,
        week_day=day,
        start_time=start,
        end_time=end
    )
    db.add(new_availability)
    db.commit()
    return new_availability


#PT Session Schduele
def book_pt_session(db: Session, member_id: int, trainer_id: int, room_id: int, date_obj: datetime.date, start: time, end: time):
    #Check trainer availibility
    day_of_week = WeekDay(date_obj.strftime("%A").upper())
    trainer_slots = db.scalars(
        select(TrainerAvailability).where(
            TrainerAvailability.trainer_id == trainer_id,
            TrainerAvailability.week_day == day_of_week
        )
    ).all()

    is_available = False
    for slot in trainer_slots:
        if slot.start_time <= start and slot.end_time >= end:
            is_available = True
            break
    
    if not is_available:
        raise ValueError("Trainer is not available at this time.")

    #Check if trainer is booked
    existing_bookings = db.scalars(
        select(PTSession).where(
            PTSession.trainer_id == trainer_id,
            PTSession.date == date_obj,
            PTSession.status == PTStatus.BOOKED
        )
    ).all()

    for booking in existing_bookings:
        if (start < booking.end_time) and (end > booking.start_time):
            raise ValueError("Trainer already has a PT session booked during this time.")

   
    new_session = PTSession(
        member_id=member_id,
        trainer_id=trainer_id,
        room_id=room_id,
        date=date_obj,
        start_time=start,
        end_time=end,
        status=PTStatus.BOOKED
    )
    db.add(new_session)
    db.commit()
    return new_session


#Trainer schduele view
def view_trainer_schedule(db: Session, trainer_id: int):
    sessions = db.scalars(
        select(PTSession).where(
            PTSession.trainer_id == trainer_id,
            PTSession.status == PTStatus.BOOKED
        ).order_by(PTSession.date, PTSession.start_time)
    ).all()
    
    return sessions


#Member dashboard
def get_member_dashboard(db: Session, member_id: int):
    latest_metric = db.scalars(
        select(HealthMetric)
        .where(HealthMetric.member_id == member_id)
        .order_by(HealthMetric.recorded_at.desc())
        .limit(1)
    ).first()

    active_goals = db.scalars(
        select(FitnessGoal).where(
            FitnessGoal.member_id == member_id,
            FitnessGoal.status == "active" 
        )
    ).all()


    upcoming_pt = db.scalars(
        select(PTSession).where(
            PTSession.member_id == member_id,
            PTSession.date >= datetime.today().date(),
            PTSession.status == PTStatus.BOOKED
        ).order_by(PTSession.date, PTSession.start_time)
    ).all()

    return {
        "latest_metric": latest_metric,
        "active_goals": active_goals,
        "upcoming_pt": upcoming_pt
    }