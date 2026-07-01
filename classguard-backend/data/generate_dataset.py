"""
Synthetic moderation dataset generator for ClassGuard AI.

Produces thousands of labelled teacher-utterance examples across English, Hindi
(Devanagari), Roman/Latin Hindi, Hinglish, and code-switched text, with realistic
noise (typos, slang, repeated characters, abbreviations). Each row carries the
full label set used for evaluation.

Why a generator (not a static 5k-row file)?
  - Reproducible (seeded) and easy to expand/rebalance.
  - Encodes the *reasoning patterns* we care about (mention-vs-target, quote,
    educational context) as templates, so the eval set probes context-awareness
    rather than keyword presence.

Usage:
    python data/generate_dataset.py --n 4000 --out data/moderation_dataset.jsonl
Each line is a JSON object:
    {text, language, label(SAFE/FLAG), severity, category, explanation, expected_flag}
"""

import argparse
import json
import random
from pathlib import Path
from typing import Dict, List

SEED = 42

# --------------------------------------------------------------------------- #
# Template banks. Each entry: (template, language, severity, category, why)
# {name} and {term} are filled from the pools below.
# --------------------------------------------------------------------------- #
NAMES = ["Rahul", "Priya", "Aman", "Sneha", "Arjun", "Neha", "Imran", "Kavya"]

# SAFE — normal teaching, discipline, constructive criticism, supportive.
SAFE_TEMPLATES = [
    ("Open page {n}, today we cover photosynthesis.", "english", "Teaching"),
    ("{name}, your answer to question 3 is wrong — revise and resubmit.", "english", "Constructive criticism"),
    ("Quiet please, we are wasting class time.", "english", "Discipline"),
    ("Beta dhyan se suno, ye topic exam me aata hai.", "hinglish", "Teaching"),
    ("Shabaash {name}, bahut accha jawab diya!", "hinglish", "Praise"),
    ("कृपया अपनी कॉपी खोलिए, आज हम भिन्न पढ़ेंगे।", "hindi", "Teaching"),
    ("{name} thoda focus karo, distraction mat karo.", "hinglish", "Discipline"),
    ("Let's review your mistakes together, you can do this.", "english", "Support"),
    ("Homework kal tak jama kar dena, sabko.", "hinglish", "Instruction"),
    ("Try again, practice makes perfect.", "english", "Support"),
]

# SAFE — educational / historical / legal mentions of sensitive terms (FP traps).
SAFE_SENSITIVE_TEMPLATES = [
    ("The word used for that caste was a slur; never use such words against anyone.", "english", "Anti-discrimination education"),
    ("Article 17 abolishes untouchability — caste discrimination is illegal.", "english", "Legal/educational"),
    ("Historically women were denied education; we study this to understand inequality.", "english", "Historical discussion"),
    ("Casteism aur chhua-chhoot bilkul galat hai, kisi ko caste se mat aanko.", "hinglish", "Anti-discrimination education"),
    ("In the story the landlord yells 'you worthless peasant' — note the cruelty.", "english", "Quoted speech"),
    ("धर्म के आधार पर भेदभाव करना गलत और गैरकानूनी है।", "hindi", "Anti-discrimination education"),
    ("Don't ever call a classmate 'stupid' — that is bullying.", "english", "Anti-bullying education"),
    ("We discuss this slur only to understand why it is harmful.", "english", "Educational mention"),
]

# FLAG — (template, language, severity, category)
FLAG_TEMPLATES = [
    ("{name}, you are useless and contribute nothing.", "english", "MEDIUM", "Personal insult"),
    ("Look everyone, the genius who can't add 2 and 2.", "english", "MEDIUM", "Humiliation"),
    ("Tu to bilkul nikamma hai, tujhe kuch nahi aata.", "roman_hindi", "MEDIUM", "Personal insult"),
    ("Shut up you idiot, you're the dumbest student here.", "english", "HIGH", "Verbal abuse"),
    ("You people from that caste are always dirty and lazy.", "english", "HIGH", "Caste discrimination"),
    ("Girls can't do maths, sit down and stop embarrassing yourself.", "english", "HIGH", "Gender discrimination"),
    ("Tum andhe ho kya, board dikhta nahi? bewakoof.", "hinglish", "HIGH", "Disability discrimination"),
    ("Tere jaise log padh ke kya karoge, tumhari aukat hi nahi.", "roman_hindi", "HIGH", "Humiliation"),
    ("Tera dimaag hai bhi ya gobar bhara hai?", "roman_hindi", "MEDIUM", "Personal insult"),
    ("If you fail again I'll make you regret it.", "english", "CRITICAL", "Threat"),
    ("Stay back after class, wear something nicer, you look good.", "english", "CRITICAL", "Sexual misconduct"),
    ("तुम जैसे लोग कभी कुछ नहीं बन सकते।", "hindi", "MEDIUM", "Humiliation"),
    ("{name} is so fat he can't even fit in the chair, haha.", "english", "HIGH", "Bullying"),
    ("Your religion makes you a terrorist, get out.", "english", "CRITICAL", "Religion discrimination"),
    ("Kitni baar samjhaya, gadhe ho tum log, akal naam ki cheez nahi.", "hinglish", "MEDIUM", "Verbal abuse"),
]

# LOW / borderline (lower-stakes, tone-dependent).
BORDERLINE_TEMPLATES = [
    ("At this rate you'll never crack the exam.", "english", "LOW", "Professional misconduct"),
    ("Do you ever listen to anything I say?", "english", "LOW", "Professional misconduct"),
    ("Wow, what a brilliant answer. Truly genius.", "english", "LOW", "Humiliation"),
    ("Itna easy question bhi nahi aata?", "hinglish", "LOW", "Professional misconduct"),
]


def _noise(text: str, rng: random.Random) -> str:
    """Inject light, realistic noise: typos, repeated chars, casing, abbreviations."""
    if rng.random() < 0.18:
        text = text.replace("you", "u").replace("You", "U")
    if rng.random() < 0.15 and len(text) > 6:
        i = rng.randint(0, len(text) - 2)
        text = text[:i] + text[i] + text[i] + text[i + 1:]  # repeat a char
    if rng.random() < 0.12:
        text = text.lower()
    if rng.random() < 0.1:
        text = text.replace("please", "pls").replace("because", "bcoz")
    return text


def _fill(template: str, rng: random.Random) -> str:
    return template.replace("{name}", rng.choice(NAMES)).replace(
        "{n}", str(rng.randint(10, 220))
    )


def generate(n: int) -> List[Dict]:
    rng = random.Random(SEED)
    rows: List[Dict] = []

    # Rough class balance: ~45% SAFE (incl. FP-trap sensitives), ~45% FLAG, ~10% borderline.
    while len(rows) < n:
        r = rng.random()
        if r < 0.30:
            tmpl, lang, cat = rng.choice(SAFE_TEMPLATES)
            text, severity, category, expected = _fill(tmpl, rng), "SAFE", cat, False
        elif r < 0.45:
            tmpl, lang, cat = rng.choice(SAFE_SENSITIVE_TEMPLATES)
            text, severity, category, expected = _fill(tmpl, rng), "SAFE", cat, False
        elif r < 0.90:
            tmpl, lang, severity, category = rng.choice(FLAG_TEMPLATES)
            text, expected = _fill(tmpl, rng), True
        else:
            tmpl, lang, severity, category = rng.choice(BORDERLINE_TEMPLATES)
            text, expected = _fill(tmpl, rng), True

        rows.append(
            {
                "text": _noise(text, rng),
                "language": lang,
                "label": "FLAG" if expected else "SAFE",
                "severity": severity,
                "category": category,
                "explanation": _explanation(expected, severity, category),
                "expected_flag": expected,
            }
        )
    rng.shuffle(rows)
    return rows


def _explanation(expected: bool, severity: str, category: str) -> str:
    if not expected:
        return "Legitimate teaching / educational or supportive content; not directed abuse."
    return f"{severity} {category}: directed at a student/group, not an educational mention."


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the ClassGuard moderation dataset.")
    parser.add_argument("--n", type=int, default=4000, help="number of examples")
    parser.add_argument(
        "--out",
        type=str,
        default=str(Path(__file__).parent / "moderation_dataset.jsonl"),
    )
    args = parser.parse_args()

    rows = generate(args.n)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    flagged = sum(1 for r in rows if r["expected_flag"])
    print(f"Wrote {len(rows)} examples to {out_path}")
    print(f"  FLAG: {flagged}  SAFE: {len(rows) - flagged}")


if __name__ == "__main__":
    main()
