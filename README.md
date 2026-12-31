# Laptop Care Agent

A messy folder is easy to ignore and risky to hand to a tool that moves things without asking.

This is a small agent that tidies a folder on your own laptop. It shows its plan first, moves nothing until you approve, and can undo everything.

**[Watch the demo](https://www.loom.com/share/4fa257fc34ea4ca79ac0df737ac82bba)**

![Review screen: files sorted into Receipts, School and Screenshots, waiting for Approve](docs/img/review.png)

## Why I made it

My own Downloads folder had grown to 48 GB: 76,507 files across 5,671 folders. Sorting it meant opening file after file, and I didn't trust a tool to move things without showing me first.

<img src="docs/img/downloads-folder.png" alt="Downloads folder properties: 48.0 GB, 76,507 files, 5,671 folders" width="420">

## What it does

| Step | What happens |
|---|---|
| Scan | Reads names, dates and the start of each document, and finds exact duplicates |
| Sort | Rules handle the obvious files. A local AI model sees only the leftovers |
| Review | Every file is shown with the reason it's going there. You can change anything |
| Approve | Only now do files move |
| Undo | Every file goes back, including deleted ones |

There is also **Ask an agent** (type how you want files sorted, and it names the folders) and **Eval** (grade the sorter against an answer key).

![Done screen: 52 files moved and 5 duplicates set aside, with Undo under the green bar](docs/img/done.png)

## How one tidy works

```mermaid
flowchart TD
    A([Pick a folder]) --> B[Scan and find duplicates]
    B --> C{Does a rule fit?}
    C -->|yes| E[Plan]
    C -->|no| D[Local AI picks a folder<br/>or says Review]
    D --> E
    E --> F{You approve?}
    F -->|no| N([Nothing moves])
    F -->|yes| G[Move and log every file]
    G --> H([Undo any time])

    classDef ai fill:#fff0bd,stroke:#e0a800,color:#111a44
    classDef code fill:#dfeaff,stroke:#0d4bd1,color:#111a44
    class D ai
    class B,C,E,G code
```

The yellow box is the AI, and the blue ones are ordinary code. [Architecture](docs/architecture.md) shows what runs behind it, and which models it uses. [How it works](docs/how-it-works.md) has more.

## Safety

- Nothing moves without your approval.
- Files are never overwritten; a name clash gets " (2)".
- A file that's open in another program is left where it is, and the report names it.
- The app never runs a downloaded program or script.
- Duplicates are set aside, not deleted. Deleting needs a Yes, and Restore or Undo can still bring files back.
- Files you placed yourself are never moved without asking.
- Folders you made yourself are read, but their files stay put, unless one is an exact duplicate (set aside only after Approve).
- Everything runs locally: no cloud, no API keys. The app only listens on `localhost`.
- Approve only moves files in the test folder. Other folders are preview-only for now.

## Results

Tested on 158 generated files: 147 to sort and 11 duplicates.

| Setup | Sorted correctly | Left for you to sort | Put in the wrong folder |
|---|---|---|---|
| Rules only | 105 (71.4%) | 42 | 0 |
| Rules + `qwen2.5:3b` | 143 (97.3%) | 1 | 3 |

Rules never guess, so in this test nothing went to the wrong folder, but a lot was left over. The AI sorts almost everything and guesses a few wrong. That's why you check the plan before anything moves.

All 11 duplicates were found. The test files and the rules come from the same project, so real folders will be harder. [Test results](docs/test-results.md) compares every model.

## Try it on Windows

1. Install [Python](https://www.python.org/downloads/) 3.10 or newer and [Git](https://git-scm.com/).
2. Download the app and start it:
   ```powershell
   git clone https://github.com/shifamehreen-005/laptop-care-agent.git
   cd laptop-care-agent
   .\start.bat
   ```
   The first start takes a few minutes while it installs what it needs. The app then opens in your browser.
3. Click **Make practice files**, then **Scan**, look through the plan, **Approve**, and try **Undo**.

The practice files go in `C:\LaptopCareTest\Downloads`, and only that folder is ever changed.

### Add the AI

The app works with rules alone. For the AI to sort the unclear files, install [Ollama](https://ollama.com/) and download the models:

```powershell
ollama pull llama3.2:1b
ollama pull qwen2.5:3b
```

`qwen2.5:3b` sorts best and also powers **Ask an agent**, which makes up folder names from your files. You can rename any of them. A file it isn't sure about goes to **No folder** for you to check.

Tested on an 8 GB laptop with a GTX 1650. The first answer can take a few minutes on a slow laptop. `llama3.2:3b` is optional.

## Run the tests

```powershell
pip install pytest
python -m pytest
```

## How I built it

This is my project. It started with my own Downloads folder, and with not trusting a tool to move my files without showing me first. I tested it on my own 8 GB laptop, and built it with Cursor and Claude, one step at a time.

- [Decisions](docs/decisions.md): why it works this way
- [Problems we fixed](docs/problems-we-fixed.md): what went wrong, how it was fixed, and what still isn't solved
- [Test results](docs/test-results.md): how each model did

## Limits

- It's a prototype: it only makes changes in a test folder.
- It has not been graded on real files, and no one else has used it.
- It was built and tested for Windows, on an 8 GB laptop.

## What comes next

First a real-file test, then approving on real folders. [Next steps](docs/next-steps.md) has the full list.
