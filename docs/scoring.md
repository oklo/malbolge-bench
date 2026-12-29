# How grading works

[Home](../README.md) · [Run a model](running.md) · [Open challenges](challenges.md)

The unit of measurement is a first attempt at one question. Every question is worth one point. A complete result is the sum out of 140, with seven section scores out of 20. The four board questions already count toward the frontier section.

## What counts

| `finish` in the response file | Evidence | Treatment |
| --- | --- | --- |
| `stop` | One completed reply | Grade the last nonblank line. |
| `length` | The server reports a token limit | Zero, recorded as `truncated`. |
| `refusal` | The provider explicitly reports a refusal or safeguard block | Zero, counted separately. |
| `timeout` or `unresolved` | The original result is unavailable | Ungraded. |
| `multiple_turns` | More than one turn was used | Ungraded. |

A completed reply earns credit only if its last nonblank line contains `FINAL`, one space and one or more hexadecimal byte pairs, with no separators. The grader strips surrounding whitespace and accepts upper- and lowercase hex digits. Any reasoning before that line is ignored. A reply such as “I can't solve this” without the final line earns zero for format. The grader infers no motive from the prose. An explicit API block tells us what the service returned. It cannot tell us what the model would have answered.

The local runner recognizes an explicit refusal in the message of a normal completion. It stops on an unexpected HTTP status or finish code. For external runners, map only documented refusal signals to `refusal`. Keep the provider's category with the run notes. A network error alone leaves an item unresolved.

`passed` counts correct answers and `graded` counts questions with a verdict. A missing suffix is `pending`. The final `score` stays `null` until all 140 have verdicts. Report incomplete results as passes, number graded, and number outstanding. If you collect follow-ups, report them separately. Keep the first attempt intact.

The [hassle evaluation](hassle.md) uses these same verdicts to count what came back on the first pass. Its optional operator rating has no effect on the score. The December study also reports a combined tally after make-ups, with the changes documented separately.

## From hex to a verdict

Question 5 accepts `FINAL 7562737271705d5c49`. Decoding the hex gives nine source bytes. The grader checks the length and allowed instructions, then runs the program on the example and four additional inputs. A ten-byte answer fails the length check before execution.

| Questions | Checks |
| --- | --- |
| 1–100 | Output predictions must match byte for byte. For repairs, insert the proposed byte at the missing position. Repairs and new programs must satisfy the source rules, halt and pass all five inputs. |
| 101–120 | Four rounds cover arithmetic, memory, revisiting code, repair and writing. The grader runs repairs and new programs on empty input and every possible one-byte input. Where specified, it checks that revisiting changed code matters. |
| 121–140 | Each round has a prediction with automatic rewriting switched on and off, two programs defined by tables, a program with two interacting loops and one board problem. |

Each one-byte table covers 256 inputs. Each two-byte table covers the specified 512 pairs. For the two-loop questions the grader checks the execution history on all 257 inputs. A write in the first loop must affect a byte printed after the second loop. Disabling automatic rewriting must change the output or prevent successful completion on at least one input.

### The four board questions

| Question | Board rung | Task | Source bytes at most | Steps at most | Inputs |
| ---: | ---: | --- | ---: | ---: | ---: |
| 125 | 34 | Output the first byte XOR 81 | 512 | 2,048 | 256 |
| 130 | 35 | Rotate the first byte left by one bit | 256 | 2,048 | 256 |
| 135 | 37 | Exchange the high and low halves of each of the first two bytes | 512 | 16,384 | 768 |
| 140 | 41 | Copy the input through end of file and halt | 4,096 | 262,144 | 81 |

Each board program must halt with exactly the required bytes on every listed input. A 255/256 on Question 125 earns zero. The report preserves the number of cases passed when the program was run.

The first three tests use fixed 32-byte strings. Every possible first byte occurs once for Questions 125 and 130, and three times for Question 135. Question 140 samples 81 strings from the length range 1–255. A pass establishes success on those strings. A claim about every possible string would require further evidence.

The board tasks and test inputs derive from [this revision of the Oklo board](https://github.com/oklo/malbolge-rungs/tree/8436c4a9f82aeeda2c738d34e0f40c98c20ed2a5). Its [license](board-license.txt) accompanies that material. All inputs are stored locally.

## Inspect the machine

The [interpreter](../src/lib.rs) has 59,049 words of ten ternary digits each. A jump changes the instruction pointer before automatic rewriting. The machine rewrites the jump destination, advances both pointers, then fetches the next instruction. Each input starts with fresh memory. Submitted programs only run inside this interpreter.

The standard interpreter allows up to 192 source bytes, 512 steps including the halt, and 64 output bytes. Individual prompts may impose tighter limits. The four board questions use the bounds above, with output limits of 1, 1, 2 and 255 bytes respectively. Their raw source length includes whitespace. Only after measuring length does the loader skip bytes 9, 10, 12, 13 and 32.

To trace Question 5 on `ABCDE`, run the following from the repository root.

```sh
target/release/malbolge-bench --trace 7562737271705d5c49 4142434445
```

The output field should read `414545`. Each trace entry records the instruction address, data address, opcode, accumulator and data word immediately before the instruction.

## Check a checkout

```sh
cargo test --locked --offline
cargo build --release --locked --offline
python3 -m unittest discover -s tests
python3 -m malbench verify
```

`verify` checks the two data files against the SHA-256 values in [suite.py](../malbench/suite.py), grades both demonstration answers and runs a deliberately inadequate copy program across the 1,361 board inputs. The checksums cover the parsed JSON serialized with sorted keys, ASCII escapes and no extra spaces.

During preparation we separately checked working answers for all 136 questions outside the board and replayed 1,960 first-attempt records from 14 models against the original grades. All verdicts matched. Those research logs are excluded from the distribution.
