"""Authentication endpoints (/api/auth/mode, /api/auth/signup, /api/auth/signin, /api/auth/me)."""

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import (
    AuthenticatedUser,
    create_local_access_token,
    hash_password,
    verify_password,
    verify_supabase_jwt,
)
from app.config import Settings, get_settings
from app.db.repository import FinanceRepository
from app.dependencies import get_repository
from app.schemas import AuthResponse, AuthUserOut, SignInRequest, SignUpRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _require_local_auth_repo(repo: FinanceRepository, settings: Settings):
    if settings.is_supabase_auth_configured or not hasattr(repo, "create_user"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "SUPABASE_AUTH_ACTIVE",
                "message": "Supabase authentication is active; sign up and sign in via Supabase.",
            },
        )
    return repo


@router.get("/mode")
def get_auth_mode(settings: Settings = Depends(get_settings)) -> Dict[str, Any]:
    return {
        "auth_mode": "supabase" if settings.is_supabase_auth_configured else "local",
        "db_mode": "supabase" if settings.is_supabase_db_configured else "sqlite",
        "gemini_configured": settings.is_gemini_configured,
    }


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def sign_up(
    payload: SignUpRequest,
    repo: FinanceRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    local_repo = _require_local_auth_repo(repo, settings)
    existing = local_repo.get_user_by_email(payload.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "EMAIL_EXISTS", "message": "An account with this email already exists. Please sign in."},
        )

    pw_hash = hash_password(payload.password)
    user = local_repo.create_user(
        email=payload.email,
        password_hash=pw_hash,
        full_name=payload.full_name,
    )
    token = create_local_access_token(
        user_id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        settings=settings,
    )
    return AuthResponse(
        access_token=token,
        user=AuthUserOut(
            id=user["id"],
            email=user["email"],
            full_name=user["full_name"],
            currency=user.get("currency", "INR"),
        ),
    )


@router.post("/signin", response_model=AuthResponse)
def sign_in(
    payload: SignInRequest,
    repo: FinanceRepository = Depends(get_repository),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    local_repo = _require_local_auth_repo(repo, settings)
    user = local_repo.get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_CREDENTIALS", "message": "Invalid email or password."},
        )

    token = create_local_access_token(
        user_id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        settings=settings,
    )
    return AuthResponse(
        access_token=token,
        user=AuthUserOut(
            id=user["id"],
            email=user["email"],
            full_name=user["full_name"],
            currency=user.get("currency", "INR"),
        ),
    )


@router.get("/me", response_model=AuthUserOut)
def get_me(
    user: AuthenticatedUser = Depends(verify_supabase_jwt),
    repo: FinanceRepository = Depends(get_repository),
) -> AuthUserOut:
    if hasattr(repo, "get_user_by_id"):
        db_user = repo.get_user_by_id(user.user_id)
        if db_user:
            return AuthUserOut(
                id=db_user["id"],
                email=db_user["email"],
                full_name=db_user.get("full_name", ""),
                currency=db_user.get("currency", "INR"),
            )
    return AuthUserOut(
        id=user.user_id,
        email=user.email or "",
        full_name=user.full_name or "",
        currency="INR",
    )
