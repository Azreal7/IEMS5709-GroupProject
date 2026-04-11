import json
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from game.engine import BLACK, RED, create_game_state, legal_moves
from game.llm import choose_ai_move
from game.models import GameSession
from game.rag import load_index, retrieve


class RagTests(TestCase):
    def write_knowledge(self, directory):
        knowledge_dir = Path(directory) / "knowledge"
        knowledge_dir.mkdir(parents=True, exist_ok=True)
        (knowledge_dir / "manual.json").write_text(
            json.dumps(
                [
                    {
                        "id": "rook-file",
                        "title": "占住要道",
                        "category": "残局技巧",
                        "tags": ["控将", "车"],
                        "content": "车类残局要先控制要道，再逐步压缩对方将位。",
                    },
                    {
                        "id": "material",
                        "title": "先保子再争先",
                        "category": "基本原则",
                        "tags": ["稳健", "交换"],
                        "content": "如果一着会被立即反吃，就不要为了表面先手贸然送子。",
                    },
                ],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return knowledge_dir

    def test_build_command_creates_index_and_retrieval_results(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            knowledge_dir = self.write_knowledge(temp_dir)
            index_dir = Path(temp_dir) / "index"
            with self.settings(
                OPENAI_API_KEY="",
                RAG_KNOWLEDGE_DIR=str(knowledge_dir),
                RAG_INDEX_DIR=str(index_dir),
            ):
                call_command("build_rag_index")
                index = load_index()
                self.assertIsNotNone(index)
                self.assertEqual(index["document_count"], 2)
                results = retrieve("如果一着会被立即反吃，就不要为了表面先手贸然送子。", top_k=2)
                self.assertGreaterEqual(len(results), 1)
                self.assertIn("先保子再争先", [item["title"] for item in results])

    def test_choose_ai_move_degrades_without_index(self):
        state = create_game_state("standard")
        moves = legal_moves(state["board"], BLACK)
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.settings(
                OPENAI_API_KEY="",
                RAG_KNOWLEDGE_DIR=str(Path(temp_dir) / "missing"),
                RAG_INDEX_DIR=str(Path(temp_dir) / "index"),
            ):
                move, reason, references = choose_ai_move(state["board"], moves, [])
                self.assertIsNotNone(move)
                self.assertIn("fallback", reason)
                self.assertEqual(references, [])

    def test_coach_endpoint_returns_summary_and_references(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            knowledge_dir = self.write_knowledge(temp_dir)
            index_dir = Path(temp_dir) / "index"
            state = create_game_state("standard")
            game = GameSession.objects.create(
                board=state["board"],
                turn=RED,
                status=state["status"],
                winner=state["winner"],
                history=[],
            )
            with self.settings(
                OPENAI_API_KEY="",
                RAG_KNOWLEDGE_DIR=str(knowledge_dir),
                RAG_INDEX_DIR=str(index_dir),
            ):
                call_command("build_rag_index")
                response = self.client.post(f"/api/games/{game.id}/coach/")
                self.assertEqual(response.status_code, 200)
                payload = response.json()
                self.assertIn("summary", payload)
                self.assertIn("tips", payload)
                self.assertIn("references", payload)
                self.assertGreaterEqual(len(payload["references"]), 1)
