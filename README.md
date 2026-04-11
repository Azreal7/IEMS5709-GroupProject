# LLM Chinese Chess

A single-player Chinese chess game: human red side vs LLM-controlled black side, with retrieval-augmented Xiangqi coaching and explainable AI moves.

## Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```

Create `backend/.env` if you want real AI moves:

```bash
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-5.2
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
# Optional OpenAI-compatible endpoint:
# OPENAI_BASE_URL=https://api.openai.com/v1
```

If `OPENAI_API_KEY` is missing or the model call fails repeatedly, the backend chooses a deterministic legal fallback move so the game remains playable. The RAG layer also falls back to a local hash-based retriever if embedding calls are unavailable.

### Build the Xiangqi RAG index

The project now includes a local RAG layer for Xiangqi endgame knowledge. Before using retrieval-enhanced move explanations, build the local index once:

```bash
cd backend
python3 manage.py build_rag_index
```

Knowledge files live under `backend/data/xiangqi_knowledge/`, and the generated local index is stored under `backend/data/rag_index/`.

### Backend features

- Rule-based Xiangqi engine validates every move and generates legal candidates.
- LLM move selection is constrained to backend-provided `legal_moves`.
- Local RAG retrieval injects Xiangqi endgame knowledge into AI move explanations.
- `POST /api/games/<id>/coach/` generates teaching-style explanations for the current position.
- If OpenAI or embeddings are unavailable, the system degrades gracefully to local fallback behavior.

## Frontend

```bash
cd frontend
npm install
npm run dev
```

The React app expects the backend at `http://localhost:8000`.

### Frontend features

- Interactive Xiangqi board with preset endgames and undo support.
- Move history with AI reasons.
- A coaching panel that explains the current position and shows retrieved knowledge references.
