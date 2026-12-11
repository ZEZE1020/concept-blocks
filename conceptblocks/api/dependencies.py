from datetime import timedelta
import hashlib
import hmac

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from conceptblocks.database import get_db
from conceptblocks.models import Account, GroupEnrollment, LearningGroup, LearnerProfile, UserSession, utc_now
from conceptblocks.security import hash_token

SESSION_COOKIE = "conceptblocks_session"
CSRF_COOKIE = "conceptblocks_csrf"
SESSION_MAX_AGE = 60 * 60 * 24 * 14


def current_account(
    request: Request,
    db: Session = Depends(get_db),
) -> Account:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    session = db.get(UserSession, hash_token(token))
    if session is None or session.expires_at <= utc_now():
        if session is not None:
            db.delete(session)
            db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session has expired.")
    account = db.get(Account, session.account_id)
    if account is None or account.verified_at is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Verify your email to continue.")
    return account


def optional_current_account(
    request: Request,
    db: Session = Depends(get_db),
) -> Account | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    session = db.get(UserSession, hash_token(token))
    if session is None or session.expires_at <= utc_now():
        if session is not None:
            db.delete(session)
            db.commit()
        return None
    account = db.get(Account, session.account_id)
    if account is None or account.verified_at is None:
        return None
    return account


def require_role(account: Account, role: str) -> None:
    if account.role != role:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This action is not available to your account.")


def learner_for_account(
    db: Session,
    account: Account,
    learner_id: str,
) -> LearnerProfile:
    learner = db.get(LearnerProfile, learner_id)
    if learner is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Learner not found.")
    if learner.guardian_id == account.id:
        return learner
    enrollment = db.scalar(
        select(GroupEnrollment.id)
        .join(LearningGroup, GroupEnrollment.group_id == LearningGroup.id)
        .where(
            GroupEnrollment.learner_id == learner_id,
            LearningGroup.educator_id == account.id,
        )
    )
    if enrollment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Learner not found.")
    return learner


def verify_csrf(request: Request) -> None:
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    header_token = request.headers.get("x-csrf-token", "")
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Refresh the page and try again.")
    origin = request.headers.get("origin")
    if origin:
        from urllib.parse import urlsplit

        origin_host = urlsplit(origin).netloc.casefold()
        request_host = request.headers.get("host", "").casefold()
        if not origin_host or origin_host != request_host:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Request origin was not accepted.")


def verified_csrf_token(request: Request) -> str:
    token = request.cookies.get(CSRF_COOKIE, "")
    if token:
        return token
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Refresh the page and try again.")


def can_manage_learner(db: Session, account: Account, learner_id: str) -> bool:
    learner = db.get(LearnerProfile, learner_id)
    return learner is not None and learner.guardian_id == account.id
