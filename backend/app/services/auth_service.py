from datetime import datetime, timedelta, timezone
import uuid
import bcrypt
import jwt
from fastapi import HTTPException, status
from ..config import settings


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    """Generate a new UUID4 string."""
    return str(uuid.uuid4())


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: object) -> bool:
    """Verify a plaintext password against a stored bcrypt hash without altering user input."""
    if not password or not password_hash:
        return False
    try:
        pw_bytes = password.encode("utf-8")
        if isinstance(password_hash, bytes):
            hash_str = password_hash.decode("utf-8")
        else:
            hash_str = str(password_hash).strip()
        if hash_str.startswith("$2y$"):
            hash_str = "$2b$" + hash_str[4:]
        return bcrypt.checkpw(pw_bytes, hash_str.encode("utf-8"))
    except Exception:
        return False


def normalize_role(role: object) -> str:
    """Normalize role string consistently across JWTs, DB records, and guards."""
    return str(role or "").strip().lower()


def create_access_token(user_id: str, email: str, role: str) -> str:
    """Create a signed JWT access token."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload = {
        "sub": user_id,
        "email": email.strip().lower(),
        "role": normalize_role(role),
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    try:
        return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
