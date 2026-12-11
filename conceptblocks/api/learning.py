from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

import graph_engine
from conceptblocks.api.dependencies import (
    current_account,
    learner_for_account,
    optional_current_account,
    require_role,
)
from conceptblocks.database import get_db
from conceptblocks.models import Account, GroupEnrollment, LearningGroup, LearnerProfile

router = APIRouter(prefix="/api", tags=["learning"])
LearnerId = Annotated[str | None, Query(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]


class ChallengeAnswerRequest(BaseModel):
    kid_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    challenge_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    answer_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")


class ProgressRequest(BaseModel):
    kid_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    concept_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    status: str = Field(min_length=1, max_length=16)


class ScenarioRequest(BaseModel):
    scenario: str = Field(min_length=1, max_length=2_000)


def _selected_learner(
    account: Account | None,
    db: Session,
    kid_id: str | None,
) -> str:
    if account is None:
        if kid_id not in {None, "kid_1"}:
            from fastapi import HTTPException, status

            raise HTTPException(status.HTTP_404_NOT_FOUND, "Learner not found.")
        return "kid_1"
    if kid_id:
        return learner_for_account(db, account, kid_id).id
    if account.role == "guardian":
        learner_id = db.scalar(
            select(LearnerProfile.id)
            .where(LearnerProfile.guardian_id == account.id)
            .order_by(LearnerProfile.created_at)
            .limit(1)
        )
    else:
        learner_id = db.scalar(
            select(LearnerProfile.id)
            .join(GroupEnrollment, GroupEnrollment.learner_id == LearnerProfile.id)
            .join(LearningGroup, LearningGroup.id == GroupEnrollment.group_id)
            .where(LearningGroup.educator_id == account.id)
            .order_by(LearnerProfile.created_at)
            .limit(1)
        )
    return learner_id or "kid_1"


@router.get("/snapshot")
def snapshot() -> dict:
    return graph_engine.export_graph_snapshot()


@router.get("/learning-guide")
def learning_guide(
    project_id: Annotated[str, Query(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")],
    kid_id: LearnerId = None,
    account: Account | None = Depends(optional_current_account),
    db: Session = Depends(get_db),
) -> dict:
    learner_id = _selected_learner(account, db, kid_id)
    return graph_engine.get_learning_guide(learner_id, project_id)


@router.get("/challenges")
def challenges(
    kid_id: LearnerId = None,
    account: Account | None = Depends(optional_current_account),
    db: Session = Depends(get_db),
) -> dict:
    learner_id = _selected_learner(account, db, kid_id)
    return {"challenges": graph_engine.list_challenges(learner_id)}


@router.get("/challenge")
def challenge(
    challenge_id: Annotated[str, Query(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")],
    kid_id: LearnerId = None,
    account: Account | None = Depends(optional_current_account),
    db: Session = Depends(get_db),
) -> dict:
    learner_id = _selected_learner(account, db, kid_id)
    return graph_engine.get_challenge_ui(challenge_id, learner_id)


@router.get("/concept")
def concept(
    concept_id: Annotated[str, Query(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")],
    kid_id: LearnerId = None,
    account: Account | None = Depends(optional_current_account),
    db: Session = Depends(get_db),
) -> dict:
    learner_id = _selected_learner(account, db, kid_id)
    return graph_engine.explore_concept(concept_id, learner_id)


@router.get("/readiness")
def readiness(
    project_id: Annotated[str, Query(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")],
    kid_id: LearnerId = None,
    account: Account | None = Depends(optional_current_account),
    db: Session = Depends(get_db),
) -> dict:
    learner_id = _selected_learner(account, db, kid_id)
    return graph_engine.get_project_readiness(learner_id, project_id)


@router.get("/recommendations")
def recommendations(
    kid_id: LearnerId = None,
    account: Account | None = Depends(optional_current_account),
    db: Session = Depends(get_db),
) -> dict:
    learner_id = _selected_learner(account, db, kid_id)
    return {"recommendations": graph_engine.recommend_next_concepts(learner_id)}


@router.get("/diagnose")
def diagnose(
    mistake_id: Annotated[str, Query(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")],
) -> dict:
    return graph_engine.diagnose_mistake(mistake_id)


@router.post("/diagnose")
def diagnose_scenario(request: ScenarioRequest) -> dict:
    return graph_engine.match_mistake_scenario(request.scenario)


@router.post("/challenge-answer")
def answer_challenge(
    request: ChallengeAnswerRequest,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict:
    require_role(account, "guardian")
    learner_for_account(db, account, request.kid_id)
    return graph_engine.submit_challenge_answer(
        request.kid_id,
        request.challenge_id,
        request.answer_id,
    )


@router.put("/progress")
def update_progress(
    request: ProgressRequest,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> dict:
    require_role(account, "guardian")
    learner_for_account(db, account, request.kid_id)
    return graph_engine.update_concept_progress(
        request.kid_id,
        request.concept_id,
        request.status,
    )
