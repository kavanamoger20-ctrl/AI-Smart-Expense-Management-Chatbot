"""Authentication helpers: Supabase JWT verification + built-in local JWT & password hashing."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import secrets
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import httpx
import jwt
from jwt import InvalidTokenError

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)

_PBKDF2_ITERATIONS = 120_000
_LOCAL_AUDIENCE = "spendsense-local"


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    access_token: str = ""


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ITERATIONS
    ).hex()
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iters_s, salt, expected = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iters = int(iters_s)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), iters
        ).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_local_access_token(
    user_id: str,
    email: str,
    full_name: str,
    settings: Settings,
    expires_days: int = 14,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "full_name": full_name,
        "aud": _LOCAL_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=expires_days)).timestamp()),
    }
    return jwt.encode(payload, settings.get_local_jwt_secret(), algorithm="HS256")


async def verify_supabase_jwt(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """Verify either Supabase JWT (when configured) or local HS256 JWT."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHORIZED", "message": "Missing Authorization Bearer token."},
        )

    token = credentials.credentials.strip()

    # 1. Local auth mode when Supabase auth is not configured
    if not settings.is_supabase_auth_configured:
        try:
            payload = jwt.decode(
                token,
                settings.get_local_jwt_secret(),
                algorithms=["HS256"],
                audience=_LOCAL_AUDIENCE,
            )
            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"code": "INVALID_TOKEN", "message": "Token missing subject claim."},
                )
            return AuthenticatedUser(
                user_id=str(user_id),
                email=payload.get("email"),
                full_name=payload.get("full_name"),
                access_token=token,
            )
        except InvalidTokenError as exc:
            logger.warning("Local JWT verification failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "INVALID_TOKEN", "message": "Invalid or expired session. Please sign in again."},
            ) from exc

    # 2. Fast local verification when SUPABASE_JWT_SECRET is configured (HS256)
    if settings.supabase_jwt_secret and "your-supabase" not in settings.supabase_jwt_secret.lower():
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
            )
            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"code": "INVALID_TOKEN", "message": "Token missing subject claim."},
                )
            return AuthenticatedUser(
                user_id=str(user_id),
                email=payload.get("email"),
                access_token=token,
            )
        except InvalidTokenError as exc:
            header = {}
            try:
                header = jwt.get_unverified_header(token)
            except Exception:
                header = {}
            if header.get("alg", "HS256") == "HS256":
                logger.warning("JWT verification failed: %s", exc)
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"code": "INVALID_TOKEN", "message": "Invalid or expired authentication token."},
                ) from exc

    # 3. Fallback: verify token directly against Supabase Auth API (/auth/v1/user)
    if settings.is_supabase_auth_configured and settings.supabase_url:
        api_key = settings.supabase_anon_key or settings.supabase_service_role_key
        auth_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/user"
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    auth_url,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "apikey": api_key,
                    },
                )
            if resp.status_code == 200:
                data = resp.json()
                user_id = data.get("id")
                if user_id:
                    return AuthenticatedUser(
                        user_id=str(user_id),
                        email=data.get("email"),
                        access_token=token,
                    )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "INVALID_TOKEN", "message": "Invalid or expired authentication token."},
            )
        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Supabase auth verification error: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"code": "AUTH_UNAVAILABLE", "message": "Authentication service unavailable."},
            ) from exc

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail={"code": "AUTH_NOT_CONFIGURED", "message": "Authentication is not configured."},
    )


verify_auth_jwt = verify_supabase_jwt
