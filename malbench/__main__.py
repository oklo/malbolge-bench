"""Generate, inspect, run and compare Malbolge Bench problems offline."""

import argparse
import json
import os
from pathlib import Path

from .grading import paired, reference, score, summarize, verify
from .machine import native
from .prompts import question
from .runner import run
from .suite import build, load, responses


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    p = commands.add_parser("build", help="freeze and verify a new question set")
    p.add_argument("suite", type=Path)
    p.add_argument("--practice", action="store_true", help="fixed public seed")
    p.add_argument("--repeats", type=int, default=5, help="rounds per level (default 5)")
    for action in ("verify", "example", "run", "grade", "compare"):
        p = commands.add_parser(action)
        p.add_argument("suite", type=Path)
        if action == "example":
            p.add_argument("id", help="practice item, for example r01-reentry")
            p.add_argument("--solution", action="store_true")
        if action == "run":
            p.add_argument("out", type=Path)
            p.add_argument("--model", required=True)
            p.add_argument(
                "--revision", required=True, help="checkpoint, quantization, server and template"
            )
            p.add_argument("--url", default="http://127.0.0.1:8080/v1")
            p.add_argument(
                "--effort", choices=("default", "none", "low", "medium", "high"), default="default"
            )
            p.add_argument("--resume", action="store_true")
            p.add_argument(
                "--count", type=int, help="planned pause after this many additional requests"
            )
        if action in ("grade", "compare"):
            p.add_argument("left", type=Path, help="responses JSONL")
        if action == "compare":
            p.add_argument("right", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        result = build(args.suite, practice=args.practice, repeats=args.repeats)
    elif args.action == "run":
        kwargs = vars(args).copy()
        kwargs.pop("action")
        run(**kwargs)
        return
    else:
        cases, commitment = load(args.suite)
        if args.action == "verify":
            result = dict(commitment=commitment, **verify(cases))
        elif args.action == "example":
            if not json.loads((args.suite / "manifest.json").read_bytes())["practice"]:
                parser.error("Examples are available only for --practice suites")
            selected = [c for c in cases if c["id"] == args.id]
            if not selected:
                parser.error("Unknown id")
            case = selected[0]
            print(question(case))
            if args.solution:
                print("\nFINAL", reference(case).hex())
                if "input" in case:
                    result = native(
                        bytes.fromhex(case["source"]), [bytes.fromhex(case["input"])], trace=True
                    )[0]
                    print("step   C   D  op      A    M[D]")
                    for i, row in enumerate(result["trace"], 1):
                        print("{:4d} {:3d} {:3d} {:3d} {:6d} {:6d}".format(i, *row))
            return
        else:
            left = score(cases, responses(args.left, cases, commitment))
            if args.action == "grade":
                result = dict(commitment=commitment, **summarize(cases, left))
            else:
                right = score(cases, responses(args.right, cases, commitment))
                result = dict(
                    commitment=commitment,
                    left=summarize(cases, left),
                    right=summarize(cases, right),
                    **paired(cases, left, right),
                )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
