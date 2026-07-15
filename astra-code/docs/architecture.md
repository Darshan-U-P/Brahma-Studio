# Architecture

Brahma Studio uses a React IDE and a FastAPI control plane. The planner agent coordinates specialist agents. Agents request tool calls instead of writing files directly. Tool implementations enforce workspace boundaries and produce auditable results.

Persistence is split by access pattern: PostgreSQL for relational metadata and logs, Redis for live session state, and Qdrant for semantic vectors. llama.cpp is loaded once by the local provider and exposed through a provider interface so cloud or hosted inference can be added without changing agent code.
