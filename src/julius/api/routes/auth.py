"""Authentication and User Profile Endpoints.

Provides registration, login with HttpOnly session cookies, logout, session verification,
password recovery, email confirmation, and profile management.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response, status

from julius.api.dependencies import (
    get_active_settings,
    get_current_user,
    get_user_repository,
)
from julius.api.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    SignInRequest,
    SignUpRequest,
    UpdatePasswordRequest,
    UpdateProfileRequest,
    UserResponse,
    VerifyEmailRequest,
)
from julius.api.schemas.common import ErrorResponse
from julius.config.settings import Settings
from julius.core.logging import get_logger
from julius.core.security import (
    create_access_token,
    create_action_token,
    hash_password,
    verify_action_token,
    verify_password,
)
from julius.domain.interfaces.repository import IUserRepository
from julius.domain.models.user import UserEntity

logger = get_logger("julius.api.routes.auth")

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


@auth_router.post(
    "/signup",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse, "description": "Validation error"},
        409: {"model": ErrorResponse, "description": "Email already registered"},
    },
)
async def signup(
    payload: SignUpRequest,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_active_settings)],
) -> UserResponse:
    """Registers a new Julius user account."""
    existing = await user_repo.get_by_email(payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "EMAIL_ALREADY_EXISTS",
                    "message": "An account with this email address is already registered.",
                }
            },
        )

    user = UserEntity(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        is_verified=False,
        is_active=True,
    )
    created = await user_repo.create(user)

    # In development/production, create verification action token
    verification_token = create_action_token(
        user_id=created.id,
        secret_key=settings.jwt_secret_key,
        purpose="verify_email",
    )
    logger.info(
        "user_signed_up",
        user_id=created.id,
        email=created.email,
        verification_token=verification_token,
    )

    return UserResponse.model_validate(created)


@auth_router.post(
    "/signin",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Invalid credentials"},
        403: {"model": ErrorResponse, "description": "Account disabled"},
    },
)
async def signin(
    payload: SignInRequest,
    response: Response,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_active_settings)],
) -> AuthResponse:
    """Authenticates user credentials and issues an HttpOnly session cookie and Bearer token."""
    user = await user_repo.get_by_email(payload.email)
    if user is None or not verify_password(payload.password, user.hashed_password):
        logger.warning("auth_failed_invalid_credentials", email=payload.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "INVALID_CREDENTIALS",
                    "message": "Invalid email address or password.",
                }
            },
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "ACCOUNT_DISABLED",
                    "message": "Your account has been deactivated. Please contact support.",
                }
            },
        )

    expires_delta = timedelta(minutes=settings.jwt_access_token_expire_minutes)
    token = create_access_token(
        data={"sub": user.id, "email": user.email},
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_delta=expires_delta,
    )

    # Set secure HttpOnly session cookie
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )

    logger.info("user_signed_in", user_id=user.id, email=user.email)
    return AuthResponse(
        user=UserResponse.model_validate(user),
        token=token,
        token_type="bearer",
    )


@auth_router.post(
    "/signout",
    status_code=status.HTTP_200_OK,
)
async def signout(
    response: Response,
    settings: Annotated[Settings, Depends(get_active_settings)],
) -> dict[str, str]:
    """Clears the session cookie to terminate user session."""
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )
    return {"message": "Successfully signed out."}


@auth_router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Unauthenticated"},
    },
)
async def get_me(
    current_user: Annotated[UserEntity, Depends(get_current_user)],
) -> UserResponse:
    """Returns the profile of the currently authenticated user."""
    return UserResponse.model_validate(current_user)


@auth_router.post(
    "/forgot-password",
    status_code=status.HTTP_200_OK,
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_active_settings)],
) -> dict[str, str]:
    """Requests a password recovery link. Returns generic success to protect user privacy."""
    user = await user_repo.get_by_email(payload.email)
    if user is not None:
        reset_token = create_action_token(
            user_id=user.id,
            secret_key=settings.jwt_secret_key,
            purpose="reset_password",
            expires_delta=timedelta(hours=2),
        )
        logger.info(
            "password_reset_requested",
            user_id=user.id,
            email=user.email,
            reset_token=reset_token,
        )

    return {
        "message": "If that email is registered, password reset instructions have been dispatched."
    }


@auth_router.post(
    "/reset-password",
    status_code=status.HTTP_200_OK,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid or expired token"},
    },
)
async def reset_password(
    payload: ResetPasswordRequest,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_active_settings)],
) -> dict[str, str]:
    """Sets a new password using a valid password recovery token."""
    user_id = verify_action_token(
        token=payload.token,
        secret_key=settings.jwt_secret_key,
        expected_purpose="reset_password",
    )
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_TOKEN",
                    "message": "The reset token is invalid, corrupted, or expired.",
                }
            },
        )

    user = await user_repo.get_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "Account no longer exists."}},
        )

    user.hashed_password = hash_password(payload.new_password)
    user.updated_at = datetime.now(UTC)
    await user_repo.update(user)

    logger.info("password_reset_completed", user_id=user.id)
    return {"message": "Your password has been successfully reset. You may now sign in."}


@auth_router.post(
    "/verify-email",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid token"},
    },
)
async def verify_email(
    payload: VerifyEmailRequest,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_active_settings)],
) -> UserResponse:
    """Verifies a user's email address using an email confirmation token."""
    user_id = verify_action_token(
        token=payload.token,
        secret_key=settings.jwt_secret_key,
        expected_purpose="verify_email",
    )
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_TOKEN",
                    "message": "Verification token is invalid, expired, or already used.",
                }
            },
        )

    user = await user_repo.get_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "USER_NOT_FOUND", "message": "User not found."}},
        )

    user.is_verified = True
    user.updated_at = datetime.now(UTC)
    updated = await user_repo.update(user)

    logger.info("email_verified", user_id=user.id, email=user.email)
    return UserResponse.model_validate(updated)


@auth_router.put(
    "/profile",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Unauthenticated"},
    },
)
async def update_profile(
    payload: UpdateProfileRequest,
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
) -> UserResponse:
    """Updates profile information for the authenticated user."""
    current_user.full_name = payload.full_name
    current_user.updated_at = datetime.now(UTC)
    updated = await user_repo.update(current_user)

    logger.info("profile_updated", user_id=current_user.id)
    return UserResponse.model_validate(updated)


@auth_router.put(
    "/password",
    status_code=status.HTTP_200_OK,
    responses={
        400: {"model": ErrorResponse, "description": "Incorrect current password"},
        401: {"model": ErrorResponse, "description": "Unauthenticated"},
    },
)
async def update_password(
    payload: UpdatePasswordRequest,
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
) -> dict[str, str]:
    """Updates password for authenticated user after verifying current password."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INCORRECT_PASSWORD",
                    "message": "Current password does not match our records.",
                }
            },
        )

    current_user.hashed_password = hash_password(payload.new_password)
    current_user.updated_at = datetime.now(UTC)
    await user_repo.update(current_user)

    logger.info("password_updated_by_user", user_id=current_user.id)
    return {"message": "Password updated successfully."}

