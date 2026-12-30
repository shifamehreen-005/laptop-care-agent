"""Put one file somewhere else on the review screen."""

import html

import streamlit as st

from planner import DUPLICATE_FOLDER
from ui.common import NO_FOLDER, action_id, file_for, widget_key
from ui.history import mark_unsaved, remember_previous, remember_review
from ui.labels import forget_suggestion_file


LEAVE = "Leave where it is"
DUPLICATE_CHOICE = "Duplicates"


def take_drop() -> None:
    token = st.session_state.get("drop_token") or ""
    if not token or token == st.session_state.get("drop_seen"):
        return
    # One drop is applied once. A later menu change must not replay it.
    handled = st.session_state.setdefault("handled_drops", [])
    if token in handled:
        st.session_state.drop_seen = token
        st.session_state.drop_token = ""
        return
    handled.append(token)
    if len(handled) > 40:
        del handled[:-40]
    st.session_state.drop_seen = token
    st.session_state.drop_token = ""
    parts = token.split("\x1f")
    kind = parts[0] if parts else ""
    file_id = parts[1] if len(parts) > 1 else ""
    if kind == "view":
        chosen = file_id or "files"
        if chosen in {"files", "duplicates", "Review", "Other", "unfiled", "large", "ai"}:
            st.session_state.file_view = chosen
        st.rerun()
        return
    plan = st.session_state.get("plan") or []
    action = next((item for item in plan if action_id(item) == file_id), None)
    if action is None:
        return
    if kind == "select":
        st.session_state.selected = file_id
    elif kind == "move" and len(parts) > 2:
        assign_label(action, parts[2])
    st.rerun()


def assign_label(action: dict, dest_key: str) -> None:
    if dest_key == "unfiled":
        park_unfiled(action)
        return
    if dest_key == "duplicates":
        send_to_duplicates(action)
        return
    labels = st.session_state.get("labels") or []
    label = next((item for item in labels if item.get("key") == dest_key), None)
    if label is None or label.get("source") == "suggested":
        return
    if (
        not action.get("leave")
        and action.get("label_key") == label.get("key")
        and action.get("destination") == label.get("name")
    ):
        return
    # The Move to menu can still say the old folder. Save sends that value
    # again, and it must not undo this move.
    remember_review()
    remember_previous(action)
    action["move_gen"] = (action.get("move_gen") or 0) + 1
    action["ignore_choice"] = choice_for(action)
    action["leave"] = False
    action["destination"] = label.get("name") or ""
    action["label_key"] = label.get("key") or ""
    action["moved_by_you"] = True
    action["suggested"] = False
    forget_suggestion_file(action)
    mark_unsaved()


def choice_for(action: dict) -> str:
    """The folder name the Move to menu should show."""
    if action.get("leave"):
        return NO_FOLDER
    if action.get("destination") == DUPLICATE_FOLDER:
        return DUPLICATE_CHOICE
    if action.get("suggested") and not action.get("moved_by_you"):
        return LEAVE
    return action.get("destination") or NO_FOLDER


def move_widget_key(ident: str, action: dict) -> str:
    # A new key after each move, so the menu cannot replay the old folder.
    return f"{widget_key('move', ident)}_{action.get('move_gen') or 0}"


def _on_move_picked(ident: str) -> None:
    """Apply a real change of the Move to menu. Ignore a replay of the old folder."""
    plan = st.session_state.get("plan") or []
    action = next((item for item in plan if action_id(item) == ident), None)
    if action is None:
        return
    # A new drag in this same run is the move. A drop we already applied is not.
    token = st.session_state.get("drop_token") or ""
    handled = st.session_state.get("handled_drops") or []
    if (
        token
        and token not in handled
        and token != st.session_state.get("drop_seen")
        and token.split("\x1f")[0] == "move"
    ):
        return
    # No folder is a holding place. The next folder the user picks is a real move.
    if choice_for(action) == NO_FOLDER:
        action["ignore_choice"] = None
    choice = st.session_state.get(move_widget_key(ident, action))
    if not choice or choice == choice_for(action):
        return
    if replayed_choice(action, choice):
        return
    _apply_choice(action, choice)


def file_is_duplicate(action: dict) -> bool:
    """True when the scan found another file with the same contents."""
    return bool(file_for(action).get("is_duplicate"))


def replayed_choice(action: dict, choice: str) -> bool:
    """A repeated old menu value is ignored. Sending a duplicate back is a real move."""
    if choice != action.get("ignore_choice"):
        return False
    if choice == DUPLICATE_CHOICE and file_is_duplicate(action) and choice_for(action) != DUPLICATE_CHOICE:
        return False
    return True


def send_to_duplicates(action: dict) -> None:
    """Put a duplicate back with the other copies. A normal file is left where it is."""
    if not file_is_duplicate(action):
        return
    if action.get("destination") == DUPLICATE_FOLDER and not action.get("leave"):
        return
    remember_review()
    remember_previous(action)
    action["move_gen"] = (action.get("move_gen") or 0) + 1
    action["ignore_choice"] = choice_for(action)
    action["leave"] = False
    action["destination"] = DUPLICATE_FOLDER
    action["label_key"] = ""
    action["moved_by_you"] = True
    action["suggested"] = False
    forget_suggestion_file(action)
    mark_unsaved()


def park_unfiled(action: dict) -> None:
    """A drop onto No folder, or the same result as choosing No folder."""
    if action.get("leave"):
        return
    remember_review()
    remember_previous(action)
    action["move_gen"] = (action.get("move_gen") or 0) + 1
    # The next menu choice is a real folder. Do not treat it as the old value.
    action["ignore_choice"] = None
    action["leave"] = True
    action["destination"] = ""
    action["label_key"] = ""
    action["moved_by_you"] = True
    action["suggested"] = False
    forget_suggestion_file(action)
    mark_unsaved()


def _apply_choice(action: dict, choice: str) -> None:
    if choice == choice_for(action):
        return
    if choice in {LEAVE, NO_FOLDER}:
        park_unfiled(action)
        return
    if choice in {DUPLICATE_CHOICE, DUPLICATE_FOLDER}:
        send_to_duplicates(action)
        return
    labels = st.session_state.get("labels") or []
    dest = next((label.get("key") or "" for label in labels if label.get("name") == choice), "")
    assign_label(action, dest)


def choose_move(action: dict) -> None:
    labels = st.session_state.get("labels") or []
    options = [label.get("name") or "" for label in labels if label.get("source") != "suggested" and label.get("name")]
    options.append(NO_FOLDER)
    if file_is_duplicate(action):
        options.append(DUPLICATE_CHOICE)
    if action.get("suggested") and not action.get("moved_by_you"):
        options.append(LEAVE)
    current = choice_for(action)
    if current == NO_FOLDER:
        action["ignore_choice"] = None
    if current not in options:
        options.insert(0, current)
    key = move_widget_key(action_id(action), action)
    incoming = st.session_state.get(key)
    gen = action.get("move_gen") or 0
    if incoming and incoming != current and not replayed_choice(action, incoming):
        # The menu changed. Apply it here too, so a file in No folder can leave.
        previous = current
        _apply_choice(action, incoming)
        if choice_for(action) != previous:
            st.rerun()
        current = choice_for(action)
        key = move_widget_key(action_id(action), action)
    elif incoming == current:
        if action.get("seen_gen") == gen:
            action["ignore_choice"] = None
        action["seen_gen"] = gen
    last = action.get("last_location") or ""
    if last:
        st.markdown(
            f'<p class="last-location">Last location: {html.escape(last)}</p>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<div class="move-gap"></div>', unsafe_allow_html=True)
    if st.session_state.get(key) != current:
        st.session_state[key] = current
    st.selectbox(
        "Move to",
        options,
        key=key,
        on_change=_on_move_picked,
        args=(action_id(action),),
    )
