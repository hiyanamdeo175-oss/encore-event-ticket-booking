from datetime import datetime, timezone
from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, Enum, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base
import enum

def utcnow(): return datetime.now(timezone.utc)

class Role(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"

class BookingStatus(str, enum.Enum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.USER)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    bookings: Mapped[list["Booking"]] = relationship(back_populates="user")

class Event(Base):
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("event_code", name="uq_event_code"), CheckConstraint("price >= 0"), CheckConstraint("seats_available >= 0"))
    id: Mapped[int] = mapped_column(primary_key=True)
    event_code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180), index=True)
    venue: Mapped[str] = mapped_column(String(180), index=True)
    category: Mapped[str] = mapped_column(String(50), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    price: Mapped[float] = mapped_column(Float)
    seats_available: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(String(1200), default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    bookings: Mapped[list["Booking"]] = relationship(back_populates="event")

class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (CheckConstraint("tickets >= 1"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    tickets: Mapped[int] = mapped_column(Integer)
    total_price: Mapped[float] = mapped_column(Float)
    booked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status: Mapped[BookingStatus] = mapped_column(Enum(BookingStatus), default=BookingStatus.CONFIRMED)
    user: Mapped[User] = relationship(back_populates="bookings")
    event: Mapped[Event] = relationship(back_populates="bookings")
