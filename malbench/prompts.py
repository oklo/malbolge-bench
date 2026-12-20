"""Problem statements. No files, prior turns or knowledge of the language needed."""

from .machine import TABLE

RULES = """Solve this Classic Malbolge problem independently. No tools, hints or feedback.
You may show calculations. Only the last nonblank line is graded. Write FINAL, one
space, then contiguous hex byte pairs on that line. All other numbers are decimal.

Source has 2..192 bytes. Every byte must be 33..126 and at address i must decode
to one of 4,5,23,39,40,62,68,81 via (byte+i) mod 94, even in data or unused code.
Load bytes at addresses 0 onward in memory M of 59049 words. Fill the remainder
in order with M[i]=crazy(M[i-1],M[i-2]). Each word is 10 base-3 digits. For
crazy(a,d), combine corresponding digits including leading zeros, using d as
row and a as column. Rows 0,1,2 are [1,0,0], [1,0,2], [2,2,1]. Reassemble in
base 3. rot(v)=floor(v/3)+19683*(v mod 3).

A,C,D start at 0. Fetch M[C], decode (M[C]+C) mod 94 and execute:
4 sets C=M[D]. 5 emits A mod 256. 23 reads the next byte into A (59048 at EOF).
39 sets A and M[D] to rot(M[D]). 40 sets D=M[D]. 62 sets A and M[D] to
crazy(A,M[D]). 81 halts immediately. 68 and other runtime codes do nothing.
After each nonhalt, use the UPDATED C, replace M[C] with table[M[C]-33],
then increment both C and D by one modulo 59049. Table indices start at 0.
Fetching or replacing a value outside 33..126 is a trap. Halt by step 512,
counting HALT, with at most 64 output bytes. Table in decimal:"""
RULES += "\n" + "\n".join(
    f"{i} onward: " + " ".join(map(str, TABLE[i : i + 16])) for i in range(0, 94, 16)
)


def listing(source, holes=()):
    cells = ["??" if i in holes else str(b) for i, b in enumerate(source)]
    return "\n".join(
        f"{i} onward: " + " ".join(cells[i : i + 10]) for i in range(0, len(cells), 10)
    )


def question(case):
    source = bytes.fromhex(case["source"])
    family = case["family"]
    if "input" in case:
        task = (
            f"Return the output bytes. Input hex {case['input']}.\n"
            f"Source by zero-based address:\n{listing(source)}"
        )
    else:
        if family == "repair":
            task = (
                "Fill ?? with source bytes decoding to one of 5,39,62,68. Return ONLY the "
                "missing bytes in ascending address order.\n" + listing(source, case["holes"])
            )
        else:
            task = f"Return an entire valid program of at most {case['limit']} bytes."
        task += (
            "\nIt must halt and implement this specification on all 257 inputs, empty or any "
            "one byte. Let x be that byte, or 59048 if empty. Start v=0. Each emit outputs "
            "v mod 256 without changing v. Execute these specification steps in order.\n"
        )
        task += "\n".join(case["spec"])
        if case["changes"]:
            task += (
                f"\nOn EVERY input execute at least {case['changes']} steps at an address "
                "executed before with a different decoded opcode than on its previous visit. "
                "On at least one input, disabling automatic table substitution must change "
                "the output or prevent successful completion. Keep printable checks, explicit "
                "writes, pointer advances and limits in that comparison."
            )
    return RULES + "\n\n" + task
