# ClassGuard AI — Presentation Voiceover Script (for ElevenLabs)

How to use this file:
- Paste ONLY the text under each "NARRATION" block into ElevenLabs.
- The "ON SCREEN" lines are notes for you (what to show while that line plays) — do not paste them.
- The "..." (ellipses) create natural pauses. You can also use <break time="0.7s" /> if your ElevenLabs model supports break tags.
- Suggested voice: calm, confident, professional. Stability ~50, Similarity ~75. Total runtime ~6 minutes.

---

## STEP 1 — Hook / The Problem

ON SCREEN: Title slide "ClassGuard AI" / a live online class

NARRATION:
Every day, millions of students attend live online classes. But here's a question nobody likes to ask... who is watching the teacher?
In a real classroom, a principal or a colleague might notice if something goes wrong. Online, there is no one. A single inappropriate, abusive, or discriminatory remark can hurt a student, and it usually surfaces only after a complaint, or after a clip goes viral. By then, the damage is already done.
This is the problem ClassGuard AI was built to solve.

---

## STEP 2 — What ClassGuard AI Is

ON SCREEN: Dashboard home / logo

NARRATION:
ClassGuard AI is a real-time safety monitor for online classrooms.
It listens to a live class, understands what the teacher is saying, and instantly detects controversial, abusive, or discriminatory content... such as caste or religious slurs, hate speech, personal insults, threats, and misinformation.
And it does this across English, Hindi, and Hinglish... the natural mix of languages Indian classrooms actually use.

---

## STEP 3 — How It Works, In One Breath

ON SCREEN: Simple flow diagram: Capture -> Transcribe -> Analyse -> Decide -> Act

NARRATION:
Under the hood, every statement flows through five simple stages.
First, we capture the live class audio.
Second, we transcribe it into text.
Third, an AI engine analyses the meaning... not just the words.
Fourth, the system decides how serious it is, and how confident it is.
And fifth, it acts... flagging the statement on a live dashboard, sending it for human review, and emailing an alert when it's serious.
Now, let me show you what makes ClassGuard special.

---

## STEP 4 — Specialty One: Real-Time Dashboard

ON SCREEN: Live dashboard — transcript filling in, counters updating

NARRATION:
The first specialty is real-time monitoring.
As the class happens, you can see the live transcript appear on screen, along with the number of sentences analysed, flags detected, and clear statements. There's no waiting, no manual review of recordings. If something goes wrong, you know in seconds... not days.

---

## STEP 5 — Specialty Two: Multilingual Understanding

ON SCREEN: Transcript showing Hindi + English + romanised Hindi

NARRATION:
The second specialty is true multilingual understanding.
Most filters only work in English. ClassGuard understands English, Hindi in Devanagari script, and romanised Hinglish... even when a teacher switches between all three in a single sentence. This is essential, because real teachers don't speak in just one language.

---

## STEP 6 — Specialty Three: Context Over Keywords

ON SCREEN: Two examples — an educational mention (SAFE) vs a targeted slur (FLAGGED)

NARRATION:
The third, and perhaps most important specialty... is context.
A simple word-filter is dangerous. The word "stupid" might be an insult... or a teacher explaining why you should never call a classmate that. ClassGuard reasons about intent. It asks: is the teacher attacking a student, or quoting, explaining, or teaching about a sensitive topic? Educational and historical discussion stays safe. Only genuine attacks get flagged. This is what keeps false alarms low... and trust high.

---

## STEP 7 — Specialty Four: Severity Grading and Categories

ON SCREEN: A flagged item showing severity badge + category tags

NARRATION:
The fourth specialty is intelligent grading.
Every statement is scored on a five-level scale... from Safe, to Low, Medium, High, and Critical. And it's tagged with categories, like caste discrimination, harassment, bullying, or threats. This means a mild remark and a serious threat are never treated the same way. The response always matches the severity.

---

## STEP 8 — Specialty Five: Multi-Provider AI Failover

ON SCREEN: Diagram: Gemini -> Groq -> OpenRouter

NARRATION:
The fifth specialty is reliability... and this one is special.
AI providers have daily usage limits. If we relied on just one, monitoring would simply stop the moment that limit was reached. So ClassGuard uses three independent AI providers in a chain... Google Gemini, then Groq, then OpenRouter.
If the first one runs out of quota, the system automatically switches to the next... instantly, with no interruption. We tested this live: when Gemini's quota was exhausted, ClassGuard seamlessly failed over to Groq and kept detecting violations correctly. The monitoring never stops.

---

## STEP 9 — Specialty Six: Fail-Closed Safety

ON SCREEN: "Monitoring unavailable" alert example

NARRATION:
The sixth specialty is a safety principle called fail-closed.
Here's the danger with most systems: if the AI ever fails, they quietly mark everything as safe... and you'd never know you were blind. ClassGuard does the opposite. If no AI can judge a statement, it does not stay silent. It raises an alert that monitoring is degraded, and sends it for human review. In safety, silence is the enemy... and we designed against it.

---

## STEP 10 — Specialty Seven: Human-in-the-Loop Review

ON SCREEN: Review Queue page

NARRATION:
The seventh specialty is the human in the loop.
ClassGuard supports moderators... it does not replace them. Confident, serious cases are escalated. But anything borderline or uncertain is routed to a person to make the final call, through a dedicated review queue. The AI does the heavy lifting at scale... humans keep the final judgment.

---

## STEP 11 — Specialty Eight: Instant Email Alerts

ON SCREEN: Example alert email from Formspree

NARRATION:
The eighth specialty is instant alerting.
When a statement is both serious and high-confidence, ClassGuard immediately emails an alert to the administrator... with the statement, its severity, the reason, and the time. The right people are informed the moment it matters, without staring at a screen all day.

---

## STEP 12 — Specialty Nine: Audit Trail and Analytics

ON SCREEN: Audit log / analytics view

NARRATION:
The ninth specialty is accountability.
Every automatic flag and every human decision is recorded in an audit trail, along with the exact version of the rules that produced it. This makes the system reproducible, transparent, and ready for reporting... so administrators can track trends and answer for every decision.

---

## STEP 13 — The Technology, Briefly

ON SCREEN: Tech stack slide

NARRATION:
Briefly, the technology.
The dashboard is built with React and TanStack. The backend is a high-performance Python engine using FastAPI. Data is stored in MongoDB. Security is handled with token-based authentication and encrypted passwords. And the intelligence comes from a flexible, multi-provider AI layer... combining Gemini, Groq, and OpenRouter for both transcription and moderation.

---

## STEP 14 — Honest Limitations

ON SCREEN: "Current Limitations" slide

NARRATION:
Now, to be honest about today's limitations.
The system is only as accurate as the audio it hears... noisy speech can weaken detection. Free AI tiers limit heavy continuous use, so production scale will need paid plans. And like any AI, it is not perfect... which is exactly why human review exists. We see these not as flaws, but as the roadmap.

---

## STEP 15 — Future Growth

ON SCREEN: Roadmap slide

NARRATION:
And the future is exciting.
We plan to support more Indian regional languages, analyse on-screen visuals and not just speech, and integrate directly with platforms like Zoom and Google Meet. Over time, we can train our own custom model to cut costs and boost accuracy, and add full compliance reporting for schools and institutions.

---

## STEP 16 — Closing

ON SCREEN: Logo + tagline

NARRATION:
ClassGuard AI brings real-time, multilingual, intelligent safety to the online classroom.
It catches problems early... it keeps humans in control... and it never goes silent.
Protecting students. Supporting teachers. Building trust... at scale.
This is ClassGuard AI. Thank you.
