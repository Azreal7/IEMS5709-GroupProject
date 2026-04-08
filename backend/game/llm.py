import json
import logging

from django.conf import settings
from openai import OpenAI

logger = logging.getLogger(__name__)


MOVE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "move_id": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["move_id", "reason"],
}


def choose_ai_move(board, legal_moves):
    if not legal_moves:
        return None, "黑方没有合法走法"
    if not settings.OPENAI_API_KEY:
        return fallback_move(legal_moves), "未配置 OPENAI_API_KEY，使用本地 fallback"

    prompt = build_prompt(board, legal_moves)
    for attempt in range(3):
        try:
            result = call_responses_api(prompt)
            move = move_by_id(legal_moves, result.get("move_id", ""))
            if move:
                return move, result.get("reason", "LLM 选择合法走法")
            logger.warning("LLM returned illegal move_id on attempt %s: %s", attempt + 1, result)
        except Exception as exc:
            logger.warning("LLM move attempt %s failed: %s", attempt + 1, exc)
            if settings.OPENAI_BASE_URL:
                try:
                    result = call_chat_completions_api(prompt)
                    move = move_by_id(legal_moves, result.get("move_id", ""))
                    if move:
                        return move, result.get("reason", "兼容接口选择合法走法")
                    logger.warning("Chat fallback returned illegal move_id on attempt %s: %s", attempt + 1, result)
                except Exception as chat_exc:
                    logger.warning("Chat fallback attempt %s failed: %s", attempt + 1, chat_exc)

    return fallback_move(legal_moves), "LLM 未返回合法走法，使用本地 fallback"


def call_responses_api(prompt):
    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL or None,
    )
    response = client.responses.create(
        model=settings.OPENAI_MODEL,
        input=[
            {
                "role": "system",
                "content": "你是中国象棋黑方 AI。你只能从用户给出的 legal_moves 中选择一步。",
            },
            {"role": "user", "content": prompt},
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "xiangqi_move",
                "schema": MOVE_SCHEMA,
                "strict": True,
            }
        },
    )
    text = getattr(response, "output_text", "")
    if not text:
        text = response.output[0].content[0].text
    return json.loads(text)


def call_chat_completions_api(prompt):
    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
    )
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "你是中国象棋黑方 AI。你只能从用户给出的 legal_moves 中选择一步。"
                    "只输出 JSON：{\"move_id\":\"...\",\"reason\":\"...\"}。"
                ),
            },
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content or "{}")


def build_prompt(board, legal_moves):
    compact_board = [
        {
            "id": piece["id"],
            "piece": piece["label"],
            "color": piece["color"],
            "type": piece["type"],
            "row": piece["row"],
            "col": piece["col"],
        }
        for piece in board
    ]
    compact_moves = [
        {
            "move_id": move["id"],
            "piece": move["piece"]["label"],
            "from": move["from"],
            "to": move["to"],
            "captured": move["captured"]["label"] if move["captured"] else None,
            "notation": move["notation"],
            "score_hint": move["scoreHint"],
        }
        for move in legal_moves
    ]
    return (
        "现在轮到黑方走棋。棋盘坐标为 row 0-9、col 0-8，黑方在 row 较小的一侧。\n"
        "必须只选择 legal_moves 中存在的 move_id，不要发明坐标，不要输出额外字段。\n"
        "策略优先级：避免被将死，能将军优先，能吃高价值子优先，改善车马炮位置，其次推进卒。\n"
        "请返回符合 schema 的 JSON。\n\n"
        f"board = {json.dumps(compact_board, ensure_ascii=False)}\n\n"
        f"legal_moves = {json.dumps(compact_moves, ensure_ascii=False)}"
    )


def fallback_move(legal_moves):
    return sorted(legal_moves, key=lambda move: (move.get("scoreHint", 0), move["id"]), reverse=True)[0]


def move_by_id(legal_moves, move_id):
    return next((move for move in legal_moves if move["id"] == move_id), None)
