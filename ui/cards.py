"""The folder cards and file chips, including drag and drop."""

import html

import streamlit as st

from planner import DUPLICATE_FOLDER
from ui.common import action_id, chip_label, is_ai_placed, large_file, widget_key
from ui.labels import accept_suggestion, label_shown, on_label, remove_label, rename_label, suggested_file_ids


def show_label_grid(plan: list[dict]) -> None:
    every = [label for label in (st.session_state.get("labels") or []) if label.get("source") != "suggested"]
    pending = suggested_file_ids()
    labels = [label for label in every if label_shown(label, plan, pending)]
    for label in labels:
        # Once a file goes in, the card stays even if that file leaves again.
        label.pop("hidden", None)
    cards = []
    # Other, Review, and Duplicates stay together at the end.
    end = []
    for label in labels:
        actions = [action for action in plan if on_label(action, label, pending)]
        card = ("label", label, actions)
        if label.get("key") in {"Other", "Review"}:
            end.append(card)
            continue
        cards.append(card)
    for suggestion in st.session_state.get("suggestions") or []:
        ids = set(suggestion.get("file_ids") or [])
        actions = [
            action
            for action in plan
            if action_id(action) in ids and not action.get("moved_by_you") and not action.get("leave")
        ]
        if len(actions) < 2:
            continue
        cards.append(("suggested", suggestion, actions))
    end.sort(key=lambda card: {"Other": 0, "Review": 1}.get(card[1].get("key"), 2))
    dupes = [
        action
        for action in plan
        if action.get("destination") == DUPLICATE_FOLDER and not action.get("leave")
    ]
    if dupes:
        end.append(("dupes", None, dupes))
    cards.extend(end)
    # Files with no folder stay together. The card stays up so a file can be dropped in.
    leftover = [action for action in plan if action_id(action) not in shown_ids(cards)]
    view = st.session_state.get("file_view") or "files"
    if view == "duplicates":
        cards = [card for card in cards if card[0] == "dupes"] or [("dupes", None, [])]
    elif view in {"Review", "Other"}:
        # Its own tab shows the card even when it is empty here.
        cards = [
            ("label", label, [action for action in plan if on_label(action, label, pending)])
            for label in every
            if label.get("key") == view
        ]
    elif view == "ai":
        cards = ai_guess_cards(plan, labels, pending)
        if not cards:
            st.write("No AI guesses.")
            return
    elif view == "unfiled":
        cards = [("loose", None, leftover)]
    elif view == "large":
        big = [action for action in plan if large_file(action)]
        cards = [("large", None, big)]
    elif view == "files":
        cards.append(("loose", None, leftover))
    if not cards:
        st.write("Nothing to sort.")
        return
    for start in range(0, len(cards), 3):
        columns = st.columns(3, gap="medium")
        for column, card in zip(columns, cards[start : start + 3]):
            kind, label, actions = card
            with column:
                if kind == "label":
                    show_label_card(label, actions)
                elif kind == "suggested":
                    show_suggested_card(label, actions)
                elif kind == "loose":
                    show_loose_card(actions)
                elif kind == "large":
                    show_large_card(actions)
                else:
                    show_duplicate_card(actions)


def shown_ids(cards: list) -> set[str]:
    found = set()
    for _, _, actions in cards:
        for action in actions:
            found.add(action_id(action))
    return found


def show_loose_card(actions: list[dict]) -> None:
    """Drop target for files that are not in a folder. Removing a label sends its files here."""
    with st.container(border=True, key="card-unfiled"):
        st.markdown(
            f'<p class="cat-head"><span class="cat-name">No folder</span>'
            f'<span class="cat-count">{len(actions)}</span></p>',
            unsafe_allow_html=True,
        )
        show_chips(actions)


def ai_guess_count(plan: list[dict], labels: list[dict]) -> int:
    pending = suggested_file_ids()
    shown = [
        label for label in labels if label.get("source") != "suggested"
    ]
    return sum(
        1
        for action in plan
        if is_ai_placed(action) and any(on_label(action, label, pending) for label in shown)
    )


def ai_guess_cards(plan: list[dict], labels: list[dict], pending: set[str]) -> list:
    """Folder cards that hold only the files the AI placed."""
    cards = []
    for label in labels:
        actions = [
            action
            for action in plan
            if is_ai_placed(action) and on_label(action, label, pending)
        ]
        if actions:
            cards.append(("label", label, actions))
    return cards


def show_label_card(label: dict, actions: list[dict]) -> None:
    key = label.get("key") or ""
    renaming = bool(st.session_state.get(f"renaming_{key}"))
    with st.container(border=True, key=f"card-{key}"):
        with st.container(key=f"head-{key}", horizontal=True, vertical_alignment="center", gap="small", wrap=False):
            edited = None
            if renaming:
                edited = st.text_input(
                    "Heading",
                    value=label.get("name") or "",
                    key=f"rename_input_{key}",
                    label_visibility="collapsed",
                )
            else:
                st.markdown(
                    f'<p class="cat-head"><span class="cat-name">{html.escape(label.get("name") or "")}</span>'
                    f'<span class="cat-count">{len(actions)}</span></p>',
                    unsafe_allow_html=True,
                )
            if st.button("✎", key=widget_key("pen", key), help="Rename"):
                st.session_state[f"renaming_{key}"] = not renaming
                st.rerun()
        if renaming and edited is not None and edited.strip() != (label.get("name") or ""):
            rename_label(label, edited)
        if st.button("Remove", key=widget_key("remove", key)):
            remove_label(label)
        show_chips(actions)


def show_suggested_card(suggestion: dict, actions: list[dict]) -> None:
    key = suggestion.get("key") or suggestion.get("name") or ""
    with st.container(border=True, key=f"suggest-{widget_key('s', key)}"):
        st.markdown(
            f'<p class="cat-head"><span class="cat-name">{html.escape(suggestion.get("name") or "")}</span>'
            f'<span class="cat-count">{len(actions)}</span></p>',
            unsafe_allow_html=True,
        )
        st.caption("Suggested")
        if st.button("Add", key=widget_key("addsug", key)):
            accept_suggestion(suggestion)
        show_chips(actions)


def show_large_card(actions: list[dict]) -> None:
    """Large files as one card. Not a drop target. The remove choice stays in the preview."""
    with st.container(border=True, key="pile-large"):
        st.markdown(
            f'<p class="cat-head"><span class="cat-name">Large files</span>'
            f'<span class="cat-count">{len(actions)}</span></p>',
            unsafe_allow_html=True,
        )
        show_chips(actions)


def show_duplicate_card(actions: list[dict]) -> None:
    with st.container(border=True, key="pile-duplicates"):
        st.markdown(
            f'<p class="cat-head"><span class="cat-name">Duplicates</span>'
            f'<span class="cat-count">{len(actions)}</span></p>',
            unsafe_allow_html=True,
        )
        show_chips(actions)


def show_chips(actions: list[dict]) -> None:
    if not actions:
        return
    selected = st.session_state.get("selected") or ""
    buttons = []
    for action in actions:
        ident = action_id(action)
        marked = " file-chip-on" if ident == selected else ""
        flag = '<span class="moved-flag">moved</span>' if action.get("moved_by_you") else ""
        buttons.append(
            f'<span class="chip-wrap">{flag}'
            f'<button type="button" class="file-chip{marked}" draggable="true" '
            f'data-file="{html.escape(ident, quote=True)}">{chip_label(action)}</button>'
            f"</span>"
        )
    st.html('<div class="chip-row">' + "".join(buttons) + "</div>")


def install_drag() -> None:
    st.html(
        """
        <script>
        (function () {
          if (window.__careDrag === 3) return;
          window.__careDrag = 3;
          let dragging = false;
          function send(payload) {
            const input = document.querySelector(".st-key-drop_token input");
            if (!input) return;
            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
            setter.call(input, payload);
            input.dispatchEvent(new Event("input", { bubbles: true }));
            input.dispatchEvent(new Event("change", { bubbles: true }));
            // Streamlit sends the value when Enter is pressed.
            setTimeout(() => {
              input.focus();
              input.dispatchEvent(new KeyboardEvent("keydown", {
                key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true
              }));
            }, 30);
          }
          function cardKey(node) {
            const card = node && node.closest ? node.closest('[class*="st-key-card-"], .st-key-pile-duplicates') : null;
            if (!card) return "";
            if (card.classList.contains("st-key-pile-duplicates")) return "duplicates";
            const found = Array.from(card.classList).find((name) => name.indexOf("st-key-card-") === 0);
            return found ? found.slice("st-key-card-".length) : "";
          }
          document.addEventListener("dragstart", (event) => {
            const chip = event.target.closest && event.target.closest(".file-chip");
            if (!chip) return;
            dragging = true;
            event.dataTransfer.setData("text/plain", chip.getAttribute("data-file") || "");
            event.dataTransfer.effectAllowed = "move";
          });
          document.addEventListener("dragend", () => {
            document.querySelectorAll(".drop-over").forEach((node) => node.classList.remove("drop-over"));
            setTimeout(() => { dragging = false; }, 0);
          });
          document.addEventListener("dragover", (event) => {
            const card = event.target.closest && event.target.closest('[class*="st-key-card-"], .st-key-pile-duplicates');
            if (!card) return;
            event.preventDefault();
            card.classList.add("drop-over");
          });
          document.addEventListener("dragleave", (event) => {
            const card = event.target.closest && event.target.closest('[class*="st-key-card-"], .st-key-pile-duplicates');
            if (card) card.classList.remove("drop-over");
          });
          document.addEventListener("drop", (event) => {
            const dest = cardKey(event.target);
            if (!dest) return;
            event.preventDefault();
            const fileId = event.dataTransfer.getData("text/plain");
            if (!fileId) return;
            send(["move", fileId, dest, String(Date.now())].join("\u001f"));
          });
          document.addEventListener("click", (event) => {
            if (dragging) return;
            const tab = event.target.closest && event.target.closest(".nav-tab");
            if (tab) {
              send(["view", tab.getAttribute("data-view") || "files", "", String(Date.now())].join("\u001f"));
              return;
            }
            const chip = event.target.closest && event.target.closest(".file-chip");
            if (!chip) return;
            const fileId = chip.getAttribute("data-file") || "";
            if (!fileId) return;
            send(["select", fileId, "", String(Date.now())].join("\u001f"));
          });
        })();
        </script>
        """,
        unsafe_allow_javascript=True,
    )
