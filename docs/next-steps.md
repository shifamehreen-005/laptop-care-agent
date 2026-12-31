# Next steps

Not built yet. Grouped by what each one would make possible.

## First

- **Real-file eval.** Grade about 20 of my own files, labeled by hand. The generated folder is easier than real life, so this is the honest number.
- **Approve on real folders.** Today any folder other than the test folder is preview-only. Turn it on once real-file evals and undo have been proven.
- **Delete that frees space.** Deleted files are kept in `undo_deleted` until Undo or Restore. Clear those copies after a set time (for example, 30 days) or with a second "Empty for good" step.
- **Better default model.** Make `qwen2.5:3b` the default for a normal scan, since it put the fewest files in the wrong folder on the 158-file test.

## Faster, and bigger folders

- **Remember files that haven't changed.** Save each file's answer with its sha256, and skip it on the next scan.
- **Sort the leftovers locally after naming folders.** Once Qwen has named the folders, match most files by name and keywords, and only ask the AI about the unsure ones.
- **Big folders (thousands of files).** Scan in the background, show "Sorted 200 of 3,000," allow Stop, and approve in batches.
- **Collapse large cards.** Over about 20 files, show the count, a search box and Show all.
- **Keep the model loaded while in Ask mode,** since switching models is the slow part on 8 GB.

## Smarter sorting

- **Test on more kinds of files:** spreadsheets, slides, scanned PDFs (with text recognition), code, and other languages.
- **Near-duplicates:** the same photo resized, or two versions of an essay.
- **Fuzzy names:** treat "recipt" like "receipt" when a file has no readable text.
- **Sort by semester, subject or project,** for example School › Fall 2026 › Biology, from dates and contents.
- **Learn how each user likes things arranged.** Every Approve, move or rename is feedback. Over time, the agent should suggest the user's own folders and stop repeating mistakes, without retraining a model.
- **Suggest new folders from patterns:** "You have 9 tax documents. Create a Taxes folder?"

## Photos

- **Sort pictures into albums** by date, place or event.
- **Search photos by description,** for example "pictures where I'm wearing a hat," using a local image model.
- **Search with an image:** give one photo, get similar ones.

## Laptop health

- **Explain what's slowing the laptop down:** a full disk, startup apps, battery wear, big old files, in plain words with one suggested fix each.
- **A Laptop Life report** that tracks storage, battery and startup over time, to help the laptop last longer.
- **Scheduled check-ups** that suggest a tidy-up and still wait for approval.

## Easier for everyone

- **Simple mode for older users:** big text, one question at a time ("Move these 8 files to Receipts?"), read aloud.
- **Family approval:** a family member approves a parent's cleanup from their phone.
- **"Ask your laptop":** where is a setting, how do I check storage, how do I unblock an app.

## Across devices

- **Connect personal devices** (phone, tablet, laptop): find duplicates across them, tidy downloads everywhere, and answer "how much space is left on my phone?" from the laptop.
- **Work with AI assistants:** expose scan, plan, apply and undo as tools, so an assistant could tidy files on request, always with the user's approval.
