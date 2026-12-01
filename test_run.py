# app/test_run.py
from datetime import date, time
from db import SessionLocal
from models.Member import Member
from models.Trainer import Trainer
from models.Room import Room, Type
from models.TrainerAvailability import WeekDay
from models.HealthMetric import HealthMetric
from models.FitnessGoal import FitnessGoal

from app.crud import set_availability, book_pt_session, view_trainer_schedule, get_member_dashboard

def run():
    db = SessionLocal()

    # --- SETUP: Create test data ---
    print("Creating dummy Member, Trainer, and Room...")
    member = Member(first_name="John", last_name="Doe", date_of_birth=date(1990, 1, 1), email="john@example.com")
    trainer = Trainer(first_name="Jane", last_name="Smith", email="jane@example.com")
    room = Room(name="Studio A", capacity=10, type=Type.TRAINING)
    db.add_all([member, trainer, room])
    db.commit()
    db.refresh(member)
    db.refresh(trainer)
    db.refresh(room)

    # --- 1. Trainer Sets Availability ---
    print("\n--- 1. Trainer Sets Availability (Monday 9:00-17:00) ---")
    set_availability(db, trainer.trainer_id, WeekDay.MONDAY, time(9, 0), time(17, 0))
    print("Success: Availability set!")

    # --- 2. Member Books PT Session ---
    print("\n--- 2. Member Books PT Session (Next Monday 10:00-11:00) ---")
    try:
        # (Assuming today is not Monday, pick a future Monday date)
        booking_date = date(2024, 12, 2) 
        session = book_pt_session(db, member.member_id, trainer.trainer_id, room.room_id, booking_date, time(10, 0), time(11, 0))
        print(f"Success: Booked PT Session ID {session.pt_id}")

        # Test Failure Case (Overlap)
        print("Testing failure case: Booking same time again...")
        book_pt_session(db, member.member_id, trainer.trainer_id, room.room_id, booking_date, time(10, 30), time(11, 30))
    except ValueError as e:
        print(f"Expected Error Caught: {e}")

    # --- 3. Trainer Views Schedule ---
    print("\n--- 3. Trainer Views Schedule ---")
    schedule = view_trainer_schedule(db, trainer.trainer_id)
    for s in schedule:
        print(f"-> {s.date} @ {s.start_time} to {s.end_time} (Member ID: {s.member_id})")

    # --- 4. Member Dashboard ---
    print("\n--- 4. Member Dashboard ---")
    # Add a metric and goal for the dashboard
    db.add(HealthMetric(member_id=member.member_id, weight_kg=80, height_cm=180, heart_rate=70))
    db.add(FitnessGoal(member_id=member.member_id, goal_type="target_weight", target_value=75))
    db.commit()

    dashboard = get_member_dashboard(db, member.member_id)
    print("Latest Metric:", dashboard["latest_metric"])
    print("Active Goals:", dashboard["active_goals"])
    print("Upcoming PT:", dashboard["upcoming_pt"])

    db.close()

if __name__ == "__main__":
    run()