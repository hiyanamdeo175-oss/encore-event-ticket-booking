from datetime import datetime, timezone
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
from .models import Role, BookingStatus

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
class LoginIn(BaseModel):
    email: EmailStr
    password: str
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; name: str; email: EmailStr; role: Role
class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
class EventIn(BaseModel):
    event_code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=180)
    venue: str = Field(min_length=2, max_length=180)
    category: str = Field(min_length=2, max_length=50)
    starts_at: datetime
    price: float = Field(ge=0)
    seats_available: int = Field(ge=0)
    description: str = Field(default="", max_length=1200)
    image_url: str = Field(default="", max_length=500)
class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; event_code: str; name: str; venue: str; category: str; starts_at: datetime
    price: float; seats_available: int; description: str; image_url: str
    @field_validator("starts_at", mode="after")
    @classmethod
    def ensure_utc(cls, value):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
class TicketIn(BaseModel): tickets: int = Field(ge=1)
class SeatsIn(BaseModel): seats: int = Field(ge=1)
class BookingOut(BaseModel):
    id: int; event_id: int; event_name: str; venue: str; starts_at: datetime
    tickets: int; total_price: float; booked_at: datetime; status: BookingStatus
    @field_validator("starts_at", "booked_at", mode="after")
    @classmethod
    def ensure_utc(cls, value):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
