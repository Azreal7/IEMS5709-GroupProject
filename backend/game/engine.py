from copy import deepcopy

BOARD_ROWS = 10
BOARD_COLS = 9
RED = "red"
BLACK = "black"
PIECE_LABELS = {
    "king": {"red": "帅", "black": "将"},
    "advisor": {"red": "仕", "black": "士"},
    "elephant": {"red": "相", "black": "象"},
    "horse": {"red": "马", "black": "马"},
    "rook": {"red": "车", "black": "车"},
    "cannon": {"red": "炮", "black": "炮"},
    "soldier": {"red": "兵", "black": "卒"},
}
PIECE_VALUES = {
    "king": 10000,
    "rook": 90,
    "cannon": 45,
    "horse": 40,
    "advisor": 20,
    "elephant": 20,
    "soldier": 10,
}


class InvalidMove(ValueError):
    pass


def initial_board():
    pieces = []

    def add(color, kind, row, col, suffix):
        pieces.append(
            {
                "id": f"{color[0]}-{kind}-{suffix}",
                "color": color,
                "type": kind,
                "label": PIECE_LABELS[kind][color],
                "row": row,
                "col": col,
            }
        )

    for color, back_row, soldier_row, cannon_row in (
        (BLACK, 0, 3, 2),
        (RED, 9, 6, 7),
    ):
        add(color, "rook", back_row, 0, "left")
        add(color, "horse", back_row, 1, "left")
        add(color, "elephant", back_row, 2, "left")
        add(color, "advisor", back_row, 3, "left")
        add(color, "king", back_row, 4, "main")
        add(color, "advisor", back_row, 5, "right")
        add(color, "elephant", back_row, 6, "right")
        add(color, "horse", back_row, 7, "right")
        add(color, "rook", back_row, 8, "right")
        add(color, "cannon", cannon_row, 1, "left")
        add(color, "cannon", cannon_row, 7, "right")
        for index, col in enumerate((0, 2, 4, 6, 8)):
            add(color, "soldier", soldier_row, col, str(index))

    return pieces


def preset_piece(color, kind, row, col, suffix):
    return {
        "id": f"{color[0]}-{kind}-{suffix}",
        "color": color,
        "type": kind,
        "label": PIECE_LABELS[kind][color],
        "row": row,
        "col": col,
    }


ENDGAME_PRESETS = {
    "standard": {
        "id": "standard",
        "name": "标准开局",
        "difficulty": "普通",
        "description": "完整开局，红方先手，适合常规对局。",
        "board": initial_board(),
        "turn": RED,
    },
    "rook-break-guards": {
        "id": "rook-break-guards",
        "name": "单车例胜双士",
        "difficulty": "简单",
        "description": "教材常见基本型，红方单车对黑方双士，练习控将与占位。",
        "board": [
            preset_piece(BLACK, "king", 0, 4, "main"),
            preset_piece(BLACK, "advisor", 0, 3, "left"),
            preset_piece(BLACK, "advisor", 0, 5, "right"),
            preset_piece(RED, "king", 9, 3, "main"),
            preset_piece(RED, "rook", 5, 3, "main"),
        ],
        "turn": RED,
    },
    "rook-pawn-edge": {
        "id": "rook-pawn-edge",
        "name": "车兵巧胜炮士象",
        "difficulty": "简单",
        "description": "教材型优势残局，红方车兵对黑方炮、士、双象，适合练习推进与牵制。",
        "board": [
            preset_piece(BLACK, "king", 0, 4, "main"),
            preset_piece(BLACK, "advisor", 0, 5, "right"),
            preset_piece(BLACK, "elephant", 2, 2, "left"),
            preset_piece(BLACK, "elephant", 2, 6, "right"),
            preset_piece(BLACK, "cannon", 2, 4, "main"),
            preset_piece(RED, "king", 9, 3, "main"),
            preset_piece(RED, "rook", 5, 2, "main"),
            preset_piece(RED, "soldier", 4, 4, "main"),
        ],
        "turn": RED,
    },
    "horse-cannon-net": {
        "id": "horse-cannon-net",
        "name": "马炮例胜士象全",
        "difficulty": "普通",
        "description": "教材常见攻杀型残局，红方马炮对黑方士象全，强调配合与卡位。",
        "board": [
            preset_piece(BLACK, "king", 0, 4, "main"),
            preset_piece(BLACK, "advisor", 0, 3, "left"),
            preset_piece(BLACK, "advisor", 0, 5, "right"),
            preset_piece(BLACK, "elephant", 2, 2, "left"),
            preset_piece(BLACK, "elephant", 2, 6, "right"),
            preset_piece(RED, "king", 9, 3, "main"),
            preset_piece(RED, "horse", 6, 3, "main"),
            preset_piece(RED, "cannon", 7, 5, "main"),
        ],
        "turn": RED,
    },
    "double-soldier-river": {
        "id": "double-soldier-river",
        "name": "双兵巧胜双士",
        "difficulty": "普通",
        "description": "教材基本型，红方双兵对黑方双士，重点在于兵形协同与限制将位。",
        "board": [
            preset_piece(BLACK, "king", 0, 4, "main"),
            preset_piece(BLACK, "advisor", 0, 3, "left"),
            preset_piece(BLACK, "advisor", 0, 5, "right"),
            preset_piece(RED, "king", 9, 3, "main"),
            preset_piece(RED, "soldier", 4, 4, "left"),
            preset_piece(RED, "soldier", 4, 6, "right"),
        ],
        "turn": RED,
    },
    "rook-horse-cold": {
        "id": "rook-horse-cold",
        "name": "炮仕例胜双士",
        "difficulty": "困难",
        "description": "传统教材中的细腻胜法，红方炮双仕对黑方双士，重在冷着与等着手法。",
        "board": [
            preset_piece(BLACK, "king", 0, 4, "main"),
            preset_piece(BLACK, "advisor", 0, 3, "left"),
            preset_piece(BLACK, "advisor", 0, 5, "right"),
            preset_piece(RED, "king", 9, 4, "main"),
            preset_piece(RED, "advisor", 9, 3, "left"),
            preset_piece(RED, "advisor", 9, 5, "right"),
            preset_piece(RED, "cannon", 7, 4, "main"),
        ],
        "turn": RED,
    },
}


def create_game_state(preset_id="standard"):
    preset = ENDGAME_PRESETS.get(preset_id) or ENDGAME_PRESETS["standard"]
    return {
        "board": deepcopy(preset["board"]),
        "turn": preset["turn"],
        "status": "playing",
        "winner": "",
        "history": [],
        "preset": {
            "id": preset["id"],
            "name": preset["name"],
            "difficulty": preset["difficulty"],
            "description": preset["description"],
        },
    }


def list_presets():
    return [
        {
            "id": preset["id"],
            "name": preset["name"],
            "difficulty": preset["difficulty"],
            "description": preset["description"],
        }
        for preset in ENDGAME_PRESETS.values()
    ]


def serialize_game(game):
    return {
        "id": game.id,
        "board": game.board,
        "turn": game.turn,
        "status": game.status,
        "winner": game.winner or None,
        "history": game.history,
        "legalMoves": legal_moves(game.board, game.turn) if game.status == "playing" else [],
    }


def legal_moves(board, color):
    return _legal_moves(board, color, include_tactics=True)


def _legal_moves(board, color, include_tactics):
    moves = []
    for piece in [p for p in board if p["color"] == color]:
        for row, col in pseudo_targets(board, piece):
            target = piece_at(board, row, col)
            move = build_move(board, piece, row, col, target)
            next_board = apply_move(board, move)
            if not in_check(next_board, color):
                move["givesCheck"] = in_check(next_board, other(color))
                if include_tactics:
                    add_tactical_metadata(next_board, move)
                moves.append(move)
    return moves


def apply_checked_move(board, color, from_pos, to_pos):
    if not in_bounds(from_pos["row"], from_pos["col"]) or not in_bounds(to_pos["row"], to_pos["col"]):
        raise InvalidMove("坐标超出棋盘范围")
    source = piece_at(board, from_pos["row"], from_pos["col"])
    if not source:
        raise InvalidMove("起点没有棋子")
    if source["color"] != color:
        raise InvalidMove("不能移动对方棋子")
    candidates = legal_moves(board, color)
    for move in candidates:
        if (
            move["from"]["row"] == from_pos["row"]
            and move["from"]["col"] == from_pos["col"]
            and move["to"]["row"] == to_pos["row"]
            and move["to"]["col"] == to_pos["col"]
        ):
            return apply_move(board, move), move
    raise InvalidMove("这一步不符合中国象棋规则")


def apply_move(board, move):
    next_board = deepcopy(board)
    moving = next(p for p in next_board if p["id"] == move["piece"]["id"])
    captured_id = move["captured"]["id"] if move.get("captured") else None
    if captured_id:
        next_board = [p for p in next_board if p["id"] != captured_id]
        moving = next(p for p in next_board if p["id"] == move["piece"]["id"])
    moving["row"] = move["to"]["row"]
    moving["col"] = move["to"]["col"]
    return next_board


def status_after_move(board, next_turn):
    red_king = find_king(board, RED)
    black_king = find_king(board, BLACK)
    if not red_king:
        return "ended", BLACK
    if not black_king:
        return "ended", RED
    if not legal_moves(board, next_turn):
        return "ended", other(next_turn)
    return "playing", ""


def build_move(board, piece, row, col, target=None):
    captured = target if target and target["color"] != piece["color"] else None
    move_id = f"{piece['id']}:{piece['row']},{piece['col']}->{row},{col}"
    return {
        "id": move_id,
        "piece": public_piece(piece),
        "from": {"row": piece["row"], "col": piece["col"]},
        "to": {"row": row, "col": col},
        "captured": public_piece(captured) if captured else None,
        "notation": notation(piece, row, col, captured),
        "scoreHint": move_score(piece, row, col, captured),
        "capturedValue": piece_value(captured),
        "movingValue": piece_value(piece),
        "canBeRecaptured": False,
        "recaptureLoss": 0,
        "netTrade": piece_value(captured),
        "isLikelyBadTrade": False,
        "bestRecapture": None,
    }


def add_tactical_metadata(next_board, move):
    moved_piece = piece_at(next_board, move["to"]["row"], move["to"]["col"])
    if not moved_piece:
        return
    recaptures = [
        reply
        for reply in _legal_moves(next_board, other(moved_piece["color"]), include_tactics=False)
        if reply.get("captured") and reply["captured"]["id"] == moved_piece["id"]
    ]
    captured_value = move["capturedValue"]
    moving_value = move["movingValue"]
    best_recapture = sorted(recaptures, key=lambda reply: (reply["piece"]["id"], reply["id"]))[0] if recaptures else None
    can_be_recaptured = bool(best_recapture)
    net_trade = captured_value - moving_value if can_be_recaptured else captured_value
    is_bad_trade = can_be_recaptured and net_trade <= 0 and not move.get("givesCheck", False)

    move["canBeRecaptured"] = can_be_recaptured
    move["recaptureLoss"] = moving_value if can_be_recaptured else 0
    move["netTrade"] = net_trade
    move["isLikelyBadTrade"] = is_bad_trade
    move["bestRecapture"] = summarize_recapture(best_recapture) if best_recapture else None
    move["scoreHint"] = tactical_score(move)


def pseudo_targets(board, piece):
    kind = piece["type"]
    row = piece["row"]
    col = piece["col"]
    if kind == "rook":
        return line_targets(board, piece, cannon=False)
    if kind == "cannon":
        return line_targets(board, piece, cannon=True)
    if kind == "horse":
        return horse_targets(board, piece)
    if kind == "elephant":
        return elephant_targets(board, piece)
    if kind == "advisor":
        return advisor_targets(board, piece)
    if kind == "king":
        return king_targets(board, piece)
    if kind == "soldier":
        direction = -1 if piece["color"] == RED else 1
        targets = [(row + direction, col)]
        crossed = row <= 4 if piece["color"] == RED else row >= 5
        if crossed:
            targets.extend([(row, col - 1), (row, col + 1)])
        return filter_open_targets(board, piece, targets)
    return []


def line_targets(board, piece, cannon=False):
    targets = []
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        row = piece["row"] + dr
        col = piece["col"] + dc
        jumped = False
        while in_bounds(row, col):
            target = piece_at(board, row, col)
            if not cannon:
                if not target:
                    targets.append((row, col))
                else:
                    if target["color"] != piece["color"]:
                        targets.append((row, col))
                    break
            else:
                if not jumped:
                    if target:
                        jumped = True
                    else:
                        targets.append((row, col))
                elif target:
                    if target["color"] != piece["color"]:
                        targets.append((row, col))
                    break
            row += dr
            col += dc
    return targets


def horse_targets(board, piece):
    specs = (
        (-2, -1, -1, 0),
        (-2, 1, -1, 0),
        (2, -1, 1, 0),
        (2, 1, 1, 0),
        (-1, -2, 0, -1),
        (1, -2, 0, -1),
        (-1, 2, 0, 1),
        (1, 2, 0, 1),
    )
    targets = []
    for dr, dc, leg_dr, leg_dc in specs:
        if piece_at(board, piece["row"] + leg_dr, piece["col"] + leg_dc):
            continue
        targets.append((piece["row"] + dr, piece["col"] + dc))
    return filter_open_targets(board, piece, targets)


def elephant_targets(board, piece):
    targets = []
    for dr, dc in ((-2, -2), (-2, 2), (2, -2), (2, 2)):
        row = piece["row"] + dr
        col = piece["col"] + dc
        eye_row = piece["row"] + dr // 2
        eye_col = piece["col"] + dc // 2
        if piece_at(board, eye_row, eye_col):
            continue
        if piece["color"] == RED and row < 5:
            continue
        if piece["color"] == BLACK and row > 4:
            continue
        targets.append((row, col))
    return filter_open_targets(board, piece, targets)


def advisor_targets(board, piece):
    targets = [(piece["row"] + dr, piece["col"] + dc) for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1))]
    return [target for target in filter_open_targets(board, piece, targets) if in_palace(piece["color"], *target)]


def king_targets(board, piece):
    targets = [(piece["row"] + dr, piece["col"] + dc) for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))]
    targets = [target for target in filter_open_targets(board, piece, targets) if in_palace(piece["color"], *target)]
    enemy = find_king(board, other(piece["color"]))
    if enemy and enemy["col"] == piece["col"] and clear_file(board, piece["col"], piece["row"], enemy["row"]):
        targets.append((enemy["row"], enemy["col"]))
    return targets


def in_check(board, color):
    king = find_king(board, color)
    if not king:
        return True
    enemy_king = find_king(board, other(color))
    if enemy_king and enemy_king["col"] == king["col"] and clear_file(board, king["col"], king["row"], enemy_king["row"]):
        return True
    for enemy in [p for p in board if p["color"] == other(color) and p["type"] != "king"]:
        if (king["row"], king["col"]) in pseudo_targets(board, enemy):
            return True
    return False


def clear_file(board, col, row_a, row_b):
    start = min(row_a, row_b) + 1
    end = max(row_a, row_b)
    return not any(piece_at(board, row, col) for row in range(start, end))


def filter_open_targets(board, piece, targets):
    result = []
    for row, col in targets:
        if not in_bounds(row, col):
            continue
        target = piece_at(board, row, col)
        if not target or target["color"] != piece["color"]:
            result.append((row, col))
    return result


def in_palace(color, row, col):
    if col < 3 or col > 5:
        return False
    return 7 <= row <= 9 if color == RED else 0 <= row <= 2


def in_bounds(row, col):
    return 0 <= row < BOARD_ROWS and 0 <= col < BOARD_COLS


def piece_at(board, row, col):
    for piece in board:
        if piece["row"] == row and piece["col"] == col:
            return piece
    return None


def find_king(board, color):
    return next((p for p in board if p["color"] == color and p["type"] == "king"), None)


def other(color):
    return BLACK if color == RED else RED


def public_piece(piece):
    if not piece:
        return None
    return {
        "id": piece["id"],
        "type": piece["type"],
        "color": piece["color"],
        "label": piece["label"],
        "row": piece["row"],
        "col": piece["col"],
    }


def notation(piece, row, col, captured=None):
    action = "吃" if captured else "到"
    return f"{piece['label']}({piece['row']},{piece['col']}){action}({row},{col})"


def move_score(piece, row, col, captured):
    score = PIECE_VALUES.get(captured["type"], 0) if captured else 0
    if piece["type"] in ("horse", "rook", "cannon") and 3 <= col <= 5:
        score += 2
    if piece["type"] == "soldier":
        score += 1
    return score


def tactical_score(move):
    score = move["netTrade"]
    if move.get("isLikelyBadTrade"):
        score -= 30
    if move.get("givesCheck"):
        score += 12
    if move["piece"]["type"] in ("horse", "rook", "cannon") and 3 <= move["to"]["col"] <= 5:
        score += 2
    if move["piece"]["type"] == "soldier":
        score += 1
    return score


def piece_value(piece):
    if not piece:
        return 0
    return PIECE_VALUES.get(piece["type"], 0)


def summarize_recapture(move):
    return {
        "id": move["id"],
        "piece": move["piece"],
        "from": move["from"],
        "to": move["to"],
        "notation": move["notation"],
    }
