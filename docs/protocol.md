# Classic Malbolge benchmark protocol · v0.1

This is an experimental, fully specified task distribution. Freeze this
contract before generating a scored set. The version names the VM rules,
question text, generator, input domains, budgets and acceptance criteria.
Use a new version for changes to any of those.

## Machine

Use bytes, no whitespace or preprocessing. Load 2 to 192 bytes from address
zero. Each must be in 33..126 and (byte + address) mod 94 must be in
{4, 5, 23, 39, 40, 62, 68, 81}, even at unused addresses. There are 59,049
ten-trit words in shared, mutable memory. Fill the rest in ascending order
with crazy(previous, second previous). For crazy(a,d), use each digit of d
as row, each digit of a as column, including leading zero trits. Rows in
order are 100, 102, 221. All registers A, C, D start at 0.

Each step fetches M[C]. Reject a nonprintable fetch. Decode the *current*
word with (M[C]+C) mod 94.

| Code | Effect |
| --- | --- |
| 4 | C gets M[D] |
| 5 | Emit A mod 256 |
| 23 | A gets next input byte, or 59048 at and after EOF |
| 39 | A and M[D] get floor(M[D]/3) + 19683 × (M[D] mod 3) |
| 40 | D gets M[D] |
| 62 | A and M[D] get crazy(A,M[D]) |
| 81 | Halt immediately, counting this step |
| 68 or any other runtime residue | No operation |

After every nonhalt step, reject nonprintable M[C] and replace it using
the following table at index M[C]-33. Use the **updated C**, including
after a jump. Increment both pointers modulo 59,049 exactly once.

```text
5z]&gqtyfr$(we4{WP)H-Zn,[%\3dL+Q;>U!pJS72FhOA1CB6v^=I_0/8|jsb9m<.TVac`uY*MK'X~xDl}REokN:#?G"i@
```

Require HALT by step 512 inclusive and at most 64 output bytes. A trap,
invalid source or exceeded bound fails the candidate. The only diagnostic
variant suppresses the table substitution, retaining the printable check,
explicit writes and pointer advances. Count a changed execution when an
address seen earlier is fetched with a different opcode from its previous
visit. A changed execution alone need not change behavior.

These choices follow [classic Malbolge](https://esolangs.org/wiki/Malbolge)
with deterministic byte I/O, explicit trap rules, bounded execution and a
canonical whitespace-free submission format. No extensions are enabled.

## Cases and scoring

Five families × four construction levels × five replicates make 100
first attempts. A round contains one of each family at one level. The
levels describe construction parameters, not established human or model
difficulty. Use the same order for every system. Draw separate seeds for
development and evaluation. Never select a seed on model performance.

* **Trace** asks for raw output. Start with short input/output paths, then
  carry the accumulator through ternary operations on designated data.
* **Memory** writes data, reads it again through D and uses words generated
  after the end of source. The calculation depends on the memory recurrence.
* **Reentry** executes a block twice or three times. A changed opcode must
  be fetched and disabling substitution must change the observed result.
* **Repair** restores a specified set of missing bytes in a revisited block.
  Require the disclosed opcode choices, a changed execution and an observable
  effect of substitution. Grade the full stated mapping. Each hole has at
  least one independently consequential alternative in the reference.
* **Synthesis** requires a complete source program. Implement the specified
  input/output function. Higher levels add ternary operations and observable
  code changes. Any qualifying program passes, including shorter programs.

Construction tasks quantify over exactly 257 inputs, the empty input and
every one-byte value. Every input must halt with the required output.
When requested, changed execution counts must meet the specified minimum
on each input. At least one input must give different output or fail when
substitution is disabled. Never test behavior outside the prompt's domain.

A fresh user message contains all semantics and one problem. Disable tools
and feedback, use temperature zero, a 4,096 generated token ceiling and a
300-second timeout. Report server, model revision, template, quantization
and reasoning control. Record differences in settings as separate tracks.
Only the final nonblank line counts. After trimming it, require uppercase
FINAL, one space and contiguous hex byte pairs. A length stop always fails.
Treat transport errors and incomplete runs separately from model failures.

One point per pass. Report counts by family and level, format and length
failures, and matched wins, losses, ties and shared misses. Use whole
five-item rounds within levels for paired bootstrap intervals. Intervals
are descriptive, especially with five rounds per level. Declare the primary
comparison in advance and replicate close calls on fresh seeds. Do not pool
practice scores, agentic tool use, retries or different protocol versions.
