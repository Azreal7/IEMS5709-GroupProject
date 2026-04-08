from django.test import TestCase

from game.engine import BLACK, RED, apply_checked_move, initial_board, legal_moves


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
