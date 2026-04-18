import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";
const rows = Array.from({ length: 10 }, (_, index) => index);
const cols = Array.from({ length: 9 }, (_, index) => index);

type Color = "red" | "black";

type Piece = {
  id: string;
  type: string;
  color: Color;
  label: string;
  row: number;
  col: number;
};

type Move = {
  id: string;
  piece: Piece;
  from: Position;
  to: Position;
  captured: Piece | null;
  notation: string;
  scoreHint: number;
  givesCheck: boolean;
};

type Position = {
  row: number;
  col: number;
};

type HistoryItem = {
  color: Color;
  actor: "human" | "ai";
  move: Move;
  reason: string;
};

type CoachResponse = {
  summary: string;
  tips: string[];
  references: string[];
};

type Game = {
  id: number;
  board: Piece[];
  turn: Color;
  status: "playing" | "ended";
  winner: Color | null;
  history: HistoryItem[];
  legalMoves: Move[];
};

type Preset = {
  id: string;
  name: string;
  difficulty: "简单" | "普通" | "困难";
  description: string;
};

function App() {
  const [game, setGame] = useState<Game | null>(null);
  const [selected, setSelected] = useState<Piece | null>(null);
  const [message, setMessage] = useState("正在创建棋局...");
  const [busy, setBusy] = useState(false);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [selectedPreset, setSelectedPreset] = useState("standard");
  const [coach, setCoach] = useState<CoachResponse | null>(null);
  const [latestReferences, setLatestReferences] = useState<string[]>([]);

  useEffect(() => {
    void loadPresets();
    void createGame();
  }, []);

  const selectedMoves = useMemo(() => {
    if (!game || !selected) {
      return [];
    }
    return game.legalMoves.filter((move) => move.piece.id === selected.id);
  }, [game, selected]);

  async function createGame() {
    setBusy(true);
    setSelected(null);
    setCoach(null);
    setLatestReferences([]);
    try {
      const next = await request<Game>("/api/games/", {
        method: "POST",
        body: JSON.stringify({ preset: selectedPreset }),
      });
      setGame(next);
      const currentPreset = presets.find((item) => item.id === selectedPreset);
      setMessage(currentPreset ? `${currentPreset.name}已载入，红方先手。` : "红方先手。");
    } catch (error) {
      setMessage(toMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function loadPresets() {
    try {
      const result = await request<{ presets: Preset[] }>("/api/presets/", { method: "GET" });
      setPresets(result.presets);
    } catch (error) {
      setMessage(toMessage(error));
    }
  }

  async function playMove(move: Move) {
    if (!game || busy) {
      return;
    }
    setBusy(true);
    setSelected(null);
    setCoach(null);
    try {
      const playerResult = await request<{ game: Game; move: Move }>(`/api/games/${game.id}/moves/`, {
        method: "POST",
        body: JSON.stringify({ from: move.from, to: move.to }),
      });
      setGame(playerResult.game);
      setMessage(`红方：${playerResult.move.notation}`);
      if (playerResult.game.status === "ended") {
        return;
      }
      setMessage("黑方 AI 思考中...");
      const aiResult = await request<{ game: Game; move?: Move; reason?: string; ragReferences?: string[] }>(`/api/games/${game.id}/ai-move/`, {
        method: "POST",
      });
      setGame(aiResult.game);
      setLatestReferences(aiResult.ragReferences ?? []);
      setMessage(aiResult.move ? `黑方：${aiResult.move.notation}。${aiResult.reason ?? ""}` : aiResult.reason ?? "黑方无棋可走。");
    } catch (error) {
      setMessage(toMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function undo() {
    if (!game || busy) {
      return;
    }
    setBusy(true);
    setSelected(null);
    setCoach(null);
    try {
      const next = await request<Game>(`/api/games/${game.id}/undo/`, { method: "POST" });
      setGame(next);
      setLatestReferences([]);
      setMessage("已悔棋。");
    } catch (error) {
      setMessage(toMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function requestCoach() {
    if (!game || busy) {
      return;
    }
    setBusy(true);
    try {
      const result = await request<CoachResponse>(`/api/games/${game.id}/coach/`, { method: "POST" });
      setCoach(result);
      setMessage("已生成当前局面讲解。");
    } catch (error) {
      setMessage(toMessage(error));
    } finally {
      setBusy(false);
    }
  }

  function onCellClick(row: number, col: number) {
    if (!game || busy || game.status !== "playing" || game.turn !== "red") {
      return;
    }
    const piece = pieceAt(game.board, row, col);
    const move = selectedMoves.find((candidate) => candidate.to.row === row && candidate.to.col === col);
    if (move) {
      void playMove(move);
      return;
    }
    if (piece?.color === "red") {
      setSelected(piece);
      setMessage(`${piece.label} 可走 ${game.legalMoves.filter((item) => item.piece.id === piece.id).length} 步。`);
      return;
    }
    setSelected(null);
  }

  const winnerText = game?.winner === "red" ? "红方胜" : game?.winner === "black" ? "黑方胜" : "";
  const humanActive = !busy && game?.status === "playing" && game.turn === "red";
  const aiActive = busy || (game?.status === "playing" && game.turn === "black");
  const currentPreset = presets.find((item) => item.id === selectedPreset);

  return (
    <main className="app">
      <section className="board-panel">
        <div className="topbar">
          <div className="title-block">
            <h1>中国象棋</h1>
            {currentPreset && (
              <div className="title-preset">
                <span>{currentPreset.name}</span>
                <span className={`difficulty difficulty-${toDifficultyClass(currentPreset.difficulty)}`}>
                  {currentPreset.difficulty}
                </span>
              </div>
            )}
            <p>{game?.status === "ended" ? winnerText : game?.turn === "red" ? "红方回合" : "黑方回合"}</p>
          </div>
          <div className="actions">
            <button onClick={undo} disabled={!game || busy || game.history.length === 0}>悔棋</button>
            <button onClick={createGame} disabled={busy}>重开</button>
          </div>
        </div>

        <div className="play-area">
          <aside className="player-rail" aria-label="对局角色">
            <section className={`player-card ai ${aiActive ? "active" : ""}`}>
              <span className="player-badge">黑方</span>
              <h2>AI 对手</h2>
              <p>{busy ? "正在思考落子" : game?.status === "ended" ? "本局已结束" : "等待行动"}</p>
            </section>

            <section className={`player-card human ${humanActive ? "active" : ""}`}>
              <span className="player-badge">红方</span>
              <h2>玩家</h2>
              <p>{humanActive ? "轮到你走棋" : game?.status === "ended" ? "本局已结束" : "等待 AI 落子"}</p>
            </section>
          </aside>

          <div className="board-wrap">
            <div className="board" aria-label="中国象棋棋盘">
              <div className="grid-lines" aria-hidden="true" />
              <svg className="palace-lines" viewBox="0 0 8 9" preserveAspectRatio="none" aria-hidden="true">
                <line x1="3" y1="0" x2="5" y2="2" />
                <line x1="5" y1="0" x2="3" y2="2" />
                <line x1="3" y1="7" x2="5" y2="9" />
                <line x1="5" y1="7" x2="3" y2="9" />
              </svg>
              <div className="river">楚河　汉界</div>
              {rows.map((row) =>
                cols.map((col) => {
                  const piece = game ? pieceAt(game.board, row, col) : null;
                  const isSelected = selected?.row === row && selected?.col === col;
                  const isTarget = selectedMoves.some((move) => move.to.row === row && move.to.col === col);
                  return (
                    <button
                      key={`${row}-${col}`}
                      className={`cell ${isSelected ? "selected" : ""} ${isTarget ? "target" : ""}`}
                      style={{ "--row": row, "--col": col } as React.CSSProperties}
                      onClick={() => onCellClick(row, col)}
                      aria-label={`第 ${row} 行第 ${col} 列`}
                    >
                      {piece && <span className={`piece ${piece.color}`}>{piece.label}</span>}
                    </button>
                  );
                }),
              )}
            </div>
          </div>
        </div>
        <p className="status">{busy ? "处理中..." : message}</p>
      </section>

      <aside className="side-panel">
        <section className="preset-panel">
          <h2>残局对战</h2>
          <label className="preset-label" htmlFor="preset-select">选择局面</label>
          <select
            id="preset-select"
            className="preset-select"
            value={selectedPreset}
            onChange={(event) => setSelectedPreset(event.target.value)}
            disabled={busy}
          >
            {presets.map((preset) => (
              <option key={preset.id} value={preset.id}>
                {preset.name} · {preset.difficulty}
              </option>
            ))}
          </select>
          {currentPreset && (
            <div className="preset-meta">
              <span className={`difficulty difficulty-${toDifficultyClass(currentPreset.difficulty)}`}>
                {currentPreset.difficulty}
              </span>
              <p>{currentPreset.description}</p>
            </div>
          )}
          <button className="preset-button" onClick={createGame} disabled={busy}>
            按当前选择开局
          </button>
        </section>

        <section className="coach-panel">
          <div className="coach-header">
            <h2>技巧讲解</h2>
            <button className="coach-button" onClick={requestCoach} disabled={!game || busy}>
              讲解当前局面
            </button>
          </div>
          {latestReferences.length > 0 && (
            <p className="coach-references">AI 参考：{latestReferences.join("、")}</p>
          )}
          {coach ? (
            <div className="coach-content">
              <p className="coach-summary">{coach.summary}</p>
              {coach.tips.length > 0 && (
                <ul className="coach-tips">
                  {coach.tips.map((tip, index) => (
                    <li key={`${tip}-${index}`}>{tip}</li>
                  ))}
                </ul>
              )}
              {coach.references.length > 0 && (
                <p className="coach-references">知识来源：{coach.references.join("、")}</p>
              )}
            </div>
          ) : (
            <p className="coach-empty">AI 落子后可生成教学讲解，帮助你理解残局技巧和当前思路。</p>
          )}
        </section>

        <section className="history-panel">
          <h2>走法记录</h2>
          <ol className="history">
            {game?.history.length ? (
              game.history.map((item, index) => (
                <li key={`${item.move.id}-${index}`}>
                  <span className={`history-side ${item.color}`}>{item.color === "red" ? "红" : "黑"}</span>
                  {item.move.notation}
                  {item.reason && <small>{item.reason}</small>}
                </li>
              ))
            ) : (
              <li>暂无走法。</li>
            )}
          </ol>
        </section>
      </aside>

      {game?.status === "ended" && game.winner === "red" && (
        <div className="result-overlay" role="dialog" aria-modal="true" aria-label="对局胜利提示">
          <div className="result-card victory">
            <span className="result-kicker">胜局已定</span>
            <h2>你赢了</h2>
            <p>红方成功拿下这盘残局。继续挑战下一局，或者复盘刚才的关键着法。</p>
            <div className="result-actions">
              <button onClick={createGame} disabled={busy}>再来一局</button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const data = isJson ? await response.json() : null;
  if (!response.ok) {
    if (data && typeof data === "object" && "error" in data && typeof data.error === "string") {
      throw new Error(data.error);
    }
    throw new Error(isJson ? "请求失败" : "服务器返回了非 JSON 响应，请检查后端服务是否正常");
  }
  if (!isJson) {
    throw new Error("接口返回格式错误");
  }
  return data as T;
}

function pieceAt(board: Piece[], row: number, col: number) {
  return board.find((piece) => piece.row === row && piece.col === col) ?? null;
}

function toMessage(error: unknown) {
  return error instanceof Error ? error.message : "发生未知错误";
}

function toDifficultyClass(difficulty: Preset["difficulty"]) {
  if (difficulty === "简单") {
    return "easy";
  }
  if (difficulty === "困难") {
    return "hard";
  }
  return "normal";
}

createRoot(document.getElementById("root")!).render(<App />);
