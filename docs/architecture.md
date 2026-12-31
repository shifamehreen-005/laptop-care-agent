# Architecture

Everything runs on your laptop. There is no cloud service and no API key.

```mermaid
flowchart LR
    U([You]) <--> W[Streamlit app<br/>app.py and ui/, localhost]
    W --> S[Scanner<br/>scanner.py]
    S --> P[Planner<br/>planner.py]
    P --> C[Sorter<br/>classifier.py]
    C <-->|only files no rule fits| O[(Ollama<br/>local model)]
    W -->|after Approve| E[Executor<br/>executor.py]
    E --> F[(Test folder)]
    E --> L[(undo.log)]
```

## Behind one tidy

- `safety.py` checks that the folder may be scanned. System folders are refused.
- `scanner.py` reads names, sizes, dates and the start of each document. It finds exact duplicates by a fingerprint of their contents (sha256). It changes nothing.
- `planner.py` asks `classifier.py` where each file should go. Rules answer first.
- For the rest, the model on your laptop is called through Ollama at temperature 0. It must answer in a fixed JSON shape and may only choose Receipts, School, Work, Other or Review.
- The app shows the plan. Nothing has moved yet.
- After Approve, `executor.py` moves the files and writes each move to `undo.log`. Undo reads that log backwards.

## Models

| Model | Used for | Why |
|---|---|---|
| `llama3.2:1b` | The default for a normal scan | Fastest, but puts the most files in the wrong folder |
| `llama3.2:3b` | Optional for a normal scan | More accurate, about twice as slow |
| `qwen2.5:3b` | Ask an agent, and optional for a scan | Fewest files in the wrong folder on the 158-file test |

Only one model stays loaded, because the 8 GB test laptop can't hold two. [Test results](test-results.md) has the numbers and [Decisions](decisions.md) has the reasons.
