import enum
from datetime import date
from typing import Optional

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base


class MaintenanceStatus(enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in progress"
    RESOLVED = "resolved"


class MaintenanceLog(Base):

    __tablename__ = "maintenance_logs"
    __table_args__ = (
        CheckConstraint(
            "resolved_date IS NULL OR resolved_date >= reported_date",
            name="ck_maintenance_dates",
        ),
    )

    log_id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(
        ForeignKey("equipment.equipment_id", ondelete="CASCADE")
    )
    issue_description: Mapped[str] = mapped_column(Text)
    reported_date: Mapped[date] = mapped_column(server_default=func.current_date())
    status: Mapped[MaintenanceStatus] = mapped_column(Enum(MaintenanceStatus), default=MaintenanceStatus.OPEN, nullable=False)
    resolved_date: Mapped[Optional[date]]

    equipment: Mapped["Equipment"] = relationship()

    def __repr__(self):
        return f"<MaintenanceLog {self.log_id} equipment={self.equipment_id} {self.status.value}>"
