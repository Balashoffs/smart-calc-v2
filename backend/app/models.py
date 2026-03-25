import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Integer, String, Text, DateTime, ForeignKey, Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class SessionStatus(str, enum.Enum):
    pending = "pending"
    stage1 = "stage1"
    stage2 = "stage2"
    stage3 = "stage3"
    done = "done"
    error = "error"


class SpecSection(str, enum.Enum):
    equipment = "equipment"
    products = "products"
    materials = "materials"


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    sessions: Mapped[list["SpecSession"]] = relationship(back_populates="user")
    settings: Mapped["UserSettings"] = relationship(back_populates="user", uselist=False)


class UserSettings(Base):
    __tablename__ = "user_settings"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    ollama_url: Mapped[str] = mapped_column(String(255), default="http://localhost")
    ollama_port: Mapped[int] = mapped_column(Integer, default=11434)
    ollama_model: Mapped[str] = mapped_column(String(100), default="llama3")
    user: Mapped["User"] = relationship(back_populates="settings")


class SpecSession(Base):
    __tablename__ = "spec_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[SessionStatus] = mapped_column(SAEnum(SessionStatus), default=SessionStatus.pending)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    user: Mapped["User"] = relationship(back_populates="sessions")
    md_raw: Mapped["SpecMdRaw"] = relationship(back_populates="session", uselist=False)
    md_clean: Mapped["SpecMdClean"] = relationship(back_populates="session", uselist=False)
    rows: Mapped[list["SpecRow"]] = relationship(back_populates="session", order_by="SpecRow.pos")


class SpecMdRaw(Base):
    __tablename__ = "spec_md_raw"
    session_id: Mapped[int] = mapped_column(ForeignKey("spec_sessions.id"), primary_key=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    session: Mapped["SpecSession"] = relationship(back_populates="md_raw")


class SpecMdClean(Base):
    __tablename__ = "spec_md_clean"
    session_id: Mapped[int] = mapped_column(ForeignKey("spec_sessions.id"), primary_key=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    session: Mapped["SpecSession"] = relationship(back_populates="md_clean")


class SpecRow(Base):
    __tablename__ = "spec_rows"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("spec_sessions.id"), nullable=False)
    pos: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    type_mark: Mapped[str | None] = mapped_column(Text, nullable=True)
    article: Mapped[str | None] = mapped_column(Text, nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[SpecSection] = mapped_column(SAEnum(SpecSection), default=SpecSection.equipment)
    session: Mapped["SpecSession"] = relationship(back_populates="rows")
