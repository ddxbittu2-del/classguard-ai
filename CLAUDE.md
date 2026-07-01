# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

ClassGuard AI — real-time safety monitoring for live online classes. It transcribes and
moderates teacher speech (English / Hindi / Hinglish), flags controversial or abusive
content, queues it for human review, and emails alerts on serious flags.

Two independent sub-projects in this directory:

- `classguard-backend/` — FastAPI (Python, async) + MongoDB. The moderation engine.
- `classguard-frontend/` — TanStack Start + React 19 + Vite + Tailwind, run with **bun**. The dashboard.

## Commands

### Backend (`classguard-backend/`)
The project uses a virtualenv at `classguard-backend/.venv`. The **system `python3` lacks the
deps** (e.g. `motor`); always use the venv interpreter.

```bash
# Run the API (hot reload) — serves on :8000
./.venv/bin/uvicorn main:app --reload --port 8000

# Tests (pure-policy unit tests, no network/DB needed)
./.venv/bin/python -m pytest tests/ -q
./.venv/bin/python -m pytest tests/test_moderation.py::test_confident_high_goes_to_priority_review_and_emails   # single test

# Install deps
./.venv/bin/pip install -r requirements.txt
```

### Frontend (`classguard-frontend/`)
```bash
bun run dev      # Vite dev server on :8080 (proxies nothing; calls backend directly)
bun run build
bun run lint
```

The frontend talks to the backend via a hardcoded base URL in `src/lib/api.ts`
(`API_BASE = "http://localhost:8000"`). If the backend is down the dashboard falls back to
local keyword detection for UI preview only.

## Architecture (the parts that span multiple files)

### Moderation request flow
```
routes/analyze_routes.py      (HTTP, auth, persistence, email, audit)
   └─ services/moderation_pipeline.py   (context window + PURE policy + verification)
        └─ services/llm_router.py        (multi-provider FAILOVER)
             └─ gemini_service / Groq / OpenRouter
```

Key facts that aren't obvious from any single file:

- **The pipeline imports `moderate` / `moderate_audio` from `services.llm_router`, NOT from
  `gemini_service`.** The router is the failover entry point. `gemini_service.py` still owns the
  shared helpers the router reuses: `_normalize_moderation`, `_extract_json`, `_post_gemini`,
  `RateLimitError`, `MODERATION_FALLBACK`. Don't reroute the pipeline back to gemini_service.

- **Multi-provider failover** (`llm_router.py`): tries providers in `settings.LLM_PROVIDER_ORDER`
  (default `gemini,groq,openrouter`). On HTTP 429 or any error it falls through to the next
  provider; Groq/OpenRouter are OpenAI-compatible chat APIs. Audio: Gemini handles
  transcribe+moderate natively; fallback is Groq Whisper transcription → text moderation chain.
  To add a provider: add a callable + config predicate to `_TEXT_PROVIDERS` and a key/model in
  `core/config.py`.

- **Fail closed, not open.** When no provider can judge an utterance, the result carries
  `available=False`. `apply_policy` (in `moderation_pipeline.py`) turns that into
  `requires_review=True` + `should_email=True` ("monitoring unavailable") instead of silently
  passing it as SAFE. Never let an unavailable/errored result become a silent SAFE.

- **`apply_policy` is a PURE function** (no I/O) and is the main unit-tested surface
  (`tests/test_moderation.py`). It maps a normalized model result → decision using confidence +
  severity thresholds from `core/config.py`: `REVIEW_CONFIDENCE_THRESHOLD` (0.75),
  `LOW_CONFIDENCE_FLOOR` (0.45), `EMAIL_MIN_SEVERITY` (HIGH), `ESCALATE_SEVERITIES` {HIGH,CRITICAL}.

- **Email is driven by `decision["should_email"]`, not by `flagged`** (see
  `analyze_routes._persist_decision`). This is deliberate so the fail-closed "monitoring
  unavailable" alert (flag=False, should_email=True) still sends. Audit logs are written only for
  `flagged` items.

- **`clean_utterance` (`moderation_pipeline.py`)** strips timestamp noise (e.g. `00:04`) out of
  transcripts before they reach the model; applied to both the current utterance and the context
  window.

### Prompt = single source of truth
`prompts/moderation.py` is version-pinned (`PROMPT_VERSION`). It defines the 5-level severity scale
`SAFE < LOW < MEDIUM < HIGH < CRITICAL`, the violation `CATEGORIES`, the system prompt, and the
curated few-shot set. Its core rule is **context over keywords** (never flag on a banned word
alone; educational/quoted/anti-discrimination mentions stay SAFE) and full multilingual handling
(English, Devanagari Hindi, romanised Hindi, Hinglish, code-switching). Every stored decision
records `prompt_version` for reproducibility. Bump `PROMPT_VERSION` when the prompt/few-shots change.

### Data & auth
- MongoDB via Motor (`database.py`); collections: `users`, `sessions`, `transcripts`, `audit_logs`.
  Indexes (incl. unique `users.email`) are created on startup. `sessions._id` is a UUID string used
  as `session_id`.
- JWT auth (`auth.py`, `get_current_user`). Per-user data isolation is enforced via
  `_get_owned_session` — queries always scope by `user_id`.
- All config/secrets load from `classguard-backend/.env` through `core/config.py` (`settings`).
  Endpoints are grouped under `/auth`, `/sessions`, `/analyze`, `/moderation`
  (review queue + resolve, audit, analytics).

## Conventions & gotchas

- Logs are structured JSON via `core/logging_config.log_event(logger, LEVEL, msg, **fields)`.
- Provider/quota state is environment-driven: switching keys or `LLM_PROVIDER_ORDER` needs the
  uvicorn process to reload (it reads `.env` at import). `--reload` watches `.py` files, not `.env`,
  so restart after editing `.env`.
- **Frontend is connected to Lovable** (`classguard-frontend/AGENTS.md`): do NOT rewrite pushed git
  history (no force-push / rebase / amend / squash of pushed commits); keep the connected branch in
  a working state.
