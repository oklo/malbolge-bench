"""Generate and reopen immutable, seed-reproducible question sets."""

import hashlib
import json
import secrets
from pathlib import Path

from . import VERSION
from .generate import PRACTICE, generate
from .grading import verify
from .prompts import question


def encoded(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    )


def digest(obj):
    return hashlib.sha256(encoded(obj).encode()).hexdigest()


def public(cases):
    return [{"id": c["id"], "prompt": question(c)} for c in cases]


def jsonl(rows):
    return "".join(encoded(r) + "\n" for r in rows)


def build(path, *, practice=False, repeats=5):
    if path.exists():
        raise FileExistsError(f"Refusing to replace {path}")
    seed = PRACTICE if practice else secrets.token_hex(32)
    cases = generate(seed, repeats)
    result = verify(cases)
    rows = public(cases)
    commitment = digest({"version": VERSION, "questions": rows})
    manifest = {
        "version": VERSION,
        "seed": seed,
        "repeats": repeats,
        "practice": practice,
        "commitment": commitment,
        "case_digest": digest(cases),
    }
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    (path / "manifest.json").write_text(encoded(manifest) + "\n", encoding="utf-8")
    (path / "questions.jsonl").write_bytes(jsonl(rows).encode())
    return dict(version=VERSION, practice=practice, commitment=commitment, **result)


def load(path):
    manifest = json.loads((path / "manifest.json").read_bytes())
    if manifest["version"] != VERSION or manifest["practice"] != (manifest["seed"] == PRACTICE):
        raise ValueError("Unexpected suite version or practice flag")
    cases = generate(manifest["seed"], manifest["repeats"])
    rows = public(cases)
    if (
        digest(cases) != manifest["case_digest"]
        or digest({"version": VERSION, "questions": rows}) != manifest["commitment"]
        or (path / "questions.jsonl").read_bytes() != jsonl(rows).encode()
    ):
        raise ValueError("Suite changed. Use the original generator and files.")
    return cases, manifest["commitment"]


def responses(path: Path, cases, commitment, *, partial=False):
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        raise ValueError("Unterminated response record")
    rows = [json.loads(line) for line in raw.splitlines()]
    if (not partial and len(rows) != len(cases)) or len(rows) > len(cases):
        raise ValueError("Incomplete or oversized response file")
    for row, case in zip(rows, cases, strict=False):
        if (
            row["id"] != case["id"]
            or row["commitment"] != commitment
            or not isinstance(row["answer"], str)
            or row["finish"] not in ("stop", "length")
        ):
            raise ValueError("Misaligned responses, provider error or different suite")
    return rows
