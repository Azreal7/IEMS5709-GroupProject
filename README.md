# LLM Chinese Chess

A single-player Chinese chess game: human red side vs LLM-controlled black side.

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
# Optional OpenAI-compatible endpoint:
# OPENAI_BASE_URL=https://api.openai.com/v1
```

If `OPENAI_API_KEY` is missing or the model call fails repeatedly, the backend chooses a deterministic legal fallback move so the game remains playable.

## Frontend

```bash
cd frontend
npm install
npm run dev
```

The React app expects the backend at `http://localhost:8000`.
