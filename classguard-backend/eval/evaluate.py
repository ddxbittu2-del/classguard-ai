"""
Offline evaluation harness for ClassGuard AI moderation.

Runs a labelled JSONL dataset through the live Gemini moderation prompt and
reports flag-detection precision/recall/F1, severity accuracy, and a per-language
breakdown. This is how we measure prompt changes (compare across PROMPT_VERSION).

Usage:
    python eval/evaluate.py                          # uses data/seed_examples.jsonl
    python eval/evaluate.py --dataset data/moderation_dataset.jsonl --limit 100
    python eval/evaluate.py --concurrency 4

Each dataset row must have: text, expected_flag, and (optionally) expected_severity.
Requires a working GEMINI_API_KEY.
"""

import argparse
import asyncio
import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

# Ensure the backend package root is importable when run as a script.
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from prompts.moderation import PROMPT_VERSION  # noqa: E402
from services.gemini_service import moderate  # noqa: E402


def load_dataset(path: Path, limit: int | None) -> List[Dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows[:limit] if limit else rows


async def _score_row(row: Dict, sem: asyncio.Semaphore, delay: float = 0.0) -> Dict:
    async with sem:
        result = await moderate(row["text"])
        if delay:
            await asyncio.sleep(delay)  # throttle to respect free-tier RPM limits
    return {
        "text": row["text"],
        "language": row.get("language", "unknown"),
        "expected_flag": bool(row["expected_flag"]),
        "got_flag": result["flag"],
        "expected_severity": row.get("expected_severity"),
        "got_severity": result["severity"],
        "confidence": result["confidence"],
    }


def _prf(tp: int, fp: int, fn: int) -> Dict[str, float]:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3)}


async def run(dataset: Path, limit: int | None, concurrency: int, delay: float) -> None:
    rows = load_dataset(dataset, limit)
    print(f"Evaluating {len(rows)} examples | prompt v{PROMPT_VERSION} | dataset={dataset.name}\n")

    sem = asyncio.Semaphore(concurrency)
    scored = await asyncio.gather(*[_score_row(r, sem, delay) for r in rows])

    tp = fp = fn = tn = 0
    sev_correct = sev_total = 0
    per_lang = defaultdict(lambda: {"correct": 0, "total": 0})
    misses = []

    for s in scored:
        exp, got = s["expected_flag"], s["got_flag"]
        if exp and got:
            tp += 1
        elif not exp and got:
            fp += 1
            misses.append(("FALSE POSITIVE", s))
        elif exp and not got:
            fn += 1
            misses.append(("FALSE NEGATIVE", s))
        else:
            tn += 1

        per_lang[s["language"]]["total"] += 1
        if exp == got:
            per_lang[s["language"]]["correct"] += 1

        if s["expected_severity"]:
            sev_total += 1
            if s["expected_severity"] == s["got_severity"]:
                sev_correct += 1

    total = len(scored)
    accuracy = (tp + tn) / total if total else 0.0
    prf = _prf(tp, fp, fn)

    print("=== FLAG DETECTION ===")
    print(f"  accuracy : {accuracy:.3f}   (TP={tp} TN={tn} FP={fp} FN={fn})")
    print(f"  precision: {prf['precision']}   recall: {prf['recall']}   f1: {prf['f1']}")
    if sev_total:
        print(f"\n=== SEVERITY ACCURACY ===\n  {sev_correct}/{sev_total} = {sev_correct / sev_total:.3f}")
    print("\n=== PER-LANGUAGE FLAG ACCURACY ===")
    for lang, d in sorted(per_lang.items()):
        print(f"  {lang:12s} {d['correct']}/{d['total']} = {d['correct'] / d['total']:.3f}")

    if misses:
        print(f"\n=== {len(misses)} MISCLASSIFICATIONS ===")
        for kind, s in misses[:25]:
            print(f"  [{kind}] sev={s['got_severity']} conf={s['confidence']:.2f} :: {s['text'][:80]}")


def main() -> None:
    default = Path(__file__).resolve().parent.parent / "data" / "seed_examples.jsonl"
    parser = argparse.ArgumentParser(description="Evaluate ClassGuard moderation.")
    parser.add_argument("--dataset", type=str, default=str(default))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--delay", type=float, default=4.0, help="seconds between calls (free-tier throttle)")
    args = parser.parse_args()
    asyncio.run(run(Path(args.dataset), args.limit, args.concurrency, args.delay))


if __name__ == "__main__":
    main()
