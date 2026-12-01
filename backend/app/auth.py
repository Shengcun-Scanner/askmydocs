"""Password hashing and JWT access-token helpers."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

# Why PyJWT and pwdlib? PyJWT signs standards-based bearer tokens; pwdlib's
# Argon2 hashing slows offline password guessing without storing plaintext.
import jwt
from pwdlib import PasswordHash

from app.config import get_settings

password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a plaintext password using the recommended password-hashing scheme."""
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Compare a candidate password against its stored hash."""
    return password_hasher.verify(password, password_hash)


def create_access_token(user_id: UUID) -> str:
    """Create a signed JWT with a subject and bounded expiration."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(
        payload,
        settings.app_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> UUID:
    """Verify a bearer token and return its user identifier."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.app_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
        return UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError) as exc:
        raise ValueError("Invalid bearer token") from exc
