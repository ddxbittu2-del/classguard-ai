# ClassGuard AI — Architecture & Design Decisions

An AI moderation system for live online classrooms. It listens to a teacher's
speech (or receives transcript text), uses Google Gemini to judge whether an
utterance violates professional classroom conduct, and routes uncertain/severe
content to human moderators with a full audit trail.

---

## 1. Real-time pipeline

```
Audio (tab/video or mic)  ──►  Speech-to-Text ─┐
Transcript text  ──────────────────────────────┤
                                                ▼
                                  Context Window (last N utterances)
                                                ▼
                                  Gemini Moderation (versioned prompt)
                                                ▼
                                  Multi-stage verification (borderline only)
                                                ▼
                                  Policy / Confidence scoring
                                                ▼
              ┌──────────────┬───────────────────┬────────────────────┐
              ▼              ▼                   ▼                    ▼
        Persist (Mongo)   Email alert        Human Review Queue    Audit Log
              ▼                                   ▼                    ▼
                              Moderator Dashboard  ◄───── Analytics ──┘
```

Speech-to-text and moderation are a **single Gemini call** for audio
(`moderate_audio`): Gemini transcribes *and* classifies in one shot. This avoids
a separate STT service, keeps latency low, and lets the model use acoustic cues.

---

## 2. Why context over keywords (false-positive reduction)

The core failure mode of naive moderation is keyword matching: flagging the word
"caste"/"stupid" regardless of intent. ClassGuard reduces false positives with
several layers:

| Mechanism | Where | What it does |
|---|---|---|
| **Context window** | `moderation_pipeline.build_context` + prompt | Feeds the last `CONTEXT_WINDOW` utterances so the model sees ongoing educational topics and repeated targeting. |
| **Mention-vs-target** | system prompt | Explicit rule: USING a slur at a student ≠ MENTIONING/QUOTING/EXPLAINING it. |
| **Educational/quote detection** | prompt + `educational_context`/`is_quote` fields | Historical, legal, literary, and anti-discrimination teaching stays SAFE. |
| **Calibrated confidence** | prompt asks for `confidence` | Ambiguous/sarcastic/short utterances get low confidence. |
| **Confidence thresholds** | `apply_policy` | Low-confidence flags become "Queue for human review", never auto-confirmed. |
| **Multi-stage verification** | `run_text_moderation` | Borderline HIGH/CRITICAL flags are re-checked by a second independent call; agreement boosts confidence, disagreement lowers it. |
| **Human-in-the-loop** | review queue | Every flag is a *recommendation*; a human confirms or dismisses. |

This is why the output is a **recommendation + confidence**, not a verdict.

---

## 3. Output schema

```json
{
  "flag": true,
  "severity": "HIGH",
  "categories": ["Caste discrimination", "Harassment"],
  "confidence": 0.97,
  "reason": "...",
  "recommended_action": "Queue for human review (priority)",
  "language": "hinglish",
  "educational_context": false,
  "is_quote": false,
  "target": "group"
}
```

- **Severity** (5 levels): `SAFE < LOW < MEDIUM < HIGH < CRITICAL`.
- **Categories** (multi-label): Professional misconduct, Personal insult,
  Humiliation, Bullying, Harassment, Threat, Caste/Religion/Gender/Disability
  discrimination, Sexual misconduct, Verbal abuse, Other policy violation.
- `recommended_action` is **deterministically set by the pipeline** from severity
  + confidence (the model's suggestion is advisory), so policy is auditable and
  not at the mercy of model variance.

---

## 4. Prompt engineering & versioning

- The full enterprise system prompt lives in `prompts/moderation.py` and is
  **version-pinned** (`PROMPT_VERSION`). Every stored decision records the prompt
  version, so results are reproducible and prompt changes are measurable.
- **Curated few-shot, not 500-inline.** A ~30-example high-signal few-shot set is
  embedded in the prompt to teach the *reasoning* (mention-vs-target, quotes,
  multilingual abuse). The large labelled corpus (thousands) lives in `data/` for
  **evaluation**, not in every request — inlining hundreds of examples per call
  would balloon latency/cost for marginal gain. This is the standard production
  tradeoff: small in-context set + large offline eval set.
- **Multilingual:** English, Hindi (Devanagari), Roman/Latin Hindi, Hinglish, and
  intra-sentence code-switching, with typo/slang tolerance.

---

## 5. Data, evaluation & testing

- `data/generate_dataset.py` — seeded synthetic generator producing thousands of
  labelled, noisy, multilingual examples (typos, repeated chars, abbreviations).
  Templates intentionally include FP-trap pairs (educational mention vs targeted
  insult).
- `data/seed_examples.jsonl` — a curated "golden" set of the critical
  distinctions, used as the evaluation smoke test.
- `eval/evaluate.py` — runs a dataset through the live prompt and reports flag
  precision/recall/F1, severity accuracy, and per-language accuracy. Throttled
  (`--delay`) to respect free-tier rate limits.
- `tests/` — offline pytest unit tests for the deterministic core (normalization,
  policy, context windowing, verification merge, prompt assembly). No network/DB.

---

## 6. Persistence & audit

MongoDB collections:
- `users`, `sessions` — unchanged.
- `transcripts` — now stores the full decision (severity, categories, confidence,
  recommended_action, review_status, language, target, educational_context,
  is_quote, prompt_version). Indexed on `(user_id, review_status)` for the queue.
- `audit_logs` — every auto-detection and every moderator action (approve /
  dismiss / escalate) with actor + timestamp.

`review_status` lifecycle: `pending → confirmed | dismissed | escalated`
(`auto_cleared` for SAFE).

---

## 7. Configuration (`core/config.py`)

All tunables are environment-overridable:

| Var | Default | Meaning |
|---|---|---|
| `GEMINI_MODEL` | `gemini-2.5-flash` | model id |
| `CONTEXT_WINDOW` | `5` | prior utterances given as context |
| `REVIEW_CONFIDENCE_THRESHOLD` | `0.75` | below ⇒ flagged item marked uncertain |
| `LOW_CONFIDENCE_FLOOR` | `0.45` | floor for emailing/logging |
| `EMAIL_MIN_SEVERITY` | `HIGH` | min severity to email an alert |
| `LOG_LEVEL` | `INFO` | structured JSON logging level |

---

## 8. Observability

`core/logging_config.py` emits **structured JSON logs** (one object per line):
moderation decisions, second-pass verifications, notification failures, startup.
Pipe to any aggregator (CloudWatch / Loki / Datadog) and alert on FP/FN rates.

---

## 9. Deployment

- `Dockerfile` + `docker-compose.yml` (`docker compose up --build`).
- Secrets via env (`.env` is git/docker-ignored; never baked into the image).
- Scale horizontally: the app is stateless; run multiple replicas behind a load
  balancer. Gemini calls are I/O-bound and async.
- **Rate limits:** the Gemini free tier caps requests/minute; for production use a
  paid tier and add a queue/backoff in front of the model. The pipeline already
  fails *soft* on 429 (returns SAFE + confidence 0 ⇒ routed to human review)
  rather than dropping content.

---

## 10. Known limitations / next steps

- Tab-audio capture requires the browser's "share tab audio" (Chrome) — a browser
  security constraint, not a code limitation.
- Acoustic STT quality depends on audio clarity; diarization (who spoke) is not
  performed — the system assumes the teacher is the speaker.
- For high volume, move moderation to a worker queue (e.g. Celery/Arq + Redis) and
  stream results to the dashboard over WebSocket.
