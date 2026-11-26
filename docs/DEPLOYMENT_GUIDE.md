# Deployment & Container Operations Guide

## 1. Production Architecture Split

- **Frontend (`frontend/`):** Static React 19 + TypeScript SPA built via Vite (`dist/`) and deployed to **Vercel** (`frontend/vercel.json`) or Nginx (`frontend/Dockerfile`).
- **Backend (`backend/`):** Python FastAPI service running Uvicorn (`backend/Dockerfile` or `render.yaml`) connected to persistent SQLite or **PostgreSQL**.

---

## 2. Environment Variables Checklist

### Backend (`.env` / Render / Docker Compose)
| Variable | Purpose | Required in Prod? |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection URL (defaults to SQLite `data/analysis.sqlite3` if omitted) | Recommended |
| `JWT_SECRET_KEY` | Strong random HS256 signing secret (generate via `openssl rand -hex 32`) | **Yes** |
| `GEMINI_API_KEY` | Google Gemini API key for LLM advisory & RAG synthesis (offline fallback works without it) | Optional |
| `CORS_ORIGINS` | Comma-separated origins (e.g. `https://boichar-predictor.vercel.app`) | **Yes** |

### Frontend (Vercel Environment Variables)
| Variable | Purpose | Example |
|---|---|---|
| `VITE_API_URL` | FastAPI backend origin (without trailing slash) | `https://boichar-predictor.onrender.com` |

---

## 3. Docker Compose Quickstart (PostgreSQL + FastAPI + Nginx)

```bash
docker compose up --build
```
- Frontend available at `http://localhost:3000`
- Backend Swagger UI available at `http://localhost:8000/docs`
- PostgreSQL persists across restarts via named volume `pgdata`.

## 4. Vercel + Render Manual Redeploy Checklist

1. Confirm `VITE_API_URL` in Vercel matches your active Render Web Service URL.
2. Trigger Vercel Redeploy with **Use existing Build Cache** unchecked whenever `VITE_API_URL` changes.
3. Confirm `CORS_ORIGINS` in Render includes the `.vercel.app` origin (`https://boichar-predictor.vercel.app`).
4. On Render free tier, allow 40–60 seconds on cold-start wakes; `GET /health` acts as the health-check path.
