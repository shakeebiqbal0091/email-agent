"""
SQLAlchemy ORM models — all DB operations go through these.
No raw SQL anywhere in the codebase.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, JSON
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Email(Base):
    """Incoming email record — one row per email received."""
    __tablename__ = "emails"

    id = Column(Integer, primary_key=True, autoincrement=True)
    gmail_message_id = Column(String(255), unique=True, nullable=False, index=True)
    sender = Column(String(500), nullable=False)
    subject = Column(String(1000), nullable=False)
    body = Column(Text)  # stored at DEBUG level only — see logging rules
    received_at = Column(DateTime, nullable=False)
    category = Column(String(50))
    criticality_score = Column(Integer)
    is_critical = Column(Boolean, default=False)
    entities = Column(JSON)  # extracted entities as JSON blob
    status = Column(
        String(50),
        default="received",
        nullable=False,
        # Valid: received | classified | auto_replied | pending_approval |
        #        approved | edited | rejected | failed
    )
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    reply = relationship("Reply", back_populates="email", uselist=False)
    notifications = relationship("Notification", back_populates="email")


class Reply(Base):
    """AI-generated and final sent reply for each email."""
    __tablename__ = "replies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email_id = Column(Integer, ForeignKey("emails.id"), nullable=False, index=True)
    ai_draft_subject = Column(String(1000))
    ai_draft_body = Column(Text)
    final_subject = Column(String(1000))  # may differ if owner edits
    final_body = Column(Text)
    status = Column(
        String(50),
        nullable=False,
        default="pending",
        # Valid: auto_sent | pending | approved | rejected | edited
    )
    sent_at = Column(DateTime)
    approved_by = Column(String(255))  # owner's identifier
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    email = relationship("Email", back_populates="reply")


class Notification(Base):
    """Log of all notifications sent to the owner."""
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email_id = Column(Integer, ForeignKey("emails.id"), nullable=False, index=True)
    channel = Column(String(50), nullable=False)  # whatsapp | email | dashboard
    sent_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(50), default="sent")  # sent | failed

    # Relationships
    email = relationship("Email", back_populates="notifications")


class FteLog(Base):
    """Daily FTE savings log — one row per batch/day."""
    __tablename__ = "fte_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(DateTime, nullable=False, default=datetime.utcnow)
    emails_processed = Column(Integer, nullable=False, default=0)
    minutes_saved = Column(Float, nullable=False, default=0.0)
    fte_saved = Column(Float, nullable=False, default=0.0)
    cost_saved_usd = Column(Float, nullable=False, default=0.0)
