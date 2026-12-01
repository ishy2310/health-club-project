import re
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.AdminController import AdminController
from models.FitnessGoal import FitnessGoal
from models.HealthMetric import HealthMetric
from models.Member import Member

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# goal_type -> (label, lowest allowed target, highest allowed target)
GOAL_TYPES = {
    "target_weight": ("Target weight (kg)", 20, 400),
    "body_fat": ("Target body fat (%)", 1, 75),
}


def goalLabel(goal_type):
    return GOAL_TYPES[goal_type][0] if goal_type in GOAL_TYPES else goal_type


def show(value, unit=""):
    return "-" if value is None else f"{value}{unit}"


class MemberDataController(AdminController):
    """Group A: Registration, Profile Management, Health History (member)
    and Member Lookup (trainer)."""

    def __init__(self, engine):
        super().__init__(engine)
        self.info[FitnessGoal] = (FitnessGoal.goal_id, lambda r: (
            f"Goal ID: {r.goal_id} | {goalLabel(r.goal_type)}: {r.target_value} | "
            f"Status: {r.status}"))
        self.info[HealthMetric] = (HealthMetric.metric_id, lambda r: (
            f"Recorded: {r.recorded_at:%Y-%m-%d %H:%M} | Height: {show(r.height_cm, ' cm')} | "
            f"Weight: {show(r.weight_kg, ' kg')} | Heart rate: {show(r.heart_rate, ' bpm')} | "
            f"Body fat: {show(r.body_fat_pct, '%')}"))

    # ---------- helpers ----------

    def readNumber(self, prompt, low, high, whole=False, optional=False):
        """Returns (ok, value). ok is False on invalid input (a message was
        printed). value is None when optional and the user pressed Enter."""
        text = input(prompt).strip()
        if not text:
            if optional:
                return True, None
            print("\nA value is required.")
            return False, None
        try:
            if whole:
                value = int(text)
            else:
                value = Decimal(text)
                if not value.is_finite():
                    raise ValueError
                value = value.quantize(Decimal("0.01"))
        except (ValueError, InvalidOperation):
            print("\nPlease enter a valid number.")
            return False, None
        if not low <= value <= high:
            print(f"\nValue must be between {low} and {high}.")
            return False, None
        return True, value

    def emailTaken(self, session, email, ignore_id=None):
        query = select(Member).where(func.lower(Member.email) == email.lower())
        if ignore_id is not None:
            query = query.where(Member.member_id != ignore_id)
        return session.scalars(query.limit(1)).first() is not None

    # ---------- Entry points used by main.py ----------

    def memberEntry(self, session):
        """Register or log in. Returns a member_id, or None to go back."""
        while True:
            choice = self.menu("Member Access", [
                "Register as a new member", "Log in with my email", "Return to Homepage"])
            if choice is None:
                return None
            member_id = self.registration(session) if choice == 1 else self.logIn(session)
            if member_id is not None:
                return member_id

    def logIn(self, session):
        # Identifies the member by email only (no password), which is enough
        # to show the login flow in the CLI.
        email = input("\nEmail: ").strip().lower()
        member = session.scalars(
            select(Member).where(func.lower(Member.email) == email).limit(1)).first()
        if member is None:
            print("\nNo member found with that email.")
            return None
        print(f"\nWelcome back, {member.first_name}.")
        return member.member_id

    def trainerMenu(self, session):
        while True:
            choice = self.menu("Trainer Menu", ["Member Lookup", "Return to Homepage"])
            if choice is None:
                return True
            self.memberLookup(session)

    # ---------- Member: User Registration ----------

    def registration(self, session):
        """Returns the new member's id, or None if registration failed."""
        print("\n=== Member Registration ===")
        first = input("First name: ").strip()
        last = input("Last name: ").strip()
        if not first or not last:
            print("\nFirst and last name are required.")
            return None

        dob = self.read("Date of birth (YYYY-MM-DD): ", "date")
        if dob is None:
            return None
        if dob >= date.today() or dob.year < 1900:
            print("\nPlease enter a valid date of birth.")
            return None

        gender = input("Gender (optional): ").strip() or None
        email = input("Email: ").strip().lower()
        if not EMAIL_PATTERN.match(email):
            print("\nPlease enter a valid email address.")
            return None
        if self.emailTaken(session, email):
            print("\nThat email is already registered.")
            return None
        phone = input("Phone (optional): ").strip() or None

        member = Member(first_name=first, last_name=last, date_of_birth=dob,
                        gender=gender, email=email, phone=phone)
        try:
            session.add(member)
            session.commit()
        except IntegrityError:  # e.g. someone registered the same email at the same moment
            session.rollback()
            print("\nThat email is already registered.")
            return None
        print(f"\nRegistration successful. Your member ID is {member.member_id}.")
        return member.member_id

    # ---------- Member: Profile Management ----------

    def profileManagement(self, session, member_id):
        while True:
            choice = self.menu("Profile Management Menu", [
                "Update personal details", "Set a new fitness goal",
                "Update a fitness goal", "Record new health metrics",
                "Return to Member Menu"])
            if choice is None:
                return True
            if choice == 1:
                self.updateDetails(session, member_id)
            elif choice == 2:
                self.addGoal(session, member_id)
            elif choice == 3:
                self.updateGoal(session, member_id)
            else:
                self.logMetric(session, member_id)

    def updateDetails(self, session, member_id):
        member = session.get(Member, member_id)
        print("\n=== Update Personal Details ===")
        print("(Press Enter to keep the current value)")
        changes = {}
        for field, label in (("first_name", "First name"), ("last_name", "Last name"),
                             ("gender", "Gender"), ("phone", "Phone")):
            value = input(f"{label} [{show(getattr(member, field))}]: ").strip()
            if value:
                changes[field] = value

        email = input(f"Email [{member.email}]: ").strip().lower()
        if email and email != member.email.lower():
            if not EMAIL_PATTERN.match(email):
                print("\nPlease enter a valid email address.")
                return
            if self.emailTaken(session, email, member_id):
                print("\nThat email is already registered to another member.")
                return
            changes["email"] = email

        if not changes:
            print("\nNo changes made.")
            return
        self.save(session, Member, "\nProfile updated.", member_id, **changes)

    def addGoal(self, session, member_id):
        print("\n=== New Fitness Goal ===")
        print("Goal type:")
        goal_type = self.choose(list(GOAL_TYPES), goalLabel)

        existing = session.scalars(select(FitnessGoal).where(
            FitnessGoal.member_id == member_id, FitnessGoal.goal_type == goal_type,
            FitnessGoal.status == "active").limit(1)).first()
        if existing is not None:
            print("\nYou already have an active goal of that type. Update it instead.")
            return

        label, low, high = GOAL_TYPES[goal_type]
        ok, target = self.readNumber(f"{label}: ", low, high)
        if not ok:
            return
        self.save(session, FitnessGoal, "\nFitness goal created.",
                  member_id=member_id, goal_type=goal_type, target_value=target,
                  status="active")

    def updateGoal(self, session, member_id):
        print("\n=== Update Fitness Goal ===")
        goals = session.scalars(
            select(FitnessGoal).where(FitnessGoal.member_id == member_id)
            .order_by(FitnessGoal.goal_id)).all()
        if not goals:
            print("\nYou don't have any fitness goals yet.")
            return
        print("Which goal would you like to update?")
        goal = self.choose(goals, lambda g: (
            f"{goalLabel(g.goal_type)}: {g.target_value} ({g.status})"))
        goal_id = goal.goal_id
        if goal.status != "active":
            print("\nOnly active goals can be changed.")
            return

        choice = self.menu("Update Goal Menu", [
            "Change target value", "Mark as achieved", "Mark as abandoned",
            "Return to Profile Menu"])
        if choice is None:
            return
        if choice == 1:
            label, low, high = GOAL_TYPES.get(goal.goal_type, ("Target value", 1, 100000))
            ok, target = self.readNumber(f"New {label.lower()}: ", low, high)
            if not ok:
                return
            self.save(session, FitnessGoal, "\nGoal updated.", goal_id, target_value=target)
        else:
            status = "achieved" if choice == 2 else "abandoned"
            self.save(session, FitnessGoal, f"\nGoal marked as {status}.", goal_id, status=status)

    # ---------- Member: Health History ----------

    def healthHistory(self, session, member_id):
        while True:
            choice = self.menu("Health History Menu", [
                "Log a new entry", "View my history", "Return to Member Menu"])
            if choice is None:
                return True
            if choice == 1:
                self.logMetric(session, member_id)
            else:
                self.viewHistory(session, member_id)

    def logMetric(self, session, member_id):
        # Always inserts a new row (recorded_at defaults to now), never updates one,
        # so earlier entries are kept as history.
        print("\n=== Record Health Metrics ===")
        print("(Press Enter to skip a measurement)")
        ok, height = self.readNumber("Height in cm: ", 50, 250, optional=True)
        if not ok:
            return
        ok, weight = self.readNumber("Weight in kg: ", 20, 400, optional=True)
        if not ok:
            return
        ok, heart_rate = self.readNumber("Heart rate in bpm: ", 20, 250, whole=True, optional=True)
        if not ok:
            return
        ok, body_fat = self.readNumber("Body fat in %: ", 1, 75, optional=True)
        if not ok:
            return
        if height is None and weight is None and heart_rate is None and body_fat is None:
            print("\nNothing entered, so no entry was recorded.")
            return
        self.save(session, HealthMetric, "\nHealth metrics recorded.", member_id=member_id,
                  height_cm=height, weight_kg=weight, heart_rate=heart_rate,
                  body_fat_pct=body_fat)

    def viewHistory(self, session, member_id):
        rows = session.scalars(
            select(HealthMetric).where(HealthMetric.member_id == member_id)
            .order_by(HealthMetric.recorded_at.desc(), HealthMetric.metric_id.desc())).all()
        print(f"\n=== My Health History ({len(rows)}) ===")
        if not rows:
            print("(none)")
        for row in rows:
            print(self.info[HealthMetric][1](row))

    # ---------- Trainer: Member Lookup (read-only) ----------

    def memberLookup(self, session):
        while True:
            print("\n=== Member Lookup ===")
            name = input("Search by name (press Enter to go back): ").strip()
            if not name:
                return True

            escaped = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            full_name = func.concat(Member.first_name, " ", Member.last_name)
            members = session.scalars(
                select(Member).where(full_name.ilike(f"%{escaped}%", escape="\\"))
                .order_by(Member.last_name, Member.first_name)).all()
            if not members:
                print("\nNo members found with that name.")
                continue
            for member in members:
                self.describeMember(session, member)

    def describeMember(self, session, member):
        # Queries only: trainers can look at member data but never change it.
        goals = session.scalars(
            select(FitnessGoal).where(FitnessGoal.member_id == member.member_id,
                                      FitnessGoal.status == "active")
            .order_by(FitnessGoal.goal_id)).all()
        last = session.scalars(
            select(HealthMetric).where(HealthMetric.member_id == member.member_id)
            .order_by(HealthMetric.recorded_at.desc(), HealthMetric.metric_id.desc())
            .limit(1)).first()

        print(f"\n--- {member.first_name} {member.last_name} (Member ID {member.member_id}) ---")
        if goals:
            for goal in goals:
                print(f"Current goal: {goalLabel(goal.goal_type)} = {goal.target_value}")
        else:
            print("Current goal: no active goal")
        if last is None:
            print("Last metric: none recorded")
        else:
            print(f"Last metric: {self.info[HealthMetric][1](last)}")