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

type Game = {
  id: number;
  board: Piece[];
  turn: Color;
  status: "playing" | "ended";
  winner: Color | null;
  history: HistoryItem[];
  legalMoves: Move[];
};

function App() {
  const [game, setGame] = useState<Game | null>(null);
  const [selected, setSelected] = useState<Piece | null>(null);
  const [message, setMessage] = useState("正在创建棋局...");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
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
    try {
      const next = await request<Game>("/api/games/", { method: "POST" });
      setGame(next);
      setMessage("红方先手。");
    } catch (error) {
      setMessage(toMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function playMove(move: Move) {
    if (!game || busy) {
      return;
    }
    setBusy(true);
    setSelected(null);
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
      const aiResult = await request<{ game: Game; move?: Move; reason?: string }>(`/api/games/${game.id}/ai-move/`, {
        method: "POST",
      });
      setGame(aiResult.game);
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
    try {
      const next = await request<Game>(`/api/games/${game.id}/undo/`, { method: "POST" });
      setGame(next);
      setMessage("已悔棋。");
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

  return (
    <main className="app">
      <section className="board-panel">
        <div className="topbar">
          <div>
            <h1>中国象棋</h1>
            <p>{game?.status === "ended" ? winnerText : game?.turn === "red" ? "红方回合" : "黑方回合"}</p>
          </div>
          <div className="actions">
            <button onClick={undo} disabled={!game || busy || game.history.length === 0}>悔棋</button>
            <button onClick={createGame} disabled={busy}>重开</button>
          </div>
        </div>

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
        <p className="status">{busy ? "处理中..." : message}</p>
      </section>

      <aside className="side-panel">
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
      </aside>
    </main>
  );
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error ?? "请求失败");
  }
  return data as T;
}

function pieceAt(board: Piece[], row: number, col: number) {
  return board.find((piece) => piece.row === row && piece.col === col) ?? null;
}

function toMessage(error: unknown) {
  return error instanceof Error ? error.message : "发生未知错误";
}

createRoot(document.getElementById("root")!).render(<App />);
