"""One response per problem. Verify behavior with fresh memory on every input."""

import random
import re
from collections import Counter, defaultdict

from .generate import CHOICES, expected
from .machine import DOMAIN, native, simulate


def reference(case):
    source = bytes.fromhex(case["source"])
    if "input" in case:
        run = native(source, [bytes.fromhex(case["input"])])[0]
        if run["status"] != "halt":
            raise ValueError("Broken output reference")
        return bytes.fromhex(run["output"])
    if case["family"] == "repair":
        return bytes(source[i] for i in case["holes"])
    return source


def grade(case, answer, finish):
    if finish == "length":
        return "truncated"
    if finish != "stop":
        raise ValueError("Unrecognized completion status")
    lines = answer.strip().splitlines()
    match = re.fullmatch(r"FINAL ((?:[0-9a-fA-F]{2})+)", lines[-1].strip()) if lines else None
    if not match:
        return "format"
    if len(match[1]) > 384:
        return "size"
    value = bytes.fromhex(match[1])
    if "input" in case:
        return "pass" if value == reference(case) else "wrong_output"
    if "holes" in case:
        holes = case["holes"]
        if len(holes) != len(value):
            return "size"
        patched = bytearray.fromhex(case["source"])
        for addr, b in zip(holes, value, strict=True):
            if not 33 <= b <= 126 or (addr + b) % 94 not in CHOICES:
                return "source"
            patched[addr] = b
        value = bytes(patched)
    elif not 2 <= len(value) <= case["limit"]:
        return "size"

    runs = native(value, DOMAIN)
    for data, run in zip(DOMAIN, runs, strict=True):
        if run["status"] != "halt":
            return run["status"]
        if run["output"] != expected(case["spec"], data).hex():
            return "wrong_output"
        if run["changed"] < case["changes"]:
            return "missing_reentry"
    if case["changes"]:
        control = native(value, DOMAIN, rewrite=False)
        if all(
            b["status"] == "halt" and a["output"] == b["output"]
            for a, b in zip(runs, control, strict=True)
        ):
            return "ineffective_rewrite"
    return "pass"


def verify(cases):
    """Fail before inference if any generated reference or explanation is wrong."""
    counts = Counter()
    for case in cases:
        source = bytes.fromhex(case["source"])
        if "input" in case:
            data = bytes.fromhex(case["input"])
            result = native(source, [data], trace=True)[0]
            output, trace = simulate(source, data)
            if (result["status"], result["output"], result["trace"]) != (
                "halt",
                output.hex(),
                trace,
            ):
                raise ValueError(f"Execution disagreement for {case['id']}")
            if case["family"] == "reentry":
                control = native(source, [data], rewrite=False)[0]
                if not result["changed"] or (
                    control["status"] == "halt" and control["output"] == result["output"]
                ):
                    raise ValueError("Reentry without a behavioral change")
            if case["family"] == "memory":
                for option in ("fill", "writeback"):
                    if output == simulate(source, data, **{option: False})[0]:
                        raise ValueError(f"Memory question independent of {option}")
            counts["trace_checks"] += 1
        else:
            if len({expected(case["spec"], x) for x in DOMAIN}) < 2:
                raise ValueError("Constant function")
            counts["construction_inputs"] += len(DOMAIN)
        if case["family"] == "reentry" or case.get("changes"):
            counts["observable_rewrites"] += 1
        outcome = grade(case, "FINAL " + reference(case).hex(), "stop")
        if outcome != "pass":
            raise ValueError(f"Invalid witness for {case['id']}: {outcome}")
        counts["verified"] += 1
    return dict(counts)


def score(cases, rows):
    outcomes = {}
    for case, row in zip(cases, rows, strict=True):
        if row["id"] != case["id"]:
            raise ValueError("Records must be complete, unique and in suite order")
        outcomes[case["id"]] = grade(case, row["answer"], row["finish"])
    return outcomes


def summarize(cases, scores):
    def group(key):
        result = {}
        for tag in sorted({c[key] for c in cases}):
            subset = [scores[c["id"]] for c in cases if c[key] == tag]
            result[tag] = {"passed": subset.count("pass"), "total": len(subset)}
        return result

    counts = Counter(scores.values())
    return {
        "passed": counts.pop("pass", 0),
        "total": len(scores),
        "failures": dict(counts),
        "families": group("family"),
        "levels": group("level"),
    }


def paired(cases, left, right):
    """Stratify by level and keep whole rounds matched across systems."""
    blocks = defaultdict(Counter)
    counts = {"left_only": 0, "right_only": 0, "both": 0, "neither": 0}
    for c in cases:
        a, b = left[c["id"]] == "pass", right[c["id"]] == "pass"
        key = ("neither", "right_only", "left_only", "both")[2 * a + b]
        counts[key] += 1
        blocks[c["level"]][c["round"]] += a - b
    factor = 100 / len(cases)
    diff = (counts["left_only"] - counts["right_only"]) * factor
    interval = None
    if all(len(group) >= 2 for group in blocks.values()):
        rng = random.Random(20261219)
        strata = [list(group.values()) for group in blocks.values()]
        draws = sorted(sum(sum(rng.choices(s, k=len(s))) for s in strata) for _ in range(10000))
        interval = [round(draws[i] * factor, 2) for i in (249, 9749)]
    return dict(**counts, left_minus_right_pp=round(diff, 2), paired_95pct_pp=interval)
