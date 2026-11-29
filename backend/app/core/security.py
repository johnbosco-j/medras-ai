"""
Core security helpers: HMAC-SHA256 signed session tokens, strict profile isolation,
consent verification, filename sanitization, MIME/magic validation, and zero-PHI audit logging.
Adapted from LICET Things/Excelsior access isolation & audit concepts.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.audit import AuditEvent
from app.models.patient import ConsentGrant, PatientProfile
from app.services.safety.nijam_shield import redact_phi_for_log

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

MAGIC_SIGNATURES = {
    "application/pdf": [b"%PDF-"],
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
}


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "document.bin").name
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned[:120] or "document.bin"


def validate_upload_bytes(filename: str, content_type: Optional[str], payload: bytes) -> str:
    """Validate upload size, extension, MIME, and magic bytes."""
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(payload) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    ext = Path(filename or "").suffix.lower().lstrip(".")
    allowed = {x.strip().lower() for x in settings.ALLOWED_EXTENSIONS.split(",")}
    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file extension '.{ext}'. Allowed: {sorted(allowed)}",
        )

    ext_to_mime = {
        "pdf": "application/pdf",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
    }
    expected_mime = ext_to_mime[ext]
    if content_type and content_type != "application/octet-stream":
        norm_ct = content_type.split(";")[0].strip().lower()
        if norm_ct not in (expected_mime, "image/jpg"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"MIME type '{norm_ct}' does not match extension '.{ext}'.",
            )

    signatures = MAGIC_SIGNATURES[expected_mime]
    if not any(payload.startswith(sig) for sig in signatures):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"File content magic bytes do not match valid {expected_mime}.",
        )
    return expected_mime


SESSION_COOKIE = "medras_session"
LOCAL_SESSION_SECRET = secrets.token_urlsafe(48)
_PERSISTED_LOCAL_SECRETS: dict[str, bytes] = {}
DEMO_PROFILE = re.compile(r"demo-[0-9a-f]{32}")
DEMO_ALIASES = {"DEMO-001": "", "DEMO-002": "-secondary", "CAREGIVER-001": "-caregiver"}


def session_secret() -> bytes:
    settings = get_settings()
    secret = settings.SECRET_KEY
    if secret and secret != "medras-development-only-change-before-use":
        return secret.encode()
    if settings.APP_ENV == "production":
        return LOCAL_SESSION_SECRET.encode()
    secret_file = Path(settings.UPLOAD_DIR).parent / ".session_secret"
    key = str(secret_file)
    if key in _PERSISTED_LOCAL_SECRETS:
        return _PERSISTED_LOCAL_SECRETS[key]
    try:
        secret_file.parent.mkdir(parents=True, exist_ok=True)
        if secret_file.is_file():
            stored = secret_file.read_text(encoding="utf-8").strip()
            if len(stored) >= 32:
                _PERSISTED_LOCAL_SECRETS[key] = stored.encode("utf-8")
                return _PERSISTED_LOCAL_SECRETS[key]
        generated = secrets.token_urlsafe(48)
        secret_file.write_text(generated, encoding="utf-8")
        os.chmod(secret_file, 0o600)
        _PERSISTED_LOCAL_SECRETS[key] = generated.encode("utf-8")
        return _PERSISTED_LOCAL_SECRETS[key]
    except OSError:
        return LOCAL_SESSION_SECRET.encode()


def demo_membership(profile_id: str) -> tuple[str, ...]:
    root = profile_id.removesuffix("-secondary").removesuffix("-caregiver")
    if not DEMO_PROFILE.fullmatch(root):
        return (profile_id,)
    return tuple(root + suffix for suffix in DEMO_ALIASES.values())


def selected_profile(profile_id: str, selection: str | None) -> str:
    if not selection:
        return profile_id
    members = demo_membership(profile_id)
    if len(members) > 1 and selection in DEMO_ALIASES:
        return members[0] + DEMO_ALIASES[selection]
    return selection


def create_session_token(profile_id: str, ttl_seconds: Optional[int] = None) -> tuple[str, int]:
    """Issue a signed HMAC-SHA256 bearer session token bound to a specific profile_id."""
    settings = get_settings()
    ttl = ttl_seconds or (settings.SESSION_TOKEN_TTL_HOURS * 3600)
    payload = {
        "sub": profile_id,
        "iat": int(time.time()),
        "exp": int(time.time()) + ttl,
        "jti": uuid.uuid4().hex[:12],
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(session_secret(), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}", ttl


def verify_session_token(token: str) -> str:
    """Validate signature & expiry of a session token; return bound profile_id."""
    parts = (token or "").split(".")
    if len(parts) != 2 or len(token) > 2048 or not token.isascii():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed session token.")
    raw, sig = parts
    expected_sig = hmac.new(session_secret(), raw.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session token signature.")
    try:
        payload = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Corrupt session token payload.")
    if not isinstance(payload.get("exp"), int) or payload["exp"] <= int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token expired.")
    sub = str(payload.get("sub") or "").strip()
    if not sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token missing subject.")
    return sub


async def get_actor_profile_id(
    request: Request,
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> str:
    token = request.cookies.get(SESSION_COOKIE)
    if authorization:
        if not authorization.lower().startswith("bearer "):
            raise HTTPException(401, "Unsupported authorization scheme.")
        token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(401, "An authenticated MEDRAS session is required.")
    return verify_session_token(token)


async def authorize_patient_access(
    db: AsyncSession,
    actor_profile_id: str,
    target_patient_id: str,
    required_scope: str = "read_docs",
) -> None:
    """
    Enforce strict patient isolation & Care Circle consent verification.
    Never trusts supplied patient_id alone.
    """
    settings = get_settings()
    if actor_profile_id == target_patient_id:
        res = await db.execute(select(PatientProfile).where(PatientProfile.id == target_patient_id))
        prof = res.scalar_one_or_none()
        if prof is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")
        if settings.DEMO_MODE and not prof.is_synthetic:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Non-synthetic profiles cannot be accessed in public demo mode.",
            )
        return

    if settings.DEMO_MODE and target_patient_id not in demo_membership(actor_profile_id):
        # Bootstrap test fixtures use distinct legacy bearer principals and still require consent.
        if actor_profile_id.startswith("demo-") or settings.APP_ENV == "production":
            raise HTTPException(403, "Selected profile is outside this synthetic session.")
    target = await db.get(PatientProfile, target_patient_id)
    if target is None or settings.DEMO_MODE and not target.is_synthetic:
        raise HTTPException(403, "Target profile is not accessible.")

    consent_q = await db.execute(
        select(ConsentGrant).where(
            ConsentGrant.patient_id == target_patient_id,
            ConsentGrant.grantee_profile_id == actor_profile_id,
            ConsentGrant.active.is_(True),
        )
    )
    grants = consent_q.scalars().all()
    if any(g.scope in (required_scope, "full_caregiver") for g in grants):
        return

    await record_audit_event(
        db=db,
        patient_id=target_patient_id,
        actor_profile_id=actor_profile_id,
        action=f"access_{required_scope}",
        resource_type="patient_profile",
        resource_id=target_patient_id,
        outcome="deny",
        details="Unauthorized cross-profile access attempt blocked",
    )
    await db.commit()
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied: cross-profile access without active consent is forbidden.",
    )


async def record_audit_event(
    db: AsyncSession,
    patient_id: str,
    actor_profile_id: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    outcome: str = "allow",
    details: str = "",
) -> None:
    evt = AuditEvent(
        id=f"aud-{uuid.uuid4().hex[:12]}",
        patient_id=patient_id,
        actor_profile_id=actor_profile_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        details_redacted=redact_phi_for_log(details),
    )
    db.add(evt)
