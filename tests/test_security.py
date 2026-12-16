import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from chatbot.core import security
from chatbot.core.exceptions import AuthenticationError

SECRET = "x" * 32


def test_password_hash_roundtrip() -> None:
    stored = security.hash_password("correct horse")

    assert stored != "correct horse"
    assert security.verify_password("correct horse", stored)
    assert not security.verify_password("wrong", stored)


def test_password_hashes_are_salted() -> None:
    assert security.hash_password("same") != security.hash_password("same")


@pytest.mark.parametrize("garbage", ["", "plain", "bcrypt$1$2$3$4$5", "scrypt$x$y$z$a$b"])
def test_verify_rejects_malformed_hashes(garbage: str) -> None:
    assert not security.verify_password("anything", garbage)


def test_access_token_roundtrip() -> None:
    user_id = uuid.uuid4()
    token, expires_at = security.create_access_token(
        user_id, secret=SECRET, algorithm="HS256", expires_minutes=5
    )

    assert expires_at > datetime.now(UTC)
    assert security.decode_access_token(token, secret=SECRET, algorithm="HS256") == user_id


def test_expired_token_is_rejected() -> None:
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) - timedelta(minutes=1)},
        SECRET,
        algorithm="HS256",
    )

    with pytest.raises(AuthenticationError, match="expired"):
        security.decode_access_token(token, secret=SECRET, algorithm="HS256")


def test_token_with_wrong_secret_is_rejected() -> None:
    token, _ = security.create_access_token(
        uuid.uuid4(), secret=SECRET, algorithm="HS256", expires_minutes=5
    )

    with pytest.raises(AuthenticationError):
        security.decode_access_token(token, secret="y" * 32, algorithm="HS256")
