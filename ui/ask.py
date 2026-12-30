"""Ask an agent: sort the files the way you describe."""

import copy

import streamlit as st

import ask_agent
import classifier
from config import ASK_MODEL
from planner import DUPLICATE_FOLDER, action_id
from ui.common import log_problem, notice, ollama_running, widget_key
from ui.history import clear_move_keys, remember_review
from ui.labels import file_line, no_clue, plain_folder
from ui.model import ask_json, free_for_ask


UNSURE_CHOICE = "Not sure"
# The first answer includes loading the model, which took over 3 minutes on an 8 GB laptop.
ASK_TIMEOUT_SECONDS = 600


def show_ask_box() -> None:
    """Ask how to sort. Samples cover type, subject, and semester."""
    st.subheader("Ask an agent")
    note = st.session_state.get("ask_note") or ""
    if note:
        st.caption(note)
    with st.container(horizontal=True, gap="small", vertical_alignment="center"):
        ask = st.text_input(
            "Ask",
            key="ask_text",
            label_visibility="collapsed",
            placeholder="How should these files be sorted?",
        )
        go = st.button("Ask", key="ask_go", type="primary")
    st.caption("Try one of these:")
    with st.container(horizontal=True, gap="small"):
        for sample in ask_agent.SAMPLES:
            if st.button(sample, key=widget_key("ask_sample", sample)):
                run_ask(sample)
                return
    if go:
        run_ask(ask)


def run_ask(ask: str) -> None:
    text = (ask or "").strip()
    if not text:
        notice("warning", "Type what you want, or tap a sample.")
        return
    remember_review()
    plan = copy.deepcopy(st.session_state.get("plan") or [])
    files = st.session_state.get("files") or []
    mode = ask_agent.pick_mode(text)
    named = None
    with st.spinner("Working…"):
        if mode == "judge":
            if not ollama_running():
                notice("warning", "Ollama isn't running. Start it, or use Group by file type.")
                return
            try:
                named = judge_names(files, plan, text)
            except (OSError, ValueError) as err:
                log_problem("Ask an agent failed.", err)
                named = None
            if named is None:
                notice("warning", "The AI couldn't name folders this time, so nothing changed. Try again.")
                return
        labels, plan, note = ask_agent.apply_ask(
            plan,
            files,
            text,
            name_for_file=(
                None
                if named is None
                else lambda record: named.get(action_id(record), "")
            ),
        )
    unsure = sum(1 for action in plan if action.get("leave"))
    if unsure:
        noun = "file needs" if unsure == 1 else "files need"
        note += f" {unsure} {noun} your review in No folder."
    st.session_state.labels = labels
    st.session_state.plan = plan
    st.session_state.suggestions = []
    st.session_state.ask_note = note
    st.session_state.labels_dirty = True
    clear_move_keys()
    st.rerun()


# Rule folders that are about a subject. The model should reuse these, not invent twins.
TOPIC_FOLDERS = ("Receipts", "School", "Work")
# Names that say nothing about what is inside.
VAGUE_FOLDERS = {"other", "documents", "document", "files", "notes"}


def judge_names(files: list[dict], plan: list[dict], ask: str) -> dict | None:
    """Rules place the obvious files. Qwen invents folders for the rest.

    None means the model named no folders, so the plan should stay as it was.
    """
    records = {action_id(item): item for item in files}
    pending = [
        records.get(action_id(action)) or {}
        for action in plan
        if action.get("destination") != DUPLICATE_FOLDER
    ]
    pending = [record for record in pending if record]
    found = {}
    leftovers = []
    for record in pending:
        ruled = classifier.rule_category(record)
        key = action_id(record)
        if ruled is not None:
            found[key] = ruled[0]
        else:
            leftovers.append(record)
    if not leftovers:
        return found
    # Two models at once on 8 GB makes every call wait. Keep only Qwen.
    free_for_ask()
    existing = [name for name in TOPIC_FOLDERS if name in found.values()]
    invented = invent_folders(leftovers, ask, existing)
    if not invented:
        return None
    taken = {name.casefold() for name in existing}
    folders = existing + [
        name for name in invented if name.casefold() not in taken | VAGUE_FOLDERS
    ]
    if not folders:
        return None
    allowed = {name.casefold(): name for name in folders}
    batch_size = 8
    for start in range(0, len(leftovers), batch_size):
        batch = leftovers[start : start + batch_size]
        chosen = assign_batch(batch, folders, ask)
        for record, name in zip(batch, chosen):
            folder_name = allowed.get(plain_folder(name).casefold(), "")
            key = action_id(record)
            if folder_name:
                found[key] = folder_name
            else:
                found[key] = ask_agent.UNSURE
            if no_clue(record):
                found[key] = ask_agent.UNSURE
    return found


def invent_folders(records: list[dict], ask: str, existing: list[str] = ()) -> list[str]:
    """One call. Qwen names the folders for this set of files."""
    sample = records
    if len(records) > 24:
        step = len(records) / 24
        sample = [records[int(index * step)] for index in range(24)]
    prompt = (
        f"The user asked: {ask}\n"
        "Invent 4 to 8 folder names that fit these files.\n"
        "Each name is 1 or 2 words. Do not copy a file name.\n"
        "Each name must say what the files are about. "
        "Do not use Miscellaneous, Review, Other, Documents, Files or Notes.\n"
        + (f"These folders already exist, so do not repeat or rename them: {', '.join(existing)}.\n" if existing else "")
        + "\n"
        + "\n\n".join(file_line(record) for record in sample)
    )
    data = ask_json(
        prompt,
        {
            "type": "object",
            "properties": {"folders": {"type": "array", "items": {"type": "string"}}},
            "required": ["folders"],
        },
        model=ASK_MODEL,
        timeout=ASK_TIMEOUT_SECONDS,
        predict=120,
    )
    raw = data.get("folders") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    names = []
    seen = set()
    file_names = {(record.get("name") or "").casefold() for record in records}
    for item in raw:
        name = plain_folder(str(item))
        key = name.casefold()
        if not name or key in seen or key in file_names or key == "review":
            continue
        seen.add(key)
        names.append(name)
        if len(names) == 8:
            break
    return names


def assign_batch(batch: list[dict], folders: list[str], ask: str) -> list[str]:
    """Put each file into one of the folders Qwen just invented."""
    lines = [f"{number}.\n{file_line(record)}" for number, record in enumerate(batch, start=1)]
    prompt = (
        f"The user asked: {ask}\n"
        "Allowed folders: " + ", ".join(folders) + "\n"
        "For each numbered file, choose the one allowed folder that fits its name and its text.\n"
        f"Choose {UNSURE_CHOICE} when you can't tell what a file is. Do not guess.\n"
        f"The choices array must have exactly {len(batch)} strings, in file order.\n\n"
        + "\n\n".join(lines)
    )
    data = ask_json(
        prompt,
        {
            "type": "object",
            "properties": {
                "choices": {"type": "array", "items": {"type": "string", "enum": [*folders, UNSURE_CHOICE]}},
            },
            "required": ["choices"],
        },
        model=ASK_MODEL,
        timeout=ASK_TIMEOUT_SECONDS,
        predict=max(120, 16 * len(batch)),
    )
    chosen = data.get("choices") if isinstance(data, dict) else None
    if not isinstance(chosen, list):
        return [""] * len(batch)
    names = [str(name) for name in chosen[: len(batch)]]
    names.extend("" for _ in range(len(batch) - len(names)))
    return names
