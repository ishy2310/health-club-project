from datetime import datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from models.Bill import Bill, BillStatus as BillStatus
from models.ClassSession import ClassSession, CapacityStatus
from models.Equipment import Equipment
from models.GroupFitnessClass import GroupFitnessClass
from models.MaintenanceLog import MaintenanceLog, MaintenanceStatus as MaintenanceStatus
from models.Member import Member
from models.Payment import Payment, PaymentStatus as PaymentStatus, Method as PaymentMethod
from models.PTSession import PTSession, PTStatus as PTStatus
from models.Room import Room
from models.Trainer import Trainer


class AdminController:

    def __init__(self, engine):
        self.Session = sessionmaker(bind=engine)
        self.info = {
            GroupFitnessClass: (GroupFitnessClass.class_id, lambda r: (
                f"Class ID: {r.class_id} | Name: {r.name} | "
                f"Description: {r.description} | Capacity: {r.capacity}")),
            ClassSession: (ClassSession.session_id, lambda r: (
                f"Session ID: {r.session_id} | Class: {r.fitness_class.name} | "
                f"Trainer ID: {r.trainer_id} | Room ID: {r.room_id} | Date: {r.date} | "
                f"Start: {r.start_time} | End: {r.end_time} | Capacity: {r.capacity} | "
                f"Status: {r.class_session_status.value}")),
            PTSession: (PTSession.pt_id, lambda r: (
                f"PT ID: {r.pt_id} | Member ID: {r.member_id} | Trainer ID: {r.trainer_id} | "
                f"Room ID: {r.room_id} | Date: {r.date} | Start: {r.start_time} | "
                f"End: {r.end_time} | Status: {r.status.value}")),
            Bill: (Bill.bill_id, lambda r: (
                f"Bill ID: {r.bill_id} | Member ID: {r.member_id} | Date: {r.date} | "
                f"Total: ${r.total:.2f} | Status: {r.status.value} | Payments: {len(r.payments)} "
                f"(${sum((p.amount for p in r.payments if p.status == PaymentStatus.COMPLETED), Decimal('0')):.2f} completed)")),
            Payment: (Payment.payment_id, lambda r: (
                f"Payment ID: {r.payment_id} | Bill ID: {r.bill_id} | Amount: ${r.amount:.2f} | "
                f"Method: {r.method.value} | Date: {r.date} | Status: {r.status.value}")),
            Trainer: (Trainer.trainer_id, lambda r: f"Trainer ID: {r.trainer_id} | Name: {r.first_name} {r.last_name}"),
            Member: (Member.member_id, lambda r: f"Member ID: {r.member_id} | Name: {r.first_name} {r.last_name}"),
            Equipment: (Equipment.equipment_id, lambda r: (
                f"Equipment ID: {r.equipment_id} | Name: {r.name} | "
                f"Status: {r.status.value} | Room: {r.room.name}")),
            MaintenanceLog: (MaintenanceLog.reported_date, lambda r: (
                f"Log ID: {r.log_id} | Equipment: {r.equipment.equipment_id} ({r.equipment.name}) | "
                f"Room: {r.equipment.room.name} | Issue: {r.issue_description} | "
                f"Reported: {r.reported_date} | Status: {r.status.value}")),
        }

    def printAll(self, session, model, title, where=None):
        query = select(model).order_by(self.info[model][0])
        if where is not None:
            query = query.where(where)
        rows = session.scalars(query).all()
        print(f"\n=== {title} ({len(rows)}) ===")
        if not rows:
            print("(none)")
        for row in rows:
            print(self.info[model][1](row))
        return rows

    def printOne(self, session, model, row_id):
        row = session.get(model, row_id)
        print(self.info[model][1](row) if row else f"\nNothing found with id {row_id}.")
        return row

    def save(self, session, model, message, row_id=None, **values):
        if row_id is None:
            session.add(model(**values))
        else:
            row = session.get(model, row_id)
            for key in values:
                setattr(row, key, values[key])
        session.commit()
        print(message)

    def checkInput(self, valid_inputs):
        while True:
            try:
                choice = int(input(": "))
            except ValueError:
                print("Please enter a valid option.")
                continue
            if choice not in valid_inputs:
                print("Please enter a valid option.")
                continue
            return choice

    def pick(self, session, model, title, question, where=None):
        rows = self.printAll(session, model, title, where)
        if not rows:
            return None
        print(question)
        return self.checkInput({getattr(r, self.info[model][0].key) for r in rows})

    def choose(self, items, label=None):
        items = list(items)
        for i, item in enumerate(items, start=1):
            print(f"  {i}. {label(item) if label else item.name.replace('_', ' ').title()}")
        return items[self.checkInput(set(range(1, len(items) + 1))) - 1]

    def menu(self, title, options):
        print(f"\n=== {title} ===\n")
        for i, option in enumerate(options, start=1):
            print(f"{i}. {option}")
        choice = self.checkInput(set(range(1, len(options) + 1)))
        if choice == len(options):
            print(f"\n=== {options[-1]} ===\n")
            return None
        return choice

    def read(self, prompt, kind):
        text = input(prompt).strip()
        try:
            if kind == "date":
                return datetime.strptime(text, "%Y-%m-%d").date()
            if kind == "time":
                return datetime.strptime(text, "%H:%M").time()
            if kind == "int":
                value = int(text)
                if value < 1:
                    print("\nValue must be at least 1.")
                    return None
                return value
            value = Decimal(text)
            if not value.is_finite() or value < 0 or (value == 0 and kind == "money"):
                print("\nAmount must be positive." if kind == "money" else "\nAmount can't be negative.")
                return None
            return value.quantize(Decimal("0.01"))
        except (ValueError, InvalidOperation):
            print(f"\nInvalid {kind}.")
            return None

    def roomTaken(self, session, room_id, check_date, start, end, ignore=None):
        checks = [
            (PTSession, PTSession.pt_id, PTSession.status, PTStatus.CANCELLED),
            (ClassSession, ClassSession.session_id, ClassSession.class_session_status, CapacityStatus.CANCELLED)]
        for model, id_col, status_col, cancelled in checks:
            query = select(model).where(
                model.room_id == room_id, model.date == check_date,
                model.start_time < end, model.end_time > start, status_col != cancelled)
            if isinstance(ignore, model):
                query = query.where(id_col != getattr(ignore, id_col.key))
            if session.scalars(query.limit(1)).first() is not None:
                return True
        return False

    def pickRoom(self, session, target=None):
        rooms = session.scalars(select(Room).order_by(Room.room_id)).all()
        if target is not None:
            rooms = [r for r in rooms if not self.roomTaken(
                session, r.room_id, target.date, target.start_time, target.end_time, target)]
        if not rooms:
            print("\nNo rooms are available.")
            return None
        print("\n=== Which room would you like to assign? ===")
        return self.choose(rooms, lambda r: f"{r.name} ({r.type.value})").room_id

    def adminMenu(self, session):
        while True:
            choice = self.menu("Admin Menu", [
                "Room Booking", "Equipment Maintenance", "Class Management",
                "Billing & Payment", "Return to Homepage"])
            if choice is None:
                return True
            screens = [self.roomBooking, self.equipmentMaintenance, self.classManagement, self.billingPayment]
            screens[choice - 1](session)

    def roomBooking(self, session):
        while True:
            choice = self.menu("Room Booking Menu", [
                "PT Session", "Group Fitness Class", "Return to Admin Menu"])
            if choice is None:
                return True

            model = PTSession if choice == 1 else ClassSession
            title = "PT Sessions" if choice == 1 else "Class Sessions"
            where = PTSession.status == PTStatus.BOOKED if choice == 1 else ClassSession.date.is_not(None)
            selected = self.pick(session, model, title, "Which session would you like to assign a room to?", where)
            if selected is None:
                continue

            target = session.get(model, selected)
            room_id = self.pickRoom(session, target)
            if room_id is None:
                continue
            self.save(session, model, "\nRoom assigned.", selected, room_id=room_id)

    def classManagement(self, session):
        while True:
            choice = self.menu("Class Management Menu", [
                "Create a new fitness class", "Create a new class session",
                "Update class session", "Return to Admin Menu"])
            if choice is None:
                return True

            if choice == 1:
                print("\n=== New Fitness Class ===")
                name = input("Class name: ").strip()
                description = input("Class description: ").strip()
                capacity = self.read("Class capacity: ", "int")
                if capacity is None:
                    continue
                if not name:
                    print("\nName is required.")
                    continue
                if session.scalars(select(GroupFitnessClass).where(GroupFitnessClass.name == name)).first():
                    print("\nA class with that name already exists.")
                    continue
                self.save(session, GroupFitnessClass, "\nFitness class created.",
                          name=name, description=description, capacity=capacity)

            elif choice == 2:
                print("\n=== New Class Session ===")
                class_id = self.pick(session, GroupFitnessClass, "Group Fitness Classes",
                                     "Which class is this session for?")
                if class_id is None:
                    continue
                capacity = session.get(GroupFitnessClass, class_id).capacity
                self.save(session, ClassSession, "\nClass session created.",
                          class_id=class_id, capacity=capacity)

            else:
                print("\n=== Update Class Session ===")
                session_id = self.pick(session, ClassSession, "Class Sessions",
                                       "Which session would you like to update?")
                if session_id is None:
                    continue

                print("\n1. Assign trainer\n2. Set date and time\n3. Back")
                sub = self.checkInput({1, 2, 3})

                if sub == 1:
                    trainer_id = self.pick(session, Trainer, "Trainers", "Which trainer?")
                    if trainer_id is None:
                        continue
                    self.save(session, ClassSession, "\nTrainer assigned.", session_id, trainer_id=trainer_id)

                elif sub == 2:
                    class_date = self.read("Date (YYYY-MM-DD): ", "date")
                    if class_date is None:
                        continue
                    start = self.read("Start time (HH:MM): ", "time")
                    if start is None:
                        continue
                    end = self.read("End time (HH:MM): ", "time")
                    if end is None:
                        continue
                    if end <= start:
                        print("\nEnd time must be after start time.")
                        continue

                    current = session.get(ClassSession, session_id)
                    if current.room_id is not None and self.roomTaken(
                            session, current.room_id, class_date, start, end, current):
                        print("\nThe session's current room is already booked at that time. "
                              "Pick a different time or reassign the room first.")
                        continue
                    self.save(session, ClassSession, "\nTime updated.", session_id,
                              date=class_date, start_time=start, end_time=end)

    def equipmentMaintenance(self, session):
        while True:
            choice = self.menu("Equipment Maintenance Menu", [
                "Create Maintenance Log", "View Open and In-Progress Logs",
                "Assign Equipment to Room", "Return to Admin Menu"])
            if choice is None:
                return True

            if choice == 1:
                print("\n=== New Maintenance Log ===")
                equipment_id = self.pick(session, Equipment, "Equipment", "Which equipment has an issue?")
                if equipment_id is None:
                    continue
                issue = input("Describe the issue: ").strip()
                if not issue:
                    print("\nAn issue description is required.")
                    continue
                self.save(session, MaintenanceLog, "\nMaintenance log created.",
                          equipment_id=equipment_id, issue_description=issue,
                          status=MaintenanceStatus.OPEN, reported_date=datetime.now().date())

            elif choice == 2:
                self.printAll(session, MaintenanceLog, "Broken Equipment (Open Logs)",
                              MaintenanceLog.status == MaintenanceStatus.OPEN)
                self.printAll(session, MaintenanceLog, "Equipment Under Repair",
                              MaintenanceLog.status == MaintenanceStatus.IN_PROGRESS)

            else:
                equipment_id = self.pick(session, Equipment, "Equipment", "Which equipment would you like to move?")
                if equipment_id is None:
                    continue
                room_id = self.pickRoom(session)
                if room_id is None:
                    continue
                self.save(session, Equipment, "\nEquipment assigned to room.", equipment_id, room_id=room_id)

    def billingPayment(self, session):
        while True:
            choice = self.menu("Billing and Payment Menu", [
                "Create bill", "Create payment", "Update payment status",
                "Update bill status", "Return to Admin Menu"])
            if choice is None:
                return True

            if choice == 1:
                print("\n=== New Bill ===")
                member_id = self.pick(session, Member, "Members", "Which member is this bill for?")
                if member_id is None:
                    continue
                total = self.read("Bill total: ", "money0")
                if total is None:
                    continue
                bill_date = self.read("Date (YYYY-MM-DD): ", "date")
                if bill_date is None:
                    continue
                self.save(session, Bill, "\nBill created.", member_id=member_id,
                          total=total, date=bill_date, status=BillStatus.PENDING)

            elif choice == 2:
                print("\n=== New Payment ===")
                bill_id = self.pick(session, Bill, "Bills", "Which bill is this payment for?")
                if bill_id is None:
                    continue
                bill = session.get(Bill, bill_id)
                if bill.status == BillStatus.CANCELLED:
                    print("\nThat bill is cancelled and can't be paid.")
                    continue

                counted = sum((p.amount for p in bill.payments
                               if p.status in (PaymentStatus.COMPLETED, PaymentStatus.PENDING)), Decimal("0"))
                balance = bill.total - counted
                if balance <= 0:
                    print("\nThat bill is already fully covered by payments.")
                    continue
                print(f"\nRemaining balance: ${balance:.2f}")

                amount = self.read("Payment amount: ", "money")
                if amount is None:
                    continue
                if amount > balance:
                    print("\nPayment can't be more than the remaining balance.")
                    continue

                print("\nPayment method:")
                method = self.choose(PaymentMethod)
                pay_date = self.read("Date (YYYY-MM-DD): ", "date")
                if pay_date is None:
                    continue
                self.save(session, Payment, "\nPayment created.", bill_id=bill_id,
                          method=method, amount=amount, date=pay_date)

            else:
                model = Payment if choice == 3 else Bill
                statuses = PaymentStatus if choice == 3 else BillStatus
                word = "Payment" if choice == 3 else "Bill"
                print(f"\n=== Update {word} Status ===")
                row_id = self.pick(session, model, word + "s", f"Which {word.lower()} would you like to update?")
                if row_id is None:
                    continue
                print("\nNew status:")
                new_status = self.choose(statuses)
                self.save(session, model, f"\n{word} status updated.", row_id, status=new_status)