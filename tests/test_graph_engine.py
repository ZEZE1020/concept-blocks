import tempfile
import unittest
from pathlib import Path

import graph_engine
import seed


class GraphEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.original_graph_path = graph_engine.DATABASE_PATH
        cls.original_seed_path = seed.DATABASE_PATH
        test_database = Path(cls.temp_dir.name) / "conceptblocks.rl"
        graph_engine.DATABASE_PATH = test_database
        seed.DATABASE_PATH = test_database
        seed.seed_database()

    @classmethod
    def tearDownClass(cls) -> None:
        graph_engine.DATABASE_PATH = cls.original_graph_path
        seed.DATABASE_PATH = cls.original_seed_path
        cls.temp_dir.cleanup()

    def test_challenge_surface_uses_supported_components_without_answer_key(self) -> None:
        surface = graph_engine.get_challenge_ui("pet-mood-decision", "test_kid")

        self.assertEqual(surface["version"], "conceptblocks.ui.v1")
        self.assertEqual(
            [component["type"] for component in surface["components"]],
            ["Hero", "Prompt", "ChoiceGroup", "HintCard", "ConceptTrail", "Reward"],
        )
        self.assertNotIn("answer_id", surface["challenge"])
        self.assertNotIn("answer_id", surface["components"][2]["props"])

    def test_challenge_answer_persists_attempt_and_completion(self) -> None:
        wrong = graph_engine.submit_challenge_answer(
            "test_kid", "pet-mood-decision", "variables"
        )
        correct = graph_engine.submit_challenge_answer(
            "test_kid", "pet-mood-decision", "conditionals"
        )

        self.assertFalse(wrong["correct"])
        self.assertEqual(wrong["attempts"], 1)
        self.assertTrue(correct["completed"])
        self.assertEqual(correct["attempts"], 2)
        learner_challenge = next(
            challenge
            for challenge in graph_engine.list_challenges("test_kid")
            if challenge["id"] == "pet-mood-decision"
        )
        self.assertTrue(learner_challenge["completed"])

    def test_concept_surface_includes_transitive_prerequisites(self) -> None:
        result = graph_engine.explore_concept("loops", "test_kid")

        self.assertEqual(
            {concept["id"] for concept in result["prerequisites"]},
            {"variables", "data-types", "booleans", "conditionals"},
        )

    def test_mistake_trace_connects_its_concept_to_projects_and_challenges(self) -> None:
        result = graph_engine.diagnose_mistake("equals-vs-compare")

        self.assertIn(
            {
                "id": "pet-mood-meter",
                "title": "Pet Mood Meter",
                "theme": "A playful pet that reacts to how it feels.",
                "role": "core",
                "concept_id": "conditionals",
                "concept_name": "Conditionals (If/Else)",
            },
            result["connected_projects"],
        )
        self.assertIn(
            {
                "id": "pet-mood-decision",
                "title": "The Pet Mood Decision",
                "difficulty": "Trail starter",
                "concept_id": "conditionals",
                "concept_name": "Conditionals (If/Else)",
            },
            result["connected_challenges"],
        )

    def test_answer_must_be_one_of_the_challenge_choices(self) -> None:
        with self.assertRaisesRegex(ValueError, "answer cards"):
            graph_engine.submit_challenge_answer(
                "test_kid", "pet-mood-decision", "made-up-answer"
            )


if __name__ == "__main__":
    unittest.main()
