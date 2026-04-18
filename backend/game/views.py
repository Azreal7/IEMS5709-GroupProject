import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .engine import (
    BLACK,
    RED,
    InvalidMove,
    apply_checked_move,
    apply_move,
    create_game_state,
    initial_board,
    legal_moves,
    list_presets,
    other,
    serialize_game,
    status_after_move,
)
from .llm import choose_ai_move, coach_position
from .models import GameSession


@csrf_exempt
@require_http_methods(["POST"])
def create_game(request):
    payload = read_json(request)
    state = create_game_state(payload.get("preset", "standard"))
    game = GameSession.objects.create(
        board=state["board"],
        turn=state["turn"],
        status=state["status"],
        winner=state["winner"],
        history=state["history"],
    )
    return JsonResponse(serialize_game(game), status=201)


@require_http_methods(["GET"])
def get_presets(request):
    return JsonResponse({"presets": list_presets()})


@require_http_methods(["GET"])
def get_game(request, game_id):
    game = get_session(game_id)
    return JsonResponse(serialize_game(game))


@csrf_exempt
@require_http_methods(["POST"])
def player_move(request, game_id):
    game = get_session(game_id)
    if game.status != "playing":
        return error("棋局已经结束", 400)
    if game.turn != RED:
        return error("当前不是红方回合", 400)
    payload = read_json(request)
    try:
        board, move = apply_checked_move(game.board, RED, payload.get("from", {}), payload.get("to", {}))
    except InvalidMove as exc:
        return error(str(exc), 400)

    game.board = board
    game.turn = BLACK
    game.status, game.winner = status_after_move(game.board, game.turn)
    append_history(game, move, RED, "human", "")
    game.save()
    return JsonResponse({"game": serialize_game(game), "move": move})


@csrf_exempt
@require_http_methods(["POST"])
def ai_move(request, game_id):
    game = get_session(game_id)
    if game.status != "playing":
        return error("棋局已经结束", 400)
    if game.turn != BLACK:
        return error("当前不是黑方回合", 400)

    moves = legal_moves(game.board, BLACK)
    move, reason, rag_references = choose_ai_move(game.board, moves, game.history)
    if not move:
        game.status = "ended"
        game.winner = RED
        game.save()
        return JsonResponse({"game": serialize_game(game), "reason": reason, "ragReferences": rag_references})

    game.board = apply_move(game.board, move)
    game.turn = other(BLACK)
    game.status, game.winner = status_after_move(game.board, game.turn)
    append_history(game, move, BLACK, "ai", reason)
    game.save()
    return JsonResponse({"game": serialize_game(game), "move": move, "reason": reason, "ragReferences": rag_references})


@csrf_exempt
@require_http_methods(["POST"])
def coach_game(request, game_id):
    game = get_session(game_id)
    tips = coach_position(game.board, legal_moves(game.board, game.turn), game.history)
    return JsonResponse(tips)


@csrf_exempt
@require_http_methods(["POST"])
def undo_round(request, game_id):
    game = get_session(game_id)
    if len(game.history) < 1:
        return error("没有可以撤销的走法", 400)
    history = list(game.history)
    steps = 2 if len(history) >= 2 and history[-1]["actor"] == "ai" else 1
    for _ in range(steps):
        history.pop()
    rebuilt = initial_board()
    turn = RED
    status = "playing"
    winner = ""
    for item in history:
        rebuilt = apply_move(rebuilt, item["move"])
        turn = other(item["color"])
        status, winner = status_after_move(rebuilt, turn)
    game.board = rebuilt
    game.turn = turn
    game.status = status
    game.winner = winner
    game.history = history
    game.save()
    return JsonResponse(serialize_game(game))


def append_history(game, move, color, actor, reason):
    game.history = list(game.history) + [
        {
            "color": color,
            "actor": actor,
            "move": move,
            "reason": reason,
        }
    ]


def read_json(request):
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except json.JSONDecodeError:
        return {}


def get_session(game_id):
    return GameSession.objects.get(id=game_id)


def error(message, status):
    return JsonResponse({"error": message}, status=status)
