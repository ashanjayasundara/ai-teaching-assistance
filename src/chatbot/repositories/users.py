"""Persistence for user accounts."""

from uuid import UUID

import asyncpg

from chatbot.core.exceptions import ConflictError
from chatbot.db.migrate import SCHEMA
from chatbot.domain import User

_USERS = f"{SCHEMA}.users"


class UserRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def create(
        self, *, username: str, email: str, full_name: str, password_hash: str
    ) -> User:
        """Insert a user. The very first account becomes an administrator."""
        try:
            record = await self._pool.fetchrow(
                f"""
                INSERT INTO {_USERS} (username, email, full_name, password_hash, is_admin)
                VALUES ($1, $2, $3, $4, NOT EXISTS (SELECT 1 FROM {_USERS}))
                RETURNING *
                """,
                username,
                email,
                full_name,
                password_hash,
            )
        except asyncpg.UniqueViolationError as exc:
            if "email" in (exc.constraint_name or ""):
                raise ConflictError("Email is already registered.") from exc
            raise ConflictError("Username is already taken.") from exc
        return User(**record)

    async def get(self, user_id: UUID) -> User | None:
        record = await self._pool.fetchrow(f"SELECT * FROM {_USERS} WHERE id = $1", user_id)
        return User(**record) if record else None

    async def get_by_login(self, login: str) -> User | None:
        """Find a user by username or email (case-insensitive)."""
        record = await self._pool.fetchrow(
            f"""
            SELECT * FROM {_USERS}
            WHERE lower(username) = lower($1) OR lower(email) = lower($1)
            """,
            login,
        )
        return User(**record) if record else None

    async def update_profile(
        self, user_id: UUID, *, full_name: str | None, email: str | None
    ) -> User | None:
        try:
            record = await self._pool.fetchrow(
                f"""
                UPDATE {_USERS}
                SET full_name = COALESCE($2, full_name),
                    email     = COALESCE($3, email)
                WHERE id = $1
                RETURNING *
                """,
                user_id,
                full_name,
                email,
            )
        except asyncpg.UniqueViolationError as exc:
            raise ConflictError("Email is already registered.") from exc
        return User(**record) if record else None

    async def update_password(self, user_id: UUID, password_hash: str) -> None:
        await self._pool.execute(
            f"UPDATE {_USERS} SET password_hash = $2 WHERE id = $1", user_id, password_hash
        )

    async def touch_last_login(self, user_id: UUID) -> None:
        await self._pool.execute(
            f"UPDATE {_USERS} SET last_login_at = now() WHERE id = $1", user_id
        )
