from datetime import datetime, timezone
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from .database import Base, engine, get_db
from .models import User, Event, Booking, Role, BookingStatus
from .schemas import RegisterIn, LoginIn, TokenOut, UserOut, EventIn, EventOut, TicketIn, SeatsIn, BookingOut
from .security import hash_password, verify_password, create_token, current_user, admin_user

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Encore — Event Ticketing API", version="1.0.0", description="Transactional event ticket booking API")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in __import__('os').getenv('CORS_ORIGINS','http://localhost:5173').split(',')], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def now_utc(): return datetime.now(timezone.utc)
def to_db_datetime(db: Session, value: datetime):
    normalized = as_utc(value)
    return normalized.replace(tzinfo=None) if db.bind.dialect.name == "sqlite" else normalized
def db_now(db: Session): return to_db_datetime(db, now_utc())
def as_utc(value: datetime):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
def event_is_future(event: Event): return as_utc(event.starts_at) > now_utc()
def booking_out(b: Booking):
    return BookingOut(id=b.id, event_id=b.event_id, event_name=b.event.name, venue=b.event.venue, starts_at=b.event.starts_at, tickets=b.tickets, total_price=b.total_price, booked_at=b.booked_at, status=b.status)

@app.get("/api/health")
def health(): return {"status":"ok", "service":"encore-api"}

@app.post("/api/auth/register", response_model=TokenOut, status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)): raise HTTPException(409, "An account with this email already exists")
    user = User(name=payload.name.strip(), email=email, password_hash=hash_password(payload.password), role=Role.USER)
    db.add(user)
    try: db.commit(); db.refresh(user)
    except IntegrityError: db.rollback(); raise HTTPException(409, "An account with this email already exists")
    return TokenOut(access_token=create_token(user), user=user)

@app.post("/api/auth/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash): raise HTTPException(401, "Email or password is incorrect")
    return TokenOut(access_token=create_token(user), user=user)

@app.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)): return user

@app.get("/api/events", response_model=list[EventOut])
def list_events(db: Session = Depends(get_db), user: User = Depends(current_user)):
    events = db.scalars(select(Event).order_by(Event.starts_at.asc())).all()
    return [e for e in events if event_is_future(e)]

@app.get("/api/events/search", response_model=list[EventOut])
def search_events(name: Optional[str] = None, venue: Optional[str] = None, category: Optional[str] = None,
                  date_from: Optional[datetime] = None, date_to: Optional[datetime] = None,
                  min_price: Optional[float] = Query(default=None, ge=0), max_price: Optional[float] = Query(default=None, ge=0),
                  db: Session = Depends(get_db), user: User = Depends(current_user)):
    stmt = select(Event)
    if name: stmt = stmt.where(Event.name.ilike(f"%{name.strip()}%"))
    if venue: stmt = stmt.where(Event.venue.ilike(f"%{venue.strip()}%"))
    if category: stmt = stmt.where(Event.category.ilike(f"%{category.strip()}%"))
    if date_from: stmt = stmt.where(Event.starts_at >= to_db_datetime(db, date_from))
    if date_to: stmt = stmt.where(Event.starts_at <= to_db_datetime(db, date_to))
    if min_price is not None: stmt = stmt.where(Event.price >= min_price)
    if max_price is not None: stmt = stmt.where(Event.price <= max_price)
    if min_price is not None and max_price is not None and min_price > max_price: raise HTTPException(422, "Minimum price cannot exceed maximum price")
    return [e for e in db.scalars(stmt.order_by(Event.starts_at.asc())).all() if event_is_future(e)]

@app.post("/api/events", response_model=EventOut, status_code=201)
def create_event(payload: EventIn, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    data = payload.model_dump(); data["event_code"] = data["event_code"].strip().upper(); data["starts_at"] = to_db_datetime(db, data["starts_at"])
    if db.scalar(select(Event).where(Event.event_code == data["event_code"])): raise HTTPException(409, "Event code already exists")
    event = Event(**data); db.add(event)
    try: db.commit(); db.refresh(event)
    except IntegrityError: db.rollback(); raise HTTPException(409, "Event code already exists")
    return event

@app.put("/api/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, payload: EventIn, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    data = payload.model_dump(); data["event_code"] = data["event_code"].strip().upper(); data["starts_at"] = to_db_datetime(db, data["starts_at"])
    duplicate = db.scalar(select(Event).where(Event.event_code == data["event_code"], Event.id != event_id))
    if duplicate: raise HTTPException(409, "Event code already exists")
    for key, value in data.items(): setattr(event, key, value)
    try: db.commit(); db.refresh(event)
    except IntegrityError: db.rollback(); raise HTTPException(409, "Event code already exists")
    return event

@app.delete("/api/events/{event_id}", status_code=204)
def delete_event(event_id: int, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    if db.scalar(select(Booking.id).where(Booking.event_id == event_id)): raise HTTPException(409, "Events with booking history cannot be deleted")
    db.delete(event); db.commit(); return None

@app.post("/api/events/{event_id}/book", response_model=BookingOut, status_code=201)
def book_event(event_id: int, payload: TicketIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    if not event_is_future(event): raise HTTPException(409, "This event has already started or ended")
    # Conditional decrement prevents overselling when concurrent requests race.
    result = db.execute(update(Event).where(Event.id == event_id, Event.seats_available >= payload.tickets, Event.starts_at > db_now(db)).values(seats_available=Event.seats_available-payload.tickets).execution_options(synchronize_session=False))
    if result.rowcount != 1:
        db.rollback(); db.refresh(event)
        if not event_is_future(event): raise HTTPException(409, "This event has already started or ended")
        raise HTTPException(409, "Not enough seats available")
    booking = Booking(user_id=user.id, event_id=event_id, tickets=payload.tickets, total_price=round(event.price * payload.tickets, 2), status=BookingStatus.CONFIRMED)
    db.add(booking)
    try: db.commit(); db.refresh(booking)
    except Exception: db.rollback(); raise
    return booking_out(booking)

@app.post("/api/events/{event_id}/add-seats", response_model=EventOut)
def add_seats(event_id: int, payload: SeatsIn, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    event = db.get(Event, event_id)
    if not event: raise HTTPException(404, "Event not found")
    event.seats_available += payload.seats; db.commit(); db.refresh(event); return event

@app.get("/api/bookings/me", response_model=list[BookingOut])
def my_bookings(db: Session = Depends(get_db), user: User = Depends(current_user)):
    bookings = db.scalars(select(Booking).where(Booking.user_id == user.id).order_by(Booking.booked_at.desc())).all()
    return [booking_out(b) for b in bookings]

@app.post("/api/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    booking = db.get(Booking, booking_id)
    if not booking: raise HTTPException(404, "Booking not found")
    if booking.user_id != user.id: raise HTTPException(403, "You can only cancel your own bookings")
    if booking.status == BookingStatus.CANCELLED: raise HTTPException(409, "This booking has already been cancelled")
    if not event_is_future(booking.event): raise HTTPException(409, "Bookings can only be cancelled before the event starts")
    # Conditional state transition prevents two concurrent cancellation requests
    # from restoring the same inventory twice.
    transition = db.execute(update(Booking).where(Booking.id == booking_id, Booking.user_id == user.id, Booking.status == BookingStatus.CONFIRMED).values(status=BookingStatus.CANCELLED))
    if transition.rowcount != 1:
        db.rollback(); raise HTTPException(409, "This booking has already been cancelled")
    db.execute(update(Event).where(Event.id == booking.event_id).values(seats_available=Event.seats_available+booking.tickets).execution_options(synchronize_session=False))
    db.commit(); db.refresh(booking); return booking_out(booking)
