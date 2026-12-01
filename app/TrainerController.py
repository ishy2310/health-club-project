from sqlalchemy import select, func
from app.AdminController import AdminController
from models.TrainerAvailability import TrainerAvailability, WeekDay
from models.PTSession import PTSession, PTStatus
from models.ClassSession import ClassSession, CapacityStatus
from models.Member import Member
from models.HealthMetric import HealthMetric
from models.FitnessGoal import FitnessGoal


class TrainerController(AdminController):

    def __init__(self, engine):
        super().__init__(engine)

    def trainerMenu(self, session, trainer_id):
        while True:
            choice = self.menu("Trainer Menu", [
                "Set Availability",
                "View Schedule",
                "Lookup Member",
                "Return to Homepage"
            ])
            if choice is None:
                return True
            if choice == 1:
                self.setAvailability(session, trainer_id)
            elif choice == 2:
                self.viewSchedule(session, trainer_id)
            elif choice == 3:
                self.lookupMember(session)

#Set availibility 
    def setAvailability(self, session, trainer_id):
        print("\n=== Set Availability ===")
        print("Which day?")
        day = self.choose(list(WeekDay))
        
        start = self.read("Start time (HH:MM): ", "time")
        if start is None:
            return
        end = self.read("End time (HH:MM): ", "time")
        if end is None:
            return
        if end <= start:
            print("\nEnd time must be after start time.")
            return

        existing = session.scalars(
            select(TrainerAvailability).where(
                TrainerAvailability.trainer_id == trainer_id,
                TrainerAvailability.week_day == day
            )
        ).all()
        for slot in existing:
            if (start < slot.end_time) and (end > slot.start_time):
                print(f"\nOverlap: you already have availability from "
                      f"{slot.start_time} to {slot.end_time} on {day.value}.")
                return

        self.save(session, TrainerAvailability, "\nAvailability added.",
                  trainer_id=trainer_id, week_day=day,
                  start_time=start, end_time=end)

#View Schduele
    def viewSchedule(self, session, trainer_id):
        print("\n=== My PT Sessions ===")
        pts = session.scalars(
            select(PTSession).where(
                PTSession.trainer_id == trainer_id,
                PTSession.status == PTStatus.BOOKED
            ).order_by(PTSession.date, PTSession.start_time)
        ).all()
        if not pts:
            print("(none)")
        for s in pts:
            print(f"PT #{s.pt_id} | {s.date} {s.start_time}-{s.end_time} | "
                  f"Member: {s.member.first_name} {s.member.last_name} | "
                  f"Room: {s.room.name}")

        print("\n=== My Class Sessions ===")
        classes = session.scalars(
            select(ClassSession).where(
                ClassSession.trainer_id == trainer_id,
                ClassSession.class_session_status != CapacityStatus.CANCELLED
            ).order_by(ClassSession.date, ClassSession.start_time)
        ).all()
        if not classes:
            print("(none)")
        for c in classes:
            print(f"Class #{c.session_id} | {c.date} {c.start_time}-{c.end_time} | "
                  f"{c.fitness_class.name} | Room: {c.room.name}")

#Member Lookup
    def lookupMember(self, session):
        print("\n=== Member Lookup ===")
        name = input("Search by name (case-insensitive): ").strip().lower()
        if not name:
            return

        members = session.scalars(
            select(Member).where(
                (func.lower(Member.first_name).contains(name))
                | (func.lower(Member.last_name).contains(name))
            )
        ).all()

        if not members:
            print(f"\nNo members match '{name}'.")
            return

        for m in members:
            print(f"\n--- {m.first_name} {m.last_name} (ID {m.member_id}) ---")

            latest_metric = session.scalars(
                select(HealthMetric)
                .where(HealthMetric.member_id == m.member_id)
                .order_by(HealthMetric.recorded_at.desc())
                .limit(1)
            ).first()
            if latest_metric:
                print(f"  Latest Metric: {latest_metric.recorded_at} | "
                      f"Weight={latest_metric.weight_kg}kg | "
                      f"Heart Rate={latest_metric.heart_rate} | "
                      f"Body Fat={latest_metric.body_fat_pct}%")
            else:
                print("  Latest Metric: (none)")

            goal = session.scalars(
                select(FitnessGoal).where(
                    FitnessGoal.member_id == m.member_id,
                    FitnessGoal.status == "active"
                )
            ).first()
            if goal:
                print(f"  Active Goal: {goal.goal_type} -> {goal.target_value}")
            else:
                print("  Active Goal: (none)")