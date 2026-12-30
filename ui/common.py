"""Shared helpers: notices, the log, formatting and the chosen folder."""

import hashlib
import html
import logging
import traceback
import urllib.error
import urllib.request
from pathlib import Path

import streamlit as st

import config
from planner import DUPLICATE_FOLDER, action_id
from config import LARGE_FILE_MB


# Windows file attributes. Online-only OneDrive files must not be opened.
FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4
FILE_ATTRIBUTE_OFFLINE = 0x1000
FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x400000
LAST_FOLDER = Path(__file__).resolve().parent.parent / "last_folder.txt"
APP_LOG = Path(__file__).resolve().parent.parent / "app.log"


class ScanStop(Exception):
    """Stop a scan with a message that is safe to show."""

    def __init__(self, message: str, warning: bool = False) -> None:
        super().__init__(message)
        self.warning = warning


def log_problem(summary: str, err: BaseException | None = None) -> None:
    """Write the real failure to app.log. The screen only gets a short sentence."""
    try:
        logger = logging.getLogger("laptop-care")
        if not logger.handlers:
            logger.setLevel(logging.INFO)
            handler = logging.FileHandler(APP_LOG, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logger.addHandler(handler)
            logger.propagate = False
        if err is None:
            logger.error("%s", summary)
            return
        details = "".join(traceback.format_exception(err))
        logger.error("%s\n%s", summary, details)
    except OSError:
        return


def notice(kind: str, text: str, clear: str = "", stay_closed: bool = False) -> None:
    """A message bar with a ✕. clear names the saved note to forget on close."""
    closed = st.session_state.setdefault("closed_notes", set())
    if text in closed:
        return
    key = widget_key("note", f"{kind}:{text}")
    with st.container(key=f"note_box_{key}", horizontal=True, vertical_alignment="center", gap="small"):
        getattr(st, kind)(text)
        if st.button("✕", key=f"note_x_{key}", help="Close"):
            if clear:
                st.session_state.pop(clear, None)
            # Warnings worked out on every run would come straight back without this.
            if stay_closed:
                closed.add(text)
            st.rerun()


def load_folder() -> str:
    try:
        if LAST_FOLDER.is_file():
            saved = LAST_FOLDER.read_text(encoding="utf-8").strip()
            if saved:
                return saved
    except OSError as err:
        log_problem("Could not read the last folder.", err)
    return config.TEST_FOLDER


def remember_folder(folder: str) -> None:
    try:
        LAST_FOLDER.write_text(folder, encoding="utf-8")
    except OSError as err:
        log_problem("Could not remember the folder.", err)


def browse_folder(current: str) -> str:
    """Open the Windows folder window on top of the browser."""
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    try:
        root.withdraw()
        # Without topmost, the dialog opens behind the browser window.
        root.attributes("-topmost", True)
        root.update()
        start_in = current if current and Path(current).is_dir() else str(Path.home())
        chosen = filedialog.askdirectory(parent=root, initialdir=start_in)
    finally:
        root.destroy()
    if not chosen:
        return ""
    return str(Path(chosen))


def is_test_folder(folder: str) -> bool:
    if not folder or not str(folder).strip():
        return False
    try:
        return Path(folder).expanduser().resolve() == Path(config.TEST_FOLDER).expanduser().resolve()
    except OSError:
        return False


def ollama_running() -> bool:
    request = urllib.request.Request("http://127.0.0.1:11434/api/tags")
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            response.read()
    except (OSError, urllib.error.URLError, TimeoutError) as err:
        log_problem("Ollama is not running.", err)
        return False
    return True


NO_FOLDER = "No folder"


def will_move(action: dict) -> bool:
    if action.get("leave") or action.get("destination") == DUPLICATE_FOLDER:
        return False
    if action.get("suggested") and not action.get("moved_by_you"):
        return False
    # A file already sitting in this folder is only shown. Approve does not move it.
    current = (action.get("folder") or "").casefold()
    destination = (action.get("destination") or "").casefold()
    if current and current == destination:
        return False
    return bool(destination)


def is_ai_placed(action: dict) -> bool:
    """True when the model chose this file's folder."""
    return action.get("reason") == "AI guess" or action.get("source") == "ai"


def chip_label(action: dict) -> str:
    """File name, with an AI guess shown in blue beside it."""
    name = html.escape(action.get("name") or "file")
    if action.get("reason") == "AI guess":
        return f'{name}<span class="ai-tag">AI guess</span>'
    if action.get("source") == "ai":
        return f'{name}<span class="ai-tag">AI</span>'
    return name


def show_field(title: str, value: str) -> None:
    st.markdown(
        f'<p class="field-label">{html.escape(title)}</p><p class="field-value">{html.escape(value)}</p>',
        unsafe_allow_html=True,
    )


def show_stamp(value) -> str:
    if not value:
        return "unknown"
    return str(value).replace("T", " ")


def file_index(files: list) -> dict:
    return {action_id(item): item for item in files}


def file_for(action: dict) -> dict:
    return file_index(st.session_state.get("files") or []).get(action_id(action)) or {}


def widget_key(prefix: str, text: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}_{digest}"


def large_file(action: dict) -> bool:
    """Bigger than LARGE_FILE_MB. The checkbox decides, the sort does not."""
    size = file_for(action).get("size_bytes") or 0
    return size > LARGE_FILE_MB * 1_048_576


def format_bytes(size: int) -> str:
    if size >= 1_048_576:
        return f"{size / 1_048_576:.1f} MB"
    if size >= 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size} bytes"


def format_seconds(seconds: float) -> str:
    if seconds >= 60:
        minutes = int(seconds // 60)
        rest = int(seconds % 60)
        return f"{minutes} min {rest} s"
    return f"{seconds:.1f} s"
