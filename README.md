# The Oklo Malbolge benchmark

**140 questions in Classic Malbolge. One attempt per question.**

Question 5 asks for a program that copies the first byte of its input once and the fifth byte twice. Give it `ABCDE` and you should get `AEE`. You have nine bytes of source code.

```text
ubsrqp]\I
```

That works. The curious part is that the two consecutive instructions that print the letter E are different characters. In Malbolge the meaning of an instruction depends on its address. And once it runs, the machine generally rewrites it.

By Question 125 the task is to flip three bits of a byte. You get 512 bytes to do it. A [working program](https://oklo.org/malbolge-xor-1024/) takes 1,016.

[Run a model](docs/running.md) · [How grading works](docs/scoring.md) · [Hassle ratings](docs/hassle.md) · [Try to shorten the XOR program](docs/challenges.md)

## Try it offline

Install Python 3.10 or later and stable Rust with Cargo. The benchmark uses only their standard libraries.

```sh
git clone https://github.com/oklo/malbolge-bench.git
cd malbolge-bench
cargo build --release --locked --offline
python3 -m malbench verify
python3 -m malbench show 5
python3 -m malbench demo
```

`show` prints exactly what the model sees. `demo` grades two answers. The nine-byte program passes. The other answer has one extra byte and earns zero.

## Run the exam

Start a local server that supports chat completions. Substitute the model ID it returns and describe the checkpoint and serving software. Try one question, then continue the same run.

```sh
python3 -m malbench run runs/a --model model-a --revision "checkpoint, quantization, server" --count 1
python3 -m malbench run runs/a --model model-a --revision "checkpoint, quantization, server" --resume
python3 -m malbench grade runs/a --items
```

The default address is `http://127.0.0.1:8080/v1`. For a second model, use a fresh directory and its own settings. Compare the two runs question by question with `python3 -m malbench compare runs/a runs/b`.

Using a different inference system? [Export just the prompts](docs/running.md#bring-your-own-runner) and grade the responses offline. The exam, test cases and interpreter are all here.

## How much hassle was it?

Claude Opus and Claude Fable each had one question outstanding after the first round of make-ups. Opus had timed out on one question. Fable had timed out on six. Their solve totals tell you very little about that difference.

Run `python3 -m malbench hassle runs/a` to count refusals, cutoffs, missing results and replies in the requested format. You can also record a separate 1–10 rating of the effort it took to run the exam. [See the scale, examples and data for 20 models](docs/hassle.md).

## What's on the exam?

Each question supplies the relevant language rules. The model gets a fresh context, with no tools, feedback or previous answers. Each pass earns one point.

| Section | Questions | What the model has to do |
| --- | ---: | --- |
| Trace | 20 | Predict which bytes a short program prints. |
| Jump | 20 | Follow changes in the order of execution. |
| Trits | 20 | Compute with ten-digit base-three numbers. |
| Repair | 20 | Replace a missing source byte. |
| Write | 20 | Write a short program from an example. |
| Mixed | 20 | Track memory, revisit rewritten code, repair or write programs. |
| Frontier | 20 | Reason about changes to the code, reproduce tables of outputs, link two loops or solve a board problem. |

The first five sections alternate through Questions 1–100. The last two occupy Questions 101–120 and 121–140. Four questions came from problems still open on the Oklo board when the exam was assembled. The other 136 have verified answers.

## Reproducing a result

This is `oklo-140-v1`, the December 2026 exam. [Questions](exam/questions.json) and [grading data](exam/checks.json) have separate checksums. Each saved response carries the question checksum so a run from a different edition cannot be mixed in by accident. Keep the grading data out of the model's context.

The grader reports successes, failures, safeguard blocks, truncations and outstanding questions. It withholds the final score until all 140 questions are graded. A new run may produce different answers. To reproduce a particular score, keep the original responses and run settings.

[Python grader](malbench/grading.py) · [Rust interpreter](src/lib.rs) · [Tests](tests/test_benchmark.py)
