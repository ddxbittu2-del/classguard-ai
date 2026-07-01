# ClassGuard AI — Backend

Real-time classroom monitoring system that uses **Google Gemini AI** to detect
controversial statements (misinformation, hate speech, religious discrimination,
political propaganda, inappropriate content, factual errors) in live class
transcripts.

Built with **FastAPI + MongoDB (Motor async driver) + JWT auth**.

## Project structure

```
classguard-backend/
├── main.py                  # FastAPI app, CORS, router wiring, startup ping + indexes
├── database.py              # Motor client, collections, init_db (indexes), ping
├── models.py                # Document serializer helpers (users/sessions/transcripts)
├── schemas.py               # Pydantic request/response schemas
├── auth.py                  # Password hashing + JWT + get_current_user dependency
├── routes/
│   ├── auth_routes.py       # /auth/register, /auth/login
│   ├── analyze_routes.py    # /analyze
│   └── session_routes.py    # /sessions/start, /end, list, detail
├── services/
│   └── gemini_service.py    # Async Gemini API client w/ retry + fallback
├── .env                     # Secrets / config (not committed)
└── requirements.txt
```

## Data model (MongoDB collections)

- **users** — `_id` (ObjectId), name, email (unique index), hashed_password, created_at
- **sessions** — `_id` (UUID string, used as `session_id`), user_id, name, language, started_at, ended_at, total_sentences, total_flags
- **transcripts** — `_id` (ObjectId), session_id, sentence, timestamp, flagged, severity, reason

## 1. Install

```bash
cd classguard-backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Configure

Edit `.env` and set real values:

```
GEMINI_API_KEY=<your_gemini_api_key>
JWT_SECRET=<a_long_random_secret>
MONGODB_URL=<your_mongodb_connection_string>
DB_NAME=classguard
FORMSPREE_URL=https://formspree.io/f/<your_form_id>
```

> Generate a strong JWT secret: `python -c "import secrets; print(secrets.token_hex(32))"`
> Get a Gemini key at https://aistudio.google.com/app/apikey
> `MONGODB_URL` accepts a standard `mongodb://` or Atlas `mongodb+srv://` string.
> Indexes (including the unique index on `users.email`) are created automatically on startup.

If `GEMINI_API_KEY` is left as the placeholder, `/analyze` still works but
returns a safe `"Analysis unavailable"` result instead of calling the API.

## 3. Run

```bash
uvicorn main:app --reload --port 8000
```

## 4. Test the API

Interactive Swagger UI:  **http://localhost:8000/docs**
ReDoc:                   **http://localhost:8000/redoc**

Typical flow in Swagger:
1. `POST /auth/register` to create an account.
2. `POST /auth/login` to get an `access_token`.
3. Click **Authorize** (top right) and paste the token.
4. `POST /sessions/start` → copy the `session_id`.
5. `POST /analyze` with `{ "sentence": "...", "session_id": "..." }`.
6. `GET /sessions` / `GET /sessions/{id}` to review results.
7. `POST /sessions/end` to close the session.

## Enterprise moderation system

ClassGuard is a context-aware AI moderation platform, not a keyword filter. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full design.

- **Versioned, context-aware prompt** ([prompts/moderation.py](prompts/moderation.py)) — mention-vs-target,
  quote/educational detection, multilingual (English/Hindi/Hinglish/Roman-Hindi/code-switching),
  curated few-shot. `PROMPT_VERSION` is stamped on every decision.
- **Rich schema:** `flag, severity (SAFE/LOW/MEDIUM/HIGH/CRITICAL), categories[], confidence,
  reason, recommended_action, language, educational_context, is_quote, target`.
- **Pipeline** ([services/moderation_pipeline.py](services/moderation_pipeline.py)) — rolling context
  window, confidence thresholds (low-confidence flags → human review, never auto-confirmed),
  multi-stage verification of borderline severe items, deterministic policy/actions.
- **Human-in-the-loop** — every flag enters a review queue; moderators confirm/dismiss/escalate.
- **Audit log + analytics** for full traceability.
- **Fail-soft** — on model/quota errors, returns SAFE + confidence 0 routed to human review.

### Moderation endpoints (all JWT-protected)
| Method | Path | Purpose |
|---|---|---|
| POST | `/analyze` | moderate text (dashboard mic path) |
| POST | `/analyze/audio` | transcribe + moderate an audio chunk |
| POST | `/moderation/moderate` | moderate text, full schema |
| GET | `/moderation/review?status=pending` | review queue |
| POST | `/moderation/review/{id}/resolve` | approve / dismiss / escalate |
| GET | `/moderation/audit` | audit trail |
| GET | `/moderation/analytics` | aggregate analytics |

The frontend **Review Queue** page (`/review`) renders the queue + analytics with
confirm/dismiss/escalate controls.

### Dataset, evaluation & tests
```bash
# Generate the synthetic multilingual dataset (thousands of labelled examples)
python data/generate_dataset.py --n 4000 --out data/moderation_dataset.jsonl

# Evaluate the live prompt (precision/recall/F1, severity & per-language accuracy)
# Throttled for free-tier rate limits; needs a working GEMINI_API_KEY.
python eval/evaluate.py                       # golden seed set
python eval/evaluate.py --dataset data/moderation_dataset.jsonl --limit 100

# Offline unit tests (no network/DB)
pytest -q
```

> **Gemini quota:** the free tier caps requests/minute and per day. For real-time
> classroom use, use a paid key; the pipeline degrades gracefully on 429 (routes
> to human review) rather than dropping content.

### Docker
```bash
docker compose up --build      # API on :8000, reads .env
```

## Live tab-audio monitoring (teacher video in another tab)

On the **Dashboard**, click **🎬 Capture Tab Audio**:
1. Open the teacher's video in a separate Chrome tab.
2. In the share picker, choose that **Chrome Tab** and tick **“Also share tab audio”**.
3. ClassGuard records ~7-second audio clips and sends each to `POST /analyze/audio`.
4. Gemini transcribes the speech (**Hindi or English**) and classifies it for abusive/
   controversial content in the same call.
5. Each clip's transcript appears in the **Live Transcript**; flagged statements appear
   in **Controversy Alerts**, and an **email alert is sent via Formspree immediately**.

The **🎙 Mic** button is the alternative path (uses this device's microphone + the
browser's live speech recognition).

> **Formspree note:** the first submission to a brand-new form requires a one-time
> confirmation — check the inbox for the form owner and confirm it, after which alerts
> are delivered automatically.

## Notes

- **`bcrypt<4.1`** is pinned in `requirements.txt` because passlib 1.7.x is
  incompatible with bcrypt ≥ 4.1 (it raises during backend detection).
- **`certifi`** is used for TLS verification so Atlas (`mongodb+srv://`)
  connections work regardless of the host's system certificate store.
- JWT tokens expire after **24 hours**.
- All `/analyze` and `/sessions` routes require a valid Bearer token.
```
