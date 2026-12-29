# Run a model

[Home](../README.md) · [Scoring](scoring.md) · [Open challenges](challenges.md)

Build the interpreter once from the repository root with `cargo build --release --locked --offline`. Run the examples below from that directory too.

## Local chat server

Serve the model with your usual inference software. Configure it for one completion per request, with tools, retrieval, persistent memory and automatic retries disabled. Give it enough context for both the longest prompt and your output allowance. Keep the repository outside the model's working environment.

The built-in client sends one user message per question to `POST /v1/chat/completions`. It accepts an HTTP server on `127.0.0.1` or `[::1]` with an explicit port. It sends no credentials and follows no redirects. Use a server you control. A local proxy could forward the prompts or incur charges.

```sh
python3 -m malbench run runs/first \
  --url http://127.0.0.1:8080/v1 \
  --model my-model --revision "v1, Q4, server build 421" --count 1
python3 -m malbench grade runs/first --partial --items
```

Use the exact model ID returned by the server. Replace the example revision with the actual model version, quantization and server build. The client checks the model ID and requests a single non-streaming completion at temperature zero. The default output limit is 32,768 tokens. The default socket timeout is 7,200 seconds. `--effort default` leaves reasoning effort to the server. For supported overrides see `python3 -m malbench run --help`.

`--count 1` records the first question of the exam. That answer counts. Resume with the same settings to finish the remaining 139.

```sh
python3 -m malbench run runs/first \
  --url http://127.0.0.1:8080/v1 \
  --model my-model --revision "v1, Q4, server build 421" --resume
python3 -m malbench grade runs/first --items > runs/first/report.json
```

For another model, start a new directory. Once both runs finish, use `python3 -m malbench compare runs/first runs/second`. Add `--partial` to compare only questions graded for both models so far. The result includes how many questions each model alone got right.

Each run keeps its configuration in `settings.json` and appends responses to `answers.jsonl`. Progress goes to standard error and the JSON summary to standard output. Keep a copy of the files together. The client accepts replies up to 2,000,000 bytes, with exactly one choice, text content and no tool calls.

## Record the hassle

Use [the hassle report](hassle.md) on the original response file. It works with a run directory or a JSONL file. Record delays, interventions and any make-ups separately as you go. These can be hard to reconstruct from the answers alone.

## Interrupted runs

A normal pause leaves the run ready for `--resume`. The runner records the question ID in `in-flight` before sending anything. It removes that marker only after saving the reply. If the connection fails, the server may still have produced an answer. Resuming never silently asks the question again.

1. Confirm the old process has stopped. Back up the directory. If a hard shutdown left an `active` file, move that stale file into the backup.
2. Compare `in-flight` with the last complete record in `answers.jsonl`. If the IDs match and the file passes `grade --partial`, the answer is already saved. Move the stale marker to the backup and resume.
3. If the marker identifies the next unanswered question and the original response cannot be recovered, use `--resume --skip-in-flight` with the same settings. It records an unresolved question and continues. A partial or damaged JSON line requires recovery from the original response log before proceeding.

## Bring your own runner

```sh
python3 -m malbench export runs/prompts.jsonl
```

The export contains 140 lines with `id`, `prompt` and `commitment`. The last field identifies the exact question set. Give the model only the text of `prompt`, verbatim, in a new session. Export refuses to overwrite a file.

Write one JSON object per question to a UTF-8 file, in export order, with a newline after every record. Copy `id` and `commitment` unchanged. Save the entire visible reply as `answer` and its termination category as `finish`. For example, given an exported object `q`, a response string `text` and an open output file `out`, a normal completion can be saved as follows.

```python
import json

row = dict(id=q["id"], commitment=q["commitment"], answer=text, finish="stop")
print(json.dumps(row), file=out, flush=True)
```

Map the provider's actual termination evidence to the [finish categories](scoring.md#what-counts). Use an empty answer if no text was returned. Retain raw provider status codes separately for auditing. Keep timeouts and unanswered questions in their original slots. A shorter file must be an uninterrupted prefix.

```sh
python3 -m malbench grade runs/answers.jsonl --items
python3 -m malbench compare runs/first runs/answers.jsonl
```

When reporting results include the exam version, model ID and date, inference software, output and reasoning budgets, sampling settings, tool policy, number graded, passes by section, truncations, safeguard blocks and unresolved requests. Providers can count reasoning tokens differently. Record any settings the provider chooses for you.
