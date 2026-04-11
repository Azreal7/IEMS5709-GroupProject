from django.test import TestCase

from game.engine import BLACK, ENDGAME_PRESETS, RED, apply_checked_move, in_check, initial_board, legal_moves
from game.llm import fallback_move, safe_reason


class EngineTests(TestCase):
    def test_initial_red_has_legal_moves(self):
        self.assertGreater(len(legal_moves(initial_board(), RED)), 0)

    def test_horse_leg_blocks_initial_horse(self):
        board = initial_board()
        board.append(
            {
                "id": "test-blocker",
                "color": RED,
                "type": "soldier",
                "label": "兵",
                "row": 8,
                "col": 1,
            }
        )
        with self.assertRaises(ValueError):
            apply_checked_move(board, RED, {"row": 9, "col": 1}, {"row": 7, "col": 0})

    def test_soldier_moves_forward(self):
        board, move = apply_checked_move(initial_board(), RED, {"row": 6, "col": 0}, {"row": 5, "col": 0})
        self.assertEqual(move["to"], {"row": 5, "col": 0})
        self.assertTrue(any(piece["id"] == "r-soldier-0" and piece["row"] == 5 for piece in board))

    def test_black_has_legal_moves(self):
        self.assertGreater(len(legal_moves(initial_board(), BLACK)), 0)

    def test_black_cannon_capture_horse_is_not_check_when_two_pieces_block_rank(self):
        moves = legal_moves(initial_board(), BLACK)
        move = next(
            item
            for item in moves
            if item["piece"]["id"] == "b-cannon-left" and item["to"] == {"row": 9, "col": 1}
        )
        self.assertEqual(move["captured"]["id"], "r-horse-left")
        self.assertFalse(move["givesCheck"])

    def test_black_cannon_capture_horse_is_bad_trade_when_rook_recaptures(self):
        moves = legal_moves(initial_board(), BLACK)
        move = next(
            item
            for item in moves
            if item["piece"]["id"] == "b-cannon-left" and item["to"] == {"row": 9, "col": 1}
        )

        self.assertTrue(move["canBeRecaptured"])
        self.assertEqual(move["bestRecapture"]["piece"]["id"], "r-rook-left")
        self.assertEqual(move["capturedValue"], 40)
        self.assertEqual(move["recaptureLoss"], 45)
        self.assertEqual(move["netTrade"], -5)
        self.assertTrue(move["isLikelyBadTrade"])
        self.assertLessEqual(move["scoreHint"], 0)

    def test_fallback_does_not_choose_bad_cannon_horse_trade(self):
        moves = legal_moves(initial_board(), BLACK)
        move = fallback_move(moves)

        self.assertNotEqual(move["id"], "b-cannon-left:2,1->9,1")

    def test_safe_reason_rewrites_false_material_gain_claim(self):
        moves = legal_moves(initial_board(), BLACK)
        move = next(
            item
            for item in moves
            if item["piece"]["id"] == "b-cannon-left" and item["to"] == {"row": 9, "col": 1}
        )

        reason = safe_reason(move, "吃掉红马，净赚子力。")

        self.assertIn("净交换不占优", reason)
        self.assertIn("反吃", reason)

    def test_endgame_presets_start_from_legal_positions(self):
        for preset in ENDGAME_PRESETS.values():
            with self.subTest(preset=preset["id"]):
                self.assertFalse(in_check(preset["board"], RED))
                self.assertFalse(in_check(preset["board"], BLACK))
                self.assertGreater(len(legal_moves(preset["board"], RED)), 0)
                self.assertGreater(len(legal_moves(preset["board"], BLACK)), 0)
