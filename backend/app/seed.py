"""Create an administrator using ADMIN_EMAIL and ADMIN_PASSWORD environment variables."""
import os
from sqlalchemy import select
from .database import Base, engine, SessionLocal
from .models import User, Role
from .security import hash_password
Base.metadata.create_all(bind=engine)
email = os.getenv("ADMIN_EMAIL"); password = os.getenv("ADMIN_PASSWORD")
if not email or not password: raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD before running this script")
with SessionLocal() as db:
    if db.scalar(select(User).where(User.email == email.lower())): raise SystemExit("Admin already exists")
    db.add(User(name=os.getenv("ADMIN_NAME", "Encore Admin"), email=email.lower(), password_hash=hash_password(password), role=Role.ADMIN)); db.commit()
print("Administrator created.")
