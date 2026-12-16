"""Password hashing (scrypt) and JWT access tokens."""

import base64
import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt

from chatbot.core.exceptions import AuthenticationError

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_KEY_LENGTH = 32
_SALT_LENGTH = 16


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def hash_password(password: str) -> str:
    salt = os.urandom(_SALT_LENGTH)
    digest = hashlib.scrypt(
        password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_KEY_LENGTH
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, n, r, p, salt, expected = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode(),
            salt=base64.b64decode(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=_KEY_LENGTH,
        )
        return hmac.compare_digest(digest, base64.b64decode(expected))
    except (ValueError, TypeError):
        return False


def create_access_token(
    user_id: UUID, *, secret: str, algorithm: str, expires_minutes: int
) -> tuple[str, datetime]:
    """Return ``(token, expires_at)``."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=expires_minutes)
    token = jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": expires_at}, secret, algorithm=algorithm
    )
    return token, expires_at


def decode_access_token(token: str, *, secret: str, algorithm: str) -> UUID:
    """Return the user id in ``token`` or raise ``AuthenticationError``."""
    try:
        payload = jwt.decode(
            token, secret, algorithms=[algorithm], options={"require": ["sub", "exp"]}
        )
        return UUID(payload["sub"])
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Session expired. Please sign in again.") from exc
    except (jwt.PyJWTError, ValueError) as exc:
        raise AuthenticationError("Invalid authentication token.") from exc
