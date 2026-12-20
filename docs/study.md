# Running a reproducible study

## Before collecting responses

1. Record the Git commit, interpreter build, Python version and host. Build
   the release binary from the checked-out code. Keep this checkout fixed.
2. Use `python3 -m malbench build runs/calibration --repeats 1` for a new
   20-item development set. The standard run uses five replicates per
   level. Use a different directory and seed for the confirmatory run.
   Building refuses to overwrite an existing directory.
3. Record the prompt commitment before querying any system. Give every
   system the identical questions. Save all settings, including supported
   reasoning controls, context size, sampling, token accounting, model
   revision, quantization, tool policy, chat template and inference engine.
4. Keep the grader isolated from the system under evaluation. A local model
   server should have no access to the seed or test harness. The runner
   supplies a user message with all necessary rules and no tools. Disable
   provider-side tools, retrieval, shared history and automatic retries.

The practice seed is fixed and public. Private generation excludes the 100
exact default practice prompts. Some construction patterns and functions
can recur. A new seed offers fresh instances, not a guarantee of wholly
novel algorithms. Keep scored seeds, manifests, answers and test prompts
private until retirement. Treat all public worked examples as development
data.

## Artifacts

| File | Contents | Access |
| --- | --- | --- |
| `manifest.json` | Private generator seed, version, settings and digests | Evaluator only |
| `questions.jsonl` | Ordered objects with `id` and `prompt` | Inference harness |
| `settings.json` | Model and serving metadata plus the question commitment | Evaluator |
| `answers.jsonl` | ID, commitment, answer, stop reason, time and usage | Evaluator |

The commitment is the SHA-256 hex digest of the JSON object containing
`version` and the ordered `questions` list. Serialize with sorted keys,
ASCII escapes, no spaces and no trailing newline. The separate private
case digest also binds reference information. Reopening a suite regenerates
it and checks both digests and the exact exported question file. Archive
the commitment independently to detect later replacement of the entire set.

For a custom adapter, send only the prompt. Save a newline-terminated JSON
object for each question, in order, with the following fields. Use the
actual digest from the build output. These are illustrative values.

```json
{"id":"r01-trace","commitment":"REPLACE_WITH_DIGEST","answer":"FINAL 00","finish":"stop"}
```

The only supported completion reasons are `stop` and `length`. Missing
submissions, tool calls, identity mismatches and transport failures require
investigation. An incomplete file cannot receive a score.

## Operating the runner

The built-in adapter uses HTTP on numeric loopback only, with an explicit
port and `/v1` prefix. It expects one text completion at
`/v1/chat/completions` and the exact requested model ID in the response.
For remote inference use a controlled tunnel or implement the file format.
The runner does not follow HTTP redirects. It cannot audit server-side
activity. A 300-second socket timeout is an inactivity bound.

Use `--count 10` for a planned pause after ten more requests. Repeat the
command with identical settings and `--resume` to continue. Omit `--count`
to finish the remaining items. The runner checks the recorded prefix and
writes an in-flight marker before each request. A failure can leave
`in-flight` or `active` in the output directory. Preserve the original
files. Confirm process exit and inspect server records before recovery.
If delivery is uncertain, exclude that attempt from strict comparisons.
Never silently repeat a difficult item or splice the best answers.

## Interpretation

- Report first-attempt accuracy, failures by reason, completion latency,
  truncations and family counts. Report all five families even when tied.
  The temperature-zero request can still yield variation across hardware
  and runtimes.
- Compare only aligned sets under comparable budgets. The comparison
  command checks item IDs, order and commitment. The researcher checks
  deployment metadata, including effort controls and any provider-specific
  limits. Separate results when those differ materially.
- The score difference is left minus right in percentage points. The
  interval uses 10,000 draws with replacement, seed 20261219. Within each
  construction level each draw samples as many whole rounds as observed.
  Both models use the same draw. Report sorted draws 250 and 9750 (one-based).
  With only one replicate per level, the interval is omitted. This reflects
  item variation conditional on these runs and omits sampling variation
  across repeated model calls.
- For six systems there are fifteen possible pairwise comparisons. Choose
  the primary comparison before the run, or account for multiplicity in any
  claims of significance. Preserve unresolved ties. Use an independent seed
  to confirm close results. Monitor both items separating nearby systems
  and items missed by strong systems. Avoid declaring difficulty levels
  validated from reference solutions alone.
- For a new version, calibrate on disjoint development sets first. As an
  initial design target, look for about 60–75% on the strongest system,
  meaningful scores above zero for smaller systems and some shared misses.
  Never trim an already scored set to achieve those numbers. Preserve prior
  generator versions so historical scores remain reproducible.

## Limits of the present distribution

The VM implements all eight operations. The generator samples a restricted
set of program shapes. Reentry uses a data-pointer-driven loop with two or
three passes. Repair changes 2, 3, 5 or 8 instructions, with five in the
three-pass variant. Synthesis specifies a register calculation, which
provides substantial algorithmic guidance. Construction covers empty and
single-byte inputs only. The baseline answers are single-turn and tool-free.
Keep longer input domains, tool-assisted search, arbitrary programs and
repeated feedback as distinct, separately versioned studies.
