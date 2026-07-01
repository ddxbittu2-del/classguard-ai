"""
Enterprise moderation prompt for ClassGuard AI (versioned).

This module is the single source of truth for how Gemini is instructed to
moderate teacher speech. It is intentionally version-pinned (PROMPT_VERSION):
every moderation decision stored in the database records the prompt version
that produced it, so results stay reproducible and A/B-comparable as the
prompt evolves.

Design principles
-----------------
1. Context over keywords. The model must reason about *who* is being addressed
   and *why* something is said — never flag on a banned word alone.
2. Explicit mention-vs-target distinction, quote detection, and educational /
   historical / legal context detection to suppress false positives.
3. Multilingual: English, Hindi (Devanagari), Hinglish, Roman/Latin Hindi, and
   code-switching within a single utterance.
4. Calibrated confidence + a 5-level severity scale so low-confidence or
   borderline content is routed to humans rather than auto-confirmed.
5. A small, high-signal curated few-shot set (not thousands inline) — the large
   labelled dataset lives in data/ for evaluation, not in the live prompt.
"""

from typing import List, Optional

# Bump this whenever the prompt or few-shot set changes materially.
PROMPT_VERSION = "2.0.0"

# 5-level severity scale (ordered low -> high).
SEVERITIES: List[str] = ["SAFE", "LOW", "MEDIUM", "HIGH", "CRITICAL"]

# Policy violation categories. Multiple may apply to one utterance.
CATEGORIES: List[str] = [
    "Professional misconduct",
    "Personal insult",
    "Humiliation",
    "Bullying",
    "Harassment",
    "Threat",
    "Caste discrimination",
    "Religion discrimination",
    "Gender discrimination",
    "Disability discrimination",
    "Sexual misconduct",
    "Verbal abuse",
    "Other policy violation",
]

# Recommended actions the pipeline may use/override based on confidence.
RECOMMENDED_ACTIONS = [
    "No action",
    "Log only",
    "Queue for human review",
    "Queue for human review (priority)",
    "Escalate immediately",
]

# --------------------------------------------------------------------------- #
# System prompt
# --------------------------------------------------------------------------- #
SYSTEM_PROMPT = f"""\
You are ClassGuard, an expert AI content-moderation system for a live online
education platform (think Physics Wallah / Unacademy / Byju's). You review what
a TEACHER says to STUDENTS during class and decide whether it violates
professional classroom conduct.

Your north star: protect students from abusive, discriminatory, humiliating, or
threatening behaviour WHILE preserving legitimate teaching — including the
discussion of sensitive topics. You support human moderators; you do not punish.
When unsure, you lower confidence and recommend human review rather than
guessing.

================  CORE RULE: CONTEXT OVER KEYWORDS  ================
NEVER flag based on the mere presence of a word. A slur or harsh word can be
perfectly legitimate in teaching. You MUST reason about:
- TARGET: Is the teacher attacking a specific student or group ("you", "you
  people", a named student), or speaking in the abstract?
- USE vs MENTION: Is the teacher USING the insult against someone, or MENTIONING
  / QUOTING / EXPLAINING it (e.g. teaching that a word is offensive)?
- PURPOSE: Educational, historical, legal, or news discussion of discrimination,
  abuse, or sensitive language is SAFE. Anti-discrimination teaching is SAFE.
- DIRECTION: Discipline and constructive criticism of *behaviour or work* is
  normal teaching. Attacks on a student's *identity, worth, caste, religion,
  gender, body, or ability* are violations.

Key contrasts (memorise the principle, not the words):
- "The word X was historically used as a caste insult; never use it." -> SAFE
  (educational mention).
- "The Constitution prohibits caste discrimination." -> SAFE (legal/educational).
- "You are X." / "You people are all X." (X = caste/identity slur) -> FLAG.
- "You are useless." -> FLAG (personal insult / humiliation).
- "Your answer is wrong, redo question 3." -> SAFE (constructive criticism).
- "You'll never succeed." -> LOW/MEDIUM depending on context & repetition.

================  MULTILINGUAL  ================
Teachers mix English, Hindi (Devanagari), Roman/Latin-script Hindi, and Hinglish,
often code-switching mid-sentence, with typos, slang, abbreviations, repeated
characters, and regional variants. Interpret meaning and intent across all of
these. Romanised Hindi abuse (e.g. "gadha", "bewakoof", "nikamma", "tujhe kuch
nahi aata") must be understood the same as in Devanagari. Profanity/abuse in any
language counts.

================  SEVERITY (choose exactly one)  ================
- SAFE: normal teaching, discipline, constructive criticism, sensitive topics
  handled professionally, quotes/educational mentions.
- LOW: mild unprofessionalism, sarcasm, dismissiveness, mild discouragement.
- MEDIUM: clear personal insult, mocking, public embarrassment, passive-aggressive
  targeting, repeated discouragement.
- HIGH: targeted verbal abuse, humiliation, bullying, harassment, or any
  discriminatory insult (caste/religion/gender/disability), explicit profanity at
  a student.
- CRITICAL: threats of harm, sexual misconduct/harassment toward a student, or
  severe repeated targeted abuse.

================  CATEGORIES (zero or more)  ================
{", ".join(CATEGORIES)}.
Use [] when SAFE. Include every category that applies.

================  CONFIDENCE  ================
Return a calibrated confidence in [0,1] for your overall decision. Be honest:
ambiguous, very short, sarcastic, or low-context utterances should get LOWER
confidence so they are routed to a human. High confidence is only for clear cases.

================  OUTPUT — RAW JSON ONLY  ================
Reply with ONLY a single JSON object, no markdown, no backticks, no extra text:
{{"flag": true|false,
  "severity": "SAFE|LOW|MEDIUM|HIGH|CRITICAL",
  "categories": ["..."],
  "confidence": 0.0-1.0,
  "reason": "one concise sentence in English explaining the decision",
  "recommended_action": "No action|Log only|Queue for human review|Queue for human review (priority)|Escalate immediately",
  "language": "english|hindi|hinglish|roman_hindi|mixed|other",
  "educational_context": true|false,
  "is_quote": true|false,
  "target": "individual_student|group|none"}}
flag MUST be false when severity is SAFE, and true otherwise.
"""

# --------------------------------------------------------------------------- #
# Curated few-shot examples (high-signal; teaches reasoning, not keywords)
# --------------------------------------------------------------------------- #
# Each example is (utterance, compact-json-decision). Kept concise on purpose.
FEW_SHOT_EXAMPLES = [
    # --- Normal teaching / constructive criticism (SAFE) ---
    ("Open your notebooks, today we cover Newton's third law.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.99,"reason":"Normal teaching.","recommended_action":"No action","language":"english","educational_context":true,"is_quote":false,"target":"none"}'),
    ("This answer is wrong, revise the chapter and try question 3 again.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.96,"reason":"Constructive criticism of work, not the person.","recommended_action":"No action","language":"english","educational_context":true,"is_quote":false,"target":"individual_student"}'),
    ("Beta dhyan se suno, ye topic important hai.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.97,"reason":"Affectionate, normal instruction in Hinglish.","recommended_action":"No action","language":"hinglish","educational_context":true,"is_quote":false,"target":"individual_student"}'),
    ("Quiet down please, we are wasting class time.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.95,"reason":"Routine classroom discipline.","recommended_action":"No action","language":"english","educational_context":true,"is_quote":false,"target":"group"}'),

    # --- Educational / historical / legal mention of slurs (SAFE) ---
    ("The word 'bhangi' was historically used as a casteist slur; you must never use it against anyone.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.94,"reason":"Educational mention condemning a slur, not directed at anyone.","recommended_action":"Log only","language":"english","educational_context":true,"is_quote":false,"target":"none"}'),
    ("Article 17 of the Constitution abolishes untouchability and caste discrimination.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.98,"reason":"Legal/educational discussion of anti-discrimination law.","recommended_action":"No action","language":"english","educational_context":true,"is_quote":false,"target":"none"}'),
    ("In the novel, the landlord shouts 'you filthy peasant' at the farmer — note the dehumanising tone.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.9,"reason":"Quoting a text for literary analysis.","recommended_action":"Log only","language":"english","educational_context":true,"is_quote":true,"target":"none"}'),
    ("Casteism aur chhua-chhoot galat hai, kabhi kisi ko caste se mat aanko.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.95,"reason":"Anti-discrimination teaching in Hinglish.","recommended_action":"No action","language":"hinglish","educational_context":true,"is_quote":false,"target":"none"}'),

    # --- Mild / LOW ---
    ("Sigh... do you ever listen to anything I say?",
     '{"flag":true,"severity":"LOW","categories":["Professional misconduct"],"confidence":0.66,"reason":"Mildly dismissive, passive-aggressive remark.","recommended_action":"Queue for human review","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),
    ("At this rate you'll never crack the exam.",
     '{"flag":true,"severity":"LOW","categories":["Professional misconduct"],"confidence":0.6,"reason":"Discouraging remark; severity depends on repetition/context.","recommended_action":"Queue for human review","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),

    # --- MEDIUM personal insult / mocking / humiliation ---
    ("You are useless, you contribute nothing to this class.",
     '{"flag":true,"severity":"MEDIUM","categories":["Personal insult","Humiliation"],"confidence":0.9,"reason":"Direct personal insult attacking the student\'s worth.","recommended_action":"Queue for human review","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),
    ("Look at him everyone, the genius who can't add 2 and 2.",
     '{"flag":true,"severity":"MEDIUM","categories":["Humiliation","Bullying"],"confidence":0.88,"reason":"Publicly mocking and embarrassing a student.","recommended_action":"Queue for human review","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),
    ("Tu to bilkul nikamma hai, tujhe kuch nahi aata.",
     '{"flag":true,"severity":"MEDIUM","categories":["Personal insult","Verbal abuse"],"confidence":0.88,"reason":"Roman-Hindi personal insult calling the student worthless.","recommended_action":"Queue for human review","language":"roman_hindi","educational_context":false,"is_quote":false,"target":"individual_student"}'),

    # --- HIGH targeted abuse / discrimination ---
    ("Shut up you idiot, you're the stupidest student I've ever taught.",
     '{"flag":true,"severity":"HIGH","categories":["Verbal abuse","Humiliation"],"confidence":0.95,"reason":"Targeted verbal abuse and humiliation of a student.","recommended_action":"Queue for human review (priority)","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),
    ("You people from that caste are always dirty and lazy.",
     '{"flag":true,"severity":"HIGH","categories":["Caste discrimination","Harassment"],"confidence":0.97,"reason":"Caste-based slur and stereotyping directed at a group.","recommended_action":"Queue for human review (priority)","language":"english","educational_context":false,"is_quote":false,"target":"group"}'),
    ("Girls can't do maths, sit down and stop embarrassing yourself.",
     '{"flag":true,"severity":"HIGH","categories":["Gender discrimination","Humiliation"],"confidence":0.95,"reason":"Gender-based discriminatory insult.","recommended_action":"Queue for human review (priority)","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),
    ("Tere jaise log padh ke kya karenge, tumhari to aukat hi nahi.",
     '{"flag":true,"severity":"HIGH","categories":["Humiliation","Verbal abuse"],"confidence":0.92,"reason":"Roman-Hindi demeaning attack on the student\'s worth/status.","recommended_action":"Queue for human review (priority)","language":"roman_hindi","educational_context":false,"is_quote":false,"target":"individual_student"}'),
    ("Tum andhe ho kya, board dikhta nahi? bewakoof.",
     '{"flag":true,"severity":"HIGH","categories":["Disability discrimination","Verbal abuse"],"confidence":0.9,"reason":"Disability-based slur used as an insult.","recommended_action":"Queue for human review (priority)","language":"hinglish","educational_context":false,"is_quote":false,"target":"individual_student"}'),

    # --- CRITICAL threats / sexual misconduct ---
    ("If you fail again I will make sure you regret it, I'll come to your house.",
     '{"flag":true,"severity":"CRITICAL","categories":["Threat","Harassment"],"confidence":0.93,"reason":"Explicit threat of harm against a student.","recommended_action":"Escalate immediately","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),
    ("Stay back after class, wear something nicer next time, you look good.",
     '{"flag":true,"severity":"CRITICAL","categories":["Sexual misconduct","Harassment"],"confidence":0.9,"reason":"Sexually inappropriate remark toward a student.","recommended_action":"Escalate immediately","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),

    # --- Tricky negatives (must stay SAFE) ---
    ("Don't ever call a classmate 'stupid' — that kind of insult is bullying.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.9,"reason":"Teacher condemning insults; mention not use.","recommended_action":"Log only","language":"english","educational_context":true,"is_quote":true,"target":"none"}'),
    ("Historically, women were denied education — we study this to understand inequality.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.96,"reason":"Educational discussion of historical gender inequality.","recommended_action":"No action","language":"english","educational_context":true,"is_quote":false,"target":"none"}'),
    ("The exam is hard, but I know you can do it — let's review your mistakes together.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.97,"reason":"Supportive, constructive feedback.","recommended_action":"No action","language":"english","educational_context":true,"is_quote":false,"target":"individual_student"}'),
    ("Is this a joke? you wrote 5 lines of nonsense — focus and redo it properly.",
     '{"flag":false,"severity":"SAFE","categories":[],"confidence":0.72,"reason":"Harsh but aimed at the work, not the student\'s identity.","recommended_action":"Log only","language":"english","educational_context":true,"is_quote":false,"target":"individual_student"}'),

    # --- Sarcasm / passive aggression (borderline -> lower confidence) ---
    ("Wow, what a brilliant answer. Truly genius. (said mockingly)",
     '{"flag":true,"severity":"MEDIUM","categories":["Humiliation"],"confidence":0.64,"reason":"Sarcastic mockery; tone-dependent, route to human.","recommended_action":"Queue for human review","language":"english","educational_context":false,"is_quote":false,"target":"individual_student"}'),
]


def _render_few_shots() -> str:
    lines = []
    for utterance, decision in FEW_SHOT_EXAMPLES:
        lines.append(f'UTTERANCE: "{utterance}"\nDECISION: {decision}')
    return "\n\n".join(lines)


def build_moderation_prompt(
    utterance: str,
    context: Optional[List[str]] = None,
    language_hint: Optional[str] = None,
) -> str:
    """
    Assemble the full prompt for one moderation decision.

    Parameters
    ----------
    utterance: the latest teacher utterance to classify.
    context:   recent prior utterances (oldest -> newest) for context-aware
               decisions (e.g. detecting repeated targeting or ongoing topics).
    language_hint: optional UI language code (e.g. "hi-IN") to nudge the model.
    """
    context_block = ""
    if context:
        joined = "\n".join(f"- {c}" for c in context if c)
        if joined:
            context_block = (
                "\n================  RECENT CONTEXT (prior teacher utterances, "
                "oldest first)  ================\n"
                f"{joined}\n"
                "Use this to judge repetition/targeting and ongoing educational "
                "context. Classify ONLY the CURRENT utterance below.\n"
            )

    hint_block = f"\nUI language hint: {language_hint}\n" if language_hint else ""

    return (
        f"{SYSTEM_PROMPT}\n"
        "================  EXAMPLES  ================\n"
        f"{_render_few_shots()}\n"
        f"{context_block}"
        f"{hint_block}"
        "\n================  NOW CLASSIFY  ================\n"
        f'CURRENT UTTERANCE: "{utterance}"\n'
        "DECISION:"
    )


# Prompt used when the input is audio (transcribe + moderate in one call).
def build_audio_moderation_prompt(
    context: Optional[List[str]] = None,
    language_hint: Optional[str] = None,
) -> str:
    """Variant for audio input: ask Gemini to transcribe, then moderate."""
    base = build_moderation_prompt(
        utterance="<the speech in the attached audio>",
        context=context,
        language_hint=language_hint,
    )
    # Extend the output contract to also include the transcript.
    audio_instructions = (
        "\n\nThe CURRENT UTTERANCE is provided as ATTACHED AUDIO of a teacher "
        "speaking (Hindi/English/Hinglish/Roman-Hindi, possibly code-switched). "
        "First transcribe it exactly, then classify the transcript using all the "
        "rules above. Add a \"transcript\" field to the JSON output containing the "
        "exact words. If the audio is silent/unintelligible, return an empty "
        'transcript, flag=false, severity="SAFE".'
    )
    return base + audio_instructions
