# Malbolge Bench

**Can a model follow a program that changes its own instructions, then write one that does the same?**

Malbolge Bench measures execution, repair and synthesis in a small, unusual
machine. Each question includes the entire machine specification, including
the ternary arithmetic and the code rewriting table. Answers are raw bytes.
A bounded Rust interpreter grades the submitted behavior locally.

**Research preview · v0.1** · [Machine and scoring rules](docs/protocol.md) ·
[Running a study](docs/study.md) · [Worked example](docs/reentry.md)

## Why the second visit matters

In practice question `r01-reentry`, the machine reaches the same addresses
twice, with different instructions in memory.

| Address | First visit | Second visit |
| ---: | --- | --- |
| 74 | Output | No-op |
| 75 | Rotate | No-op |
| 76 | CRAZY | No-op |
| 77 | Output | No-op |
| 78 | CRAZY | No-op |
| 79 | Jump back | Jump out |

The program emits **`b0374b`**. Disable automatic rewriting and it emits
`b0374b9822`. We use this kind of controlled change to check that rewriting
has observable consequences. On **50 of 100** questions, the reference
program must revisit changed code and the control run must differ.

## Try it in under a minute

Use Python 3.10+ and stable Rust with Cargo. The interpreter uses the Rust
standard library. The benchmark uses the Python standard library. Run from
the root of a fresh checkout. No package downloads, model or account are
needed for these commands once the toolchains are installed.

```sh
cargo build --release --locked --offline
python3 -m malbench build runs/demo --practice
python3 -m malbench example runs/demo r01-reentry --solution
python3 -m malbench verify runs/demo
```

The example prints the puzzle, answer and step-by-step trace. Omit
`--solution` to try solving it first. A full practice check should report
100 verified items, 60 trace checks, 50 observable rewrites and 10,280
construction inputs. The fixed practice prompt commitment is
`0a7bddf70bdc0dc76d38bfffdab73440018f1b6db4506f352261c2228584b903`.

## What the score covers

| Family | Items | What the model must do |
| --- | ---: | --- |
| Trace | 20 | Predict bytes across reads, EOF and ternary operations |
| Memory | 20 | Follow a data pointer back to modified data and into generated memory |
| Reentry | 20 | Execute a block again after its instructions have changed |
| Repair | 20 | Supply missing bytes in a self-modifying program |
| Synthesis | 20 | Construct a complete executable program within a byte budget |

A standard set has four construction levels with five cases per family at
each level. The last two synthesis levels require self-modification. All
repair and synthesis submissions are executed on **every input in their
specified domain** — empty and all 256 one-byte strings. Distinct valid
programs receive equal credit. The interpreter never executes submitted
bytes as host code.

The levels are design hypotheses. Model difficulty, ranking stability and
headroom remain to be measured. This benchmark targets a specified set of
program behaviors. A high score alone gives limited evidence about general
coding ability.

## Run a model

Create a fresh local suite with a private random seed. Point the runner at
your own OpenAI-compatible loopback server. Replace the two example model
labels with the exact identifier returned by the server and your deployment
details.

```sh
python3 -m malbench build runs/study
python3 -m malbench run runs/study runs/a --model MODEL_ID --revision CHECKPOINT_DETAILS
python3 -m malbench grade runs/study runs/a/answers.jsonl
```

Use a separate output directory for each model. Supply the same suite to
all of them. After running a second system into `runs/b`, compare the two.

```sh
python3 -m malbench compare runs/study runs/a/answers.jsonl runs/b/answers.jsonl
```

The report gives matched outcomes and a paired interval for the score
difference. [The study guide](docs/study.md) covers offline submissions,
pausing, manifests, contamination and interpretation. The runner makes
one request per problem. It never sends a seed, reference program for
construction, prior conversation or grade.

## Check the implementation

```sh
cargo fmt --check
cargo clippy --locked --offline --all-targets -- -D warnings
cargo test --locked --offline
cargo build --release --locked --offline
python3 -m unittest discover -s tests
```

The [Rust oracle](src/lib.rs) is independent of the
[Python evaluator](malbench/machine.py) used in generation. Verification
checks the entire execution trace for prediction questions and evaluates
the [construction specifications](malbench/generate.py) against native
execution. No live model is used in the tests.

The distribution and VM decisions are documented in
[the protocol](docs/protocol.md). When reporting results, cite the repository
URL, exact Git commit, protocol version and prompt commitment.
