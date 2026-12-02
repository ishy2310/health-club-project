from datetime import date

from sqlalchemy import select

from app.AdminController import AdminController
from models.ClassSession import ClassSession, CapacityStatus
from models.PTSession import PTSession, PTStatus
from models.Room import Room
from models.Trainer import Trainer
from models.TrainerAvailability import TrainerAvailability, WeekDay
from app.MemberDataController import MemberDataController
from app.ClassRegistrationController import ClassRegistrationController




class MemberController(ClassRegistrationController):

    def __init__(self, engine):
        super().__init__(engine)
        self.info[PTSession] = (PTSession.pt_id, lambda r: (
            f"PT ID: {r.pt_id} | Trainer: {r.trainer.first_name} {r.trainer.last_name} | "
            f"Room ID: {r.room_id} | Date: {r.date} | Start: {r.start_time} | "
            f"End: {r.end_time} | Status: {r.status.value}"))
        self.info[Room] = (Room.room_id, lambda r: (
            f"Room ID: {r.room_id} | Name: {r.name} | Type: {r.type.value}"))

    # check if date/time is available
    def readSlot(self, prefix=""):
        check_date = self.read(f"{prefix}date (YYYY-MM-DD): ".capitalize(), "date")
        if check_date is None:
            return None
        start = self.read(f"{prefix}start time (HH:MM): ".capitalize(), "time")
        if start is None:
            return None
        end = self.read(f"{prefix}end time (HH:MM): ".capitalize(), "time")
        if end is None:
            return None
        if end <= start:
            print("\nThe end time must be after the start time.")
            return None
        return check_date, start, end

    def trainerAvailable(self, session, trainer_id, check_date, start, end):
        weekday = WeekDay[check_date.strftime("%A").upper()]
        slots = session.scalars(select(TrainerAvailability).where(TrainerAvailability.trainer_id == trainer_id, TrainerAvailability.week_day == weekday)).all()
        return any(s.start_time <= start and s.end_time >= end for s in slots)

    def trainerTaken(self, session, trainer_id, check_date, start, end, ignore=None):
        # have to check PT sessions and Class sessions
        checks = [
            (PTSession, PTSession.pt_id, PTSession.status == PTStatus.BOOKED),
            (ClassSession, ClassSession.session_id,
             ClassSession.class_session_status != CapacityStatus.CANCELLED)]
        for model, id_col, active in checks:
            query = select(model).where(
                model.trainer_id == trainer_id, model.date == check_date,
                model.start_time < end, model.end_time > start, active)
            if isinstance(ignore, model):
                query = query.where(id_col != getattr(ignore, id_col.key))
            if session.scalars(query.limit(1)).first() is not None:
                return True
        return False

    def pickTrainer(self, session, check_date, start, end):
        trainers = [t for t in session.scalars(select(Trainer).order_by(Trainer.trainer_id)).all()
                    if self.trainerAvailable(session, t.trainer_id, check_date, start, end)
                    and not self.trainerTaken(session, t.trainer_id, check_date, start, end)]
        if not trainers:
            print("\nNo trainers are available for that date and time.")
            return None
        print("\n=== Available Trainers ===")
        return self.choose(trainers, lambda t: f"{t.first_name} {t.last_name}").trainer_id

    def pickFreeRoom(self, session, check_date, start, end, ignore=None):
        rooms = [r for r in session.scalars(select(Room).order_by(Room.room_id)).all()
                 if not self.roomTaken(session, r.room_id, check_date, start, end, ignore)]
        if not rooms:
            print("\nNo rooms are available for that date and time.")
            return None
        print("\n=== Available Rooms ===")
        return self.choose(rooms, lambda r: f"{r.name} ({r.type.value})").room_id

    def memberMenu(self, session, member_id):
        while True:
            choice = self.menu("Member Menu", [
                "Profile Management", "Health History",
                "PT Session Scheduling", "Group Class Registration",
                "Return to Homepage"])
            if choice is None:
                return True
            if choice == 1:
                self.profileManagement(session, member_id)
            elif choice == 2:
                self.healthHistory(session, member_id)
            elif choice == 3:
                self.ptSessionScheduling(session, member_id)
            else:
                self.groupClassRegistration(session, member_id)


    def ptSessionScheduling(self, session, member_id):
        while True:
            choice = self.menu("PT Session Scheduling Menu", [
                "Book a PT Session", "Reschedule a PT Session",
                "View My PT Sessions", "Return to Customer Menu"])
            if choice is None:
                return True

            if choice == 1:
                print("\n=== Book a PT Session ===")
                slot = self.readSlot()
                if slot is None:
                    continue
                trainer_id = self.pickTrainer(session, *slot)
                if trainer_id is None:
                    continue
                room_id = self.pickFreeRoom(session, *slot)
                if room_id is None:
                    continue
                self.save(session, PTSession, "\nPT session booked successfully.",
                          member_id=member_id, trainer_id=trainer_id, room_id=room_id,
                          date=slot[0], start_time=slot[1], end_time=slot[2],
                          status=PTStatus.BOOKED)

            elif choice == 2:
                print("\n=== Reschedule a PT Session ===")
                selected_id = self.pick(
                    session, PTSession, "My Booked PT Sessions",
                    "Which session would you like to reschedule?",
                    (PTSession.member_id == member_id) & (PTSession.status == PTStatus.BOOKED))
                if selected_id is None:
                    continue
                current = session.get(PTSession, selected_id)
                slot = self.readSlot("New ")
                if slot is None:
                    continue

                if not self.trainerAvailable(session, current.trainer_id, *slot):
                    print("\nYour current trainer is not available for that time.")
                    continue
                if self.trainerTaken(session, current.trainer_id, *slot, current):
                    print("\nYour current trainer already has another session at that time.")
                    continue
                room_id = self.pickFreeRoom(session, *slot, current)
                if room_id is None:
                    continue
                self.save(session, PTSession, "\nPT session rescheduled successfully.", selected_id,
                          date=slot[0], start_time=slot[1], end_time=slot[2], room_id=room_id)

            else:
                self.printAll(session, PTSession, "My PT Sessions", PTSession.member_id == member_id)
