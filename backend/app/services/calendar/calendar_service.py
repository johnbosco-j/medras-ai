"""
Care task confirmation, idempotent local calendar persistence (Asia/Kolkata),
ICS export via icalendar, and complete Google Calendar OAuth 2.0 integration.
Adapted from Sous deterministic action confirmation & idempotency policies.
"""
from __future__ import annotations

import urllib.parse
import uuid
from datetime import date, datetime, timedelta
from threading import Lock
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

import httpx
from icalendar import Calendar, Event
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import record_audit_event
from app.models.care_task import CareTask
from app.schemas.common import ActionConfirmRequest, ActionConfirmResponse, CareTaskOut

GOOGLE_CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events"
_OAUTH_TOKEN_STORE: Dict[str, str] = {}
_OAUTH_LOCK = Lock()


def set_google_access_token(patient_id: str, access_token: str) -> None:
    with _OAUTH_LOCK:
        _OAUTH_TOKEN_STORE[patient_id] = access_token


def get_google_access_token(patient_id: str) -> Optional[str]:
    with _OAUTH_LOCK:
        return _OAUTH_TOKEN_STORE.get(patient_id)


def task_to_out(task: CareTask) -> CareTaskOut:
    return CareTaskOut(
        id=task.id,
        document_id=task.document_id,
        page_number=task.page_number,
        task_type=task.task_type,
        title=task.title,
        generic_title=task.generic_title,
        description=task.description,
        scheduled_at=task.scheduled_at,
        all_day=task.all_day,
        timezone=task.timezone,
        date_ambiguous=task.date_ambiguous,
        ambiguity_prompt=task.ambiguity_prompt,
        status=task.status,
        idempotency_key=task.idempotency_key,
        google_sync_status=task.google_sync_status,
        google_event_id=task.google_event_id,
        source_snippet=task.source_snippet,
    )


def google_calendar_configured() -> bool:
    settings = get_settings()
    return bool(settings.GOOGLE_CALENDAR_CLIENT_ID and settings.GOOGLE_CALENDAR_CLIENT_SECRET)


is_google_calendar_configured = google_calendar_configured


def build_google_auth_url(state: str) -> Dict[str, Any]:
    """Build minimal-scope Google OAuth consent URL if credentials are configured."""
    settings = get_settings()
    if not google_calendar_configured():
        return {"configured": False, "status": "key_not_set", "auth_url": None}
    params = urllib.parse.urlencode(
        {
            "client_id": settings.GOOGLE_CALENDAR_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_CALENDAR_REDIRECT_URI,
            "response_type": "code",
            "scope": GOOGLE_CALENDAR_SCOPE,
            "access_type": "online",
            "prompt": "consent",
            "state": state,
        }
    )
    return {
        "configured": True,
        "status": "ready",
        "scope": GOOGLE_CALENDAR_SCOPE,
        "auth_url": f"https://accounts.google.com/o/oauth2/v2/auth?{params}",
    }


async def exchange_google_oauth_code(
    patient_id: str,
    code: str,
    redirect_uri: Optional[str] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Exchange authorization code for an access token; never fakes authorization."""
    settings = get_settings()
    if not google_calendar_configured():
        return {"status": "unavailable", "authorized": False, "reason": "Google OAuth credentials not configured."}
    async with httpx.AsyncClient(timeout=15.0, transport=transport) as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CALENDAR_CLIENT_ID,
                "client_secret": settings.GOOGLE_CALENDAR_CLIENT_SECRET,
                "redirect_uri": redirect_uri or settings.GOOGLE_CALENDAR_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
    if resp.status_code >= 400:
        return {"status": "error", "authorized": False, "reason": f"Google OAuth returned HTTP {resp.status_code}."}
    token_data = resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        return {"status": "error", "authorized": False, "reason": "No access_token returned by Google."}
    set_google_access_token(patient_id, access_token)
    return {"status": "authorized", "authorized": True, "scope": token_data.get("scope", GOOGLE_CALENDAR_SCOPE)}


async def attempt_google_calendar_sync(
    task: CareTask,
    use_generic_title: bool = True,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """
    Create a Google Calendar event ONLY when OAuth credentials and user access token exist.
    Never returns fake success when credentials or tokens are missing.
    """
    if not google_calendar_configured():
        return {
            "status": "unavailable",
            "synced": False,
            "reason": "Google Calendar OAuth credentials are not configured (key_not_set). Saved to local calendar & ICS.",
        }
    token = get_google_access_token(task.patient_id)
    if not token:
        return {
            "status": "pending_oauth_token",
            "synced": False,
            "reason": "Google Calendar OAuth is configured, but user OAuth access token has not been authorized in this session.",
        }

    summary = task.generic_title if use_generic_title else task.title
    tz_name = task.timezone or "Asia/Kolkata"
    raw_dt = task.scheduled_at or ""
    if task.all_day or len(raw_dt) == 10:
        d = date.fromisoformat(raw_dt[:10])
        event_body: Dict[str, Any] = {
            "summary": summary,
            "description": "MEDRAS Care Reminder (generic title for privacy).",
            "start": {"date": d.isoformat()},
            "end": {"date": (d + timedelta(days=1)).isoformat()},
        }
    else:
        dt = datetime.fromisoformat(raw_dt)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo(tz_name))
        event_body = {
            "summary": summary,
            "description": "MEDRAS Care Reminder (generic title for privacy).",
            "start": {"dateTime": dt.isoformat(), "timeZone": tz_name},
            "end": {"dateTime": (dt + timedelta(minutes=30)).isoformat(), "timeZone": tz_name},
        }

    try:
        async with httpx.AsyncClient(timeout=15.0, transport=transport) as client:
            resp = await client.post(
                "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json=event_body,
            )
    except (httpx.TimeoutException, httpx.RequestError) as exc:
        return {"status": "failed", "synced": False, "reason": f"Network error calling Google Calendar: {type(exc).__name__}"}

    if resp.status_code >= 400:
        return {"status": "failed", "synced": False, "reason": f"Google Calendar API returned HTTP {resp.status_code}."}

    created = resp.json()
    return {
        "status": "synced",
        "synced": True,
        "event_id": created.get("id"),
        "html_link": created.get("htmlLink"),
    }


async def confirm_care_action(
    db: AsyncSession,
    patient_id: str,
    actor_profile_id: str,
    action_id: str,
    req: ActionConfirmRequest,
) -> ActionConfirmResponse:
    """
    Execute explicit user confirmation for a CareTask with idempotency protection.
    Never creates duplicate events on retry; never fakes Google Calendar sync.
    """
    replay_q = await db.execute(
        select(CareTask).where(
            CareTask.patient_id == patient_id,
            CareTask.idempotency_key == req.idempotency_key,
        )
    )
    existing_replay = replay_q.scalar_one_or_none()
    if existing_replay is not None:
        return ActionConfirmResponse(
            task=task_to_out(existing_replay),
            executed=existing_replay.status in ("confirmed", "synced", "completed"),
            idempotent_replay=True,
            local_calendar_saved=existing_replay.status in ("confirmed", "synced", "completed"),
            ics_download_url=f"/care-tasks/{existing_replay.id}/ics",
            google_sync={
                "status": existing_replay.google_sync_status,
                "synced": existing_replay.google_sync_status == "synced",
                "event_id": existing_replay.google_event_id,
            },
            message="Idempotent replay: action already processed without duplicate event.",
        )

    task_q = await db.execute(
        select(CareTask).where(CareTask.id == action_id, CareTask.patient_id == patient_id)
    )
    task = task_q.scalar_one_or_none()
    if task is None:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care task not found.")

    if not req.confirmed:
        task.status = "cancelled"
        task.idempotency_key = req.idempotency_key
        await record_audit_event(
            db,
            patient_id=patient_id,
            actor_profile_id=actor_profile_id,
            action="cancel_care_task",
            resource_type="care_task",
            resource_id=task.id,
            outcome="allow",
            details="User declined/cancelled proposed care action",
        )
        await db.commit()
        await db.refresh(task)
        return ActionConfirmResponse(
            task=task_to_out(task),
            executed=False,
            idempotent_replay=False,
            local_calendar_saved=False,
            ics_download_url=None,
            google_sync={"status": "not_requested", "synced": False},
            message="Action cancelled by user; no calendar event was created.",
        )

    if req.title:
        task.title = req.title.strip()
    if req.scheduled_at:
        task.scheduled_at = req.scheduled_at.strip()
        task.date_ambiguous = False
        task.ambiguity_prompt = None
    if req.all_day is not None:
        task.all_day = req.all_day

    if task.date_ambiguous and not task.all_day:
        return ActionConfirmResponse(
            task=task_to_out(task),
            executed=False,
            idempotent_replay=False,
            local_calendar_saved=False,
            ics_download_url=None,
            google_sync={"status": "blocked_ambiguous_date", "synced": False},
            message=task.ambiguity_prompt or "Follow-up date is ambiguous. Please clarify before confirming.",
        )

    task.idempotency_key = req.idempotency_key
    task.status = "confirmed"

    google_sync_info: Dict[str, Any] = {"status": "not_requested", "synced": False}
    if req.sync_google:
        google_sync_info = await attempt_google_calendar_sync(task, use_generic_title=req.use_generic_title)
        task.google_sync_status = google_sync_info["status"]
        if google_sync_info.get("synced"):
            task.status = "synced"
            task.google_event_id = google_sync_info.get("event_id")
    else:
        task.google_sync_status = "local_only"

    await record_audit_event(
        db,
        patient_id=patient_id,
        actor_profile_id=actor_profile_id,
        action="confirm_care_task",
        resource_type="care_task",
        resource_id=task.id,
        outcome="allow",
        details=f"Confirmed local calendar task status={task.status}",
    )
    await db.commit()
    await db.refresh(task)

    return ActionConfirmResponse(
        task=task_to_out(task),
        executed=True,
        idempotent_replay=False,
        local_calendar_saved=True,
        ics_download_url=f"/care-tasks/{task.id}/ics",
        google_sync=google_sync_info,
        message=(
            "Saved to your local MEDRAS calendar (Asia/Kolkata)."
            + (
                f" {google_sync_info.get('reason', '')}"
                if req.sync_google and google_sync_info.get("reason")
                else ""
            )
        ).strip(),
    )


def build_ics_bytes(task: CareTask, use_generic_title: bool = True) -> bytes:
    """Generate RFC 5545 .ics calendar file for confirmed local calendar task."""
    cal = Calendar()
    cal.add("prodid", "-//MEDRAS AI//Care Calendar//EN")
    cal.add("version", "2.0")

    event = Event()
    event.add("uid", f"{task.id}@medras.local")
    summary = task.generic_title if use_generic_title else task.title
    event.add("summary", summary)
    event.add("description", "Confirmed follow-up from MEDRAS AI (verify details with your clinic).")

    tz = ZoneInfo(task.timezone or "Asia/Kolkata")
    raw_dt = task.scheduled_at or ""
    if task.all_day or len(raw_dt) == 10:
        try:
            d = date.fromisoformat(raw_dt[:10])
        except ValueError:
            d = datetime.now(tz).date()
        event.add("dtstart", d)
        event.add("dtend", d + timedelta(days=1))
    else:
        try:
            dt = datetime.fromisoformat(raw_dt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=tz)
        except ValueError:
            dt = datetime.now(tz)
        event.add("dtstart", dt)
        event.add("dtend", dt + timedelta(minutes=30))

    event.add("dtstamp", datetime.now(ZoneInfo("UTC")))
    cal.add_component(event)
    return cal.to_ical()


def new_task_id() -> str:
    return f"tsk-{uuid.uuid4().hex[:10]}"
