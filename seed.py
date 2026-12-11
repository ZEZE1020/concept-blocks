"""Create the reproducible ConceptBlocks starter graph."""

import json
from pathlib import Path
from typing import Any

import relate


ROOT = Path(__file__).resolve().parent
DATABASE_PATH = ROOT / "data" / "conceptblocks.rl"

CONCEPTS: list[dict[str, Any]] = [
    {
        "id": "variables",
        "name": "Variables",
        "age_band": "7-10",
        "summary": "A named place to keep information your program can use.",
        "kid_analogy": "A labeled box where you can put a pet's name or score.",
    },
    {
        "id": "data-types",
        "name": "Data Types",
        "age_band": "8-11",
        "summary": "Different kinds of information, such as numbers, text, and true/false.",
        "kid_analogy": "Like sorting your toys into boxes for blocks, books, and balls.",
    },
    {
        "id": "booleans",
        "name": "Booleans",
        "age_band": "8-11",
        "summary": "A value that can only be true or false.",
        "kid_analogy": "A yes-or-no answer, like whether your room is tidy.",
    },
    {
        "id": "conditionals",
        "name": "Conditionals (If/Else)",
        "age_band": "8-12",
        "summary": "Choose what a program does based on a condition.",
        "kid_analogy": "If it rains, take an umbrella; otherwise, go play outside.",
    },
    {
        "id": "loops",
        "name": "Loops",
        "age_band": "8-12",
        "summary": "Repeat instructions, sometimes until a condition changes.",
        "kid_analogy": "Clap five times without writing a new instruction for every clap.",
    },
    {
        "id": "lists",
        "name": "Lists",
        "age_band": "8-12",
        "summary": "Keep an ordered collection of values together.",
        "kid_analogy": "A numbered playlist with all your favorite songs in one place.",
    },
    {
        "id": "functions",
        "name": "Functions",
        "age_band": "9-12",
        "summary": "Give a reusable group of instructions a name.",
        "kid_analogy": "A recipe card you can use whenever it is time to bake.",
    },
    {
        "id": "events",
        "name": "Events",
        "age_band": "8-12",
        "summary": "Make something happen when an action or signal occurs.",
        "kid_analogy": "A doorbell rings, and then you go answer the door.",
    },
]

PROJECTS: list[dict[str, Any]] = [
    {
        "id": "pet-mood-meter",
        "title": "Pet Mood Meter",
        "theme": "A playful pet that reacts to how it feels.",
        "difficulty": "Beginner",
    },
    {
        "id": "falling-stars",
        "title": "Catch the Falling Stars",
        "theme": "Move a basket to catch stars and keep score.",
        "difficulty": "Growing",
    },
    {
        "id": "secret-code-maker",
        "title": "Secret Code Maker",
        "theme": "Turn a message into a fun secret code.",
        "difficulty": "Growing",
    },
]

MISTAKES: list[dict[str, Any]] = [
    {
        "id": "equals-vs-compare",
        "pattern": "= vs == confusion",
        "kid_explanation": "One symbol can put a value in a box; two can ask whether values match.",
        "fix_hint": "Check whether this line is setting a value or asking a yes-or-no question.",
        "stems_from": "conditionals",
        "unlocks": "booleans",
    },
    {
        "id": "off-by-one-loop",
        "pattern": "Off-by-one loop",
        "kid_explanation": "The repeat count is one too many or one too few.",
        "fix_hint": "Count the first and last turn carefully, then check where counting begins.",
        "stems_from": "loops",
        "unlocks": "lists",
    },
    {
        "id": "infinite-loop-condition",
        "pattern": "Infinite loop condition",
        "kid_explanation": "The repeat rule never becomes false, so the program keeps going.",
        "fix_hint": "Trace what changes on each turn and ask what will eventually stop the loop.",
        "stems_from": "loops",
        "unlocks": "conditionals",
    },
    {
        "id": "unset-variable",
        "pattern": "Using a variable before setting it",
        "kid_explanation": "The program opens a labeled box before anything has been put inside.",
        "fix_hint": "Find where the value is first created and make sure that happens before it is read.",
        "stems_from": "variables",
        "unlocks": "data-types",
    },
    {
        "id": "list-index-starts-at-one",
        "pattern": "Wrong list index starting at 1",
        "kid_explanation": "Many programs count the first list spot as zero, not one.",
        "fix_hint": "Check the list's first position and its length before choosing a spot.",
        "stems_from": "lists",
        "unlocks": "variables",
    },
]

PREREQUISITES = [
    ("variables", "data-types"),
    ("data-types", "booleans"),
    ("booleans", "conditionals"),
    ("conditionals", "loops"),
    ("variables", "lists"),
    ("data-types", "lists"),
    ("variables", "functions"),
    ("conditionals", "functions"),
    ("functions", "events"),
    ("conditionals", "events"),
]

PROJECT_CONCEPTS = {
    "pet-mood-meter": [
        ("variables", "core"),
        ("booleans", "core"),
        ("conditionals", "core"),
        ("functions", "stretch"),
        ("events", "stretch"),
    ],
    "falling-stars": [
        ("variables", "core"),
        ("loops", "core"),
        ("events", "core"),
        ("lists", "stretch"),
        ("conditionals", "stretch"),
    ],
    "secret-code-maker": [
        ("variables", "core"),
        ("lists", "core"),
        ("loops", "core"),
        ("data-types", "stretch"),
        ("functions", "stretch"),
    ],
}

CHALLENGES: list[dict[str, Any]] = [
    {
        "id": "pet-mood-decision",
        "title": "The Pet Mood Decision",
        "story": "Pip the puppy is wagging. Help the program pick a happy response.",
        "difficulty": "Trail starter",
        "reward": "Decision Maker",
        "prompt": "Which idea helps a program choose between two responses?",
        "hint": "Look for the idea that gives a program a choice when a condition is true or false.",
        "answer_id": "conditionals",
        "choices": [
            {"id": "variables", "label": "Variables — a labeled box"},
            {"id": "conditionals", "label": "If / Else — choose a path"},
            {"id": "lists", "label": "Lists — a row of items"},
        ],
        "concept_ids": ["variables", "booleans", "conditionals"],
    },
    {
        "id": "star-counter",
        "title": "The Star Counter",
        "story": "A little rocket collects stars. Each catch should add one point to the score.",
        "difficulty": "Loop explorer",
        "reward": "Loop Navigator",
        "prompt": "The rocket should check for stars again and again. Which idea repeats the check?",
        "hint": "Find the idea that repeats a set of instructions instead of writing them over and over.",
        "answer_id": "loops",
        "choices": [
            {"id": "events", "label": "Events — notice an action"},
            {"id": "loops", "label": "Loops — repeat instructions"},
            {"id": "functions", "label": "Functions — name a recipe"},
        ],
        "concept_ids": ["variables", "loops", "events"],
    },
    {
        "id": "secret-message",
        "title": "The Secret Message",
        "story": "A message is a row of letters. Help the decoder visit each letter in order.",
        "difficulty": "Code breaker",
        "reward": "Message Maker",
        "prompt": "Which idea keeps the letters together in order?",
        "hint": "Think of a playlist: one named collection with items in numbered spots.",
        "answer_id": "lists",
        "choices": [
            {"id": "booleans", "label": "Booleans — yes or no"},
            {"id": "lists", "label": "Lists — an ordered collection"},
            {"id": "events", "label": "Events — a signal to act"},
        ],
        "concept_ids": ["variables", "data-types", "lists"],
    },
]

LEARNER_PROGRESS = [
    ("variables", "mastered", 2),
    ("data-types", "mastered", 1),
    ("booleans", "learning", 3),
    ("conditionals", "learning", 2),
    ("loops", "stuck", 4),
    ("lists", "unseen", 0),
    ("functions", "unseen", 0),
    ("events", "unseen", 0),
]


def seed_database() -> Path:
    """Create or refresh the starter graph without duplicating entities."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with relate.connect(str(DATABASE_PATH)) as connection:
        for concept in CONCEPTS:
            connection.execute(
                """
                MERGE (c:Concept {id: $id})
                SET c.name = $name, c.age_band = $age_band,
                    c.summary = $summary, c.kid_analogy = $kid_analogy
                """,
                concept,
            )

        for project in PROJECTS:
            connection.execute(
                """
                MERGE (p:Project {id: $id})
                SET p.title = $title, p.theme = $theme,
                    p.difficulty = $difficulty
                """,
                project,
            )

        for mistake in MISTAKES:
            connection.execute(
                """
                MERGE (m:Mistake {id: $id})
                SET m.pattern = $pattern, m.kid_explanation = $kid_explanation,
                    m.fix_hint = $fix_hint
                """,
                mistake,
            )

        for prerequisite_id, concept_id in PREREQUISITES:
            connection.execute(
                """
                MATCH (prerequisite:Concept {id: $prerequisite_id})
                MATCH (concept:Concept {id: $concept_id})
                MERGE (prerequisite)-[:PREREQUISITE_OF]->(concept)
                """,
                {"prerequisite_id": prerequisite_id, "concept_id": concept_id},
            )

        for project_id, concepts in PROJECT_CONCEPTS.items():
            for concept_id, role in concepts:
                connection.execute(
                    """
                    MATCH (project:Project {id: $project_id})
                    MATCH (concept:Concept {id: $concept_id})
                    MERGE (project)-[r:USES_CONCEPT]->(concept)
                    SET r.role = $role
                    """,
                    {"project_id": project_id, "concept_id": concept_id, "role": role},
                )

        for challenge in CHALLENGES:
            connection.execute(
                """
                MERGE (challenge:Challenge {id: $id})
                SET challenge.title = $title, challenge.story = $story,
                    challenge.difficulty = $difficulty, challenge.reward = $reward,
                    challenge.prompt = $prompt, challenge.hint = $hint,
                    challenge.answer_id = $answer_id, challenge.choices_json = $choices_json
                """,
                {
                    **{key: value for key, value in challenge.items() if key not in {"choices", "concept_ids"}},
                    "choices_json": json.dumps(challenge["choices"]),
                },
            )
            for concept_id in challenge["concept_ids"]:
                connection.execute(
                    """
                    MATCH (challenge:Challenge {id: $challenge_id})
                    MATCH (concept:Concept {id: $concept_id})
                    MERGE (challenge)-[:NEEDS_CONCEPT]->(concept)
                    """,
                    {"challenge_id": challenge["id"], "concept_id": concept_id},
                )

        for relationship in ("COMPLETED", "ATTEMPTED"):
            connection.execute(
                f"""
                MATCH (learner:Learner {{kid_id: $kid_id}})-[r:{relationship}]->(:Challenge)
                DELETE r
                """,
                {"kid_id": "kid_1"},
            )

        for mistake in MISTAKES:
            for relationship, target_key in (
                ("STEMS_FROM", "stems_from"),
                ("UNLOCKS_CONCEPT", "unlocks"),
            ):
                connection.execute(
                    f"""
                    MATCH (mistake:Mistake {{id: $mistake_id}})
                    MATCH (concept:Concept {{id: $concept_id}})
                    MERGE (mistake)-[:{relationship}]->(concept)
                    """,
                    {
                        "mistake_id": mistake["id"],
                        "concept_id": mistake[target_key],
                    },
                )

        connection.execute(
            """
            MERGE (learner:Learner {kid_id: $kid_id})
            SET learner.display_name = "Sample learner"
            """,
            {"kid_id": "kid_1"},
        )

        for concept_id, status, attempts in LEARNER_PROGRESS:
            connection.execute(
                """
                MATCH (concept:Concept {id: $concept_id})
                MERGE (state:LearnerState {
                    kid_id: $kid_id, concept_id: $concept_id
                })
                SET state.status = $status, state.attempts = $attempts
                MERGE (state)-[:TRACKS]->(concept)
                """,
                {
                    "kid_id": "kid_1",
                    "concept_id": concept_id,
                    "status": status,
                    "attempts": attempts,
                },
            )

    return DATABASE_PATH


if __name__ == "__main__":
    print(f"Seeded ConceptBlocks graph: {seed_database()}")
