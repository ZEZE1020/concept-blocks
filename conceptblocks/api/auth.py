from datetime import timedelta
import hashlib
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from conceptblocks.api.dependencies import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    SESSION_MAX_AGE,
    current_account,
    verified_csrf_token,
)
from conceptblocks.config import get_settings
from conceptblocks.database import get_db
from conceptblocks.mail import send_account_email
from conceptblocks.models import Account, AccountToken, AuthAttempt, LearnerProfile, UserSession, utc_now
from conceptblocks.security import hash_password, hash_token, make_token, session_expiry, verify_password
import graph_engine

router = APIRouter(prefix="/api/auth", tags=["authentication"])
DUMMY_PASSWORD_HASH = hash_password("ConceptBlocks login timing sentinel")
EMAIL_PATTERN = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$")


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    display_name: str = Field(min_length=1, max_length=80)
    role: str
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.strip().casefold()
        if not EMAIL_PATTERN.fullmatch(email):
            raise ValueError("Enter a valid email address.")
        return email

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Enter a name to display.")
        return name

    @field_validator("role")
    @classmethod
    def validate_role(cls, value: str) -> str:
        if value not in {"guardian", "educator"}:
            raise ValueError("Choose guardian or educator.")
        return value


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().casefold()


class TokenRequest(BaseModel):
    token: str = Field(min_length=24, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().casefold()


class ResetPasswordRequest(TokenRequest):
    password: str = Field(min_length=12, max_length=128)


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


def _client_key(request: Request, scope: str, identifier: str = "") -> str:
    address = request.client.host if request.client else "unknown"
    return hashlib.sha256(f"{scope}:{address}:{identifier}".encode()).hexdigest()


def _enforce_rate_limit(db: Session, key: str, limit: int = 12) -> None:
    cutoff = utc_now() - timedelta(minutes=15)
    attempts = db.scalar(
        select(func.count()).select_from(AuthAttempt).where(
            AuthAttempt.key_hash == key,
            AuthAttempt.created_at >= cutoff,
        )
    ) or 0
    if attempts >= limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Try again later.")
    db.add(AuthAttempt(key_hash=key))
    db.execute(delete(AuthAttempt).where(AuthAttempt.created_at < utc_now() - timedelta(days=1)))
    db.commit()


def _send_token_email(
    account: Account,
    purpose: str,
    subject: str,
    intro: str,
    db: Session,
    route: str,
    expires: timedelta,
) -> None:
    raw_token = make_token()
    db.add(
        AccountToken(
            token_hash=hash_token(raw_token),
            account_id=account.id,
            purpose=purpose,
            expires_at=utc_now() + expires,
        )
    )
    db.commit()
    link = f"{get_settings().public_base_url}/account/#{route}={quote(raw_token)}"
    send_account_email(
        account.email,
        subject,
        f"Hello {account.display_name},\n\n{intro}\n\n{link}\n\n"
        f"This link expires in {int(expires.total_seconds() // 3600)} hours. "
        "If you did not request this, you can ignore this message.",
    )


def _set_session(response: Response, db: Session, account: Account) -> str:
    raw_session = make_token()
    csrf_token = make_token()
    db.add(
        UserSession(
            token_hash=hash_token(raw_session),
            account_id=account.id,
            expires_at=session_expiry(),
        )
    )
    db.commit()
    response.set_cookie(
        SESSION_COOKIE,
        raw_session,
        httponly=True,
        secure=get_settings().production,
        samesite="lax",
        path="/",
        max_age=SESSION_MAX_AGE,
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        httponly=False,
        secure=get_settings().production,
        samesite="strict",
        path="/",
        max_age=SESSION_MAX_AGE,
    )
    return csrf_token


@router.get("/csrf")
def csrf_token(request: Request, response: Response) -> dict[str, str]:
    token = verified_csrf_token(request) if request.cookies.get(CSRF_COOKIE) else make_token()
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=False,
        secure=get_settings().production,
        samesite="strict",
        path="/",
        max_age=SESSION_MAX_AGE,
    )
    response.headers["Cache-Control"] = "no-store"
    return {"csrf_token": token}


@router.get("/session")
def session_status(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        session = db.get(UserSession, hash_token(token))
        account = db.get(Account, session.account_id) if session and session.expires_at > utc_now() else None
    else:
        account = None
    csrf = verified_csrf_token(request) if request.cookies.get(CSRF_COOKIE) else make_token()
    response.set_cookie(
        CSRF_COOKIE,
        csrf,
        httponly=False,
        secure=get_settings().production,
        samesite="strict",
        path="/",
        max_age=SESSION_MAX_AGE,
    )
    response.headers["Cache-Control"] = "no-store"
    if account is None or account.verified_at is None:
        return {"account": None, "csrf_token": csrf}
    return {
        "account": {
            "id": account.id,
            "email": account.email,
            "display_name": account.display_name,
            "role": account.role,
        },
        "csrf_token": csrf,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _enforce_rate_limit(db, _client_key(request, "register-ip"), limit=20)
    _enforce_rate_limit(db, _client_key(request, "register-email", body.email), limit=5)
    account = db.scalar(select(Account).where(Account.email == body.email))
    if account:
        if account.verified_at is None:
            _send_token_email(
                account,
                "verify_email",
                "Verify your ConceptBlocks account",
                "Verify your email address to activate your adult account.",
                db,
                "verify",
                timedelta(hours=24),
            )
        return {"message": "If that address can be registered, check your email for next steps."}
    account = Account(
        email=body.email,
        display_name=body.display_name,
        role=body.role,
        password_hash=hash_password(body.password),
    )
    db.add(account)
    db.commit()
    _send_token_email(
        account,
        "verify_email",
        "Verify your ConceptBlocks account",
        "Verify your email address to activate your adult account.",
        db,
        "verify",
        timedelta(hours=24),
    )
    return {"message": "Check your email for a verification link before signing in."}


@router.post("/verify")
def verify_email(body: TokenRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    token = db.get(AccountToken, hash_token(body.token))
    if (
        token is None
        or token.purpose != "verify_email"
        or token.used_at is not None
        or token.expires_at <= utc_now()
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This verification link is invalid or expired.")
    account = db.get(Account, token.account_id)
    if account is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This verification link is invalid or expired.")
    account.verified_at = utc_now()
    now = utc_now()
    db.execute(
        update(AccountToken)
        .where(
            AccountToken.account_id == account.id,
            AccountToken.purpose == "verify_email",
            AccountToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    db.commit()
    return {"message": "Email verified. You can now sign in."}


@router.post("/login")
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict:
    _enforce_rate_limit(db, _client_key(request, "login-ip"), limit=30)
    _enforce_rate_limit(db, _client_key(request, "login-email", body.email), limit=10)
    account = db.scalar(select(Account).where(Account.email == body.email))
    password_ok = verify_password(
        body.password,
        account.password_hash if account else DUMMY_PASSWORD_HASH,
    )
    if account is None or not password_ok:
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect.")
    if account.verified_at is None:
        db.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Verify your email before signing in.")
    db.execute(delete(UserSession).where(UserSession.account_id == account.id))
    csrf = _set_session(response, db, account)
    return {
        "account": {
            "id": account.id,
            "email": account.email,
            "display_name": account.display_name,
            "role": account.role,
        },
        "csrf_token": csrf,
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    raw_session = request.cookies.get(SESSION_COOKIE)
    if raw_session:
        session = db.get(UserSession, hash_token(raw_session))
        if session:
            db.delete(session)
            db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path="/", samesite="strict")
    return {"message": "Signed out."}


@router.post("/forgot-password")
def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    _enforce_rate_limit(db, _client_key(request, "reset-ip"), limit=20)
    _enforce_rate_limit(db, _client_key(request, "reset-email", body.email), limit=5)
    account = db.scalar(
        select(Account).where(Account.email == body.email, Account.verified_at.is_not(None))
    )
    if account:
        _send_token_email(
            account,
            "reset_password",
            "Reset your ConceptBlocks password",
            "Use this link to choose a new password.",
            db,
            "reset",
            timedelta(hours=1),
        )
    db.commit()
    return {"message": "If an account exists for that address, a reset link has been sent."}


@router.post("/reset-password")
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    token = db.get(AccountToken, hash_token(body.token))
    if (
        token is None
        or token.purpose != "reset_password"
        or token.used_at is not None
        or token.expires_at <= utc_now()
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This reset link is invalid or expired.")
    account = db.get(Account, token.account_id)
    if account is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This reset link is invalid or expired.")
    account.password_hash = hash_password(body.password)
    now = utc_now()
    db.execute(
        update(AccountToken)
        .where(
            AccountToken.account_id == account.id,
            AccountToken.purpose == "reset_password",
            AccountToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    db.execute(delete(UserSession).where(UserSession.account_id == account.id))
    db.commit()
    return {"message": "Password changed. Sign in with your new password."}


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: DeleteAccountRequest,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> Response:
    if not verify_password(body.password, account.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The password is incorrect.")
    if account.role == "guardian":
        learners = list(
            db.scalars(select(LearnerProfile).where(LearnerProfile.guardian_id == account.id))
        )
        for learner in learners:
            graph_engine.delete_learner_profile(learner.id)
    db.delete(account)
    db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path="/", samesite="strict")
    return response
