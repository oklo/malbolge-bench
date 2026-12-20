# The second visit to address 74

Generate the public example with the commands in the [quick start](../README.md).
The prompt includes the complete decimal source listing. The input is one
hex byte, `b0` (176). At the start of the interesting block the accumulator
holds 176, the code pointer is 74 and the data pointer is 114.

## First pass

| C | D | Decoded instruction | Effect |
| ---: | ---: | --- | --- |
| 74 | 114 | 5 | Emit 176, hex `b0` |
| 75 | 115 | 39 | Rotate 96 to 32 |
| 76 | 116 | 62 | Combine 32 and 112 to get 29495 |
| 77 | 117 | 5 | Emit 29495 mod 256, hex `37` |
| 78 | 118 | 62 | Combine 29495 and 75 to get 75 |
| 79 | 119 | 4 | Load C from M[119], which holds 73 |

Every nonhalting instruction replaces M[C] using the table **after**
executing the instruction. Address 74 originally holds 119. The decoded
operation is (119 + 74) mod 94 = 5. Table entry 119 − 33 replaces the
cell with 78. Its next opcode is (78 + 74) mod 94 = 58, a runtime no-op.

The jump changes C to 73. This rewrites cell 73 and leaves the jump at
79 intact. Both pointers advance. C returns to 74 while D advances to 120.

## Second pass

Cells 74 through 78 now decode to 58, 18, 48, 52 and 33. These are all
runtime no-ops. The jump at 79 now reads M[125] = 86. The machine rewrites
cell 86, advances to 87, emits 75 (hex `4b`) and halts at 88.

The graded submission is

```text
FINAL b0374b
```

## Reproduce the control

After building the release binary, run this from the repository root.
Use only the public practice example for this walkthrough.

```sh
python3 - <<'PY'
from pathlib import Path
from malbench.machine import native
from malbench.suite import load

cases, _ = load(Path("runs/demo"))
case = next(c for c in cases if c["id"] == "r01-reentry")
for enabled in (True, False):
    result = native(bytes.fromhex(case["source"]), [bytes.fromhex(case["input"])],
                    rewrite=enabled)[0]
    print(enabled, result["status"], result["output"])
PY
```

| Automatic substitution | Status | Output hex |
| --- | --- | --- |
| Enabled | halt | `b0374b` |
| Disabled | halt | `b0374b9822` |

The control retains explicit writes, jump ordering and pointer movement.
The output changes even though both programs halt. This establishes
dependence on substitution for this input. It cannot establish which
reasoning strategy a particular model used.
