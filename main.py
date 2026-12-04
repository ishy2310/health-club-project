from datetime import date, time

from db import Base, SessionLocal, engine
import models
from app.AdminController import AdminController
from app.MemberController import MemberController
from app.MemberDataController import MemberDataController
from app.Seed import seed_database
from app.TrainerController import TrainerController
from models.HealthMetric import create_member_view
from models.ClassSession import create_capacity_trigger
from sqlalchemy import text


def reset_database():

    with engine.connect() as conn:
        conn.execute(text("DROP VIEW IF EXISTS member_latest_metric_view CASCADE;"))
        conn.commit()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    create_member_view(engine)
    create_capacity_trigger(engine)

def main():
    reset_database()

    with SessionLocal() as session:
        seed_database(session)
    
    admin = AdminController(engine)
    member = MemberController(engine)
    member_data = MemberDataController(engine)

    trainer = TrainerController(engine)

    while (True):
        valid_inputs = {1,2,3, 4}
        while True:
            try:
                print("1. Member\n2.Trainer\n3.Admin\n4. Exit")
                choice = int(input(": "))
            except ValueError:
                print("Please enter a valid option.")
                continue
            if choice not in valid_inputs:
                print("Please enter a valid option.")
                continue
            else:
                break
        match(choice):
            case 1:
                with member.Session() as session:
                    member_id = member.memberEntry(session)
                    if member_id is not None:
                        member.memberMenu(session, member_id)
            case 2:
                with trainer.Session() as session:
                    trainer.trainerMenu(session, 1)
            case 3:
                with admin.Session() as session:
                    admin.adminMenu(session)
            case 4:
                break




# main guard
if __name__ == "__main__":
    main()