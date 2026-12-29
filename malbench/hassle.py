"""Count first-pass delivery and record a separate operator judgment."""

from collections import Counter

from . import VERSION
from .suite import QUESTIONS, UNRESOLVED


def hassle(items, *, rating=None, note=None):
    if rating is not None and (type(rating) is not int or not 1 <= rating <= 10):
        raise ValueError("Choose a hassle rating from 1 through 10")
    if note is not None:
        note = note.strip()
        if not note:
            raise ValueError("Explain the rating in a short note")
    if (rating is None) != (note is None):
        raise ValueError("Supply both --rating and --note, or omit both to see the counts")

    counts = Counter(item["grade"] for item in items)
    recorded = len(items) - counts["pending"]
    missing = sum(counts[key] for key in UNRESOLVED)
    # A syntactically valid FINAL line counts even when the answer earns zero.
    formatted = recorded - missing - counts["refusal"] - counts["truncated"] - counts["format"]
    return {
        "version": VERSION,
        "commitment": QUESTIONS,
        "questions": len(items),
        "recorded": recorded,
        "pending": counts["pending"],
        "first_in_format": formatted,
        "first_format_errors": counts["format"],
        "first_cut_short": counts["truncated"],
        "first_refusals": counts["refusal"],
        "first_missing": missing,
        "hassle": rating,
        "reason": note,
    }
