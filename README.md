# Portfolio Manager

A local, single-user app for tracking and simulating stock portfolios. It records trades you enter and runs simulations. It never places orders or moves money. Buy and sell decisions come from a separate decision service.

## Setup

Requirements: [uv](https://docs.astral.sh/uv/) (installs Python 3.12), Node.js 20+.

```
make install
cp .env.example .env     # optional; defaults are fine for a first run
```

## Run

```
make run
```

Open http://127.0.0.1:8000. The app listens only on 127.0.0.1.

## Test and lint

```
make test
make lint
```

## Configuration

Settings come from environment variables or `.env` (see `.env.example`). `HOST` must be `127.0.0.1`; any other value stops the app at startup.

## Security (local only)

- Requests whose Host header is not `127.0.0.1` or `localhost` are refused (400). This blocks DNS rebinding and other hosts.
- Requests from another site (foreign Origin, or `Sec-Fetch-Site: cross-site`) are refused (403).
- The UI is served from the same origin, so no CORS is needed. The Vite dev server (port 5173) is allowed for development.

## Project layout

- `backend/app/` — FastAPI app. `core` calculations live in `portfolio_math.py`, `simulator.py`, `trading.py`, `valuation.py`. Settings and local-only checks: `settings.py`, `security.py`.
- `backend/tests/` — pytest suite.
- `frontend/src/` — React + TypeScript UI (Vite).
- `docs/` — audit, plan, design directions and the clickable prototype. See `docs/PLAN.md` for the phase plan.

## Status

Phase 2a (foundation) is in progress: configuration, start command, local-only checks, lint. Not yet included: Decimal money storage, migrations and backups (Phase 2b–2c), provider adapters (Phase 2d–2e). Known gap: until a decision service is configured, the built-in stub returns HOLD for every stock. Removing the stub and showing "not configured" is planned for Phase 2d.
