from datetime import date

from sqlalchemy import func, select

from app.MemberDataController import MemberDataController
from models.ClassEnrollment import ClassEnrollment
from models.ClassSession import ClassSession, CapacityStatus
from models.PTSession import PTSession, PTStatus


class ClassRegistrationController(MemberDataController):
    """Member: Group Class Registration (register, cancel, view)."""

    # ---------- helpers ----------

    def seatsTaken(self, session, session_id):
        # Cancelled enrollments don't hold a seat.
        return session.scalar(
            select(func.count()).select_from(ClassEnrollment).where(
                ClassEnrollment.session_id == session_id,
                ClassEnrollment.status != "CANCELLED")) or 0

    def sessionLine(self, session, class_session):
        taken = self.seatsTaken(session, class_session.session_id)
        if class_session.date and class_session.start_time and class_session.end_time:
            when = (f"{class_session.date} "
                    f"{class_session.start_time:%H:%M}-{class_session.end_time:%H:%M}")
        else:
            when = "time TBA"
        room = class_session.room.name if class_session.room else "room TBA"
        return (f"{class_session.fitness_class.name} | {when} | {room} | "
                f"{taken}/{class_session.capacity} seats taken "
                f"({class_session.class_session_status.value})")

    def memberBusy(self, session, member_id, class_session):
        """Returns a message if the member already has something at that time."""
        other_class = session.scalars(
            select(ClassSession)
            .join(ClassEnrollment, ClassEnrollment.session_id == ClassSession.session_id)
            .where(ClassEnrollment.member_id == member_id,
                   ClassEnrollment.status == "ENROLLED",
                   ClassSession.session_id != class_session.session_id,
                   ClassSession.class_session_status != CapacityStatus.CANCELLED,
                   ClassSession.date == class_session.date,
                   ClassSession.start_time < class_session.end_time,
                   ClassSession.end_time > class_session.start_time)
            .limit(1)).first()
        if other_class is not None:
            return "You are already registered for another class at that time."

        pt_session = session.scalars(
            select(PTSession).where(
                PTSession.member_id == member_id, PTSession.status == PTStatus.BOOKED,
                PTSession.date == class_session.date,
                PTSession.start_time < class_session.end_time,
                PTSession.end_time > class_session.start_time).limit(1)).first()
        if pt_session is not None:
            return "You have a PT session booked at that time."
        return None

    # ---------- Member: Group Class Registration ----------

    def groupClassRegistration(self, session, member_id):
        while True:
            choice = self.menu("Group Class Registration Menu", [
                "Register for a class", "Cancel a registration",
                "View my classes", "Return to Member Menu"])
            if choice is None:
                return True
            if choice == 1:
                self.registerForClass(session, member_id)
            elif choice == 2:
                self.cancelRegistration(session, member_id)
            else:
                self.viewMyClasses(session, member_id)

    def registerForClass(self, session, member_id):
        print("\n=== Register for a Group Class ===")
        # Upcoming, scheduled, not cancelled. Full classes are listed on purpose
        # so the member can see them; registering for one is refused below.
        sessions = session.scalars(
            select(ClassSession).where(
                ClassSession.class_session_status != CapacityStatus.CANCELLED,
                ClassSession.date >= date.today(),
                ClassSession.start_time.is_not(None),
                ClassSession.end_time.is_not(None))
            .order_by(ClassSession.date, ClassSession.start_time)).all()
        if not sessions:
            print("\nThere are no upcoming classes to register for.")
            return

        print("Which class would you like to join?")
        chosen = self.choose(sessions, lambda cs: self.sessionLine(session, cs))

        enrollment = session.scalars(
            select(ClassEnrollment).where(
                ClassEnrollment.member_id == member_id,
                ClassEnrollment.session_id == chosen.session_id)).first()
        if enrollment is not None and enrollment.status != "CANCELLED":
            print("\nYou are already registered for that class.")
            return

        taken = self.seatsTaken(session, chosen.session_id)
        if taken >= chosen.capacity:
            print("\nSorry, that class is full.")
            return

        reason = self.memberBusy(session, member_id, chosen)
        if reason is not None:
            print(f"\n{reason}")
            return

        if enrollment is None:
            session.add(ClassEnrollment(member_id=member_id, session_id=chosen.session_id,
                                        status="ENROLLED"))
        else:
            # Re-joining after a cancellation reuses the old row (one row per member and class).
            enrollment.status = "ENROLLED"
            enrollment.enrollment_date = date.today()
        if taken + 1 >= chosen.capacity:
            chosen.class_session_status = CapacityStatus.FULL
        session.commit()
        print("\nYou are registered for the class.")

    def cancelRegistration(self, session, member_id):
        print("\n=== Cancel a Registration ===")
        enrollments = session.scalars(
            select(ClassEnrollment)
            .join(ClassSession, ClassSession.session_id == ClassEnrollment.session_id)
            .where(ClassEnrollment.member_id == member_id,
                   ClassEnrollment.status == "ENROLLED",
                   ClassSession.date >= date.today())
            .order_by(ClassSession.date, ClassSession.start_time)).all()
        if not enrollments:
            print("\nYou have no upcoming registrations to cancel.")
            return

        print("Which registration would you like to cancel?")
        enrollment = self.choose(enrollments, lambda e: self.sessionLine(
            session, session.get(ClassSession, e.session_id)))
        enrollment.status = "CANCELLED"
        class_session = session.get(ClassSession, enrollment.session_id)
        if class_session.class_session_status == CapacityStatus.FULL:
            class_session.class_session_status = CapacityStatus.OPEN  # a seat just opened up
        session.commit()
        print("\nRegistration cancelled.")

    def viewMyClasses(self, session, member_id):
        rows = session.execute(
            select(ClassEnrollment, ClassSession)
            .join(ClassSession, ClassSession.session_id == ClassEnrollment.session_id)
            .where(ClassEnrollment.member_id == member_id)
            .order_by(ClassSession.date.desc(), ClassSession.start_time.desc())).all()
        print(f"\n=== My Classes ({len(rows)}) ===")
        if not rows:
            print("(none)")
        for enrollment, class_session in rows:
            print(f"{self.sessionLine(session, class_session)} | {enrollment.status}")