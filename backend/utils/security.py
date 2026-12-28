import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from database import get_db
from models import AdminAuditLog, CaregiverConnection, User

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger("dosemate.security")

_EPHEMERAL_SECRET: str | None = None
_SECRET_LOCK = threading.Lock()
_REVOKED_TOKENS: dict[str, float] = {}
_REVOKED_LOCK = threading.Lock()

bearer_scheme = HTTPBearer(auto_error=False)


def _get_jwt_secret() -> str:
    global _EPHEMERAL_SECRET
    env_secret = os.getenv("JWT_SECRET_KEY")
    if env_secret:
        return env_secret
    with _SECRET_LOCK:
        if _EPHEMERAL_SECRET is None:
            _EPHEMERAL_SECRET = secrets.token_urlsafe(48)
            logger.warning(
                "JWT_SECRET_KEY is not set; using an ephemeral secret for this process. "
                "Set JWT_SECRET_KEY in environment for production."
            )
        return _EPHEMERAL_SECRET


def get_token_expiry_seconds() -> int:
    minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    return max(1, minutes) * 60


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def create_access_token(user_id: int, role: str, email: str) -> dict[str, Any]:
    """Create a signed HS256 JWT access token with unique jti for revocation."""
    now = int(time.time())
    expires_in = get_token_expiry_seconds()
    exp = now + expires_in
    jti = uuid.uuid4().hex

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "role": role,
        "email": email,
        "jti": jti,
        "iat": now,
        "exp": exp,
    }

    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = hmac.new(
        _get_jwt_secret().encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    token = f"{header_b64}.{payload_b64}.{_b64url_encode(signature)}"

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": expires_in,
    }


def _prune_revoked_tokens(now: float) -> None:
    expired = [jti for jti, exp in _REVOKED_TOKENS.items() if exp <= now]
    for jti in expired:
        _REVOKED_TOKENS.pop(jti, None)


def revoke_token(payload: dict[str, Any]) -> None:
    """Revoke a token by its jti until it naturally expires."""
    jti = payload.get("jti")
    exp = float(payload.get("exp", time.time()))
    if not jti:
        return
    with _REVOKED_LOCK:
        _prune_revoked_tokens(time.time())
        _REVOKED_TOKENS[jti] = exp


def is_token_revoked(jti: str | None) -> bool:
    if not jti:
        return True
    now = time.time()
    with _REVOKED_LOCK:
        _prune_revoked_tokens(now)
        return jti in _REVOKED_TOKENS


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify HS256 JWT signature, expiry, and revocation status."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token")
        header_b64, payload_b64, sig_b64 = parts

        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(
            _get_jwt_secret().encode("utf-8"),
            signing_input,
            hashlib.sha256,
        ).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise ValueError("Invalid token signature")

        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        exp = payload.get("exp")
        if exp is None or time.time() >= float(exp):
            raise ValueError("Token has expired")

        if is_token_revoked(payload.get("jti")):
            raise ValueError("Token has been revoked")

        return payload
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_token_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_access_token(credentials.credentials)


def get_current_user(
    payload: dict[str, Any] = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> User:
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found for token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive",
        )
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.account_type != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


def is_approved_caregiver(caregiver_id: int, patient_id: int, db: Session) -> bool:
    conn = (
        db.query(CaregiverConnection)
        .filter(
            CaregiverConnection.patient_id == patient_id,
            CaregiverConnection.caregiver_id == caregiver_id,
            CaregiverConnection.status == "APPROVED",
        )
        .first()
    )
    return conn is not None


def ensure_patient_access(current_user: User, patient_id: int, db: Session) -> None:
    """Allow patient (self), approved caregiver, or admin to access a patient's records."""
    if current_user.account_type == "ADMIN":
        return
    if current_user.user_id == patient_id:
        return
    if current_user.account_type == "CAREGIVER" and is_approved_caregiver(
        current_user.user_id, patient_id, db
    ):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this patient's data",
    )


def ensure_actor_matches(current_user: User, actor_user_id: int, field_name: str = "user") -> None:
    """Prevent non-admin users from impersonating another user ID in write actions."""
    if current_user.account_type == "ADMIN":
        return
    if current_user.user_id != actor_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{field_name} must match the authenticated user",
        )


def log_admin_action(
    db: Session,
    admin_user_id: int,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    target_user_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> AdminAuditLog:
    entry = AdminAuditLog(
        admin_user_id=admin_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        target_user_id=target_user_id,
        details=details,
    )
    db.add(entry)
    return entry
