from datetime import timedelta
import hashlib
import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import graph_engine
from conceptblocks.api.dependencies import current_account, learner_for_account, require_role
from conceptblocks.api.auth import _client_key, _enforce_rate_limit
from conceptblocks.config import get_settings
from conceptblocks.database import get_db
from conceptblocks.mail import send_account_email
from conceptblocks.models import (
    Account,
    GroupEnrollment,
    GroupInvitation,
    LearningGroup,
    LearnerProfile,
    utc_now,
)
from conceptblocks.security import hash_token, make_token

router = APIRouter(prefix="/api", tags=["accounts"])
JOIN_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
EMAIL_PATTERN = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$")


class LearnerCreateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=32)

    @field_validator("display_name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Enter a nickname for this learner.")
        return name


class GroupCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Enter a name for this class.")
        return name


class JoinGroupRequest(BaseModel):
    code: str = Field(min_length=8, max_length=16)
    learner_id: str = Field(min_length=1, max_length=64)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return "".join(value.upper().split())


class InviteGuardianRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.strip().casefold()
        if not EMAIL_PATTERN.fullmatch(email):
            raise ValueError("Enter a valid email address.")
        return email


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=24, max_length=128)
    learner_id: str = Field(min_length=1, max_length=64)


def _learner_summary(
    learner: LearnerProfile,
    graph_profiles: dict[str, dict] | None = None,
) -> dict:
    if graph_profiles is None:
        graph_profiles = {
            profile["kid_id"]: profile
            for profile in graph_engine.list_learner_profiles()
        }
    summary = graph_profiles.get(
        learner.id,
        {
            "mastered": 0,
            "learning": 0,
            "stuck": 0,
            "unseen": 0,
            "attempts": 0,
            "completed_challenges": 0,
        },
    )
    return {
        "kid_id": learner.id,
        "display_name": learner.display_name,
        **{key: summary[key] for key in ("mastered", "learning", "stuck", "unseen", "attempts", "completed_challenges")},
    }


@router.get("/learners")
def list_learners(
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict[str, list[dict]]:
    if account.role == "guardian":
        learners = list(
            db.scalars(
                select(LearnerProfile)
                .where(LearnerProfile.guardian_id == account.id)
                .order_by(LearnerProfile.display_name)
            )
        )
    else:
        learners = list(
            db.scalars(
                select(LearnerProfile)
                .join(GroupEnrollment, GroupEnrollment.learner_id == LearnerProfile.id)
                .join(LearningGroup, LearningGroup.id == GroupEnrollment.group_id)
                .where(LearningGroup.educator_id == account.id)
                .distinct()
                .order_by(LearnerProfile.display_name)
            )
        )
    graph_profiles = {
        profile["kid_id"]: profile for profile in graph_engine.list_learner_profiles()
    }
    return {
        "learners": [
            _learner_summary(learner, graph_profiles) for learner in learners
        ]
    }


@router.post("/learners", status_code=status.HTTP_201_CREATED)
def create_learner(
    body: LearnerCreateRequest,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict[str, dict[str, str]]:
    require_role(account, "guardian")
    profile = graph_engine.create_learner_profile(body.display_name)
    try:
        db.add(
            LearnerProfile(
                id=profile["kid_id"],
                guardian_id=account.id,
                display_name=profile["display_name"],
            )
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        graph_engine.delete_learner_profile(profile["kid_id"])
        raise
    return {"learner": profile}


@router.delete("/learners/{learner_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_learner(
    learner_id: str,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> None:
    require_role(account, "guardian")
    learner = db.get(LearnerProfile, learner_id)
    if learner is None or learner.guardian_id != account.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Learner not found.")
    graph_engine.delete_learner_profile(learner_id)
    db.delete(learner)
    db.commit()


@router.get("/groups")
def list_groups(
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict[str, list[dict]]:
    if account.role == "educator":
        groups = list(
            db.scalars(
                select(LearningGroup)
                .where(LearningGroup.educator_id == account.id)
                .order_by(LearningGroup.name)
            )
        )
        return {
            "groups": [
                {
                    "id": group.id,
                    "name": group.name,
                    "join_code_hint": group.join_code_hint,
                }
                for group in groups
            ]
        }

    rows = db.execute(
        select(LearningGroup, Account.display_name)
        .join(GroupEnrollment, GroupEnrollment.group_id == LearningGroup.id)
        .join(Account, Account.id == LearningGroup.educator_id)
        .where(GroupEnrollment.guardian_id == account.id)
        .order_by(LearningGroup.name)
    ).all()
    return {
        "groups": [
            {"id": group.id, "name": group.name, "educator_name": educator_name}
            for group, educator_name in rows
        ]
    }


@router.post("/groups", status_code=status.HTTP_201_CREATED)
def create_group(
    body: GroupCreateRequest,
    request: Request,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict:
    require_role(account, "educator")
    _enforce_rate_limit(
        db, _client_key(request, "create-class", account.id), limit=10
    )
    code = "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(10))
    group = LearningGroup(
        educator_id=account.id,
        name=body.name,
        join_code_hash=hashlib.sha256(code.encode()).hexdigest(),
        join_code_hint=code[-4:],
    )
    db.add(group)
    db.commit()
    return {"group": {"id": group.id, "name": group.name, "join_code": code}}


@router.post("/groups/join", status_code=status.HTTP_201_CREATED)
def join_group(
    body: JoinGroupRequest,
    request: Request,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    require_role(account, "guardian")
    _enforce_rate_limit(db, _client_key(request, "class-join-ip"), limit=30)
    _enforce_rate_limit(
        db, _client_key(request, "class-join-account", account.id), limit=15
    )
    learner = db.get(LearnerProfile, body.learner_id)
    if learner is None or learner.guardian_id != account.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Learner not found.")
    code_hash = hashlib.sha256(body.code.encode()).hexdigest()
    group = db.scalar(select(LearningGroup).where(LearningGroup.join_code_hash == code_hash))
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class code not found.")
    existing = db.scalar(
        select(GroupEnrollment).where(
            GroupEnrollment.group_id == group.id,
            GroupEnrollment.learner_id == learner.id,
        )
    )
    if existing is None:
        db.add(
            GroupEnrollment(
                group_id=group.id,
                learner_id=learner.id,
                guardian_id=account.id,
            )
        )
        db.commit()
    return {"message": f"{learner.display_name} joined {group.name}. The class can now view learning progress."}


@router.get("/groups/{group_id}/learners")
def group_learners(
    group_id: str,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict[str, list[dict]]:
    require_role(account, "educator")
    group = db.scalar(
        select(LearningGroup).where(
            LearningGroup.id == group_id,
            LearningGroup.educator_id == account.id,
        )
    )
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    learners = list(
        db.scalars(
            select(LearnerProfile)
            .join(GroupEnrollment, GroupEnrollment.learner_id == LearnerProfile.id)
            .where(GroupEnrollment.group_id == group.id)
            .order_by(LearnerProfile.display_name)
        )
    )
    graph_profiles = (
        {
            profile["kid_id"]: profile
            for profile in graph_engine.list_learner_profiles()
        }
        if learners
        else {}
    )
    return {
        "learners": [
            _learner_summary(learner, graph_profiles) for learner in learners
        ]
    }


@router.delete(
    "/groups/{group_id}/learners/{learner_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_group_learner(
    group_id: str,
    learner_id: str,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> None:
    enrollment = db.scalar(
        select(GroupEnrollment).where(
            GroupEnrollment.group_id == group_id,
            GroupEnrollment.learner_id == learner_id,
        )
    )
    if enrollment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class enrollment not found.")
    allowed = (
        account.role == "guardian" and enrollment.guardian_id == account.id
    ) or (
        account.role == "educator"
        and db.scalar(
            select(LearningGroup.id).where(
                LearningGroup.id == group_id,
                LearningGroup.educator_id == account.id,
            )
        )
        is not None
    )
    if not allowed:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class enrollment not found.")
    db.delete(enrollment)
    db.commit()


@router.post("/groups/{group_id}/invitations", status_code=status.HTTP_201_CREATED)
def invite_guardian(
    group_id: str,
    body: InviteGuardianRequest,
    request: Request,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    require_role(account, "educator")
    _enforce_rate_limit(
        db, _client_key(request, "class-invite", account.id), limit=20
    )
    group = db.scalar(
        select(LearningGroup).where(
            LearningGroup.id == group_id,
            LearningGroup.educator_id == account.id,
        )
    )
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found.")
    token = make_token()
    invitation = GroupInvitation(
        group_id=group.id,
        email=body.email,
        token_hash=hash_token(token),
        expires_at=utc_now() + timedelta(days=7),
    )
    db.add(invitation)
    db.commit()
    invite_url = f"{get_settings().public_base_url}/account/#invite={token}"
    send_account_email(
        body.email,
        f"Invitation to {group.name} on ConceptBlocks",
        f"{account.display_name} invited a learner from your guardian account to {group.name}.\n\n"
        "Sign in as the guardian, choose a learner, and accept the invitation to share progress:\n"
        f"{invite_url}\n\nThis invitation expires in seven days.",
    )
    return {"message": "Invitation sent. The guardian must sign in and choose a learner to share."}


@router.post("/invitations/accept", status_code=status.HTTP_201_CREATED)
def accept_invitation(
    body: AcceptInvitationRequest,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    require_role(account, "guardian")
    invitation = db.get(GroupInvitation, hash_token(body.token))
    if (
        invitation is None
        or invitation.email != account.email
        or invitation.accepted_at is not None
        or invitation.expires_at <= utc_now()
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This invitation is invalid or expired.")
    learner = db.get(LearnerProfile, body.learner_id)
    if learner is None or learner.guardian_id != account.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Learner not found.")
    db.add(
        GroupEnrollment(
            group_id=invitation.group_id,
            learner_id=learner.id,
            guardian_id=account.id,
        )
    )
    invitation.accepted_at = utc_now()
    db.commit()
    return {"message": f"{learner.display_name} is now enrolled. The class can view learning progress."}


@router.get("/learner-insights")
def learner_insights(
    kid_id: str,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict:
    learner_for_account(db, account, kid_id)
    return graph_engine.get_learner_insights(kid_id)


class InvitationDetailsRequest(BaseModel):
    token: str = Field(min_length=24, max_length=128)


@router.post("/invitations/details")
def invitation_details(
    body: InvitationDetailsRequest,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict:
    require_role(account, "guardian")
    invitation = db.get(GroupInvitation, hash_token(body.token))
    if (
        invitation is None
        or invitation.email != account.email
        or invitation.accepted_at is not None
        or invitation.expires_at <= utc_now()
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invitation not found.")
    group = db.get(LearningGroup, invitation.group_id)
    educator = db.get(Account, group.educator_id) if group else None
    learners = list(db.scalars(select(LearnerProfile).where(LearnerProfile.guardian_id == account.id)))
    return {
        "group": group.name if group else "Class",
        "educator": educator.display_name if educator else "Educator",
        "learners": [{"kid_id": learner.id, "display_name": learner.display_name} for learner in learners],
    }
