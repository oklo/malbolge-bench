# How short can you make it?

[Home](../README.md) · [Run a model](running.md) · [Scoring](scoring.md)

The [1,016-byte XOR program](https://oklo.org/malbolge-xor-1024/) reads a byte, flips three bits, prints the result and halts. A 700-byte solution would be a substantial improvement. It would still earn zero on Question 125, which allows 512 bytes.

The separate XOR challenge lets you measure that improvement today. Use a file containing the raw Malbolge program. The command takes the source itself, without the exam's `FINAL` line or hex encoding.

```sh
cargo build --release --locked --offline
python3 -m malbench show 125
python3 -m malbench xor candidate.mal
```

The grader uses Question 125's 256 inputs and 2,048-step limit, with a relaxed ceiling of 4,096 raw source bytes. It checks that the program prints exactly one byte equal to the first input byte XOR 81 and halts on every test. Only programs passing all 256 cases qualify. Among them, smaller `size` wins. A trailing newline counts. The `meets_q125_limits` field tells you whether the program also fits the exam limit.

For a reproducible result, share the source, byte count, grader revision and output. Describe the tools, earlier solutions, compute budget and number of attempts you used. Keep this record separate from a one-shot exam score.

## Designing the next exam

Two kinds of question can stay useful as models improve.

**Questions with known solutions.** Start with a working program. Run it to generate an output table, then ask for any program that reproduces the table within the same byte and step limits. Keep the original program aside and verify it with the final grader. Increase difficulty by requiring more loops to interact, more inputs, or a tighter limit that the original program still meets. Try fresh examples on a separate calibration set before fixing a new exam.

**Open problems.** Choose a task with an unambiguous test, publish the rules and invite the shortest successful program. One candidate is to read two independent bytes and output their bitwise XOR. All 65,536 input pairs can be checked. Another is to reverse an input string and halt, with the lengths and test strings fixed in advance. These are proposals. Whether a program exists within any proposed limits is an open question.

A first working program establishes a feasible upper bound on length. Later improvements can be measured in bytes, even if nobody knows the optimum. Keep the original 140 questions fixed so earlier scores remain comparable. Give any new exam its own version and checksums.

Related examples include [FrontierMath's Erdős problems](https://arxiv.org/abs/2609.25050), where proposed results can be checked formally, and [FrontierCS](https://frontier-cs.org/v1/), where a valid construction can improve on an earlier one.
