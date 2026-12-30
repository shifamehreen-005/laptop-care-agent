"""The review screen, up to Approve."""

import html
import time

import streamlit as st

import executor
from planner import DUPLICATE_FOLDER
from ui.ask import show_ask_box
from ui.cards import ai_guess_count, install_drag, show_label_grid
from ui.common import action_id, is_test_folder, large_file, log_problem, notice, widget_key, will_move
from ui.history import reset_to_original, undo_review_change
from ui.labels import (
    add_user_label,
    create_label_now,
    label_shown,
    labels_to_keep,
    on_label,
    save_review_labels,
    suggested_file_ids,
)
from ui.moves import take_drop
from ui.preview import show_details
from ui.scanning import show_scan_notes


def show_plan() -> None:
    plan = st.session_state.get("plan") or []
    files = st.session_state.get("files") or []
    take_drop()
    st.text_input("drop", key="drop_token", label_visibility="collapsed")
    install_drag()
    st.markdown('<h1 class="app-title">Laptop Care Agent</h1>', unsafe_allow_html=True)
    show_review_bar(plan)
    if st.session_state.get("ask_mode"):
        show_ask_box()
    show_file_nav(files, plan)
    show_add_row(plan)
    show_scan_notes()
    main, side = st.columns([3, 1], gap="large")
    with main:
        show_label_grid(plan)
        show_review_lists(plan)
    with side:
        show_details(plan)


def show_review_bar(plan: list[dict]) -> None:
    with st.container(key="review_bar", horizontal=True, vertical_alignment="center", gap="small"):
        with st.container(key="choices", horizontal=True, gap="small", width="content"):
            if st.button("Approve", key="approve"):
                apply_chosen(plan)
            if st.button("Cancel", key="cancel"):
                st.session_state.screen = "start"
                st.rerun()
            can_step_back = bool(st.session_state.get("undo_stack"))
            if st.button("Undo", key="undo_review", disabled=not can_step_back):
                undo_review_change()
                st.rerun()
            if st.button("Reset", key="reset_review", disabled=not can_step_back):
                reset_to_original()
                st.rerun()
    st.caption("Nothing moves until you approve.")


def show_file_nav(files: list, plan: list[dict]) -> None:
    """Files shows everything. The other tabs show one group."""
    view = st.session_state.get("file_view") or "files"
    pending = suggested_file_ids()
    labels = st.session_state.get("labels") or []
    _, loose = review_counts(plan)
    counts = {
        "files": len(files),
        "duplicates": sum(
            1 for action in plan if action.get("destination") == DUPLICATE_FOLDER and not action.get("leave")
        ),
        "unfiled": loose,
        "large": sum(1 for action in plan if large_file(action)),
    }
    for key in ("Review", "Other"):
        label = next((item for item in labels if item.get("key") == key), None)
        if label is None:
            counts[key] = 0
            continue
        counts[key] = sum(1 for action in plan if on_label(action, label, pending))
    items = (
        ("files", "Files", counts["files"]),
        ("duplicates", "Duplicates", counts["duplicates"]),
        ("Review", "Review", counts.get("Review", 0)),
        ("Other", "Other", counts.get("Other", 0)),
        ("unfiled", "No folder", counts["unfiled"]),
        ("large", "Large files", counts["large"]),
        ("ai", "AI guesses", ai_guess_count(plan, labels)),
    )
    tabs = []
    for key, label, count in items:
        selected = " nav-on" if key == view else ""
        tabs.append(
            f'<button type="button" class="nav-tab{selected}" data-view="{html.escape(key, quote=True)}">'
            f'<span class="nav-word">{html.escape(label)}</span>'
            f'<span class="nav-count">{count}</span></button>'
        )
    mode = html.escape(st.session_state.get("scan_mode") or "Rules only")
    st.html(f'<div class="file-nav">{"".join(tabs)}<span class="nav-mode">{mode}</span></div>')


def show_add_row(plan: list[dict]) -> None:
    folders, loose = review_counts(plan)
    folder_word = "folder" if folders == 1 else "folders"
    file_word = "file" if loose == 1 else "files"
    st.markdown(
        f'<p class="folder-line">{folders} {folder_word} · {loose} {file_word} without a folder</p>',
        unsafe_allow_html=True,
    )
    open_create = bool(st.session_state.get("show_create"))
    if open_create:
        st.markdown(
            """
            <style>
            .stApp .st-key-create_label button,
            .stApp .st-key-create_label button:hover,
            .stApp .st-key-create_label button:focus,
            .stApp .st-key-create_label button:active {
                background: #FFFFFF;
                color: #2F6FDE;
                border: 2px solid #2F6FDE;
                font-weight: 700;
                box-shadow: none;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )
    if st.button("Create label", key="create_label"):
        st.session_state.show_create = not open_create
        if open_create:
            st.session_state.pending_label = ""
            st.session_state.pending_note = ""
        st.rerun()
    if open_create:
        st.markdown('<p class="add-heading">Create a new label</p>', unsafe_allow_html=True)
        show_similar_ask()
        show_add_label()


def chosen_actions(plan: list[dict]) -> list[dict]:
    chosen = []
    for action in plan:
        if action.get("leave"):
            continue
        if action.get("suggested") and not action.get("moved_by_you"):
            continue
        if action.get("destination") == DUPLICATE_FOLDER or will_move(action):
            chosen.append(action)
    return chosen


def review_counts(plan: list[dict]) -> tuple[int, int]:
    """Folder cards, and files that are not on any named card."""
    labels = [label for label in (st.session_state.get("labels") or []) if label.get("source") != "suggested"]
    pending = suggested_file_ids()
    placed: set[str] = set()
    for label in labels:
        for action in plan:
            if on_label(action, label, pending):
                placed.add(action_id(action))
    for suggestion in st.session_state.get("suggestions") or []:
        ids = set(suggestion.get("file_ids") or [])
        matched = [
            action
            for action in plan
            if action_id(action) in ids and not action.get("moved_by_you") and not action.get("leave")
        ]
        if len(matched) < 2:
            continue
        for action in matched:
            placed.add(action_id(action))
    for action in plan:
        if action.get("destination") == DUPLICATE_FOLDER and not action.get("leave"):
            placed.add(action_id(action))
    loose = sum(1 for action in plan if action_id(action) not in placed)
    return sum(1 for label in labels if label_shown(label, plan, pending)), loose


def show_similar_ask() -> None:
    """A close name asks first. The question goes away after Still create or No."""
    pending = (st.session_state.get("pending_label") or "").strip()
    note = st.session_state.get("pending_note") or ""
    if not pending or not note:
        return
    st.markdown(f'<p class="similar-ask">{html.escape(note)}</p>', unsafe_allow_html=True)
    with st.container(horizontal=True, gap="small"):
        if st.button("Still create", key="confirm_similar"):
            create_label_now(pending, "")
        if st.button("No", key="cancel_similar"):
            st.session_state.pending_label = ""
            st.session_state.pending_note = ""
            st.session_state.label_note = ""
            st.rerun()


def show_add_label() -> None:
    if st.session_state.pop("clear_new_name", False):
        st.session_state.new_name = ""
    with st.form("add_label", border=False):
        with st.container(key="add_fields", horizontal=True, vertical_alignment="center", gap="small"):
            name = st.text_input("Name", key="new_name", label_visibility="collapsed", placeholder="")
            submitted = st.form_submit_button("Enter", key="add_label_go")
    if submitted:
        add_user_label(name, "")


def set_aside_ids(plan: list[dict]) -> set[str]:
    found = set()
    for action in plan:
        if not large_file(action):
            continue
        if st.session_state.get(widget_key("aside", action_id(action))):
            found.add(action_id(action))
    return found


def actions_to_apply(plan: list[dict]) -> list[dict]:
    """Labels, your moves, and ticked large files. One list, one Approve."""
    aside = set_aside_ids(plan)
    chosen = [action for action in chosen_actions(plan) if action_id(action) not in aside]
    for action in plan:
        if action_id(action) not in aside:
            continue
        parked = dict(action)
        parked["destination"] = DUPLICATE_FOLDER
        parked["leave"] = False
        parked["suggested"] = False
        chosen.append(parked)
    return chosen


def show_review_lists(plan: list[dict]) -> None:
    """Suggested fixes stay under the cards, and only when there are any."""
    fixes = [
        action
        for action in plan
        if action.get("suggested") and not action.get("moved_by_you") and not action.get("leave")
    ]
    if not fixes:
        return
    st.markdown("**Suggested fixes**")
    for action in fixes:
        reason = action.get("reason") or "A rule says this belongs elsewhere."
        label = f"{action.get('name') or 'file'} — {reason}"
        if st.button(label, key=widget_key("fixrow", action_id(action))):
            st.session_state.selected = action_id(action)
            st.rerun()


def apply_chosen(plan: list[dict]) -> None:
    # A real folder still does not move, and its labels are not kept.
    if not is_test_folder(st.session_state.get("folder") or ""):
        log_problem("Approve did nothing because the scanned folder is not the test folder.")
        notice("warning", "Nothing was moved.")
        return
    chosen = actions_to_apply(plan)
    if not chosen:
        notice("info", "Nothing selected.")
        return
    started = time.perf_counter()
    stuck = []
    with st.spinner("Moving..."):
        run_id = executor.apply_plan(
            chosen,
            True,
            executor.log_path_for_folder(),
            suggestions=any(action.get("suggested") for action in chosen),
            stuck=stuck,
        )
    if not run_id:
        return
    if not save_review_labels(labels_to_keep(st.session_state.get("labels") or [])):
        return
    st.session_state.labels_dirty = False
    moved = executor.moves_for_run(executor.log_path_for_folder(), run_id)
    moves = [row for row in moved if "from" in row]
    st.session_state.run_id = run_id
    st.session_state.report = {
        "moved": len(moves),
        "stuck": stuck,
        "set_aside": set_aside_bytes(moves),
        "duplicates": st.session_state.get("duplicates_found") or 0,
        "large": st.session_state.get("large_found") or 0,
        "seconds": st.session_state.get("scan_seconds", 0) + (time.perf_counter() - started),
    }
    st.session_state.screen = "report"
    st.session_state.undo_note = ""
    st.session_state.hold_note = ""
    st.session_state.hold_ask = False
    st.session_state.undo_ask = False
    st.session_state.working = ""
    st.rerun()


def set_aside_bytes(moves: list[dict]) -> int:
    sizes = {}
    for item in st.session_state.get("files") or []:
        sizes[(item.get("folder") or "", item.get("name") or "")] = item.get("size_bytes") or 0
    total = 0
    for row in moves:
        destination = row.get("to") or ""
        if not destination.startswith(f"{DUPLICATE_FOLDER}/"):
            continue
        source = row.get("from") or ""
        if "/" in source:
            folder, name = source.rsplit("/", 1)
        else:
            folder, name = "", source
        total += sizes.get((folder, name), 0)
    return total
