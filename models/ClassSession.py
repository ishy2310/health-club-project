import enum
from datetime import date, time

from sqlalchemy import Date, Time, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base
from sqlalchemy import text

class CapacityStatus(enum.Enum):
    OPEN = "OPEN"
    FULL = "FULL"
    BOOKED = "BOOKED"
    CANCELLED = "CANCELLED"
    COMPLETED = "COMPLETED"

class ClassSession(Base):
    __tablename__ = "class_sessions"

    session_id: Mapped[int] = mapped_column(primary_key = True)
    class_id: Mapped[int] = mapped_column(ForeignKey("fitness_classes.class_id"), nullable = False)
    trainer_id: Mapped[int] = mapped_column(ForeignKey("trainers.trainer_id"), nullable = True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.room_id"), nullable = True)
    date: Mapped[date] = mapped_column(Date, nullable=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=True)
    end_time: Mapped[time] = mapped_column(Time, nullable=True)
    capacity: Mapped[int] = mapped_column(nullable = False)
    class_session_status: Mapped[CapacityStatus] = mapped_column(Enum(CapacityStatus), default = CapacityStatus.BOOKED, nullable = False)

    fitness_class: Mapped["GroupFitnessClass"] = relationship(back_populates="sessions")
    trainer: Mapped["Trainer"] = relationship(backref="class_sessions")
    room: Mapped["Room"] = relationship(back_populates="class_sessions")

    def __repr__(self):
        return f"<ClassSession {self.session_id} class={self.class_id} {self.date} {self.start_time}>"


def create_capacity_trigger(engine):
    with engine.connect() as conn:
        #Creating trigger function
        conn.execute(text("""
            CREATE OR REPLACE FUNCTION check_class_capacity()
            RETURNS TRIGGER AS $$
            DECLARE
                current_enrollment_count INTEGER;
                max_capacity INTEGER;
            BEGIN
                -- Count current enrollments
                SELECT COUNT(*) INTO current_enrollment_count 
                FROM class_enrollments 
                WHERE session_id = NEW.session_id AND status = 'ENROLLED';
                
                -- Get max capacity
                SELECT capacity INTO max_capacity 
                FROM class_sessions 
                WHERE session_id = NEW.session_id;
                
                -- If full, update the status
                IF current_enrollment_count >= max_capacity THEN
                    UPDATE class_sessions 
                    SET class_session_status = 'FULL' 
                    WHERE session_id = NEW.session_id;
                END IF;
                
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
        """))
        
        conn.execute(text("""
            DROP TRIGGER IF EXISTS trigger_update_class_capacity ON class_enrollments;
            CREATE TRIGGER trigger_update_class_capacity
            AFTER INSERT ON class_enrollments
            FOR EACH ROW
            EXECUTE FUNCTION check_class_capacity();
        """))
        conn.commit()