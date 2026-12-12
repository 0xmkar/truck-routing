# Truck routing API

Django REST Framework service for the weather-aware truck routing assessment.

- `GET /health/` reports liveness and does not query Postgres.
- `POST /api/v1/trips/` plans up to three truck routes and scores the weather at each checkpoint.
- `POST /api/v1/corridors/` returns the 48-hour forecast along one route.
- `GET /api/v1/places/?q=` suggests places as the driver types.

## Environments

- `config.settings.local` — host process and Docker Compose. Uses SQLite when `DATABASE_URL` is empty, and Postgres when it is set. Allows the Vite origin `http://localhost:5173`.
- `config.settings.test` — pytest. In-memory SQLite, no Docker.
- `config.settings.production` — deploy. Requires `SECRET_KEY`, `ALLOWED_HOSTS`, and `DATABASE_URL`, and rejects a `django-insecure` key.

`manage.py` defaults to local settings. Copy `.env.example` to `.env` to override them. Do not commit `.env`.

## Run on the host

```bash
cd backend
uv sync
uv run pytest
uv run python manage.py runserver
```

`GET http://127.0.0.1:8000/health/` returns:

```json
{"status": "ok", "service": "truck-routing-api"}
```

## Run with Docker

From `backend/`:

```bash
docker compose up --build
```

Compose starts Gunicorn and Postgres 16. The API is at `http://localhost:8000/health/`.
The database password in `docker-compose.yml` is only for this local stack.

Worker count comes from `WEB_CONCURRENCY` (default 2). On a deployed host, set it to `2 * CPU + 1`.
The app process is stateless: request data stays in Postgres, and connections are reused via `CONN_MAX_AGE`.
