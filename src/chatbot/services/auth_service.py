"""Registration, login, profile management and token authentication."""

import asyncio
from datetime import datetime
from uuid import UUID

from chatbot.core import security
from chatbot.core.exceptions import AuthenticationError, PermissionDeniedError
from chatbot.domain import User
from chatbot.repositories.users import UserRepository
from chatbot.schemas.auth import ProfileUpdate, RegisterRequest

# Verified when the account doesn't exist so timing doesn't reveal valid usernames.
_DUMMY_HASH = security.hash_password("not-a-real-password")


class AuthService:
    def __init__(
        self,
        users: UserRepository,
        *,
        secret_key: str,
        algorithm: str,
        token_expire_minutes: int,
        allow_registration: bool = True,
    ) -> None:
        self._users = users
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._token_expire_minutes = token_expire_minutes
        self._allow_registration = allow_registration

    async def register(self, request: RegisterRequest) -> User:
        if not self._allow_registration:
            raise PermissionDeniedError("Registration is disabled.")

        # scrypt is CPU-bound; keep it off the event loop.
        password_hash = await asyncio.to_thread(security.hash_password, request.password)
        return await self._users.create(
            username=request.username,
            email=request.email,
            full_name=request.full_name.strip(),
            password_hash=password_hash,
        )

    async def login(self, login: str, password: str) -> tuple[str, datetime, User]:
        user = await self._users.get_by_login(login)
        stored_hash = user.password_hash if user else _DUMMY_HASH
        valid = await asyncio.to_thread(security.verify_password, password, stored_hash)

        if not (user and valid and user.is_active):
            raise AuthenticationError("Invalid username or password.")

        await self._users.touch_last_login(user.id)
        token, expires_at = security.create_access_token(
            user.id,
            secret=self._secret_key,
            algorithm=self._algorithm,
            expires_minutes=self._token_expire_minutes,
        )
        return token, expires_at, user

    async def authenticate(self, token: str) -> User:
        user_id = security.decode_access_token(
            token, secret=self._secret_key, algorithm=self._algorithm
        )
        user = await self._users.get(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Account not found or disabled.")
        return user

    async def update_profile(self, user_id: UUID, update: ProfileUpdate) -> User:
        user = await self._users.update_profile(
            user_id,
            full_name=update.full_name.strip() if update.full_name is not None else None,
            email=update.email,
        )
        if user is None:
            raise AuthenticationError("Account not found.")
        return user

    async def change_password(self, user: User, current_password: str, new_password: str) -> None:
        valid = await asyncio.to_thread(
            security.verify_password, current_password, user.password_hash
        )
        if not valid:
            raise AuthenticationError("Current password is incorrect.")

        new_hash = await asyncio.to_thread(security.hash_password, new_password)
        await self._users.update_password(user.id, new_hash)
