# Brahma Studio

Brahma Studio is a production-oriented, local-first AI software engineering platform. It combines a React IDE, FastAPI backend, multi-agent orchestration, tool-mediated file changes, project indexing, persistent memory, Git/GitHub workflows, terminal streaming, Docker execution, and a pluggable LLM provider layer with llama.cpp as the default local inference engine.

## Repository layout

```text
astra-code/
  frontend/   React, TypeScript, Vite IDE
  backend/    FastAPI services, agents, tools, indexing, memory
  models/     Local GGUF model storage
  plugins/    External tool/plugin packages
  docker/     Container assets
  storage/    Runtime workspace storage
  configs/    Environment and app configuration
  scripts/    Developer automation
  docs/       Product and engineering documentation
```

> This repository currently stores the application under `astra-code/` as requested by the v1.0 architecture.

## Quick start

```bash
cd astra-code
cp .env.example .env
docker compose -f docker/docker-compose.yml up --build
```

Frontend: http://localhost:5173
Backend API: http://localhost:8000
API docs: http://localhost:8000/docs

## Development

Backend:

```bash
cd astra-code/backend
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
uvicorn app.main:app --reload
```

Frontend:

```bash
cd astra-code/frontend
npm install
npm run dev
```

## Core principles

- LLMs never modify files directly; all changes go through auditable tools.
- Planner-led multi-agent execution coordinates specialist agents.
- Local llama.cpp inference is the default provider; cloud providers are pluggable.
- Project intelligence is built from metadata, tree-sitter-ready parsing hooks, embeddings, PostgreSQL, Qdrant, and Redis-backed session state.
- AI execution is designed for sandboxing, logging, and explicit safety checks.
