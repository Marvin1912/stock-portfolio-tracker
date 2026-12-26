"""ORM model for the ReportRead entity."""

from __future__ import annotations

import datetime

from sqlalchemy import DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ReportRead(Base):
    """Marks the monthly report of one calendar month as read.

    Reports themselves are computed on request; a missing row means unread.
    """

    __tablename__ = "report_read"
    __table_args__ = ({"schema": "finance"},)

    year: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    month: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    read_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
