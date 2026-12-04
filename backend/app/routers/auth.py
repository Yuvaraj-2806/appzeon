from fastapi import APIRouter, Depends, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.dependencies import get_current_user
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MessageResponse,
    ProfileUpdateRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new developer account",
)
async def register(
    payload: RegisterRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserResponse:
    """Create a public user account with the Developer role."""
    return await auth_service.register_user(db, payload)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and get a JWT access token",
)
async def login(
    payload: LoginRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> TokenResponse:
    """Verify email and password and return an access token."""
    return await auth_service.authenticate_user(db, payload)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the currently authenticated user",
)
async def get_me(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
    """Return the profile of the signed-in user."""
    return current_user


@router.put(
    "/me",
    response_model=UserResponse,
    summary="Update the currently authenticated user's name",
)
async def update_me(
    payload: ProfileUpdateRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserResponse:
    """Update the display name of the signed-in user."""
    return await auth_service.update_profile(db, current_user.id, payload)


@router.post(
    "/change-password",
    response_model=MessageResponse,
    summary="Change the current user password",
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> MessageResponse:
    """Update the password for the authenticated user."""
    await auth_service.change_user_password(db, current_user.id, payload)
    return MessageResponse(message="Password updated successfully")
