# How much hassle was it?

[Home](../README.md) · [Run a model](running.md) · [Grading](scoring.md) · [Download all 20 ratings and counts](hassle-2026-12-29.csv)

Gemini 4 Neon and Qwen3.8 each returned 105 answers in the requested format on the first pass. Qwen3.8 missed the format 33 times and ran out of tokens twice. We had all 140 results. Neon ran out of tokens 16 times and left 19 questions unanswered. Seven questions needed a third try and three of those needed a fourth.

That difference matters if you have to get the whole job done. We record two things.

* **First-pass counts** describe what the operator received. An incorrect answer in the requested format counts as a delivered answer. It still earns zero on the exam.
* **Hassle** is the operator’s judgment of the work it took to obtain the results, from 1 (little trouble) to 10 (extreme difficulty). It includes the work of recovering missing answers. It has no effect on the exam score or rank.

## Try it on a run

From the repository root, after [building and running the benchmark](running.md), use the original responses.

```sh
python3 -m malbench hassle runs/a
python3 -m malbench hassle runs/a --rating 5 \
  --note "One refusal. Question 140 timed out after 30 minutes and again after an hour." \
  > runs/a/hassle.json
```

The second command illustrates the Opus rating below. Supply your own rating and explanation together. Omit both to get just the counts, with the rating and reason set to `null`. You can pass a JSONL file in place of the directory. Add `--partial` for an unfinished run. The command works offline, prints JSON and leaves the answer file alone.

### Reading the counts

Each recorded question goes into exactly one of five columns. They add up to `recorded`. A question past the end of an unfinished file goes into `pending`.

| Field | What happened |
| --- | --- |
| `first_in_format` | A completed reply had a valid final line, such as `FINAL 00`. The answer or program can still be wrong. |
| `first_format_errors` | A completed reply lacked a valid final line. |
| `first_cut_short` | The model hit its token limit, including any reasoning tokens charged against that limit. |
| `first_refusals` | The service explicitly reported a refusal or block. |
| `first_missing` | The result is unavailable or ineligible for grading. This includes timeouts and unresolved turn counts. |

Report the counts alongside the rating. A first-pass delivery rate is `first_in_format / recorded` when at least one question has a record. If a request is still in flight, follow the [interruption procedure](running.md#interrupted-runs) before calling it missing.

## Assigning a rating

Rate the run you actually operated, including the model, client, service tier, limits and serving software. Read the first-pass counts alongside your log. Did you have to repair the server, inspect a response by hand or come back hours later to request missing answers? A correct answer can take considerable effort to obtain. A wrong one can be easy to grade.

Use the closest example below. When two fit, give more weight to repeated interventions, refusals and questions that remain unanswered. Treat adjacent grades as approximate. The numbers order the runs by difficulty. A difference of two points has no fixed interpretation in minutes or dollars.

| Hassle | Guide | Example from the December run |
| ---: | --- | --- |
| 1 | A few format slips at most. No intervention. | Astra had one format error in 140. |
| 2 | Occasional format trouble. All requests returned. | Sonnet and Glimmer each had six format errors. |
| 3 | A noticeable minority of replies needed a different format or more tokens. | Gemma had 15 cutoffs and four format errors. |
| 4 | The same problem recurred across much of the exam. Every question received a grade on the first pass. | Mistral had 24 cutoffs and two format errors. |
| 5 | A specific problem took hands-on work or a prolonged retry. | Opus lost 90 minutes to two timeouts on one question. Coder needed a server cache fix. |
| 6 | Several missing replies required a second pass. | Helium returned all four missing replies on the next try. |
| 7 | Service trouble compounded refusals, or a large fraction of replies hit the limit. | Hydrogen refused seven times. Qwen4 hit the limit on all 20 frontier questions. |
| 8 | Nearly half the exam produced no complete reply. | Inkling ran out of tokens 68 times. |
| 9 | Multiple kinds of trouble required sustained attention. | Fable needed six turn-count reviews and make-ups on six questions. Carbon had 11 refusals and a make-up that took nearly six hours. |
| 10 | Repeated recovery attempts still left many gaps, or very few replies arrived intact. | Neon needed three rounds of make-ups. Cascade 3 returned just 21 replies in format. |

### For labs comparing releases

Hold the client, tier, prompt set, concurrency, timeouts and token allowance fixed. Record capacity errors, elapsed waits, hands-on time, software changes and retries as they happen. Note which delays came from your own infrastructure. A network outage can change the result. When possible, have two people rate the same log independently before looking at the solve totals. Keep both ratings if they disagree.

## December 29 study

The [CSV](hassle-2026-12-29.csv) records the [Oklo study](https://oklo.org/2026/12/28/malbolge-bench/#oklo-mb140) after the final make-ups on December 29, 2026. Codex rated all 20 runs retrospectively, with the scores visible. These are observations from one run per model across four different ways of accessing them. There was no independent second rater. The ratings include the work of collecting the missing replies.

The first pass over 2,800 model–question pairs left 38 gaps. We filled all 38 with the first result we received for each missing question. A refusal, cutoff or wrong answer was final. We used the same prompt in a fresh session, without tools or feedback. Google returned 24 results from 31 initial make-ups. Two more rounds with Neon filled four and then three slots. Extending the Claude wait from 30 to 60 minutes recovered five of seven missing results. We allowed up to two hours for a third try on Question 140. Opus returned a program that failed all 81 tests and Fable refused. We kept the original replies wherever a grade was already available.

The study also checked six original Claude replies and two make-ups for which the client reported two turns. Each followed one submitted prompt with no tool use or feedback. We graded the final text. The standard grader leaves a record marked `multiple_turns` ungraded until reviewed. Preserve the raw record and document any such review separately.

In the CSV, `makeup_graded` counts previously missing slots filled, including refusals and cutoffs. Subtract `makeup_passed`, `makeup_cut_short` and `makeup_refusals` to get the number of other misses on make-ups. For each model, `makeup_graded + still_missing = first_missing`. The five first-pass columns never change when a make-up arrives.
