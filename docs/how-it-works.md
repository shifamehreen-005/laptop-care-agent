# How it works

```mermaid
flowchart LR
    A[Pick a folder] --> B[Scan]
    B --> C[Sort: rules first, AI for leftovers]
    C --> D[Review the plan]
    D -- edit labels, move files --> D
    D -- Cancel --> E[Nothing moves]
    D -- Approve --> F[Move files, log every move]
    F --> G[Done: report, delete or restore]
    G --> H[Undo anytime]
```

- **Pick a folder.** System folders (like `C:\Windows`) are blocked. *Approve only moves files in the test folder*; any other folder is preview-only for now.
- **Scan.** Reads each file's name, size, dates and the start of its text (PDF, Word, text, CSV). Finds exact duplicates by their contents, not their names.
- **Sort.** Rules handle the obvious files (extensions, "Screenshot" names, keywords like *invoice* or *lecture*). A local AI model only sees the leftovers and can only choose Receipts, School, Work, Other or Review.
- **Review.** Every file is shown on a label card with the reason it's going there. AI decisions are marked. You can rename, add or remove labels, move files between labels, preview a file, or open it on your PC. Programs and scripts can't be opened from here. Duplicates and large files (over 100 MB) have their own cards.
- **Approve.** Nothing moves until you click Approve.
- **Done.** Shows what moved, plus disk and battery health. Duplicates sit in `_safe_to_remove`. *Delete files* removes them after a Yes/No, but keeps a copy so *Restore* can bring them back.
- **Undo.** Puts every file back, including deleted ones, and removes the empty folders it created.

**Two extra modes:**
- **Ask an agent** (a toggle on the start page): after the scan, type a request such as "Sort by what's inside" and `qwen2.5:3b` names new folders for the leftovers and sorts them in. A file it isn't sure about goes to *No folder* for you to check. You can rename any folder. "Group by file type" sorts by extension without AI. Nothing moves until Approve.
- **Eval** (in the sidebar): grades the sorter against an answer key, compares models, and never changes the folder.

## Which duplicate is kept

Duplicates have identical contents, whatever their names. In each group, the app checks these in order:
- Copy-style names ("(1)", " - Copy") always lose.
- Otherwise, the file that arrived first (earliest created date) is kept.
- Ties go to the older modified date, then alphabetical order.

## Project files

| File | Job |
|---|---|
| `config.py` | Test folder, categories, models |
| `make_test_folder.py` | Builds the fake folder and `labels.csv` |
| `add_label.py` | Adds one line to the answer key, for a file you add yourself |
| `scanner.py` | Reads files and finds duplicates (never changes anything) |
| `classifier.py` + `prompts/sort_prompt.txt` | Rules, then the AI with guardrails |
| `planner.py` | Builds the plan and its plain-English summary |
| `executor.py` | Applies an approved plan, deletes with a kept copy, undoes |
| `app.py` | Starts the app |
| `ui/`, `styles.html` | The screens, one module for each job, and their look |
| `start.bat` | Sets up and starts the app on Windows |
| `ask_agent.py` | Ask an agent |
| `evaluate.py`, `eval_view.py`, `evals/run_eval.py` | Eval (read-only) |
| `safety.py` | Blocks system folders |
| `folders.py` | Saved labels |
| `health.py` | Disk and battery health |
| `verify.py` | Folder snapshots for tests and eval |
| `tests/` | Undo, eval, hard-file and Ask tests |
| [`decisions.md`](decisions.md) | Why it works this way |
| [`problems-we-fixed.md`](problems-we-fixed.md) | What went wrong and how it was fixed |
| [`next-steps.md`](next-steps.md) | Future work |
