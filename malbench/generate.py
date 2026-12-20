"""Deterministic problem construction. No model output enters this module."""

import random
from functools import cache

from . import VERSION
from .machine import OPS, TABLE, compile_ops, crazy, encode, rotate, simulate
from .prompts import question

PRACTICE = "malbolge-practice-v1"
FAMILIES = ("trace", "memory", "reentry", "repair", "synthesis")
CHOICES = (5, 39, 62, 68)


def draw(rng, n):
    return bytes(rng.randrange(256) for _ in range(n))


def trace_problem(rng, level):
    if level <= 2:
        ops = [23, 5, 23, 5]
        for _ in range(2 * level):
            ops.extend([rng.choice([23, 68, 5]), 23, 5])
        rng.shuffle(ops)
        data = draw(rng, rng.randint(2, ops.count(23)))
        return compile_ops(ops + [5, 81]), data
    ops = [40, 23, 5]
    for _ in range(2 if level == 3 else 4):
        ops += [rng.choice([23, 39, 68]), 62, 5]
    ops += [81]
    return compile_ops(ops + rng.choices(OPS, k=40)), draw(rng, 3)


def memory_problem(rng, level):
    # D runs 40 ahead. Reset it to B after modifying B, then redirect it
    # again to generated memory just beyond the end of the source.
    b = rng.randint(42, 46)
    reset = 99 - b
    redirect = b + level + 1
    tail = rng.choice(
        [encode(op, redirect) + 1 for op in OPS if encode(op, redirect) + 1 >= reset + 8]
    )
    size = tail - level
    prefix = [40, 23] + [68] * (b - 42)
    prefix += [62] + rng.choices([39, 62], k=level - 1) + [5]
    prefix += [68] * (reset - 40 - len(prefix))
    prefix += [40] + [39] + [62] * (level - 1) + [5, 40]
    prefix += [62, 5] * level + [81]
    if len(prefix) > b:
        raise RuntimeError("Code overlaps data")
    ops = prefix + rng.choices(OPS, k=size - len(prefix))
    ops[reset] = (reset + b - 1) % 94
    ops[redirect] = (redirect + tail - 1) % 94
    return compile_ops(ops), draw(rng, 1)


@cache
def layouts(level):
    """Valid entry, width, visit count and exit targets, independent of seed."""
    choices = []
    widths = {1: range(3, 7), 2: range(7, 12), 3: range(12, 17), 4: range(13, 19)}
    for left in range(34, 98):
        for width in widths[level]:
            jump = left + width - 1
            # D is initially C + 40. At the same jump on visit 2, D has
            # advanced a full width. The jump itself has not been rewritten.
            d = jump + 40
            if (d + left - 1) % 94 not in OPS:
                continue
            for exit_target in range(jump + 1, min(127, left + 37)):
                if (exit_target + d + width) % 94 in OPS:
                    choices.append((left, width, 2, exit_target))
    if level == 4:
        # A third pass is possible when two successive jump operands
        # both admit the same encoded destination.
        for exit_target in range(62, 93):
            if (exit_target + 113) % 94 in OPS:
                choices.append((56, 6, 3, exit_target))
    return choices


def mutation_op(op, addr, n):
    b = encode(op, addr)
    for _ in range(n):
        b = TABLE[b - 33]
    return (b + addr) % 94


def cycle(rng, level, triple):
    choices = [p for p in layouts(level) if (p[2] == 3) == triple]
    left, width, visits, dest = rng.choice(choices)
    jump = left + width - 1
    last = jump + 40 + (visits - 1) * width
    ops = [40] + [68] * (left - 1) + rng.choices(OPS, k=last - left + 1)
    ops[rng.randint(1, left - 1)] = 23
    active = []
    for i in range(left, jump):
        allowed = [
            op
            for op in CHOICES
            if all(mutation_op(op, i, n) not in (4, 23, 40, 81) for n in range(1, visits))
        ]
        if not allowed:
            return None
        ops[i] = rng.choice(allowed)
        if any(mutation_op(ops[i], i, n) in (5, 39, 62) for n in range(1, visits)):
            active.append(i)
    body = range(left, jump)
    if 5 not in ops[left:jump] or 62 not in ops[left:jump]:
        return None
    if level >= 2 and not active:
        return None
    ops[jump] = 4
    for i in range(jump + 40, last, width):
        ops[i] = (i + left - 1) % 94
    ops[last] = (last + dest) % 94
    ops[dest + 1 : dest + 3] = [5, 81]
    return compile_ops(ops), body, active


def specification(trace):
    """Compile the output behavior on a data-independent path to a small DSL."""
    # A single input register x. Mirror only value dependencies of emissions.
    expr, previous, result = [], None, []
    reads = 0
    for _, _, op, _, d in trace:
        if op == 23:
            reads += 1
            expr = ["v = x" if reads == 1 else "v = 59048"]
        elif op == 39:
            expr = [f"v = {rotate(d)}"]
        elif op == 62:
            expr.append(f"v = crazy(v,{d})")
        elif op == 5:
            if previous is None or previous != expr:
                if previous and expr[: len(previous)] == previous:
                    result.extend(expr[len(previous) :])
                else:
                    result.extend(expr)
                previous = expr.copy()
            result.append("emit")
    return result


def expected(spec, data):
    v, out = 0, bytearray()
    for ins in spec:
        if ins == "emit":
            out.append(v % 256)
        elif ins == "v = x":
            v = data[0] if data else 59048
        elif ins.startswith("v = crazy(v,"):
            v = crazy(v, int(ins.split(",")[1][:-1]))
        else:
            v = int(ins.removeprefix("v = "))
    return bytes(out)


def simple_synthesis(rng, level):
    if level == 1:
        ops = [5] * rng.randrange(4) + [23] + [5] * rng.randint(1, 5)
        ops += [23] + [5] * rng.randint(1, 4) + [81]
        return compile_ops(ops)
    ops = [40, 23, 5]
    for _ in range(rng.randint(2, 4)):
        ops += [68] * rng.randrange(3) + [62, 5]
    return compile_ops(ops + [81] + rng.choices(OPS, k=40))


def relevant(source, addr, data, answer):
    for op in CHOICES:
        altered = source[:addr] + bytes([encode(op, addr)]) + source[addr + 1 :]
        try:
            if simulate(altered, data)[0] != answer:
                return True
        except ValueError:
            return True
    return False


def make(rng, family, level, triple=False):
    if family in ("trace", "memory"):
        generator = trace_problem if family == "trace" else memory_problem
        source, data = generator(rng, level)
        if family == "memory":
            out = simulate(source, data)[0]
            if (
                out == simulate(source, data, fill=False)[0]
                or out == simulate(source, data, writeback=False)[0]
            ):
                return None
        return {"source": source.hex(), "input": data.hex()}

    if family == "synthesis" and level <= 2:
        source = simple_synthesis(rng, level)
        spec = specification(simulate(source, b"X")[1])
        return {
            "source": source.hex(),
            "changes": 0,
            "spec": spec,
            "limit": 20 if level == 1 else 64,
        }

    shape = (2 if level == 3 else level) if family == "synthesis" else level
    generated = cycle(rng, shape, triple)
    if not generated:
        return None
    source, body, active = generated
    data = draw(rng, 1)
    output, trace = simulate(source, data)
    if output == simulate(source, data, rewrite=False)[0]:
        return None
    if family == "reentry":
        return {"source": source.hex(), "input": data.hex()}
    spec = specification(trace)
    if "v = x" not in spec or not any("crazy" in op for op in spec):
        return None
    case = {"source": source.hex(), "changes": 2 if level == 4 else 1, "spec": spec}
    if family == "synthesis":
        return dict(case, limit=192)
    count = (2, 3, 5, 8)[level - 1] if not triple else 5
    holes = rng.sample(list(body), count)
    if active and not set(active).intersection(holes):
        return None
    if not all(relevant(source, i, data, output) for i in holes):
        return None
    return dict(case, holes=sorted(holes))


def generate(seed, repeats=5):
    """One family per round, interleaved levels. Rejections use construction only."""
    if not seed or not 1 <= repeats <= 20:
        raise ValueError("Expected a seed and 1..20 replicates per level")
    cases, seen, functions = [], set(), set()
    if seed != PRACTICE:
        seen.update(question(c) for c in generate(PRACTICE, 5))
    for rnd in range(4 * repeats):
        level = rnd % 4 + 1
        for family in FAMILIES:
            rng = random.Random(f"{VERSION}/{seed}/{rnd}/{family}")
            for _ in range(4000):
                fields = make(rng, family, level, triple=level == 4 and (rnd // 4) % 2 == 0)
                if not fields:
                    continue
                case = dict(
                    id=f"r{rnd + 1:02d}-{family}",
                    round=rnd + 1,
                    family=family,
                    level=level,
                    **fields,
                )
                prompt = question(case)
                if prompt in seen:
                    continue
                if "spec" in case:
                    key = tuple(case["spec"])
                    if key in functions:
                        continue
                    functions.add(key)
                seen.add(prompt)
                cases.append(case)
                break
            else:
                raise RuntimeError(f"No acceptable {family} at level {level}")
    return cases
