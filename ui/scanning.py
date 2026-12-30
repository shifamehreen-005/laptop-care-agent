"""Read a folder and build the plan. Nothing is moved here."""

import copy
import html
import stat
import time
from pathlib import Path

import streamlit as st

import scanner
from config import DEFAULT_MODEL, LARGE_FILE_MB
from planner import build_plan
from ui.common import (
    FILE_ATTRIBUTE_HIDDEN,
    FILE_ATTRIBUTE_OFFLINE,
    FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS,
    FILE_ATTRIBUTE_SYSTEM,
    ScanStop,
    log_problem,
    notice,
    ollama_running,
    remember_folder,
)
from ui.history import clear_choices
from ui.labels import load_review_labels, prepare_review
from ui.model import keep_only


SKIP_BITS = (
    FILE_ATTRIBUTE_HIDDEN
    | FILE_ATTRIBUTE_SYSTEM
    | FILE_ATTRIBUTE_OFFLINE
    | FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
)
MAX_FILES = 2000
TOO_MANY = "This folder has more than 2,000 files, so the scan stopped."
AI_OFF = "AI is off (Ollama isn't running). Unclear files go to Review."


def run_scan(folder: str, use_ai: bool, ask_on: bool = False, model: str = "") -> None:
    st.session_state.ai_note = ""
    st.session_state.skipped = []
    st.session_state.ask_note = ""
    started = time.perf_counter()
    try:
        with st.spinner("Scanning..."):
            # One model in memory. A leftover Qwen makes a normal scan wait.
            # Ask an agent does not sort during the scan. It waits for a question.
            if use_ai:
                keep_only(model or DEFAULT_MODEL)
            else:
                keep_only("")
            files, skipped, disk_folders = collect_scan(folder)
            ai_note = ""
            if use_ai and not ollama_running():
                use_ai = False
                ai_note = AI_OFF
            plan = build_plan(files, use_ai=use_ai, model=model or DEFAULT_MODEL)
            labels = load_review_labels()
            suggestions = prepare_review(files, plan, labels, use_ai, disk_folders)
    except ScanStop as err:
        if err.warning:
            notice("warning", str(err))
        else:
            notice("error", str(err))
        return
    except Exception as err:
        log_problem("Scan failed.", err)
        notice("error", "That folder couldn't be scanned.")
        return
    remember_folder(folder)
    st.session_state.files = files
    st.session_state.plan = plan
    st.session_state.labels = labels
    st.session_state.suggestions = suggestions
    if use_ai:
        st.session_state.scan_mode = f"Rules + {model or DEFAULT_MODEL}"
    else:
        st.session_state.scan_mode = "Rules only"
    st.session_state.ask_mode = ask_on
    st.session_state.selected = ""
    st.session_state.skipped = skipped
    st.session_state.ai_note = ai_note
    st.session_state.duplicates_found = sum(1 for item in files if item.get("is_duplicate"))
    st.session_state.large_found = sum(
        1 for item in files if (item.get("size_bytes") or 0) > LARGE_FILE_MB * 1_048_576
    )
    st.session_state.scan_seconds = time.perf_counter() - started
    st.session_state.screen = "plan"
    st.session_state.undo_note = ""
    st.session_state.labels_dirty = False
    st.session_state.save_note = ""
    st.session_state.file_view = "files"
    st.session_state.undo_stack = []
    st.session_state.show_create = False
    st.session_state.label_note = ""
    st.session_state.pending_label = ""
    st.session_state.pending_note = ""
    st.session_state.original_review = {
        "plan": copy.deepcopy(plan),
        "labels": copy.deepcopy(labels),
        "suggestions": copy.deepcopy(suggestions),
    }
    clear_choices()
    st.rerun()


def collect_scan(path: str) -> tuple[list[dict], list[str], list[str]]:
    """List every file under the chosen folder, then open only the safe ones.

    Hidden, system, and online-only files are not opened. More than 2,000 files
    stops the scan before any file contents are read. The third value is every
    folder found, including empty ones.
    """
    folder = Path(path).expanduser().resolve()
    readable: list[tuple[Path, str]] = []
    problems: list[tuple[str, BaseException]] = []
    seen = 0
    for directory, folder_name in scan_dirs(folder):
        try:
            entries = sorted(directory.iterdir(), key=lambda entry: entry.name.lower())
        except OSError as err:
            log_problem(f"Could not list {directory}", err)
            if directory == folder:
                raise ScanStop("That folder couldn't be scanned.") from err
            continue
        for item in entries:
            try:
                info = item.stat()
            except OSError as err:
                seen += 1
                if seen > MAX_FILES:
                    log_problem(TOO_MANY)
                    raise ScanStop(TOO_MANY, warning=True) from err
                problems.append((skipped_name(folder_name, item.name), err))
                continue
            if not stat.S_ISREG(info.st_mode):
                continue
            seen += 1
            if seen > MAX_FILES:
                log_problem(TOO_MANY)
                raise ScanStop(TOO_MANY, warning=True)
            attrs = getattr(info, "st_file_attributes", 0) or 0
            if attrs & SKIP_BITS:
                continue
            readable.append((item, folder_name))
    skipped = []
    for label, err in problems:
        log_problem(f"Skipped {label}", err)
        skipped.append(label)
    files = []
    for item, folder_name in readable:
        record = scanner.describe_file(folder, item, folder_name)
        if record.get("sha256"):
            files.append(record)
            continue
        label = skipped_name(folder_name, item.name)
        log_problem(f"Skipped {label}: {record.get('error') or 'could not open'}")
        skipped.append(label)
    scanner.mark_duplicates(files)
    disk_folders = [name for _directory, name in scan_dirs(folder) if name]
    return files, skipped, disk_folders


def scan_dirs(folder: Path) -> list[tuple[Path, str]]:
    found = [(folder, "")]
    for name in scanner.folders_to_read(folder):
        sub = folder / name
        if not scanner.stays_in(folder, sub):
            continue
        try:
            if not sub.is_dir():
                continue
            info = sub.stat()
        except OSError as err:
            log_problem(f"Could not open folder {name}", err)
            continue
        attrs = getattr(info, "st_file_attributes", 0) or 0
        if attrs & SKIP_BITS:
            continue
        found.append((sub, name))
    return found


def skipped_name(folder_name: str, name: str) -> str:
    if folder_name:
        return f"{folder_name}/{name}"
    return name


def show_scan_notes() -> None:
    note = st.session_state.get("ai_note") or ""
    if note:
        notice("warning", note, clear="ai_note")
    skipped = st.session_state.get("skipped") or []
    if not skipped:
        return
    notice("warning", "These files were skipped because they couldn't be opened.", clear="skipped")
    names = "<br>".join(html.escape(name) for name in skipped)
    st.markdown(f'<p class="skipped-list">{names}</p>', unsafe_allow_html=True)
