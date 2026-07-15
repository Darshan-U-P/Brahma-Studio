# API

- `GET /health` reports service readiness.
- `GET /api/agents` lists registered agent roles.
- `POST /api/agents/plan` returns a planner-generated task breakdown.
- `WS /ws/chat` is reserved for streaming assistant responses.
- `WS /ws/terminal` is reserved for live terminal output.
