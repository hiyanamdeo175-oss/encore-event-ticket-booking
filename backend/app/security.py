"""Password hashing and compact HS256 JWT helpers using Python's standard library."""
import os, json, hmac, hashlib, base64, secrets
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .database import get_db
from .models import User, Role

SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-this-secret-before-deploying").encode()
TOKEN_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "60"))
bearer = HTTPBearer()

def _b64(data: bytes) -> str: return base64.urlsafe_b64encode(data).rstrip(b"=").decode()
def _unb64(data: str) -> bytes: return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${_b64(salt)}${_b64(digest)}"

def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt, expected = encoded.split("$")
        if algorithm != "pbkdf2_sha256": return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), _unb64(salt), int(rounds))
        return hmac.compare_digest(actual, _unb64(expected))
    except (ValueError, TypeError): return False

def create_token(user: User) -> str:
    header = _b64(json.dumps({"alg":"HS256","typ":"JWT"}, separators=(",", ":")).encode())
    payload = _b64(json.dumps({"sub":str(user.id),"role":user.role.value,"exp":int((datetime.now(timezone.utc)+timedelta(minutes=TOKEN_MINUTES)).timestamp())}, separators=(",", ":")).encode())
    signing_input = f"{header}.{payload}".encode()
    signature = _b64(hmac.new(SECRET_KEY, signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"

def decode_token(token: str) -> dict:
    try:
        header, payload, signature = token.split(".")
        header_data = json.loads(_unb64(header))
        if header_data.get("alg") != "HS256": raise ValueError("Unsupported algorithm")
        expected = hmac.new(SECRET_KEY, f"{header}.{payload}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _unb64(signature)): raise ValueError("Invalid signature")
        claims = json.loads(_unb64(payload))
        if int(claims.get("exp", 0)) <= int(datetime.now(timezone.utc).timestamp()): raise ValueError("Expired token")
        return claims
    except Exception as exc:
        raise ValueError("Invalid or expired token") from exc

def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)) -> User:
    error = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired authentication token", headers={"WWW-Authenticate":"Bearer"})
    try: user_id = decode_token(credentials.credentials).get("sub")
    except ValueError: raise error
    user = db.get(User, int(user_id)) if user_id else None
    if not user: raise error
    return user

def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != Role.ADMIN: raise HTTPException(403, "Administrator access required")
    return user
