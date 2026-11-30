
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    Float,
    Text,
    JSON
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.database import Base


class Scan(Base):
    __tablename__ = "scans"

    id = Column(Integer, primary_key=True, index=True)
    repository_url = Column(String, nullable=False)
    status = Column(String, default="pending")
    python_file_count = Column(Integer, default=0)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    findings = relationship(
        "Finding",
        back_populates="scan",
        cascade="all, delete-orphan"
    )


class Finding(Base):
    __tablename__ = "findings"

    id = Column(Integer, primary_key=True, index=True)

    scan_id = Column(
        Integer,
        ForeignKey("scans.id"),
        nullable=False
    )

    scanner = Column(String, nullable=False)
    rule_id = Column(String)
    title = Column(String)
    message = Column(Text)

    severity = Column(String)
    confidence = Column(String)

    file_path = Column(Text)
    line_number = Column(Integer)

    cwe = Column(JSON)
    code = Column(Text)
    fix = Column(Text)
    references = Column(JSON)

    risk_score = Column(Float)
    risk_level = Column(String)

    scan = relationship(
        "Scan",
        back_populates="findings"
    )
