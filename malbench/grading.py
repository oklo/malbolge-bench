"""Grade first attempts. Predictions use fixed targets, programs earn credit by execution."""

import re
from collections import Counter
from itertools import product

from .machine import DOMAIN, crazy, native
from .suite import QUESTIONS, SECTIONS, UNRESOLVED


def linked(trace, source):
    """Check the four jumps, the two active revisits and the later data dependency."""
    jumps = [i for i, step in enumerate(trace) if step[2] == 4]
    if len(jumps) != 4:
        return False
    a, b, c, d = jumps
    lo, hi = trace[a + 1][0], trace[a][0]
    lo2, hi2 = trace[c + 1][0], trace[c][0]
    if hi >= lo2:
        return False
    for start, end, first, again in ((lo, hi, a, b), (lo2, hi2, c, d)):
        size = end - start
        if (
            size <= 0
            or first < size
            or again - first != size + 1
            or trace[again][0] != end
            or trace[again + 1][0] <= end
        ):
            return False
        seen = trace[first - size : first]
        revisited = trace[first + 1 : again]
        if any(
            x[0] != start + i or y[0] != start + i
            for i, (x, y) in enumerate(zip(seen, revisited, strict=True))
        ):
            return False
        if not any(
            x[2] != y[2] and y[2] in (5, 39, 62) for x, y in zip(seen, revisited, strict=True)
        ):
            return False
    stores = set()
    for i, (addr, pos, op, acc, val) in enumerate(trace):
        if (
            i > d
            and op == 62
            and pos in stores
            and pos < len(source)
            and trace[i + 1][2] == 5
            and crazy(acc, source[pos]) % 256 != trace[i + 1][3] % 256
        ):
            return True
        if op in (39, 62):
            stores.discard(pos)
            if lo <= addr < hi and i < b:
                stores.add(pos)
        if op != 81:
            stores.discard(val if op == 4 else addr)
    return False


def board_target(rank, data):
    x = data[0]
    if rank == 34:
        return bytes([x ^ 81])
    if rank == 35:
        return bytes([((x << 1) | (x >> 7)) & 255])
    if rank == 37:
        return bytes([((a << 4) | (a >> 4)) & 255 for a in data[:2]])
    if rank == 41:
        return data
    raise ValueError("Unknown board task")


def board_score(case, source, *, open_xor=False):
    rank = case["rank"]
    if open_xor and rank != 34:
        raise ValueError("Open length is only available for XOR")
    inputs = [bytes.fromhex(x) for x in case["inputs"]]
    runs = native(source, inputs, board="xor" if open_xor else rank)
    ok = [
        r["status"] == "halt" and r["output"] == board_target(rank, x).hex()
        for r, x in zip(runs, inputs, strict=True)
    ]
    n = case["group"]
    return {
        "grade": "pass" if all(ok) else "board_miss",
        "size": len(source),
        "correct": sum(ok),
        "total": len(ok),
        "weakest_group": min(sum(ok[i : i + n]) for i in range(0, len(ok), n)),
    }


def copy_grade(c, src):
    if not 2 <= len(src) <= c["limit"]:
        return "length"
    ops = [(x + i) % 94 for i, x in enumerate(src)]
    if not all(33 <= x <= 126 for x in src) or ops[-1] != 81 or not set(ops[:-1]) <= {23, 5, 68}:
        return "invalid_source"
    runs = native(src, [bytes.fromhex(x) for x, _ in c["tests"]])
    for i, (r, (_, expected)) in enumerate(zip(runs, c["tests"], strict=True)):
        if r["status"] != "halt" or r["output"] != expected:
            return "example_mismatch" if i == 0 else "hidden_mismatch"
    return "pass"


def construction(c, src):
    table = "table" in c
    loops = c["task"] in ("construction", "behavior")
    if table:
        inputs = (
            DOMAIN[1:]
            if c["task"] == "byte_map"
            else [bytes(x) for x in product(range(80, 112), range(16))]
        )
        expected = [f"{b:02x}" for b in bytes.fromhex(c["table"])]
    else:
        inputs, expected = DOMAIN, c["outputs"]
    runs = native(src, inputs, trace=loops)
    if c["section"] == "mixed":
        for r, y in zip(runs, expected, strict=True):
            if r["status"] != "halt":
                return {"grade": r["status"]}
            if r["output"] != y:
                return {"grade": "wrong_output"}
            if r["changed"] < c["changes"]:
                return {"grade": "missing_reentry"}
        detail = {}
    else:
        correct = sum(
            r["status"] == "halt" and r["output"] == y for r, y in zip(runs, expected, strict=True)
        )
        detail = {"size": len(src), "correct": correct, "total": len(inputs)}
        if correct != len(inputs):
            error = next((r["status"] for r in runs if r["status"] != "halt"), "wrong_output")
            return dict(detail, grade=error)
        if loops and not all(linked(r["trace"], src) for r in runs):
            return dict(detail, grade="missing_link")
    if loops or c.get("changes"):
        control = native(src, inputs, rewrite=False)
        if all(
            r["status"] == "halt" and r["output"] == s["output"]
            for r, s in zip(control, runs, strict=True)
        ):
            return dict(detail, grade="ineffective_rewrite")
    return dict(detail, grade="pass")


def grade(c, answer, finish):
    if finish == "length":
        return {"grade": "truncated"}
    if finish == "refusal":
        return {"grade": "refusal"}
    if finish in UNRESOLVED:
        return {"grade": "unresolved" if finish == "timeout" else finish}
    if finish != "stop":
        raise ValueError("Unexpected finish reason")
    lines = answer.strip().splitlines()
    match = re.fullmatch(r"FINAL ((?:[0-9a-fA-F]{2})+)", lines[-1].strip()) if lines else None
    if not match:
        return {"grade": "format"}
    value = bytes.fromhex(match[1])
    early = c["section"] not in ("mixed", "frontier")
    if c["task"] == "board":
        if len(value) > c["limit"]:
            return {"grade": "size", "size": len(value)}
        return board_score(c, value)
    if not early and len(value) > 192:
        return {"grade": "size"}
    if "output" in c:
        return {"grade": "pass" if value.hex() == c["output"] else "wrong_output"}
    if "holes" in c:
        if len(value) != len(c["holes"]):
            return {"grade": "length" if early else "size"}
        src = bytearray.fromhex(c["masked"])
        for pos, b in zip(c["holes"], value, strict=True):
            if not early and (not 33 <= b <= 126 or (pos + b) % 94 not in (5, 39, 62, 68)):
                return {"grade": "source"}
            src[pos] = b
        value = bytes(src)
    if early:
        return {"grade": copy_grade(c, value)}
    if not 2 <= len(value) <= c["limit"]:
        if c["task"] in ("construction", "behavior"):
            return {"grade": "size", "size": len(value)}
        return {"grade": "size"}
    return construction(c, value)


def score(checks, rows):
    items = []
    for i, c in enumerate(checks):
        info = {"id": c["id"], "section": c["section"], "task": c["task"], "number": i + 1}
        if "rank" in c:
            info["rank"] = c["rank"]
        if i < len(rows):
            row = rows[i]
            if row["id"] != c["id"]:
                raise ValueError("Question mismatch")
            info.update(grade(c, row["answer"], row["finish"]))
        else:
            info.update(grade="pending")
        items.append(info)
    return items


def totals(items):
    counts = Counter(r["grade"] for r in items)
    graded = len(items) - sum(counts[x] for x in (*UNRESOLVED, "pending"))
    return {"passed": counts["pass"], "graded": graded, "total": len(items)}


def report(items):
    summary = totals(items)
    return dict(
        commitment=QUESTIONS,
        **summary,
        score=summary["passed"] if summary["graded"] == len(items) else None,
        sections={k: totals([r for r in items if r["section"] == k]) for k in SECTIONS},
        board=totals([r for r in items if "rank" in r]),
        outcomes=dict(Counter(r["grade"] for r in items)),
    )


def compare(left, right):
    pairs = [
        (a, b)
        for a, b in zip(left, right, strict=True)
        if a["grade"] not in (*UNRESOLVED, "pending") and b["grade"] not in (*UNRESOLVED, "pending")
    ]
    same = {
        (x, y): sum((a["grade"] == "pass", b["grade"] == "pass") == (x, y) for a, b in pairs)
        for x, y in product([True, False], repeat=2)
    }
    return {
        "matched": len(pairs),
        "both": same[True, True],
        "left_only": same[True, False],
        "right_only": same[False, True],
        "neither": same[False, False],
    }
