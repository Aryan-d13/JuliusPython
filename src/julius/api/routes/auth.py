"""Authentication and User Profile Endpoints.

Provides registration, login with HttpOnly session cookies, logout, session verification,
password recovery, email confirmation, and profile management.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response, status

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from julius.api.dependencies import (
    get_active_settings,
    get_current_user,
    get_user_repository,
)
from julius.api.schemas.auth import (
    AuthResponse,
    DevMockAuthRequest,
    GoogleAuthRequest,
    SignInRequest,
    SignUpRequest,
    UpdateProfileRequest,
    UserResponse,
)
from julius.api.schemas.common import ErrorResponse
from julius.config.settings import Settings
from julius.core.logging import get_logger
from julius.core.security import create_access_token
from julius.domain.interfaces.repository import IUserRepository
from julius.domain.models.user import UserEntity

logger = get_logger("julius.api.routes.auth")

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


@auth_router.post(
    "/google",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Invalid Google credential"},
        403: {"model": ErrorResponse, "description": "Account disabled"},
    },
)
async def google_auth(
    payload: GoogleAuthRequest,
    response: Response,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_active_settings)],
) -> AuthResponse:
    """Authenticates a user via Google OAuth ID token, persists profile, and sets session cookie."""
    try:
        # Verify Google ID token against Google's public certificates
        req = google_requests.Request()
        audience = settings.google_client_id if settings.google_client_id else None
        idinfo = google_id_token.verify_oauth2_token(payload.credential, req, audience=audience)
    except Exception as exc:
        logger.warning("google_oauth_verification_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "INVALID_GOOGLE_CREDENTIAL",
                    "message": f"Could not verify Google authentication token: {exc}",
                }
            },
        )

    google_sub = str(idinfo.get("sub", "")).strip()
    email = str(idinfo.get("email", "")).strip().lower()
    if not google_sub or not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "MISSING_GOOGLE_CLAIMS",
                    "message": "Google token missing required 'sub' or 'email' claims.",
                }
            },
        )

    full_name = idinfo.get("name")
    avatar_url = idinfo.get("picture")

    # 1. First look up by immutable Google subject ID
    user = await user_repo.get_by_google_sub(google_sub)
    if user is None:
        # 2. Fall back to email matching for initial account linking
        user = await user_repo.get_by_email(email)
        if user is not None:
            user.google_sub = google_sub
            if avatar_url:
                user.avatar_url = avatar_url
            if full_name and not user.full_name:
                user.full_name = full_name
            user.is_verified = True
            user = await user_repo.update(user)
            logger.info("google_account_linked_by_email", user_id=user.id, email=email)
        else:
            # 3. Create fresh user entity
            user = UserEntity(
                email=email,
                google_sub=google_sub,
                full_name=full_name,
                avatar_url=avatar_url,
                is_verified=True,
                is_active=True,
            )
            user = await user_repo.create(user)
            logger.info("google_user_registered", user_id=user.id, email=email)
    else:
        # Update profile avatar or name if changed in Google
        if (avatar_url and user.avatar_url != avatar_url) or (full_name and user.full_name != full_name):
            user.avatar_url = avatar_url or user.avatar_url
            user.full_name = full_name or user.full_name
            user = await user_repo.update(user)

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

    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )

    return AuthResponse(
        user=UserResponse.model_validate(user),
        token=token,
        token_type="bearer",
    )


@auth_router.post(
    "/dev-mock",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    responses={
        403: {"model": ErrorResponse, "description": "Mock authentication disabled"},
    },
)
async def dev_mock_auth(
    payload: DevMockAuthRequest,
    response: Response,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_active_settings)],
) -> AuthResponse:
    """Strictly gated local development authentication simulation (disabled by default)."""
    if not settings.enable_dev_mock_auth:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "DEV_MOCK_AUTH_DISABLED",
                    "message": "Local developer mock authentication is disabled. Set ENABLE_DEV_MOCK_AUTH=true in .env to enable.",
                }
            },
        )

    clean_email = payload.email.strip().lower()
    mock_sub = f"dev-mock-sub-{clean_email}"
    user = await user_repo.get_by_google_sub(mock_sub)
    if user is None:
        user = await user_repo.get_by_email(clean_email)
        if user is not None:
            user.google_sub = mock_sub
            user = await user_repo.update(user)
        else:
            user = UserEntity(
                email=clean_email,
                google_sub=mock_sub,
                full_name=payload.full_name or clean_email.split("@")[0].replace(".", " ").title(),
                avatar_url=None,
                is_verified=True,
                is_active=True,
            )
            user = await user_repo.create(user)

    expires_delta = timedelta(minutes=settings.jwt_access_token_expire_minutes)
    token = create_access_token(
        data={"sub": user.id, "email": user.email},
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expires_delta=expires_delta,
    )

    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )

    logger.info("dev_mock_user_signed_in", user_id=user.id, email=user.email)
    return AuthResponse(
        user=UserResponse.model_validate(user),
        token=token,
        token_type="bearer",
    )


@auth_router.post(
    "/signup",
    status_code=status.HTTP_400_BAD_REQUEST,
    responses={
        400: {"model": ErrorResponse, "description": "Email/password auth is disabled"},
    },
)
async def signup(payload: SignUpRequest) -> None:
    """Rejects email/password registration; Google OAuth is the exclusive entry point."""
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "error": {
                "code": "AUTH_METHOD_DISABLED",
                "message": "Email and password registration is retired. Please authenticate using Google OAuth.",
            }
        },
    )


@auth_router.post(
    "/signin",
    status_code=status.HTTP_400_BAD_REQUEST,
    responses={
        400: {"model": ErrorResponse, "description": "Email/password auth is disabled"},
    },
)
async def signin(payload: SignInRequest) -> None:
    """Rejects email/password sign-in; Google OAuth is the exclusive entry point."""
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "error": {
                "code": "AUTH_METHOD_DISABLED",
                "message": "Email and password login is retired. Please authenticate using Google OAuth.",
            }
        },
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


@auth_router.post(
    "/forgot-password",
    status_code=status.HTTP_400_BAD_REQUEST,
    responses={
        400: {"model": ErrorResponse, "description": "Disabled in Google OAuth only mode"},
    },
)
async def forgot_password() -> None:
    """Rejects password recovery; Julius exclusively supports Google OAuth."""
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "error": {
                "code": "AUTH_METHOD_DISABLED",
                "message": "Password management is disabled because Julius uses Google OAuth exclusively.",
            }
        },
    )


@auth_router.post(
    "/reset-password",
    status_code=status.HTTP_400_BAD_REQUEST,
    responses={
        400: {"model": ErrorResponse, "description": "Disabled in Google OAuth only mode"},
    },
)
async def reset_password() -> None:
    """Rejects password reset; Julius exclusively supports Google OAuth."""
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "error": {
                "code": "AUTH_METHOD_DISABLED",
                "message": "Password management is disabled because Julius uses Google OAuth exclusively.",
            }
        },
    )


@auth_router.post(
    "/verify-email",
    status_code=status.HTTP_400_BAD_REQUEST,
    responses={
        400: {"model": ErrorResponse, "description": "Disabled in Google OAuth only mode"},
    },
)
async def verify_email() -> None:
    """Rejects manual email verification; Google OAuth handles email verification natively."""
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "error": {
                "code": "AUTH_METHOD_DISABLED",
                "message": "Email verification is managed automatically via Google OAuth.",
            }
        },
    )


@auth_router.put(
    "/password",
    status_code=status.HTTP_400_BAD_REQUEST,
    responses={
        400: {"model": ErrorResponse, "description": "Disabled in Google OAuth only mode"},
    },
)
async def update_password() -> None:
    """Rejects password change; Julius exclusively supports Google OAuth."""
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={
            "error": {
                "code": "AUTH_METHOD_DISABLED",
                "message": "Password management is disabled because Julius uses Google OAuth exclusively.",
            }
        },
    )

