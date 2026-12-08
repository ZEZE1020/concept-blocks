"""Relate-backed queries for the ConceptBlocks tutor."""

from collections import defaultdict, deque
import json
from pathlib import Path
import re
from threading import Lock
from typing import Any

import relate


DATABASE_PATH = Path(__file__).resolve().parent / "data" / "conceptblocks.rl"
DATABASE_WRITE_LOCK = Lock()


def _ensure_database() -> None:
    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"ConceptBlocks graph not found at {DATABASE_PATH}. Run `python seed.py` first."
        )


def _rows(connection: Any, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    return [dict(row) for row in connection.execute(query, params).fetchall()]


def _concepts(connection: Any) -> dict[str, dict[str, Any]]:
    return {
        row["id"]: row
        for row in _rows(
            connection,
            """
            MATCH (c:Concept)
            RETURN c.id AS id, c.name AS name, c.age_band AS age_band,
                   c.summary AS summary, c.kid_analogy AS kid_analogy
            """,
        )
    }


def _prerequisite_map(connection: Any) -> dict[str, set[str]]:
    prerequisites: dict[str, set[str]] = defaultdict(set)
    for row in _rows(
        connection,
        """
        MATCH (prerequisite:Concept)-[:PREREQUISITE_OF]->(concept:Concept)
        RETURN prerequisite.id AS prerequisite_id, concept.id AS concept_id
        """,
    ):
        prerequisites[row["concept_id"]].add(row["prerequisite_id"])
    return prerequisites


def _prerequisite_closure(
    concept_ids: list[str], prerequisites: dict[str, set[str]]
) -> set[str]:
    result = set(concept_ids)
    queue = deque(concept_ids)
    while queue:
        current = queue.popleft()
        for prerequisite_id in prerequisites.get(current, set()):
            if prerequisite_id not in result:
                result.add(prerequisite_id)
                queue.append(prerequisite_id)
    return result


def _learner_statuses(connection: Any, kid_id: str) -> dict[str, dict[str, Any]]:
    return {
        row["concept_id"]: {"status": row["status"], "attempts": row["attempts"]}
        for row in _rows(
            connection,
            """
            MATCH (state:LearnerState {kid_id: $kid_id})-[:TRACKS]->(concept:Concept)
            RETURN concept.id AS concept_id, state.status AS status,
                   state.attempts AS attempts
            """,
            {"kid_id": kid_id},
        )
    }


def _with_progress(
    concept: dict[str, Any], statuses: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    progress = statuses.get(concept["id"], {"status": "unseen", "attempts": 0})
    return {**concept, **progress}


def _recommendations(
    concepts: dict[str, dict[str, Any]],
    prerequisites: dict[str, set[str]],
    statuses: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    recommendations = []
    for concept_id, concept in concepts.items():
        if statuses.get(concept_id, {}).get("status") == "mastered":
            continue
        if all(
            statuses.get(prerequisite_id, {}).get("status") == "mastered"
            for prerequisite_id in prerequisites.get(concept_id, set())
        ):
            recommendations.append(_with_progress(concept, statuses))
    return sorted(recommendations, key=lambda item: item["name"])


def get_project_readiness(kid_id: str, project_id: str) -> dict[str, Any]:
    """Return mastered and missing project concepts, including prerequisites."""
    _ensure_database()
    with relate.connect(str(DATABASE_PATH), read_only=True) as connection:
        projects = _rows(
            connection,
            """
            MATCH (p:Project {id: $project_id})
            RETURN p.id AS id, p.title AS title, p.theme AS theme,
                   p.difficulty AS difficulty
            """,
            {"project_id": project_id},
        )
        if not projects:
            raise ValueError(f"Unknown project id: {project_id}")

        used_concepts = _rows(
            connection,
            """
            MATCH (p:Project {id: $project_id})-[r:USES_CONCEPT]->(c:Concept)
            RETURN c.id AS id, c.name AS name, r.role AS role
            """,
            {"project_id": project_id},
        )
        concepts = _concepts(connection)
        prerequisites = _prerequisite_map(connection)
        statuses = _learner_statuses(connection, kid_id)

    required_ids = {row["id"] for row in used_concepts}
    complete_ids = _prerequisite_closure(list(required_ids), prerequisites)
    required = []
    for concept_id in complete_ids:
        concept = _with_progress(concepts[concept_id], statuses)
        direct_use = next((row for row in used_concepts if row["id"] == concept_id), None)
        concept["role"] = direct_use["role"] if direct_use else "prerequisite"
        required.append(concept)
    required.sort(key=lambda item: (item["role"] == "prerequisite", item["name"]))

    mastered = [concept for concept in required if concept["status"] == "mastered"]
    missing = [concept for concept in required if concept["status"] != "mastered"]
    next_concepts = [
        concept
        for concept in _recommendations(concepts, prerequisites, statuses)
        if concept["id"] in complete_ids
    ]
    return {
        "kid_id": kid_id,
        "project": projects[0],
        "required": required,
        "mastered": mastered,
        "missing": missing,
        "unlocked_next": next_concepts,
        "ready": not missing,
    }


def diagnose_mistake(mistake_id: str) -> dict[str, Any]:
    """Trace a beginner mistake to concepts, prerequisites, and a gentle hint."""
    _ensure_database()
    with relate.connect(str(DATABASE_PATH), read_only=True) as connection:
        mistakes = _rows(
            connection,
            """
            MATCH (m:Mistake {id: $mistake_id})
            RETURN m.id AS id, m.pattern AS pattern,
                   m.kid_explanation AS kid_explanation, m.fix_hint AS fix_hint
            """,
            {"mistake_id": mistake_id},
        )
        if not mistakes:
            raise ValueError(f"Unknown mistake id: {mistake_id}")

        stems = _rows(
            connection,
            """
            MATCH (m:Mistake {id: $mistake_id})-[:STEMS_FROM]->(c:Concept)
            RETURN c.id AS id
            """,
            {"mistake_id": mistake_id},
        )
        unlocks = _rows(
            connection,
            """
            MATCH (m:Mistake {id: $mistake_id})-[:UNLOCKS_CONCEPT]->(c:Concept)
            RETURN c.id AS id
            """,
            {"mistake_id": mistake_id},
        )
        connected_projects = _rows(
            connection,
            """
            MATCH (m:Mistake {id: $mistake_id})-[:STEMS_FROM]->(concept:Concept)
                  <-[uses:USES_CONCEPT]-(project:Project)
            RETURN DISTINCT project.id AS id, project.title AS title,
                   project.theme AS theme, uses.role AS role,
                   concept.id AS concept_id, concept.name AS concept_name
            ORDER BY project.title
            """,
            {"mistake_id": mistake_id},
        )
        connected_challenges = _rows(
            connection,
            """
            MATCH (m:Mistake {id: $mistake_id})-[:STEMS_FROM]->(concept:Concept)
                  <-[:NEEDS_CONCEPT]-(challenge:Challenge)
            RETURN DISTINCT challenge.id AS id, challenge.title AS title,
                   challenge.difficulty AS difficulty,
                   concept.id AS concept_id, concept.name AS concept_name
            ORDER BY challenge.title
            """,
            {"mistake_id": mistake_id},
        )
        concepts = _concepts(connection)
        prerequisites = _prerequisite_map(connection)

    if not stems:
        raise ValueError(f"Mistake {mistake_id!r} has no STEMS_FROM concept.")
    stem_ids = [row["id"] for row in stems]
    prerequisite_ids = _prerequisite_closure(stem_ids, prerequisites) - set(stem_ids)
    return {
        "mistake": mistakes[0],
        "stems_from": [concepts[concept_id] for concept_id in stem_ids],
        "prerequisites": [
            concepts[concept_id] for concept_id in sorted(prerequisite_ids)
        ],
        "unlocks": [concepts[row["id"]] for row in unlocks],
        "connected_projects": connected_projects,
        "connected_challenges": connected_challenges,
        "kid_analogy": concepts[stem_ids[0]]["kid_analogy"],
        "hint": mistakes[0]["fix_hint"],
    }


def explore_concept(concept_id: str, kid_id: str = "kid_1") -> dict[str, Any]:
    """Return a concept's Relate-connected learning trail and learner progress."""
    _ensure_database()
    with relate.connect(str(DATABASE_PATH), read_only=True) as connection:
        concepts = _concepts(connection)
        concept = concepts.get(concept_id)
        if concept is None:
            raise ValueError(f"Unknown concept id: {concept_id}")

        prerequisite_ids = _rows(
            connection,
            """
            MATCH (prerequisite:Concept)-[:PREREQUISITE_OF*1..]->(target:Concept)
            WHERE target.id = $concept_id
            RETURN DISTINCT prerequisite.id AS id
            """,
            {"concept_id": concept_id},
        )
        next_ids = _rows(
            connection,
            """
            MATCH (source:Concept {id: $concept_id})-[:PREREQUISITE_OF]->(next:Concept)
            RETURN next.id AS id
            """,
            {"concept_id": concept_id},
        )
        projects = _rows(
            connection,
            """
            MATCH (project:Project)-[r:USES_CONCEPT]->(concept:Concept {id: $concept_id})
            RETURN project.id AS id, project.title AS title, r.role AS role
            """,
            {"concept_id": concept_id},
        )
        mistakes = _rows(
            connection,
            """
            MATCH (mistake:Mistake)-[:STEMS_FROM]->(concept:Concept {id: $concept_id})
            RETURN mistake.id AS id, mistake.pattern AS pattern
            """,
            {"concept_id": concept_id},
        )
        statuses = _learner_statuses(connection, kid_id)

    return {
        "concept": _with_progress(concept, statuses),
        "prerequisites": [
            _with_progress(concepts[row["id"]], statuses) for row in prerequisite_ids
        ],
        "next_concepts": [
            _with_progress(concepts[row["id"]], statuses) for row in next_ids
        ],
        "projects": projects,
        "mistakes": mistakes,
    }


def update_concept_progress(kid_id: str, concept_id: str, status: str) -> dict[str, Any]:
    """Persist a learner's progress for a concept in the Relate graph."""
    match status:
        case "unseen" | "learning" | "mastered" | "stuck":
            pass
        case _:
            raise ValueError(
                "Status must be one of: unseen, learning, mastered, or stuck."
            )

    _ensure_database()
    with DATABASE_WRITE_LOCK:
        with relate.connect(str(DATABASE_PATH)) as connection:
            rows = _rows(
                connection,
                """
                MATCH (concept:Concept {id: $concept_id})
                MERGE (state:LearnerState {kid_id: $kid_id, concept_id: $concept_id})
                SET state.status = $status,
                    state.attempts = coalesce(state.attempts, 0) + 1
                MERGE (state)-[:TRACKS]->(concept)
                RETURN state.kid_id AS kid_id, state.status AS status,
                       state.attempts AS attempts, concept.id AS concept_id
                """,
                {"kid_id": kid_id, "concept_id": concept_id, "status": status},
            )
            if not rows:
                raise ValueError(f"Unknown concept id: {concept_id}")
            return rows[0]


def list_challenges(kid_id: str = "kid_1") -> list[dict[str, Any]]:
    """List graph-backed challenges and the learner's completion state."""
    _ensure_database()
    with relate.connect(str(DATABASE_PATH), read_only=True) as connection:
        challenges = _rows(
            connection,
            """
            MATCH (challenge:Challenge)
            RETURN challenge.id AS id, challenge.title AS title,
                   challenge.story AS story, challenge.difficulty AS difficulty,
                   challenge.reward AS reward
            ORDER BY challenge.title
            """,
        )
        requirements = _rows(
            connection,
            """
            MATCH (challenge:Challenge)-[:NEEDS_CONCEPT]->(concept:Concept)
            RETURN challenge.id AS challenge_id, concept.id AS concept_id,
                   concept.name AS name
            """,
        )
        completed = {
            row["id"]
            for row in _rows(
                connection,
                """
                MATCH (:Learner {kid_id: $kid_id})-[:COMPLETED]->(challenge:Challenge)
                RETURN challenge.id AS id
                """,
                {"kid_id": kid_id},
            )
        }
        attempted = {
            row["id"]: row["attempts"]
            for row in _rows(
                connection,
                """
                MATCH (:Learner {kid_id: $kid_id})-[attempt:ATTEMPTED]->(challenge:Challenge)
                RETURN challenge.id AS id, attempt.count AS attempts
                """,
                {"kid_id": kid_id},
            )
        }

    requirements_by_challenge: dict[str, list[dict[str, str]]] = defaultdict(list)
    for requirement in requirements:
        requirements_by_challenge[requirement["challenge_id"]].append(
            {"id": requirement["concept_id"], "name": requirement["name"]}
        )
    return [
        {
            **challenge,
            "concepts": requirements_by_challenge[challenge["id"]],
            "completed": challenge["id"] in completed,
            "attempts": attempted.get(challenge["id"], 0),
        }
        for challenge in challenges
    ]


def get_challenge_ui(challenge_id: str, kid_id: str = "kid_1") -> dict[str, Any]:
    """Build a bounded, A2UI-inspired challenge surface from graph data."""
    _ensure_database()
    with relate.connect(str(DATABASE_PATH), read_only=True) as connection:
        challenges = _rows(
            connection,
            """
            MATCH (challenge:Challenge {id: $challenge_id})
            RETURN challenge.id AS id, challenge.title AS title,
                   challenge.story AS story, challenge.difficulty AS difficulty,
                   challenge.reward AS reward, challenge.prompt AS prompt,
                   challenge.hint AS hint, challenge.choices_json AS choices_json
            """,
            {"challenge_id": challenge_id},
        )
        if not challenges:
            raise ValueError(f"Unknown challenge id: {challenge_id}")
        challenge = challenges[0]
        concepts = _rows(
            connection,
            """
            MATCH (challenge:Challenge {id: $challenge_id})-[:NEEDS_CONCEPT]->(concept:Concept)
            RETURN concept.id AS id, concept.name AS name, concept.summary AS summary
            """,
            {"challenge_id": challenge_id},
        )
        completed = _rows(
            connection,
            """
            MATCH (:Learner {kid_id: $kid_id})-[:COMPLETED]->(challenge:Challenge {id: $challenge_id})
            RETURN challenge.id AS id
            """,
            {"kid_id": kid_id, "challenge_id": challenge_id},
        )

    choices = json.loads(challenge.pop("choices_json"))
    challenge["completed"] = bool(completed)
    components = [
        {
            "type": "Hero",
            "props": {
                "title": challenge["title"],
                "subtitle": challenge["difficulty"],
                "story": challenge["story"],
            },
        },
        {"type": "Prompt", "props": {"text": challenge["prompt"]}},
        {
            "type": "ChoiceGroup",
            "props": {"choices": choices, "completed": challenge["completed"]},
        },
        {"type": "HintCard", "props": {"text": challenge["hint"]}},
        {"type": "ConceptTrail", "props": {"concepts": concepts}},
        {
            "type": "Reward",
            "props": {"title": challenge["reward"], "completed": challenge["completed"]},
        },
    ]
    return {
        "version": "conceptblocks.ui.v1",
        "surface": "challenge",
        "challenge": challenge,
        "components": components,
    }


def submit_challenge_answer(
    kid_id: str, challenge_id: str, answer_id: str
) -> dict[str, Any]:
    """Check a challenge response and persist attempts/completions in Relate."""
    _ensure_database()
    with DATABASE_WRITE_LOCK:
        with relate.connect(str(DATABASE_PATH)) as connection:
            challenge_rows = _rows(
                connection,
                """
                MATCH (challenge:Challenge {id: $challenge_id})
                RETURN challenge.answer_id AS answer_id, challenge.hint AS hint,
                       challenge.choices_json AS choices_json,
                       challenge.reward AS reward
                """,
                {"challenge_id": challenge_id},
            )
            if not challenge_rows:
                raise ValueError(f"Unknown challenge id: {challenge_id}")
            challenge = challenge_rows[0]
            choices = json.loads(challenge["choices_json"])
            if answer_id not in {choice["id"] for choice in choices}:
                raise ValueError("Choose one of the challenge's answer cards.")

            correct = answer_id == challenge["answer_id"]
            attempt_rows = _rows(
                connection,
                """
                MATCH (challenge:Challenge {id: $challenge_id})
                MERGE (learner:Learner {kid_id: $kid_id})
                MERGE (learner)-[attempt:ATTEMPTED]->(challenge)
                SET attempt.count = coalesce(attempt.count, 0) + 1
                RETURN attempt.count AS attempts
                """,
                {"kid_id": kid_id, "challenge_id": challenge_id},
            )
            if correct:
                connection.execute(
                    """
                    MATCH (challenge:Challenge {id: $challenge_id})
                    MATCH (learner:Learner {kid_id: $kid_id})
                    MERGE (learner)-[:COMPLETED]->(challenge)
                    """,
                    {"kid_id": kid_id, "challenge_id": challenge_id},
                )
            return {
                "correct": correct,
                "completed": correct,
                "attempts": attempt_rows[0]["attempts"],
                "reward": challenge["reward"] if correct else None,
                "feedback": (
                    "You found the right idea. Nice reasoning!"
                    if correct
                    else "Good try. Follow the hint and choose the idea that fits the story."
                ),
                "hint": None if correct else challenge["hint"],
            }


def recommend_next_concepts(kid_id: str) -> list[dict[str, Any]]:
    """Find unmastered concepts whose prerequisite concepts are mastered."""
    _ensure_database()
    with relate.connect(str(DATABASE_PATH), read_only=True) as connection:
        return _recommendations(
            _concepts(connection),
            _prerequisite_map(connection),
            _learner_statuses(connection, kid_id),
        )


def match_mistake_scenario(scenario: str) -> dict[str, Any]:
    """Match offline free-text descriptions to the closest seeded bug pattern."""
    tokens = set(re.findall(r"[a-z0-9]+", scenario.casefold()))
    if not tokens:
        raise ValueError("Describe the bug in a few words, or choose a sample scenario.")

    _ensure_database()
    with relate.connect(str(DATABASE_PATH), read_only=True) as connection:
        mistakes = _rows(
            connection,
            "MATCH (m:Mistake) RETURN m.id AS id, m.pattern AS pattern",
        )

    scored = []
    for mistake in mistakes:
        pattern_tokens = set(re.findall(r"[a-z0-9]+", mistake["pattern"].casefold()))
        shared = tokens & pattern_tokens
        if shared:
            scored.append((len(shared) / len(pattern_tokens), mistake["id"]))
    if not scored:
        raise ValueError(
            "I couldn't match that description to a sample bug. Try a sample scenario "
            "or include a key phrase such as loop, variable, or list index."
        )
    best_score = max(score for score, _ in scored)
    best_id = sorted(
        mistake_id for score, mistake_id in scored if score == best_score
    )[0]
    return diagnose_mistake(best_id)


def export_graph_snapshot() -> dict[str, list[dict[str, Any]]]:
    """Export all graph nodes and edges as JSON-ready dictionaries."""
    _ensure_database()
    with relate.connect(str(DATABASE_PATH), read_only=True) as connection:
        nodes = _rows(
            connection,
            """
            MATCH (n)
            RETURN elementId(n) AS element_id, labels(n) AS labels,
                   properties(n) AS properties
            """,
        )
        edges = _rows(
            connection,
            """
            MATCH (source)-[r]->(target)
            RETURN elementId(source) AS source, elementId(target) AS target,
                   type(r) AS type, properties(r) AS properties
            """,
        )
    return {"nodes": nodes, "edges": edges}
