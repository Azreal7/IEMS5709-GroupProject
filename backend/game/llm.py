import json
import logging

from django.conf import settings
from openai import APIStatusError, OpenAI

from .rag import reference_titles, render_context, retrieve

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

COACH_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "summary": {"type": "string"},
        "tips": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": ["summary", "tips"],
}


def choose_ai_move(board, legal_moves, history=None):
    if not legal_moves:
        return None, "黑方没有合法走法", []
    rag_chunks = retrieve(build_retrieval_query(board, legal_moves, history or []))
    rag_context = render_context(rag_chunks)
    rag_refs = reference_titles(rag_chunks)
    if not settings.OPENAI_API_KEY:
        return fallback_move(legal_moves), local_reason(legal_moves, rag_refs), rag_refs

    prompt = build_prompt(board, legal_moves, rag_context)
    for attempt in range(3):
        try:
            result = call_llm(prompt)
            move = move_by_id(legal_moves, result.get("move_id", ""))
            if move:
                return move, safe_reason(move, result.get("reason", "LLM 选择合法走法")), rag_refs
            logger.warning("LLM returned illegal move_id on attempt %s: %s", attempt + 1, result)
        except Exception as exc:
            logger.warning("LLM move attempt %s failed after all API modes: %s", attempt + 1, describe_error(exc))

    return fallback_move(legal_moves), local_reason(legal_moves, rag_refs), rag_refs


def coach_position(board, legal_moves, history=None):
    history = history or []
    rag_chunks = retrieve(build_retrieval_query(board, legal_moves, history))
    references = reference_titles(rag_chunks)
    rag_context = render_context(rag_chunks)
    latest = history[-1] if history else None

    if not settings.OPENAI_API_KEY:
        return local_coaching(board, legal_moves, latest, rag_chunks)

    prompt = build_coach_prompt(board, legal_moves, latest, rag_context)
    for attempt in range(2):
        try:
            result = call_llm(
                prompt,
                schema=COACH_SCHEMA,
                schema_name="xiangqi_coach",
                system_text="你是中国象棋残局教练。你要根据局面和检索到的知识给出简短、具体、能落到当前棋局的讲解。",
            )
            summary = (result.get("summary") or "").strip()
            tips = [item.strip() for item in result.get("tips", []) if item.strip()]
            if summary:
                return {
                    "summary": summary,
                    "tips": tips[:3],
                    "references": references,
                }
        except Exception as exc:
            logger.warning("LLM coach attempt %s failed: %s", attempt + 1, describe_error(exc))

    return local_coaching(board, legal_moves, latest, rag_chunks)


def call_llm(prompt, schema=MOVE_SCHEMA, schema_name="xiangqi_move", system_text=None):
    try:
        return call_responses_api(prompt, schema=schema, schema_name=schema_name, system_text=system_text)
    except Exception as exc:
        logger.warning("Responses API failed, trying Chat Completions fallback: %s", describe_error(exc))
        return call_chat_completions_api(prompt, schema=schema, system_text=system_text)


def call_responses_api(prompt, schema, schema_name, system_text):
    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL or None,
    )
    response = client.responses.create(
        model=settings.OPENAI_MODEL,
        input=[
            {
                "role": "system",
                "content": system_text or "你是中国象棋黑方 AI。你只能从用户给出的 legal_moves 中选择一步。",
            },
            {"role": "user", "content": prompt},
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": schema_name,
                "schema": schema,
                "strict": True,
            }
        },
    )
    text = getattr(response, "output_text", "")
    if not text:
        text = response.output[0].content[0].text
    return json.loads(text)


def call_chat_completions_api(prompt, schema, system_text):
    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL or None,
    )
    if schema is MOVE_SCHEMA:
        fallback_instruction = "只输出 JSON：{\"move_id\":\"...\",\"reason\":\"...\"}。"
    else:
        fallback_instruction = "只输出 JSON：{\"summary\":\"...\",\"tips\":[\"...\",\"...\"]}。"
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    (system_text or "你是中国象棋黑方 AI。你只能从用户给出的 legal_moves 中选择一步。")
                    + fallback_instruction
                ),
            },
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content or "{}")


def build_prompt(board, legal_moves, rag_context=""):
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
        f"retrieved_knowledge = {rag_context or '无'}\n\n"
        f"board = {json.dumps(compact_board, ensure_ascii=False)}\n\n"
        f"legal_moves = {json.dumps(compact_moves, ensure_ascii=False)}"
    )


def build_coach_prompt(board, legal_moves, latest, rag_context):
    compact_board = [
        {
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
            "notation": move["notation"],
            "piece": move["piece"]["label"],
            "to": move["to"],
            "captured": move["captured"]["label"] if move["captured"] else None,
            "gives_check": move.get("givesCheck", False),
            "score_hint": move.get("scoreHint", 0),
        }
        for move in legal_moves[:12]
    ]
    latest_text = "暂无最近一步"
    if latest:
        latest_text = f"{latest['color']}方走了{latest['move']['notation']}，说明：{latest.get('reason') or '无'}"
    return (
        "你要给玩家做残局教学讲解。输出一个 summary 和最多 3 条 tips。\n"
        "summary 要点出当前局面的主要技巧主题；tips 要具体，最好能落到当前一步、子力协同或风险控制。\n"
        "不要杜撰胜负结论，不要脱离给定局面泛泛谈理论。\n\n"
        f"retrieved_knowledge = {rag_context or '无'}\n\n"
        f"latest_move = {latest_text}\n\n"
        f"board = {json.dumps(compact_board, ensure_ascii=False)}\n\n"
        f"candidate_moves = {json.dumps(compact_moves, ensure_ascii=False)}"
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


def build_retrieval_query(board, legal_moves, history):
    piece_summary = ",".join(f"{piece['color']}-{piece['type']}" for piece in board)
    move_summary = "；".join(
        f"{move['notation']}|将军={move.get('givesCheck', False)}|净交换={move.get('netTrade', 0)}"
        for move in legal_moves[:8]
    )
    history_summary = "；".join(
        f"{item['color']}:{item['move']['notation']}" for item in history[-4:]
    )
    return (
        "中国象棋残局技巧检索\n"
        f"棋子分布：{piece_summary}\n"
        f"候选步：{move_summary}\n"
        f"最近走法：{history_summary or '无'}"
    )


def local_reason(legal_moves, rag_refs):
    move = fallback_move(legal_moves)
    if move.get("captured") and move.get("netTrade", 0) > 0:
        base = f"本地 fallback 选择 {move['notation']}，争取有利交换。"
    elif move.get("givesCheck", False):
        base = f"本地 fallback 选择 {move['notation']}，在不明显亏损的前提下保持先手。"
    else:
        base = f"本地 fallback 选择 {move['notation']}，优先稳健保子。"
    if rag_refs:
        return f"{base} 参考知识：{rag_refs[0]}。"
    return base


def local_coaching(board, legal_moves, latest, rag_chunks):
    references = reference_titles(rag_chunks)
    safe_moves = [move for move in legal_moves if not move.get("isLikelyBadTrade", False)]
    summary = "当前局面应优先稳住子力，再寻找连续先手。"
    if latest:
        summary = f"最近一步是{latest['move']['notation']}，接下来应围绕子力协同和风险控制继续组织。"
    if references:
        summary = f"{summary} 可参考：{'、'.join(references[:2])}。"

    tips = []
    if safe_moves:
        tips.append("优先选择不容易被立即反吃的着法，先把净亏损步排除。")
    if any(move.get("givesCheck", False) for move in legal_moves):
        tips.append("若能在不亏子的前提下将军，再考虑用将军逼缩对方将位。")
    if references:
        tips.append(f"结合知识库主题“{references[0]}”观察当前局面的控将、协同或卡位机会。")

    return {
        "summary": summary,
        "tips": tips[:3],
        "references": references,
    }
