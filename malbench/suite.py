"""Pinned prompts and offline grading data for the December 2026 examination."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = "ceff849bc0f83bc67c30cff8c3416f49cb4ef7d5b1f90387ca3038f3eb33e789"
CHECKS = "17f01f4e05455bd597eac2ad26ec612f79f95df0c07c280fab922230cad31d62"
SECTIONS = ("trace", "jump", "trits", "repair", "synth", "mixed", "frontier")
UNRESOLVED = ("timeout", "multiple_turns", "unresolved")


def encoded(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def digest(obj):
    return hashlib.sha256(encoded(obj).encode()).hexdigest()


def load(folder=ROOT / "exam"):
    prompts = json.loads((folder / "questions.json").read_bytes())
    checks = json.loads((folder / "checks.json").read_bytes())
    if digest(prompts) != QUESTIONS or digest(checks) != CHECKS:
        raise ValueError("Exam data changed. Restore the two original files in exam/.")
    if len(prompts) != 140 or len({p["id"] for p in prompts}) != 140:
        raise ValueError("Expected 140 distinct questions")
    for p, c in zip(prompts, checks, strict=True):
        if p["id"] != c["id"] or set(p) != {"id", "prompt"}:
            raise ValueError("Question and check IDs disagree")
    return prompts, checks


def responses(path, questions, *, partial=False):
    data = path.read_bytes()
    if data and not data.endswith(b"\n"):
        raise ValueError("Unterminated response record")
    lines = data.splitlines()
    if (not partial and len(lines) != len(questions)) or len(lines) > len(questions):
        raise ValueError(
            f"Got {len(lines)} rows, expected {len(questions)}. Use --partial for a prefix."
        )
    rows = []
    for i, (line, q) in enumerate(zip(lines, questions, strict=False), 1):
        r = json.loads(line)
        if not isinstance(r, dict) or (
            r.get("id") != q["id"]
            or r.get("commitment") != QUESTIONS
            or not isinstance(r.get("answer"), str)
            or r.get("finish") not in ("stop", "length", "refusal", *UNRESOLVED)
        ):
            raise ValueError(f"Wrong exam, misaligned response or unexpected record on line {i}")
        rows.append(r)
    return rows
