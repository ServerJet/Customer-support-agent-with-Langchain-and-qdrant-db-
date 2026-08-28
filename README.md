# Support Agent

A customer-support agent built with LangChain, FastAPI, and Streamlit. Uses Qdrant for semantic search and per-user chat memory, and SQL (via SQLAlchemy) for complaints, sessions, and an append-only complaint edit audit trail.

## Architecture

- **`app/`** — Entry points. `app.py` is a FastAPI server exposing `POST /chat` and `GET /complaint/{complaint_number}`. `streamlit_app.py` is a Streamlit chat UI. Both call `core.agent.run_agent_turn`.
- **`core/`** — `llm.py` resolves the chat model via LangChain's `init_chat_model()` from a config string (e.g. `groq:openai/gpt-oss-120b`). `agent.py` builds the system prompt, wires the six tools from `tools/tools.py` to `create_agent()`, and integrates session management and chat memory indexing.
- **`tools/`** — The six functions exposed to the LLM: `search_services`, `register_complaint`, `check_complaint_status`, `retrieve_past_context`, `list_my_complaints`, `update_complaint_description`. Every tool that touches complaint data reads `user_id` from the LangChain run config (`RunnableConfig`, injected server-side per request), not from an LLM-supplied argument. This scopes all complaint access to the calling user regardless of what the model attempts to pass.
- **`retrieval/`** — `embeddings.py` resolves the embedding model via `init_embeddings()` from a config string (e.g. `ollama:mxbai-embed-large`). `vector_store.py` manages two Qdrant collections (`knowledge_base`, `user_memory`) in local/embedded mode, auto-detecting the embedding vector size by probing the configured model once. `rag.py` backs `search_services`. `memory.py` backs `retrieve_past_context`, indexing every chat turn and filtering retrieval by `user_id`.
- **`persistence/`** — `models.py` defines four SQLAlchemy tables: `Complaint` (current state), `ComplaintUpdateLog` (append-only audit trail of every description edit), `Session`, `ChatMessageRecord`. `database.py` contains all SQL CRUD, wrapped in a context manager that commits on success and rolls back on exception. `session_manager.py` is an in-memory session manager: it keeps a bounded per-user message history, tracks idle time, and on a 30-minute timeout closes the old session in SQL and opens a new one, carrying over a short tail of prior messages.
- **`schemas/`** — Pydantic models for FastAPI request/response bodies and for the LLM tool argument schemas.
- **`admin/`** — Functions never imported by `core/` or `tools/`: `list_all_complaints`, `change_complaint_status`, `get_complaint_history`, `list_all_sessions`. This import boundary is what makes status changes and cross-user complaint history structurally unreachable by the agent, not merely disallowed by prompt instruction. Includes a CLI (`python -m admin.admin ...`).
- **`config/`** — A single `Settings` object (`pydantic-settings`), loaded from `.env`.
- **`scripts/ingest_kb.py`** — Loads `data/knowledge_base.json`, deletes and rebuilds the `knowledge_base` Qdrant collection from it.

## Data model

- `complaints.description` holds the current text only. Every edit — append or full replace — is recorded in `complaint_update_log` before the live row is updated, capturing the previous text, the new text, the mode, who made the change, and when. A replace does not delete the previous text; it remains readable via `admin.admin history <complaint_number>`.
- `complaints.status` is changed only by `admin.database.change_complaint_status`, called only from `admin/admin.py`. No agent tool can call this function.
- Session history is held in memory per process (`SessionManager._active`, keyed by `user_id`) and is not persisted across a process restart. `ChatMessageRecord` in SQL is a separate, permanent log of every turn, independent of the in-memory session state.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Set in `.env`:
```
CHAT_MODEL_STRING=groq:openai/gpt-oss-120b
EMBEDDING_MODEL_STRING=ollama:mxbai-embed-large
GROQ_API_KEY=...
```

Provider strings follow the `provider:model` format read by `init_chat_model()` / `init_embeddings()`. Changing providers requires only an `.env` edit and installing the corresponding LangChain integration package (e.g. `langchain-openai`, `langchain-anthropic`).

If using Ollama for embeddings, the Ollama service must be running and the model must be pulled:
```bash
ollama pull mxbai-embed-large
```

## Ingest the knowledge base

```bash
python -m scripts.ingest_kb
```

Reads `data/knowledge_base.json` and replaces the contents of the `knowledge_base` Qdrant collection. Must be re-run after any change to that file.

## Run

FastAPI:
```bash
uvicorn app.app:app --reload --host 0.0.0.0 --port 8000
```

Streamlit:
```bash
streamlit run app/streamlit_app.py
```

## Admin CLI

```bash
python -m admin.admin list-complaints [--status open|in_progress|resolved|closed]
python -m admin.admin change-status <complaint_number> <status>
python -m admin.admin history <complaint_number>
python -m admin.admin list-sessions [--user-id <id>]
```

## Known limitations

- Session state is held in process memory. Restarting the API or Streamlit process clears all active sessions; only the SQL chat log persists across a restart.
- `user_id` is supplied by the client with no authentication layer. The Streamlit UI generates a random `user_id` per browser session; the FastAPI endpoint accepts it as a request field with no verification.
- Qdrant runs in local/embedded mode by default (`qdrant_path`), which locks the storage directory to a single process. Concurrent processes (e.g. the API and a manual ingest script) accessing the same path at the same time will conflict. Set `QDRANT_URL` to point at a Qdrant server to remove this constraint.
- No rate limiting or input size limits are enforced on chat messages before they are embedded.

## Project layout

```
support_agent/
├── app/
├── core/
├── tools/
├── retrieval/
├── persistence/
├── schemas/
├── admin/
├── config/
├── scripts/
├── data/
├── requirements.txt
└── .env.example
```
