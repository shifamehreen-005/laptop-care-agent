# Test results

Tested on 158 generated files: 147 to sort and 11 duplicates. Full tables are in [`evals/`](../evals/).

Each file ends up in one of three ways:

- **Sorted correctly** (*Correct* in the app).
- **Left for you** (*Review* in the app). The sorter wasn't sure, so it asks. This is safe.
- **Wrong folder** (*Wrong moves* in the app). The sorter guessed and got it wrong. This is worse, because you may not find the file.

| Setup | Sorted correctly | Left for you | Wrong folder | Accuracy | Time per AI file |
|---|---|---|---|---|---|
| Rules only | 105 | 42 | 0 | 71.4% | — |
| llama3.2:1b (with reason) | 127 | 2 | 18 | 86.4% | 1.1 s |
| llama3.2:3b (with reason) | 141 | 0 | 6 | 95.9% | 2.6 s |
| qwen2.5:3b (with reason) | 142 | 0 | 5 | 96.6% | 2.4 s |
| **qwen2.5:3b (without reason)** | **143** | **1** | **3** | **97.3%** | **2.0 s** |

- **Duplicates:** 11 found, 0 missed, 0 wrongly flagged.
- **Rules never guess.** Nothing went to the wrong folder, but 42 files were left for you.
- **The AI guesses.** It sorts almost everything, and gets a few wrong. `llama3.2:1b` put 18 files in the wrong folder. The 3B models put 3 to 6 there, at about twice the time.
- **So you always check the plan first.** Nothing moves until you approve.
- **Asking for a short reason** helped llama, but not qwen.
- **The folder was unchanged** after every eval run.
- **Honest limit:** the test files and the rules come from the same project, so real folders will be harder.

These numbers come from one generated test folder. No one else has used the app, and it has not been graded on real files yet.

## The same test, run again

The big test was run twice. The table above is the first run (15 November). The second run (16 November) was close, but `qwen2.5:3b` did slightly worse:

| Setup | First run | Second run |
|---|---|---|
| Rules only | 71.4%, 0 in the wrong folder | 71.4%, 0 in the wrong folder |
| llama3.2:1b (with reason) | 86.4%, 18 in the wrong folder | 85.0%, 20 in the wrong folder |
| llama3.2:3b (with reason) | 95.9%, 6 in the wrong folder | 96.6%, 5 in the wrong folder |
| qwen2.5:3b (without reason) | 97.3%, 3 in the wrong folder | 96.6%, 4 in the wrong folder |

So `qwen2.5:3b` and `llama3.2:3b` are close. Qwen put the fewest files in the wrong folder both times. On the smaller set of 58 practice files, `llama3.2:3b` did slightly better.

## Ask an agent

One run each with `qwen2.5:3b` on the 147 practice files that aren't duplicates, request "Sort by what's inside". A file counts as matching only if its folder name is the same as the answer key's, so a sensible new name counts as a miss.

| | Before the folder fix | After |
|---|---|---|
| Matches the answer key | 112 | 113 |
| Receipts, School or Work file in another folder | 28 | 15 |
| Left for review | 1 | 15 |
| "Other" file put in a topic folder | 6 | 4 |

The fix was made after looking at these files, so treat the gain with care. It took about 3.5 minutes.
