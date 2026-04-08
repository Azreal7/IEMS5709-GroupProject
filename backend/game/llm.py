import json
import logging

from django.conf import settings
from openai import APIStatusError, OpenAI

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
            result = call_llm(prompt)
            move = move_by_id(legal_moves, result.get("move_id", ""))
            if move:
                return move, safe_reason(move, result.get("reason", "LLM 选择合法走法"))
            logger.warning("LLM returned illegal move_id on attempt %s: %s", attempt + 1, result)
        except Exception as exc:
            logger.warning("LLM move attempt %s failed after all API modes: %s", attempt + 1, describe_error(exc))

    return fallback_move(legal_moves), "LLM 未返回合法走法，使用本地 fallback"


def call_llm(prompt):
    try:
        return call_responses_api(prompt)
    except Exception as exc:
        logger.warning("Responses API failed, trying Chat Completions fallback: %s", describe_error(exc))
        return call_chat_completions_api(prompt)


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
        base_url=settings.OPENAI_BASE_URL or None,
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
            "gives_check": move.get("givesCheck", False),
            "captured_value": move.get("capturedValue", 0),
            "moving_value": move.get("movingValue", 0),
            "can_be_recaptured": move.get("canBeRecaptured", False),
            "recapture_loss": move.get("recaptureLoss", 0),
            "net_trade": move.get("netTrade", 0),
            "is_likely_bad_trade": move.get("isLikelyBadTrade", False),
            "best_recapture": move.get("bestRecapture"),
            "notation": move["notation"],
            "score_hint": move["scoreHint"],
        }
        for move in legal_moves
    ]
    return (
        "现在轮到黑方走棋。棋盘坐标为 row 0-9、col 0-8，黑方在 row 较小的一侧。\n"
        "你必须只选择 legal_moves 中存在的 move_id，不要发明坐标，不要输出额外字段。\n"
        "你不是在写棋评，而是在黑方可选步中选最稳健、最有效的一步。\n"
        "legal_moves 里的 gives_check 是后端规则引擎计算出的唯一将军依据；只有 gives_check 为 true 才能在 reason 中说将军。\n"
        "legal_moves 里的 net_trade 是一层交换估值：吃到的棋子价值减去走后可能被立即反吃的己方棋子价值。\n"
        "如果 can_be_recaptured=true，必须认真考虑 best_recapture；如果 is_likely_bad_trade=true 或 net_trade<=0，不得说“净赚”“白赚”“赢子”“赚子”。\n"
        "\n"
        "决策规则按优先级严格执行：\n"
        "1. 如果黑方当前处于危险局面，优先避免立即被将死、被连续将军、或被大子白吃。\n"
        "2. 除非能获得明确且更大的战术收益，否则不要走 is_likely_bad_trade=true 的步。\n"
        "3. 吃子只有在 net_trade>0、明显有利交换、或形成真实战术收益时才优先；不要为了表面进攻而送子。\n"
        "4. 没有具体收益时，稳健保子、改善子力位置、保护将帅，优先于空洞进攻。\n"
        "5. 不要把“向前压”“靠近对方帅”“看起来主动”当成充分理由；如果没有实际收益，这类走法应降级。\n"
        "6. 只有在不明显亏损的前提下，才考虑将军、先手、压制和进攻。\n"
        "\n"
        "reason 必须简短、具体、基于局面事实，不能空泛。优先说明以下之一：\n"
        "- 避免被吃 / 避免失子\n"
        "- 净赚子力 / 有利交换\n"
        "- 化解危险\n"
        "- 形成真实将军（仅当 gives_check=true）\n"
        "不要使用“制造攻势”“主动进攻”“形成压力”之类空泛表述，除非 legal_moves 中有明确依据支持。\n"
        "\n"
        "如果多个候选步看起来都能进攻，优先选择更不容易被反吃、净损失更小、局面更稳的一步。\n"
        "请返回符合 schema 的 JSON。\n\n"
        f"board = {json.dumps(compact_board, ensure_ascii=False)}\n\n"
        f"legal_moves = {json.dumps(compact_moves, ensure_ascii=False)}"
    )


def fallback_move(legal_moves):
    return sorted(
        legal_moves,
        key=lambda move: (
            not move.get("isLikelyBadTrade", False),
            move.get("givesCheck", False),
            move.get("netTrade", 0),
            move.get("scoreHint", 0),
            move["id"],
        ),
        reverse=True,
    )[0]


def move_by_id(legal_moves, move_id):
    return next((move for move in legal_moves if move["id"] == move_id), None)


def safe_reason(move, reason):
    if not reason:
        return "LLM 选择合法走法"
    if not move.get("givesCheck", False) and ("将军" in reason or "照将" in reason or "将死" in reason):
        if move.get("captured"):
            return f"吃掉{move['captured']['label']}，但这步不构成将军。"
        return "选择该合法走法，但这步不构成将军。"
    if is_unearned_material_claim(move, reason):
        captured = move.get("captured")
        recapture = move.get("bestRecapture")
        if captured and recapture:
            return (
                f"吃掉{captured['label']}，但对方可立即用{recapture['piece']['label']}反吃"
                f"{move['piece']['label']}，净交换不占优。"
            )
        if captured:
            return f"吃掉{captured['label']}，但净交换不占优。"
        return "选择该合法走法，但不能视为净赚子力。"
    return reason


def is_unearned_material_claim(move, reason):
    material_claims = ("净赚", "赚子", "白赚", "赢子", "得子", "占便宜", "净收益")
    if not any(claim in reason for claim in material_claims):
        return False
    return move.get("isLikelyBadTrade", False) or move.get("netTrade", 0) <= 0


def describe_error(exc):
    if isinstance(exc, APIStatusError):
        return f"{exc.status_code} {exc.message}"
    return str(exc)
