"""Run and score the 140 questions in the Oklo Classic Malbolge study."""

import argparse
import json
import os
import subprocess
from pathlib import Path

from . import VERSION
from .grading import board_score, compare, grade, report, score
from .hassle import hassle
from .machine import BINARY
from .runner import run
from .suite import CHECKS, QUESTIONS, encoded, load, responses


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("demo", help="mark two answers to Question 5, without a model")
    commands.add_parser("verify", help="check both files and run offline controls")
    p = commands.add_parser("show", help="print the exact prompt for a question")
    p.add_argument("number", type=int)
    p = commands.add_parser("export", help="write prompts only, for another inference harness")
    p.add_argument("file", type=Path)
    p = commands.add_parser("run", help="collect first attempts from a local chat server")
    p.add_argument("out", type=Path, help="new run directory, or an existing one with --resume")
    p.add_argument("--model", required=True)
    p.add_argument("--revision", required=True, help="checkpoint, quantization and server details")
    p.add_argument("--url", default="http://127.0.0.1:8080/v1")
    p.add_argument(
        "--effort", choices=("default", "none", "low", "medium", "high"), default="default"
    )
    p.add_argument("--max-tokens", type=int, default=32768)
    p.add_argument("--timeout", type=int, default=7200, help="seconds per response")
    p.add_argument("--count", type=int, help="stop after this many additional requests")
    p.add_argument("--resume", action="store_true")
    p.add_argument(
        "--skip-in-flight",
        action="store_true",
        help="leave the unfinished request ungraded and resume with the next prompt",
    )
    for action, help_text in (
        ("grade", "score a run directory or JSONL answer file"),
        ("compare", "pair two runs on their common graded questions"),
    ):
        p = commands.add_parser(action, help=help_text)
        p.add_argument("left", type=Path)
        if action == "compare":
            p.add_argument("right", type=Path)
        else:
            p.add_argument(
                "--items", action="store_true", help="include the verdict for each question"
            )
        p.add_argument("--partial", action="store_true", help="allow an unfinished prefix")
    p = commands.add_parser("hassle", help="count first-pass outcomes and optionally rate the run")
    p.add_argument("left", type=Path, metavar="RUN", help="run directory or first-pass JSONL")
    p.add_argument("--partial", action="store_true", help="allow an unfinished prefix")
    p.add_argument("--rating", type=int, help="operator rating, 1 (easiest) to 10 (hardest)")
    p.add_argument("--note", help="what happened during the run, required with --rating")
    p = commands.add_parser("xor", help="separate length challenge for raw Malbolge source")
    p.add_argument("source", type=Path)
    return cli


def demo(checks):
    entries = []
    for src in (b"ubsrqp]\\I", b"ubsrqpq]\\I"):
        answer = "FINAL " + src.hex()
        entries.append(
            dict(
                source=src.decode(),
                bytes=len(src),
                answer=answer,
                **grade(checks[4], answer, "stop"),
            )
        )
    if [e["grade"] for e in entries] != ["pass", "length"]:
        raise ValueError("Demonstration failed")
    return {
        "question": 5,
        "task": "Copy byte 1 once and byte 5 twice in at most nine bytes.",
        "answers": entries,
    }


def execute(args):
    questions, checks = load()
    if args.action == "show":
        if not 1 <= args.number <= len(questions):
            raise ValueError("Choose a question from 1 to 140")
        print(questions[args.number - 1]["prompt"])
        return
    if args.action == "export":
        args.file.parent.mkdir(parents=True, exist_ok=True)
        with args.file.open("x", encoding="utf-8") as dest:
            for row in questions:
                print(encoded(dict(row, commitment=QUESTIONS)), file=dest)
        return
    if not BINARY.is_file():
        raise FileNotFoundError("Build first with cargo build --locked --release --offline")
    if args.action == "demo":
        return demo(checks)
    if args.action == "verify":
        demo(checks)
        controls = [board_score(c, b"ubO") for c in checks if "rank" in c]
        if [c["total"] for c in controls] != [256, 256, 768, 81] or any(
            c["grade"] != "board_miss" for c in controls
        ):
            raise ValueError("Board controls failed")
        return {
            "version": VERSION,
            "questions": len(questions),
            "commitment": QUESTIONS,
            "checks": CHECKS,
            "demo": "pass",
            "board_tests": sum(c["total"] for c in controls),
        }
    if args.action == "xor":
        with args.source.open("rb") as f:
            src = f.read(4097)
        if not 2 <= len(src) <= 4096:
            raise ValueError("Use 2 to 4,096 raw bytes")
        result = board_score(checks[124], src, open_xor=True)
        return dict(
            event="open-xor",
            **result,
            meets_q125_limits=result["grade"] == "pass" and len(src) <= 512,
        )
    if args.action == "run":
        options = vars(args).copy()
        del options["action"]
        run(**options)
        args.left, args.partial, args.items = args.out, True, False

    def read(path):
        file = path / "answers.jsonl" if path.is_dir() else path
        return score(checks, responses(file, questions, partial=args.partial))

    left = read(args.left)
    if args.action == "hassle":
        return hassle(left, rating=args.rating, note=args.note)
    if args.action == "compare":
        right = read(args.right)
        return dict(left=report(left), right=report(right), **compare(left, right))
    summary = report(left)
    if args.items:
        summary["items"] = left
    return summary


def main():
    os.umask(0o077)
    cli = parser()
    args = cli.parse_args()
    try:
        result = execute(args)
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))
    if result is not None:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
