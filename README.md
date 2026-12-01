# Portfolio Manager

A portfolio management UI and API. Buy/sell decisions are **not** made here. Each stock's decision and reasoning come from a separate decision service.

## Layout

- `backend/`: FastAPI service. Manages holdings and joins each holding with its decision from the decision service.
- `frontend/`: React + TypeScript (Vite) UI.

## Decision service

Set `DECISION_SERVICE_URL` to point at the decision service. Without it, the API uses a stub that returns HOLD with a note.

Assumed contract (to confirm):

```
POST {DECISION_SERVICE_URL}/decisions
{"symbols": ["AAPL", "MSFT"]}
→ [{"symbol": "AAPL", "decision": "BUY|SELL|HOLD", "reasoning": "..."}]
```

If the decision service fails, `/portfolio/decisions` still returns 200, and each affected holding carries an `error`.

## Run

Backend:

```
cd backend
uv venv --python 3.12 .venv
VIRTUAL_ENV=.venv uv pip install -e ".[dev]"
.venv/bin/uvicorn app.main:app --reload --port 8000
.venv/bin/python -m pytest
```

Frontend:

```
cd frontend
npm install
npm run dev      # http://localhost:5173
npm test
```
