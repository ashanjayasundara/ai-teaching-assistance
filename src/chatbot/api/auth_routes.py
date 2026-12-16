"""Registration, login and profile endpoints."""

from fastapi import APIRouter, status

from chatbot.api.dependencies import AuthServiceDep, CurrentUser
from chatbot.schemas.auth import (
    LoginRequest,
    PasswordChange,
    ProfileUpdate,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, auth: AuthServiceDep) -> UserOut:
    return UserOut.model_validate(await auth.register(request))


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, auth: AuthServiceDep) -> TokenResponse:
    token, expires_at, user = await auth.login(request.username, request.password)
    return TokenResponse(
        access_token=token, expires_at=expires_at, user=UserOut.model_validate(user)
    )


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut)
async def update_me(update: ProfileUpdate, user: CurrentUser, auth: AuthServiceDep) -> UserOut:
    return UserOut.model_validate(await auth.update_profile(user.id, update))


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(change: PasswordChange, user: CurrentUser, auth: AuthServiceDep) -> None:
    await auth.change_password(user, change.current_password, change.new_password)
