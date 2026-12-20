"""Native execution and a separate, lazy Python evaluator for building cases."""

import json
import os
import subprocess
from pathlib import Path

OPS = (4, 5, 23, 39, 40, 62, 68, 81)
TABLE = (
    b"5z]&gqtyfr$(we4{WP)H-Zn,[%\\3dL+Q;>U!pJS72FhOA1CB6v^=I_0/8|"
    b"jsb9m<.TVac`uY*MK'X~xDl}REokN:#?G\"i@"
)
DOMAIN = [b""] + [bytes([x]) for x in range(256)]
ROOT = Path(__file__).resolve().parents[1]
BINARY = (
    ROOT / "target" / "release" / ("malbolge-bench.exe" if os.name == "nt" else "malbolge-bench")
)


def native(source, inputs, *, rewrite=True, trace=False):
    """Run each input from a pristine copy of the same loaded memory."""
    args = [str(BINARY)]
    if trace:
        args.append("--trace")
    if not rewrite:
        args.append("--no-rewrite")
    args.append(source.hex() or "-")
    args.extend(data.hex() or "-" for data in inputs)
    result = subprocess.run(args, check=True, text=True, capture_output=True, timeout=30)
    runs = [json.loads(line) for line in result.stdout.splitlines()]
    if len(runs) != len(inputs):
        raise RuntimeError("Missing oracle result")
    return runs


def encode(op, i):
    if op not in OPS:
        raise ValueError("Undefined source operation")
    return 33 + (op - i - 33) % 94


def compile_ops(ops):
    return bytes(encode(op, i) for i, op in enumerate(ops))


def crazy(a, d):
    return sum(int("100102221"[3 * (d // p % 3) + a // p % 3]) * p for p in POWERS)


POWERS = tuple(3**i for i in range(10))


def rotate(x):
    return x // 3 + (x % 3) * 19683


def simulate(source, data, *, rewrite=True, fill=True, writeback=True):
    """Slow independent construction check. Never use it to accept submissions."""
    if not 2 <= len(source) <= 192 or any(
        not 33 <= b <= 126 or (b + i) % 94 not in OPS for i, b in enumerate(source)
    ):
        raise ValueError("invalid source")
    # Expand from immutable original data, even when an earlier word was modified.
    base, writes = list(source), {}

    def read(addr):
        while addr >= len(base):
            base.append(crazy(base[-1], base[-2]) if fill else 0)
        return writes.get(addr, base[addr])

    a = c = d = 0
    data = iter(data)
    out, trace = bytearray(), []
    for _ in range(512):
        cell = read(c)
        if not 33 <= cell <= 126:
            raise ValueError("fetch")
        op = (c + cell) % 94
        value = read(d)
        trace.append([c, d, op, a, value])
        if op == 81:
            return bytes(out), trace
        if op == 23:
            a = next(data, 59048)
        elif op == 5:
            if len(out) >= 64:
                raise ValueError("output")
            out.append(a % 256)
        elif op == 4:
            c = value
        elif op == 40:
            d = value
        elif op == 39:
            a = rotate(value)
            if writeback:
                writes[d] = a
        elif op == 62:
            a = crazy(a, value)
            if writeback:
                writes[d] = a
        if not 33 <= read(c) <= 126:
            raise ValueError("rewrite")
        if rewrite:
            writes[c] = TABLE[read(c) - 33]
        c, d = (c + 1) % 59049, (d + 1) % 59049
    raise ValueError("steps")
