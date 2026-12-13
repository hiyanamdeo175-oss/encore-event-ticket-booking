import pytest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, get_db
from app.models import User, Role
from app.security import hash_password

@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db=TestingSession()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db]=override_db
    with TestingSession() as db:
        db.add(User(name="Test Admin", email="admin@example.com", password_hash=hash_password("StrongPass123"), role=Role.ADMIN))
        db.commit()
    with TestClient(app) as c: yield c
    app.dependency_overrides.clear(); Base.metadata.drop_all(engine)

@pytest.fixture()
def user_token(client):
    r=client.post('/api/auth/register',json={"name":"Test User","email":"user@example.com","password":"StrongPass123"})
    assert r.status_code==201
    return r.json()['access_token']

@pytest.fixture()
def admin_token(client):
    r=client.post('/api/auth/login',json={"email":"admin@example.com","password":"StrongPass123"})
    return r.json()['access_token']

@pytest.fixture()
def event_payload():
    from datetime import datetime, timedelta, timezone
    return {"event_code":"LIVE-001","name":"The Midnight Show","venue":"Pune Arena","category":"concert","starts_at":(datetime.now(timezone.utc)+timedelta(days=30)).isoformat(),"price":1250,"seats_available":10,"description":"An unforgettable live experience.","image_url":""}
