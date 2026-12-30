# Test results

Graded on a generated test folder (158 files: 147 sorted, 11 duplicates). Full tables are in [`evals/`](../evals/).

| Setup | Correct | Review | Wrong moves | Accuracy | Time per AI file |
|---|---|---|---|---|---|
| Rules only | 105 | 42 | 0 | 71.4% | — |
| llama3.2:1b (with reason) | 127 | 2 | 18 | 86.4% | 1.1 s |
| llama3.2:3b (with reason) | 141 | 0 | 6 | 95.9% | 2.6 s |
| qwen2.5:3b (with reason) | 142 | 0 | 5 | 96.6% | 2.4 s |
| **qwen2.5:3b (without reason)** | **143** | **1** | **3** | **97.3%** | **2.0 s** |

- **Duplicates:** 11 found, 0 missed, 0 wrongly flagged.
- **Rules are safe but limited:** 0 wrong moves, but 42 files left for the user.
- **The 1B model helps, but makes 18 wrong moves.** The 3B models cut that to 3–6 at about twice the time.
- **Asking for a short reason** helped llama, but not qwen.
- **The folder was unchanged** after every eval run.
- **Honest limit:** the test files and the rules come from the same project, so real folders will be harder.
- A **wrong move** (a file filed in the wrong folder) is counted separately from Review, because it's worse: the user may not find the file.

These numbers come from one generated test folder. No one else has used the app, and it has not been graded on real files yet.

## Ask an agent

One run each with `qwen2.5:3b` on the 147 practice files that aren't duplicates, request "Sort by what's inside". A file counts as matching only if its folder name is the same as the answer key's, so a sensible new name counts as a miss.

| | Before the folder fix | After |
|---|---|---|
| Matches the answer key | 112 | 113 |
| Receipts, School or Work file in another folder | 28 | 15 |
| Left for review | 1 | 15 |
| "Other" file put in a topic folder | 6 | 4 |

The fix was made after looking at these files, so treat the gain with care. It took about 3.5 minutes.
