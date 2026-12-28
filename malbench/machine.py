"""All submitted programs execute in the bounded Rust interpreter."""

import json
import os
import subprocess
from pathlib import Path

BINARY = (
    Path(__file__).resolve().parents[1]
    / "target"
    / "release"
    / ("malbolge-bench.exe" if os.name == "nt" else "malbolge-bench")
)
DOMAIN = [b""] + [bytes([x]) for x in range(256)]


def native(source, inputs, *, rewrite=True, trace=False, board=None):
    if not BINARY.is_file():
        raise FileNotFoundError(
            "Build the interpreter with cargo build --release --locked --offline"
        )
    args = [str(BINARY)]
    if trace:
        args.append("--trace")
    if not rewrite:
        args.append("--no-rewrite")
    if board is not None:
        args.extend(["--board", str(board)])
    args.append(source.hex() or "-")
    # Keep command lines small even for the longer stream tests.
    runs = []
    batch = 32 if board is not None else 256
    for i in range(0, len(inputs), batch):
        part = inputs[i : i + batch]
        result = subprocess.run(
            [*args, *(x.hex() or "-" for x in part)], capture_output=True, check=True, timeout=120
        )
        runs.extend(json.loads(line) for line in result.stdout.splitlines())
    if len(runs) != len(inputs):
        raise ValueError("Incomplete interpreter results")
    return runs


def crazy(a, d):
    return sum(
        int("100102221"[3 * (d // p % 3) + a // p % 3]) * p for p in (3**i for i in range(10))
    )
