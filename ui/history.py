"""Undo and reset for edits made on the review screen."""

import copy

import streamlit as st

from planner import DUPLICATE_FOLDER
from ui.common import NO_FOLDER


def clear_choices() -> None:
    for key in list(st.session_state):
        if key.startswith("cat_") or key.startswith("fix_") or key == "suggest":
            del st.session_state[key]


def remember_previous(action: dict) -> None:
    """The folder this file is leaving. Remove can put it back, and the preview can name it."""
    action["previous"] = {
        "destination": action.get("destination") or "",
        "label_key": action.get("label_key") or "",
        "leave": bool(action.get("leave")),
        "reason": action.get("reason") or "",
        "source": action.get("source") or "",
        "suggested": bool(action.get("suggested")),
        "moved_by_you": bool(action.get("moved_by_you")),
    }
    note_last_location(action)


def note_last_location(action: dict) -> None:
    """Remember the folder this file is leaving, for the preview line."""
    if action.get("leave") or not action.get("destination"):
        action["last_location"] = NO_FOLDER
    elif action.get("destination") == DUPLICATE_FOLDER:
        action["last_location"] = "Duplicates"
    else:
        action["last_location"] = action.get("destination") or NO_FOLDER


def mark_unsaved() -> None:
    """A later edit means the last save no longer matches the screen."""
    st.session_state.labels_dirty = True
    st.session_state.save_note = ""


def remember_review() -> None:
    """Keep the screen as it was, so Undo can step back one change."""
    stack = st.session_state.setdefault("undo_stack", [])
    stack.append(
        {
            "plan": copy.deepcopy(st.session_state.get("plan") or []),
            "labels": copy.deepcopy(st.session_state.get("labels") or []),
            "suggestions": copy.deepcopy(st.session_state.get("suggestions") or []),
            "dirty": bool(st.session_state.get("labels_dirty")),
            "save_note": st.session_state.get("save_note") or "",
        }
    )
    if len(stack) > 20:
        del stack[0]


def reset_to_original() -> None:
    """Put the review back to the way the scan first arranged it."""
    saved = st.session_state.get("original_review")
    if not saved:
        return
    st.session_state.plan = copy.deepcopy(saved["plan"])
    st.session_state.labels = copy.deepcopy(saved["labels"])
    st.session_state.suggestions = copy.deepcopy(saved["suggestions"])
    st.session_state.undo_stack = []
    st.session_state.labels_dirty = False
    st.session_state.save_note = ""
    st.session_state.label_note = ""
    st.session_state.pending_label = ""
    st.session_state.pending_note = ""
    clear_move_keys()


def undo_review_change() -> None:
    stack = st.session_state.get("undo_stack") or []
    if not stack:
        return
    saved = stack.pop()
    st.session_state.plan = saved["plan"]
    st.session_state.labels = saved["labels"]
    st.session_state.suggestions = saved["suggestions"]
    st.session_state.labels_dirty = saved.get("dirty", False)
    st.session_state.save_note = saved.get("save_note") or ""
    clear_move_keys()


def clear_move_keys() -> None:
    for key in list(st.session_state):
        if str(key).startswith("move_"):
            del st.session_state[key]
