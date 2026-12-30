"""Laptop Care window. Scan, approve, then move. Nothing moves before Approve.

Start here. The screens themselves live in the ui folder.
"""

import importlib
from pathlib import Path

import streamlit as st

import eval_view
import executor
from ui.common import browse_folder, load_folder, log_problem, notice
from ui.model import warm_model
from ui.plan_view import show_plan
from ui.report import show_battery, show_disk, show_hold_copies, show_report, show_undo
from ui.start import show_start


def main() -> None:
    # Streamlit reloads this file and can keep an older executor in memory.
    importlib.reload(executor)
    st.set_page_config(layout="wide", page_title="Laptop Care Agent")
    try:
        inject_css()
        mode = st.sidebar.radio(
            "Mode", ["Tidy", "Eval"], key="mode", disabled=bool(st.session_state.get("eval_running"))
        )
        if mode == "Eval":
            # The eval loads and unloads each model itself, so no warm-up here.
            eval_view.show_eval(log_problem, notice, browse_folder)
            return
        warm_model()
        if not st.session_state.get("folder"):
            st.session_state.folder = load_folder()
        screen = st.session_state.get("screen", "start")
        if screen != "plan":
            # The last screen stays faded on the page until this run ends.
            # The plan screen keeps it, so its cards don't flicker on every click.
            st.markdown(
                '<style>[data-stale="true"] { display: none !important; }</style>',
                unsafe_allow_html=True,
            )
        if screen == "plan":
            show_plan()
        elif screen == "report":
            st.title("Laptop Care Agent")
            st.markdown('<p class="done-bar">Done! Files organized.</p>', unsafe_allow_html=True)
            show_undo(return_start=True)
            show_report()
            show_hold_copies()
            show_disk()
            show_battery()
        else:
            show_start()
    except Exception as err:
        # st.rerun() uses an exception. That one has to keep going.
        if err.__class__.__name__ in {"RerunException", "StopException"}:
            raise
        log_problem("The screen failed.", err)
        notice("error", "Something went wrong. Please try again.")


def inject_css() -> None:
    """The app's look lives in styles.html, so this file stays about behavior."""
    css = Path(__file__).with_name("styles.html").read_text(encoding="utf-8")
    st.markdown(css, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
