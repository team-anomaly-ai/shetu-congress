"""Demo authentication with signed session tokens.

The demo lets a visitor sign in as one of the synthetic personas with one shared demo password,
shown on the sign-in page so judges can try every role. Signing in returns a token signed with HMAC-SHA256; every request must carry it as
`Authorization: Bearer <token>`. The server verifies the signature and expiry, so a request cannot
simply claim to be someone. Permission checks stay here on the server (rule R9), and swapping this
module for a real identity provider (OIDC) does not change any route.
"""

import base64
import hashlib
import hmac
import time
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from shetu_api.config import get_settings
from shetu_api.db import get_session
from shetu_api.models import Assignment, Duty, Leave, Person, Role

SessionDep = Annotated[Session, Depends(get_session)]


@lru_cache
def _secret() -> bytes:
    s = get_settings()
    if s.session_secret:
        return s.session_secret.encode()
    return hashlib.sha256(f"shetu-session:{s.database_url}".encode()).digest()


def _sign(payload: str) -> str:
    mac = hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def issue_token(person_id: str) -> str:
    expires = int(time.time()) + get_settings().session_hours * 3600
    payload = f"{person_id}.{expires}"
    return f"{payload}.{_sign(payload)}"


def _verify(token: str) -> str | None:
    try:
        person_id, expires, signature = token.rsplit(".", 2)
    except ValueError:
        return None
    if not hmac.compare_digest(signature, _sign(f"{person_id}.{expires}")):
        return None
    if not expires.isdigit() or int(expires) < time.time():
        return None
    return person_id


def current_person(
    session: SessionDep, authorization: Annotated[str | None, Header()] = None
) -> Person:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in first.")
    person_id = _verify(token)
    if person_id is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Your session has expired. Sign in again."
        )
    person = session.get(Person, person_id)
    if person is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown account.")
    return person


Me = Annotated[Person, Depends(current_person)]


def is_cover_on(session: Session, leave: Leave, person: Person) -> bool:
    return (
        session.query(Assignment)
        .join(Duty)
        .filter(Duty.leave_id == leave.id, Assignment.cover_person_id == person.id)
        .first()
        is not None
    )


def is_hr_of(person: Person, leave: Leave) -> bool:
    """SECURITY: HR sees and approves only inside its own organization, never across tenants."""
    return person.role == Role.HR and person.organization == leave.employee.organization


def can_view(session: Session, leave: Leave, person: Person) -> bool:
    return (
        person.id in (leave.employee_id, leave.manager_id)
        or is_hr_of(person, leave)
        or is_cover_on(session, leave, person)
    )


def require(allowed: bool, message: str) -> None:
    if not allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, message)
