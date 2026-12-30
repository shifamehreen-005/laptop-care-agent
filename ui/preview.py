"""The side panel for one file."""

import os
import subprocess
from pathlib import Path

import streamlit as st

import scanner
from ui.common import (
    action_id,
    file_for,
    format_bytes,
    large_file,
    log_problem,
    notice,
    show_field,
    show_stamp,
    widget_key,
)
from ui.moves import choose_move


PREVIEW_LONG = 800
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff"}
# Opening one of these runs it. A downloaded file could be anything, so only these may open.
OPEN_TYPES = IMAGE_TYPES | {
    ".txt", ".md", ".csv", ".pdf", ".docx", ".xlsx", ".pptx", ".mp3", ".mp4", ".wav", ".zip",
}


def show_details(plan: list[dict]) -> None:
    with st.container(border=True, key="preview_pane"):
        selected = st.session_state.get("selected") or ""
        action = next((item for item in plan if action_id(item) == selected), None)
        with st.container(horizontal=True, vertical_alignment="center", gap="small", key="preview_head"):
            st.markdown('<p class="preview-title">Preview</p>', unsafe_allow_html=True)
            if action is not None and st.button("↻", key="clear_preview", help="Reload"):
                st.session_state.selected = ""
                st.rerun()
        if action is None:
            st.caption("Click a file.")
            return
        record = file_for(action)
        show_field("File name", action.get("name") or "file")
        st.markdown('<p class="field-label">Contents</p>', unsafe_allow_html=True)
        show_preview(record)
        size = record.get("size_bytes")
        show_field("Size", format_bytes(size or 0) if size is not None else "Unknown")
        show_field("Created", show_stamp(record.get("added")))
        show_field("Modified", show_stamp(record.get("modified")))
        show_field("Other notes", notes_for(action, record))
        choose_move(action)
        if large_file(action):
            st.caption("Big file – do you still need it?")
            st.checkbox("Remove when you approve", key=widget_key("aside", action_id(action)))
        path = Path(record.get("path") or "")
        with st.container(horizontal=True, gap="small", key="preview_actions"):
            if can_open(path) and st.button("Open file", key="open_file"):
                open_file(path)
            if st.button("Show in folder", key="show_folder"):
                show_in_folder(path)


def notes_for(action: dict, record: dict) -> str:
    """Other notes stay the scan note. Moving a file does not replace them."""
    if record.get("is_duplicate"):
        return duplicate_why(record)
    reason = action.get("reason") or ""
    if reason == "moved by you":
        return "None"
    return reason or "None"


def duplicate_why(record: dict) -> str:
    """Same bytes as the kept file, where each copy sits, and why this one is the extra."""
    files = st.session_state.get("files") or []
    digest = record.get("sha256") or ""
    group = [item for item in files if digest and item.get("sha256") == digest]
    keeper = next((item for item in group if not item.get("is_duplicate")), None)
    if keeper is None:
        kept = record.get("duplicate_of") or "another file"
        return f"Same contents as {kept}. This copy can go to Safe to remove."
    kept_name = keeper.get("name") or "another file"
    here = folder_phrase(record)
    there = folder_phrase(keeper)
    if here == there:
        where = f"Both copies are in {here}."
    else:
        where = f"This copy is in {here}, and {kept_name} is in {there}."
    return f"Same contents as {kept_name}. {where} {why_extra(record, keeper)}"


def folder_phrase(record: dict) -> str:
    return record.get("folder") or "the main folder"


def why_extra(record: dict, keeper: dict) -> str:
    if scanner.is_copy_style(record.get("name") or "") and not scanner.is_copy_style(keeper.get("name") or ""):
        return "This name looks like a copy, so the plain name is kept."
    added = record.get("added") or ""
    kept_added = keeper.get("added") or ""
    if added and kept_added and added > kept_added:
        return "This one was added later, so the older one is kept."
    modified = record.get("modified") or ""
    kept_modified = keeper.get("modified") or ""
    if added == kept_added and modified and kept_modified and modified > kept_modified:
        return "This one was edited later, so the older edit is kept."
    if added == kept_added and modified == kept_modified:
        return "They arrived at the same time, so the other name is kept."
    return "The other copy is the one to keep."


def show_preview(record: dict) -> None:
    path = Path(record.get("path") or "")
    extension = (record.get("extension") or path.suffix).lower()
    if not path.is_file():
        st.write("No preview")
        return
    if extension in IMAGE_TYPES:
        try:
            st.image(str(path))
        except Exception as err:
            log_problem(f"Could not preview {path.name}", err)
            st.write("No preview")
        return
    if extension not in {".txt", ".pdf", ".docx"}:
        st.write("No preview")
        return
    try:
        text = read_preview(path, extension)
    except Exception as err:
        log_problem(f"Could not preview {path.name}", err)
        st.write("No preview")
        return
    if text.strip():
        st.text(text[:PREVIEW_LONG])
        return
    st.write("No preview")


def read_preview(path: Path, extension: str) -> str:
    if extension == ".txt":
        return path.read_text(encoding="utf-8", errors="replace")[:PREVIEW_LONG]
    if extension == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        parts = []
        total = 0
        for page in reader.pages:
            piece = page.extract_text() or ""
            parts.append(piece)
            total += len(piece)
            if total >= PREVIEW_LONG:
                break
        return "".join(parts)[:PREVIEW_LONG]
    from docx import Document

    document = Document(str(path))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    return text[:PREVIEW_LONG]


def can_open(path: Path) -> bool:
    return path.suffix.lower() in OPEN_TYPES


def open_file(path: Path) -> None:
    if not path.is_file():
        notice("error", "That file couldn't be opened.")
        return
    try:
        os.startfile(path)  # noqa: S606 - the user asked to open the file they clicked.
    except OSError as err:
        log_problem(f"Could not open {path}", err)
        notice("error", "That file couldn't be opened.")


def show_in_folder(path: Path) -> None:
    if not path.exists():
        notice("error", "That folder couldn't be opened.")
        return
    try:
        subprocess.Popen(["explorer", f"/select,{path}"])
    except OSError as err:
        log_problem(f"Could not show {path}", err)
        notice("error", "That folder couldn't be opened.")
