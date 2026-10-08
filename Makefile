# Agri-Residue Biochar Platform — Makefile
# Usage: make <target>
# Requires: Python 3.11+ in PATH, Node 18+ in PATH

.PHONY: install install-backend install-frontend dev dev-backend dev-frontend test lint eval clean

## ── Installation ──────────────────────────────────────────────────────────

install: install-backend install-frontend

install-backend:
	@echo "Installing backend dependencies..."
	cd backend && pip install -r requirements.txt

install-frontend:
	@echo "Installing frontend dependencies..."
	cd frontend && npm install

## ── Development servers ───────────────────────────────────────────────────

dev-backend:
	@echo "Starting FastAPI backend on http://localhost:8000 ..."
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	@echo "Starting Vite frontend on http://localhost:5173 ..."
	cd frontend && npm run dev

dev:
	@echo "Run 'make dev-backend' and 'make dev-frontend' in separate terminals."

## ── Testing ───────────────────────────────────────────────────────────────

test:
	@echo "Running backend tests..."
	cd backend && python -m pytest tests/ -v --tb=short

lint:
	@echo "Linting backend with ruff..."
	cd backend && ruff check app/ tests/

## ── ML Training (scripts only, not executed by default) ──────────────────

train-seg:
	cd backend && python ml/train_seg.py

train-gan:
	cd backend && python ml/train_gan.py

train-regression:
	cd backend && python ml/train_regression.py

## ── Evaluation ────────────────────────────────────────────────────────────

eval:
	cd backend && python ml/eval_all.py

## ── Clean ─────────────────────────────────────────────────────────────────

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	cd frontend && rm -rf dist node_modules/.vite 2>/dev/null || true
