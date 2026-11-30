from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import select

from models.Admin import Admin
from models.Bill import Bill, BillStatus as BillStatus
from models.ClassEnrollment import ClassEnrollment
from models.ClassSession import ClassSession, CapacityStatus
from models.Equipment import Equipment, EquipmentStatus as EquipmentStatus
from models.FitnessGoal import FitnessGoal
from models.GroupFitnessClass import GroupFitnessClass
from models.HealthMetric import HealthMetric
from models.MaintenanceLog import MaintenanceLog, MaintenanceStatus as MaintenanceStatus
from models.Member import Member
from models.Payment import Payment, PaymentStatus as PaymentStatus, Method as PaymentMethod
from models.PTSession import PTSession, PTStatus as PTStatus
from models.Room import Room, Type as RoomType
from models.Trainer import Trainer
from models.TrainerAvailability import TrainerAvailability, WeekDay


def seed_database(session):

    if session.scalars(select(Member).limit(1)).first():
        print("Database already has data - skipping seed.")
        return

    # Members
    members = [
        Member(first_name="Jasmine", last_name="Abuel", date_of_birth=date(2005, 6, 25),
               gender="F", email="jasmine@example.com", phone="613-111-0001",
               join_date=date(2025, 1, 10)),
        Member(first_name="Shreya", last_name="Karthik", date_of_birth=date(2005, 1, 2),
               gender="F", email="shreya@example.com", phone="613-123-0002",
               join_date=date(2025, 2, 14)),
        Member(first_name="Ishani", last_name="Mehta", date_of_birth=date(2005, 2, 1),
               gender="F", email="Ishani@example.com", phone="613-321-0003",
               join_date=date(2025, 3, 1)),
        Member(first_name="John", last_name="Doe", date_of_birth=date(1992, 3, 15),
               gender="M", email="john@example.com", phone="613-222-0004",
               join_date=date(2025, 5, 20)),
        Member(first_name="Abdelghny", last_name="Orogat", date_of_birth=date(1998, 6, 30),
               gender="M", email="abdelghny@example.com", phone="613-333-0005",
               join_date=date(2025, 8, 5)),
    ]

    # Trainers
    trainers = [
        Trainer(first_name="Jane", last_name="Doe", email="jane@gym.com", phone="613-555-006"),
        Trainer(first_name="Carl", last_name="Ton", email="carl@gym.com", phone="613-555-007"),
        Trainer(first_name="Taylor", last_name="Swift", email="taylor@gym.com", phone="613-555-008"),
    ]

    # Admin (1 admin)
    admins = [
        Admin(first_name="Micheal", last_name="Jordan", email="admin@gym.com", phone="613-555-009"),
    ]

    session.add_all(members + trainers + admins)
    session.flush() 

    Jasmine, Shreya, Ishani, John, Abdelghny = members
    Jane, Carl, Taylor = trainers

    # Rooms
    a = Room(name="Room Studio A", type=RoomType.STUDIO, capacity=25)
    b = Room(name="Room Studio B", type=RoomType.STUDIO, capacity=15)
    c = Room(name="Room Training C", type=RoomType.TRAINING, capacity=4)
    d = Room(name="Training Training Room D", type=RoomType.TRAINING, capacity=4)
    session.add_all([a, b, c, d])
    session.flush()

    # equipment
    treadmill = Equipment(name="Treadmill", room_id=a.room_id,last_maintenance_date=None)
    stairmaster = Equipment(name="StairMaster", room_id=b.room_id, last_maintenance_date=None)
    pullup = Equipment(name="Pullup Machine", room_id=c.room_id,status=EquipmentStatus.UNDER_REPAIR, last_maintenance_date=date(2026, 8, 15))
    weights = Equipment(name="Weight Rack", room_id=d.room_id,status=EquipmentStatus.NON_FUNCTIONAL,last_maintenance_date=date(2020, 6, 10))
    yoga = Equipment(name="Yoga Mats", room_id=d.room_id,last_maintenance_date=date(2004, 1, 2))
    session.add_all([treadmill, stairmaster, pullup, weights, yoga])
    session.flush()

    session.add_all([
        MaintenanceLog(equipment_id=weights.equipment_id, issue_description="Missing 5 weight, replacements ordered", reported_date=date(2026, 11, 20), status=MaintenanceStatus.OPEN),
        MaintenanceLog(equipment_id=pullup.equipment_id,issue_description="Pull up bar is loose",reported_date=date(2026, 11, 10), status=MaintenanceStatus.IN_PROGRESS),
        MaintenanceLog(equipment_id=treadmill.equipment_id,issue_description="Belt needed lubrication",reported_date=date(2003, 12, 30), status=MaintenanceStatus.RESOLVED,resolved_date=date(2004, 1, 2)),
    ])

    # Trainer availabilities (week days only)
    availability = []
    for day in (WeekDay.MONDAY, WeekDay.WEDNESDAY, WeekDay.FRIDAY):
        availability.append(TrainerAvailability(trainer_id=Jane.trainer_id, week_day=day,start_time=time(8, 0), end_time=time(16, 0)))
    for day in (WeekDay.TUESDAY, WeekDay.THURSDAY):
        availability.append(TrainerAvailability(trainer_id=Carl.trainer_id, week_day=day,start_time=time(10, 0), end_time=time(18, 0)))
    for day in WeekDay:
        availability.append(TrainerAvailability(trainer_id=Taylor.trainer_id, week_day=day,start_time=time(12, 0), end_time=time(20, 0)))
    session.add_all(availability)

    # Fitness goals
    session.add_all([
        FitnessGoal(member_id=Jasmine.member_id, goal_type="target_weight", target_value=Decimal("60.00"), status="active"),
        FitnessGoal(member_id=Shreya.member_id, goal_type="target_weight", target_value=Decimal("85.00"), status="active"),
        FitnessGoal(member_id=Ishani.member_id, goal_type="target_weight", target_value=Decimal("22.00"), status="active"),
        FitnessGoal(member_id=John.member_id, goal_type="body_fat",target_value=Decimal("78.00"), status="abandoned"),
        FitnessGoal(member_id=Abdelghny.member_id, goal_type="body_fat", target_value=Decimal("20.00"), status="achieved"),
    ])

    session.add_all([
        HealthMetric(member_id=Jasmine.member_id, recorded_at=datetime(2026, 9, 1, 9, 0),height_cm=Decimal("165.00"), weight_kg=Decimal("68.00"), heart_rate=72, body_fat_pct=Decimal("27.00")),
        HealthMetric(member_id=Abdelghny.member_id, recorded_at=datetime(2026, 11, 1, 9, 0),height_cm=Decimal("165.00"), weight_kg=Decimal("65.50"), heart_rate=68, body_fat_pct=Decimal("25.50")),
        HealthMetric(member_id=Shreya.member_id, recorded_at=datetime(2026, 10, 5, 18, 30),height_cm=Decimal("180.00"), weight_kg=Decimal("78.00"),heart_rate=65, body_fat_pct=Decimal("16.00")),
        HealthMetric(member_id=Ishani.member_id, recorded_at=datetime(2026, 10, 12, 8, 15),height_cm=Decimal("170.00"), weight_kg=Decimal("64.00"), heart_rate=70, body_fat_pct=Decimal("26.00")),
        HealthMetric(member_id=John.member_id, recorded_at=datetime(2026, 10, 20, 17, 0), height_cm=Decimal("175.00"), weight_kg=Decimal("90.00"),heart_rate=78, body_fat_pct=Decimal("24.00")),
    ])

    # Group fitness classes
    yoga = GroupFitnessClass(name="Yoga Flow", description="Beginner friendly yoga", capacity=20)
    run = GroupFitnessClass(name="Running Class", description="High intensity running", capacity=12)
    hiit = GroupFitnessClass(name="HIIT Blast", description="Group interval training session", capacity=15)
    session.add_all([yoga, run, hiit])
    session.flush()

    yoga_s = ClassSession(class_id=yoga.class_id, trainer_id=Jane.trainer_id, room_id=c.room_id, date=date(2026, 12, 7), start_time=time(9, 0), end_time=time(10, 0),capacity=2, class_session_status=CapacityStatus.OPEN)
    run_s = ClassSession(class_id=run.class_id, trainer_id=Taylor.trainer_id, room_id=d.room_id, date=date(2026, 12, 8), start_time=time(17, 0), end_time=time(18, 0), capacity=2, class_session_status=CapacityStatus.FULL)
    hiit_s = ClassSession(class_id=hiit.class_id, trainer_id=Carl.trainer_id, room_id=c.room_id, date=date(2026, 11, 19), start_time=time(11, 0), end_time=time(11, 30), capacity=3, class_session_status=CapacityStatus.CANCELLED)
    session.add_all([yoga_s, run_s, hiit_s])
    session.flush()

    # Class sessions
    session.add_all([
        ClassEnrollment(member_id=Jasmine.member_id, session_id=run_s.session_id, enrollment_date=date(2026, 11, 25), status="ENROLLED"),
        ClassEnrollment(member_id=Ishani.member_id, session_id=run_s.session_id, enrollment_date=date(2026, 11, 26), status="ENROLLED"),
        ClassEnrollment(member_id=Shreya.member_id, session_id=yoga_s.session_id, enrollment_date=date(2026, 11, 27), status="ENROLLED"),
        ClassEnrollment(member_id=Abdelghny.member_id, session_id=hiit_s.session_id, enrollment_date=date(2026, 11, 28), status="CANCELLED")
    ])

    # PT Sessions
    session.add_all([
        PTSession(member_id=Jasmine.member_id, trainer_id=Jane.trainer_id, room_id=a.room_id,date=date(2026, 12, 2), start_time=time(10, 0), end_time=time(11, 0), status=PTStatus.BOOKED),
        PTSession(member_id=Abdelghny.member_id, trainer_id=Carl.trainer_id, room_id=a.room_id,date=date(2026, 11, 17), start_time=time(13, 0), end_time=time(14, 0),status=PTStatus.COMPLETED),
        PTSession(member_id=Ishani.member_id, trainer_id=Jane.trainer_id, room_id=a.room_id, date=date(2026, 11, 25), start_time=time(9, 0), end_time=time(10, 0), status=PTStatus.CANCELLED),
        ])

    # Bills
    bill_Jasmine = Bill(member_id=Jasmine.member_id, date=date(2026, 11, 1), total=Decimal("89.99"), status=BillStatus.PAID)
    bill_Shreya = Bill(member_id=Shreya.member_id, date=date(2026, 11, 1), total=Decimal("129.50"), status=BillStatus.PENDING)
    bill_John = Bill(member_id=John.member_id, date=date(2026, 11, 10), total=Decimal("45.00"), status=BillStatus.CANCELLED)
    session.add_all([bill_Jasmine, bill_Shreya, bill_John])
    session.flush()

    session.add_all([
        Payment(bill_id=bill_Jasmine.bill_id, amount=Decimal("89.99"), date=date(2026, 11, 2), method=PaymentMethod.CREDIT, status=PaymentStatus.COMPLETED),
        Payment(bill_id=bill_Shreya.bill_id, amount=Decimal("60.00"), date=date(2026, 11, 3), method=PaymentMethod.DEBIT, status=PaymentStatus.FAILED),
        Payment(bill_id=bill_Shreya.bill_id, amount=Decimal("69.50"), date=date(2026, 11, 28), method=PaymentMethod.CASH, status=PaymentStatus.PENDING),
        Payment(bill_id=bill_John.bill_id, amount=Decimal("45.00"), date=date(2026, 11, 11), method=PaymentMethod.CREDIT, status=PaymentStatus.REFUNDED),
    ])

    session.commit()
    print("Intial data seeded")
