"""The first screen."""

import html
import subprocess
import sys
from pathlib import Path

import streamlit as st

import safety
from config import DEFAULT_MODEL, MODELS
from ui.common import browse_folder, is_test_folder, log_problem, notice, remember_folder
from ui.report import show_undo
from ui.scanning import run_scan

MAKER = Path(__file__).resolve().parent.parent / "make_test_folder.py"


def needs_practice_files(folder: str) -> bool:
    """True on a first run: the practice folder is chosen and has nothing in it."""
    path = Path(folder)
    return is_test_folder(folder) and (not path.is_dir() or not any(path.iterdir()))


def offer_practice_files() -> None:
    st.info("New here? Make a folder of sample files to try the app on. Your own files aren't touched.")
    if not st.button("Make practice files", key="make_practice", type="primary"):
        return
    with st.spinner("Making sample files..."):
        done = subprocess.run(
            [sys.executable, str(MAKER), "--count", "50"],
            capture_output=True,
            text=True,
            check=False,
        )
    if done.returncode != 0:
        log_problem(f"Practice files failed: {done.stdout}{done.stderr}")
        notice("error", "The sample files couldn't be made. app.log says why.")
        return
    st.rerun()


def show_start() -> None:
    st.markdown(
        '<h1 class="app-title">Laptop Care Agent</h1>'
        '<p class="app-tagline">Tidy a folder safely. Nothing moves until you approve.</p>',
        unsafe_allow_html=True,
    )
    show_undo()
    folder = st.session_state.folder
    if st.button("Browse…"):
        try:
            chosen = browse_folder(folder)
        except Exception as err:
            log_problem("The folder window failed.", err)
            notice("error", "The folder window couldn't be opened.")
            chosen = ""
        if chosen:
            if chosen != folder:
                st.session_state.understand = False
            st.session_state.folder = chosen
            remember_folder(chosen)
            st.rerun()
    st.markdown(
        f'<p class="folder-path">{html.escape(st.session_state.folder)}</p>',
        unsafe_allow_html=True,
    )
    ok, reason = safety.is_allowed_folder(st.session_state.folder)
    if needs_practice_files(st.session_state.folder):
        offer_practice_files()
    elif not ok:
        notice("warning", reason, stay_closed=True)
    real = ok and not is_test_folder(st.session_state.folder)
    if real:
        notice(
            "warning",
            "This is a real folder, so it is preview only. You can see the plan, "
            "but nothing will move.",
            stay_closed=True,
        )
        understood = st.checkbox("I understand", key="understand")
    else:
        understood = True
    st.toggle("Use AI for unclear files", value=True, key="use_ai")
    st.selectbox("Model", MODELS, index=MODELS.index(DEFAULT_MODEL), key="scan_model")
    st.toggle(
        "Ask an agent",
        value=bool(st.session_state.get("ask_agent", False)),
        key="ask_agent",
        help="The scan stays the same. A question after that uses qwen2.5:3b.",
    )
    if st.session_state.get("ask_agent"):
        st.caption("The scan is unchanged. Ask a question and qwen2.5:3b sorts from that.")
    if st.button("Scan", key="scan", disabled=not (ok and understood)):
        run_scan(
            st.session_state.folder,
            bool(st.session_state.get("use_ai", True)),
            ask_on=bool(st.session_state.get("ask_agent")),
            model=st.session_state.get("scan_model") or DEFAULT_MODEL,
        )
