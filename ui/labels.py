"""The folders files can go into: loading, suggesting, renaming, removing."""

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

import streamlit as st

import classifier
import folders
import scanner
from planner import DUPLICATE_FOLDER
from ui.common import ScanStop, action_id, file_index, log_problem, notice
from ui.history import clear_move_keys, mark_unsaved, remember_previous, remember_review
from ui.model import ask_json


def on_label(action: dict, label: dict, pending: set[str]) -> bool:
    if action.get("leave") or action.get("destination") == DUPLICATE_FOLDER:
        return False
    if action_id(action) in pending and not action.get("moved_by_you"):
        return False
    # A suggestion stays on the folder the file is in until you accept it.
    if action.get("suggested") and not action.get("moved_by_you"):
        return (action.get("folder") or "") == (label.get("name") or "")
    return action.get("label_key") == label.get("key") or action.get("destination") == label.get("name")


def load_review_labels() -> list[dict]:
    try:
        labels = folders.load_labels()
    except (OSError, json.JSONDecodeError, ValueError) as err:
        log_problem("Could not read labels.", err)
        raise ScanStop("The labels couldn't be read.") from err
    # A label you made is kept only after Approve. Saving alone does not.
    return [
        label
        for label in labels
        if label.get("source") != "yours" or label.get("approved")
    ]


def prepare_review(
    files: list, plan: list[dict], labels: list[dict], use_ai: bool, disk_folders: list[str] | None = None
) -> list[dict]:
    include_kept_files(files, plan)
    add_disk_labels(files, labels, disk_folders or [])
    attach_labels(plan, labels)
    suggestions = []
    if use_ai:
        records = file_index(files)
        yours = [label for label in labels if label.get("source") == "yours"]
        if yours:
            place_with_yours(plan, records, yours)
        suggestions = suggested_labels(plan, records, labels)
    hide_empty_labels(plan, labels, disk_folders or [], suggestions)
    return suggestions


def hide_empty_labels(plan: list[dict], labels: list[dict], disk_folders: list[str], suggestions: list[dict]) -> None:
    """Cards come from this folder. A saved label with no files here starts hidden.

    It stays in Move to, so it comes back as soon as a file goes in.
    """
    on_disk = {name.casefold() for name in disk_folders}
    pending = {file_id for item in suggestions for file_id in (item.get("file_ids") or [])}
    for label in labels:
        if label.get("source") not in {"default", "yours"}:
            continue
        if (label.get("name") or "").casefold() in on_disk:
            continue
        if not any(on_label(action, label, pending) for action in plan):
            label["hidden"] = True


def label_shown(label: dict, plan: list[dict], pending: set[str]) -> bool:
    if label.get("source") == "suggested":
        return False
    if not label.get("hidden"):
        return True
    return any(on_label(action, label, pending) for action in plan)


def add_disk_labels(files: list, labels: list[dict], disk_folders: list[str] | None = None) -> None:
    """Every folder in the chosen directory gets a card, even when it is empty."""
    known = {(label.get("name") or "").casefold() for label in labels}
    known.add("_safe_to_remove")
    found = list(disk_folders or [])
    found.extend((record.get("folder") or "").strip() for record in files)
    for name in found:
        name = (name or "").strip()
        if not name or name.casefold() in known:
            continue
        known.add(name.casefold())
        labels.append(
            {
                "key": name,
                "name": name,
                "description": "",
                "source": "disk",
            }
        )


def include_kept_files(files: list, plan: list[dict]) -> None:
    """A file already in the right folder is left out of the plan. Put it back so it stays visible."""
    seen = {action_id(action) for action in plan}
    for record in files:
        current = record.get("folder") or ""
        name = record.get("name") or ""
        if f"{current}/{name}" in seen:
            continue
        plan.append(
            {
                "name": name,
                "folder": current,
                "destination": current,
                "reason": "already in this folder",
                "source": "rule",
            }
        )


def attach_labels(plan: list[dict], labels: list[dict]) -> None:
    by_key = {label["key"]: label for label in labels}
    by_name = {(label.get("name") or "").casefold(): label for label in labels}
    for action in plan:
        destination = action.get("destination") or ""
        if destination == DUPLICATE_FOLDER:
            action["label_key"] = ""
            continue
        label = by_key.get(destination) or by_name.get(destination.casefold())
        if label is None:
            # The suggested folder is gone. A file already in a folder stays there.
            current = (action.get("folder") or "").strip()
            held = by_name.get(current.casefold()) if current else None
            if held is not None:
                action["label_key"] = held["key"]
                action["destination"] = held["name"]
                action["suggested"] = False
                continue
            action["label_key"] = destination
            action["leave"] = True
            continue
        action["label_key"] = label["key"]
        action["destination"] = label["name"]


def place_with_yours(plan: list[dict], records: dict, yours: list[dict]) -> None:
    allowed = {label.get("name") or "" for label in yours}
    for action in plan:
        if not waiting_for_label(action):
            continue
        record = records.get(action_id(action)) or {}
        # Code and web files stay put on a normal scan. Asking the model once per file is slow.
        if (record.get("extension") or "").lower() in classifier.SKIP_AI:
            continue
        try:
            choice = ask_label(record, yours)
        except (OSError, urllib.error.URLError, json.JSONDecodeError, TimeoutError, ValueError) as err:
            log_problem(f"Could not label {action.get('name')}", err)
            continue
        if choice not in allowed:
            continue
        extension = record.get("extension") or ""
        if not classifier.ai_answer_fits(choice, extension):
            continue
        if (action.get("destination") or "") != choice or action.get("leave"):
            remember_previous(action)
            forget_suggestion_file(action)
        action["destination"] = choice
        action["label_key"] = next(label["key"] for label in yours if label.get("name") == choice)
        action["source"] = "ai"
        action["reason"] = "AI guess"


def suggested_labels(plan: list[dict], records: dict, labels: list[dict]) -> list[dict]:
    groups: dict[str, dict] = {}
    for action in plan:
        if not waiting_for_label(action):
            continue
        record = records.get(action_id(action)) or {}
        if (record.get("extension") or "").lower() in classifier.SKIP_AI:
            continue
        try:
            raw = ask_short_name(record)
        except (OSError, urllib.error.URLError, json.JSONDecodeError, TimeoutError, ValueError) as err:
            log_problem(f"Could not name a folder for {action.get('name')}", err)
            continue
        name = tidy_short_name(raw)
        if not name or folders.validate_name(name, labels):
            continue
        bucket = groups.setdefault(name.casefold(), {"name": name, "file_ids": []})
        bucket["file_ids"].append(action_id(action))
    suggestions = []
    for bucket in groups.values():
        if len(bucket["file_ids"]) < 2:
            continue
        suggestions.append(
            {
                "key": folders.new_key(bucket["name"], labels + suggestions),
                "name": bucket["name"],
                "description": "Suggested from these files.",
                "source": "suggested",
                "file_ids": bucket["file_ids"],
            }
        )
    return suggestions


def waiting_for_label(action: dict) -> bool:
    if action.get("leave") or action.get("moved_by_you") or action.get("suggested"):
        return False
    if action.get("destination") == DUPLICATE_FOLDER:
        return False
    return action.get("label_key") in {"Other", "Review"}


def ask_label(record: dict, yours: list[dict]) -> str:
    lines = "\n".join(f"{label['name']}: {label.get('description') or label['name']}" for label in yours)
    names = [label["name"] for label in yours]
    prompt = (
        f"File name: {record.get('name') or ''}\n"
        f"Text: {(record.get('preview_text') or '')[:300]}\n"
        "\n"
        "Which folder is this file? If none fit, answer Review.\n"
        "\n"
        f"{lines}\n"
        "Review\n"
    )
    data = ask_json(
        prompt,
        {
            "type": "object",
            "properties": {"folder_name": {"type": "string", "enum": names + ["Review"]}},
            "required": ["folder_name"],
        },
    )
    if not data:
        return ""
    return str(data.get("folder_name") or "")


def ask_short_name(record: dict) -> str:
    prompt = (
        f"File name: {record.get('name') or ''}\n"
        f"Text: {(record.get('preview_text') or '')[:300]}\n"
        "\n"
        "Give a folder name of 1 or 2 words for this file.\n"
    )
    data = ask_json(
        prompt,
        {
            "type": "object",
            "properties": {"folder_name": {"type": "string"}},
            "required": ["folder_name"],
        },
    )
    if not data:
        return ""
    return str(data.get("folder_name") or "")


def plain_folder(name: str) -> str:
    """Miscellaneous is a junk drawer. The holding folder is Other."""
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(name or "").replace("_", " "))
    cleaned = tidy_short_name(spaced)
    if cleaned.casefold() in {"miscellaneous", "misc", "general", "various", "uncategorized", "mixed"}:
        return "Other"
    return cleaned


def no_clue(record: dict) -> bool:
    """Review is only for a generic name and almost no text."""
    text = (record.get("preview_text") or "").strip()
    stem = Path(record.get("name") or "").stem.casefold()
    generic = bool(re.fullmatch(r"(doc|document|file|scan|download|untitled|new)[\s_\-]*\d*", stem))
    return len(text) < 20 and generic


def file_line(record: dict) -> str:
    """Same shape as the eval prompt: name, type, then the text in quotes."""
    name = record.get("name") or "file"
    extension = record.get("extension") or Path(name).suffix or "unknown"
    text = ask_snippet(record) or "(none)"
    return (
        f"File name: {name}\n"
        f"File type: {extension}\n"
        "Text (start, middle, and end):\n"
        f'"""\n{text}\n"""'
    )


def ask_snippet(record: dict) -> str:
    """Start, middle, and end. Falls back to the short scan preview."""
    path = record.get("path") or ""
    if path:
        try:
            sample = scanner.text_sample(Path(path))
        except (OSError, ValueError):
            sample = ""
        if sample:
            return sample
    words = " ".join((record.get("preview_text") or "").split())
    return scanner.windows(words) if words else ""


def tidy_short_name(raw: str) -> str:
    text = re.sub(r"[\\/:*?\"<>|]+", " ", raw or "")
    words = [word.strip(" .,;:!?'\"()[]") for word in text.split()]
    words = [word for word in words if word][:2]
    if not words:
        return ""
    return " ".join(word[:1].upper() + word[1:] for word in words)


def similar_label_note(name: str, labels: list[dict]) -> str:
    """The question to ask before creating a name close to one that already exists."""
    cleaned = name.strip().casefold()
    close = []
    for label in labels:
        other = (label.get("name") or "").strip()
        if other and names_are_similar(cleaned, other.casefold()) and other not in close:
            close.append(other)
    if not close:
        return ""
    if len(close) == 1:
        return f"{close[0]} is already a label. Still create?"
    listed = ", ".join(close[:-1]) + " and " + close[-1]
    return f"{listed} are already labels. Still create?"


def names_are_similar(left: str, right: str) -> bool:
    if left == right:
        return False
    left_words = name_words(left)
    right_words = name_words(right)
    for word in left_words:
        for other in right_words:
            if word == other:
                return True
            short, long = (word, other) if len(word) <= len(other) else (other, word)
            if len(short) >= 4 and long.startswith(short):
                return True
    return False


def name_words(name: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", name) if len(word) >= 3}


def add_user_label(name: str, description: str) -> None:
    labels = st.session_state.get("labels") or []
    wanted = (name or "").strip().casefold()
    hidden = next(
        (label for label in labels if label.get("hidden") and (label.get("name") or "").casefold() == wanted),
        None,
    )
    if hidden is not None:
        remember_review()
        hidden.pop("hidden", None)
        st.session_state.clear_new_name = True
        st.session_state.show_create = False
        st.rerun()
    error = folders.validate_name(name, labels)
    if error:
        notice("warning", error)
        return
    question = similar_label_note(name, labels)
    if question:
        st.session_state.pending_label = name.strip()
        st.session_state.pending_note = question
        st.session_state.label_note = ""
        st.rerun()
        return
    create_label_now(name, description)


def create_label_now(name: str, description: str) -> None:
    """Create the label, then sort into it when AI is on."""
    labels = st.session_state.get("labels") or []
    error = folders.validate_name(name, labels)
    if error:
        notice("warning", error)
        return
    st.session_state.pending_label = ""
    st.session_state.pending_note = ""
    st.session_state.label_note = ""
    remember_review()
    label = {
        "key": folders.new_key(name, labels),
        "name": name.strip(),
        "description": (description or "").strip(),
        "source": "yours",
    }
    labels.append(label)
    st.session_state.labels = labels
    mark_unsaved()
    if (st.session_state.get("scan_mode") or "").startswith("Rules + "):
        st.caption("Sorting based on the new label.")
        with st.spinner("Sorting..."):
            place_with_yours(
                st.session_state.get("plan") or [],
                file_index(st.session_state.get("files") or []),
                [item for item in labels if item.get("source") == "yours"],
            )
    clear_move_keys()
    st.session_state.clear_new_name = True
    st.session_state.show_create = False
    st.rerun()


def accept_suggestion(suggestion: dict) -> None:
    labels = st.session_state.get("labels") or []
    error = folders.validate_name(suggestion.get("name") or "", labels)
    if error:
        notice("warning", error)
        return
    remember_review()
    label = {
        "key": folders.new_key(suggestion.get("name") or "", labels),
        "name": suggestion.get("name") or "",
        "description": suggestion.get("description") or "Suggested from these files.",
        "source": "yours",
    }
    labels.append(label)
    st.session_state.labels = labels
    mark_unsaved()
    wanted = set(suggestion.get("file_ids") or [])
    for action in st.session_state.get("plan") or []:
        if action_id(action) not in wanted or action.get("moved_by_you") or action.get("leave"):
            continue
        remember_previous(action)
        action["destination"] = label["name"]
        action["label_key"] = label["key"]
        action["source"] = "ai"
        action["reason"] = "AI guess"
        action["leave"] = False
    st.session_state.suggestions = [
        item for item in (st.session_state.get("suggestions") or []) if item.get("key") != suggestion.get("key")
    ]
    clear_move_keys()
    st.rerun()


def rename_label(label: dict, new_name: str) -> None:
    labels = st.session_state.get("labels") or []
    error = folders.validate_name(new_name, labels, ignore_key=label.get("key") or "")
    if error:
        notice("warning", error)
        return
    remember_review()
    cleaned = new_name.strip()
    old = label.get("name") or ""
    label["name"] = cleaned
    mark_unsaved()
    for action in st.session_state.get("plan") or []:
        if action.get("leave"):
            continue
        if action.get("label_key") == label.get("key") or action.get("destination") == old:
            action["destination"] = cleaned
    st.session_state[f"renaming_{label.get('key')}"] = False
    clear_move_keys()
    st.rerun()


def remove_label(label: dict) -> None:
    remember_review()
    key = label.get("key") or ""
    name = label.get("name") or ""
    labels = [item for item in (st.session_state.get("labels") or []) if item.get("key") != key]
    st.session_state.labels = labels
    for action in st.session_state.get("plan") or []:
        if action.get("destination") == DUPLICATE_FOLDER:
            continue
        if action.get("label_key") == key or action.get("destination") == name:
            put_back(action, labels, name)
    mark_unsaved()
    clear_move_keys()
    st.rerun()


def put_back(action: dict, labels: list[dict], removed_name: str) -> None:
    """Send a file back to the folder it left. No earlier folder means No folder."""
    prev = action.get("previous") or {}
    dest = prev.get("destination") or ""
    prev_key = prev.get("label_key") or ""
    home = None
    if dest and dest != DUPLICATE_FOLDER and not prev.get("leave"):
        for item in labels:
            if prev_key and item.get("key") == prev_key:
                home = item
                break
        if home is None:
            for item in labels:
                if item.get("name") == dest:
                    home = item
                    break
    if home is not None:
        action["leave"] = False
        action["destination"] = home.get("name") or ""
        action["label_key"] = home.get("key") or ""
    elif dest == DUPLICATE_FOLDER and not prev.get("leave"):
        action["leave"] = False
        action["destination"] = DUPLICATE_FOLDER
        action["label_key"] = ""
    else:
        action["leave"] = True
        action["destination"] = ""
        action["label_key"] = ""
    if prev:
        action["reason"] = prev.get("reason") or ""
        action["source"] = prev.get("source") or ""
        action["moved_by_you"] = bool(prev.get("moved_by_you"))
        action.pop("previous", None)
    if home is not None:
        # Stay on the folder card. A suggestion flag would hide that destination.
        action["suggested"] = False
    action["last_location"] = removed_name


def save_review_labels(labels: list[dict]) -> bool:
    try:
        folders.save_labels(labels)
    except OSError as err:
        log_problem("Could not save labels.", err)
        notice("error", "The labels couldn't be saved.")
        return False
    return True


def labels_to_keep(labels: list[dict]) -> list[dict]:
    """Write the current labels, and mark the ones you made as approved."""
    kept = []
    for label in labels:
        if label.get("source") in {"suggested", "disk"}:
            continue
        item = dict(label)
        item.pop("hidden", None)
        if item.get("source") == "yours":
            item["approved"] = True
        kept.append(item)
    return kept


def forget_suggestion_file(action: dict) -> None:
    """A file the user moved no longer belongs to a suggestion."""
    ident = action_id(action)
    kept = []
    for item in st.session_state.get("suggestions") or []:
        ids = [file_id for file_id in (item.get("file_ids") or []) if file_id != ident]
        if len(ids) < 2:
            continue
        updated = dict(item)
        updated["file_ids"] = ids
        kept.append(updated)
    st.session_state.suggestions = kept


def suggested_file_ids() -> set[str]:
    found = set()
    for item in st.session_state.get("suggestions") or []:
        found.update(item.get("file_ids") or [])
    return found
