"""The screen after Approve: report, undo, delete copies, disk and battery."""

import streamlit as st

import executor
import health
from ui.common import format_bytes, format_seconds, is_test_folder, log_problem, notice


def close_delete_ask() -> None:
    st.session_state.hold_ask = False


@st.dialog("Delete files", on_dismiss=close_delete_ask)
def delete_dialog() -> None:
    st.write("Delete the whole Safe to remove folder?")
    with st.container(horizontal=True, gap="small"):
        yes = st.button("Yes", key="delete_yes", type="primary")
        no = st.button("No", key="delete_no")
    if no:
        st.session_state.hold_ask = False
        st.rerun()
    if yes:
        # Close the popup first. The page does the work and shows Working.
        st.session_state.hold_ask = False
        st.session_state.working = "delete"
        st.rerun()


def close_undo_ask() -> None:
    st.session_state.undo_ask = False


@st.dialog("Undo", on_dismiss=close_undo_ask)
def undo_dialog() -> None:
    st.write("Put every file back where it was before Approve?")
    with st.container(horizontal=True, gap="small"):
        yes = st.button("Yes", key="undo_yes", type="primary")
        no = st.button("No", key="undo_no")
    if no:
        st.session_state.undo_ask = False
        st.rerun()
    if yes:
        st.session_state.undo_ask = False
        st.session_state.working = "undo"
        st.rerun()


def undo_now() -> None:
    try:
        executor.undo_approval(st.session_state.run_id, executor.log_path_for_folder())
    except Exception as err:
        log_problem("Undo failed.", err)
        notice("error", "Those files couldn't be put back.")
        return
    st.session_state.run_id = None
    st.session_state.hold_note = ""
    st.session_state.hold_ask = False
    st.session_state.undo_note = "Undone. Files are back."
    st.session_state.screen = "start"
    st.rerun()


def show_undo(ask_home: bool = False, return_start: bool = False) -> None:
    """On the done screen, go back to how the folder was before Approve."""
    if return_start:
        st.write("Put every file back?")
        run_id = st.session_state.get("run_id")
        if st.button("Undo", key="undo_done", disabled=not run_id):
            # Streamlit shows one dialog at a time.
            st.session_state.hold_ask = False
            st.session_state.undo_ask = True
            st.rerun()
        # The spinner takes the popup's place on the page, so the popup closes at once.
        if st.session_state.get("working") == "undo" and run_id:
            st.session_state.working = ""
            with st.spinner("Working…"):
                undo_now()
        if st.session_state.get("undo_ask") and run_id:
            undo_dialog()
        return
    if st.session_state.get("ask_home"):
        notice("success", "Undone. Files are back.")
        st.write("Go back to the home page?")
        with st.container(horizontal=True, gap="small"):
            if st.button("Yes", key="home_yes"):
                st.session_state.ask_home = False
                st.session_state.undo_note = ""
                st.session_state.screen = "start"
                st.rerun()
            if st.button("No", key="home_no"):
                st.session_state.ask_home = False
                st.rerun()
        return
    if not st.session_state.get("run_id"):
        if st.session_state.get("undo_note"):
            notice("success", st.session_state.undo_note, clear="undo_note")
        return
    if st.button("Undo", key="undo_disk"):
        try:
            executor.undo(st.session_state.run_id, executor.log_path_for_folder())
        except Exception as err:
            log_problem("Undo failed.", err)
            notice("error", "Those files couldn't be put back.")
            return
        st.session_state.run_id = None
        st.session_state.undo_note = "Undone. Files are back."
        if ask_home:
            st.session_state.ask_home = True
        st.rerun()
    if st.session_state.get("undo_note"):
        notice("success", st.session_state.undo_note, clear="undo_note")


def show_report() -> None:
    report = st.session_state.get("report") or {}
    st.subheader("Report")
    one, two, three, four, five = st.columns(5)
    one.metric("Files moved", report.get("moved", 0))
    two.metric("Set aside", format_bytes(report.get("set_aside", 0)))
    three.metric("Duplicates found", report.get("duplicates", 0))
    four.metric("Large files found", report.get("large", 0))
    five.metric("Time", format_seconds(report.get("seconds", 0)))
    stuck = report.get("stuck") or []
    if stuck:
        st.warning(
            "Left where they were, probably open in another program: "
            + ", ".join(stuck)
            + ". Close them and scan again."
        )


def show_hold_copies() -> None:
    """Ask first. After a delete, the button there becomes Restore."""
    st.subheader("Delete files")
    st.write("This removes the whole Safe to remove folder.")
    note = st.session_state.get("hold_note") or ""
    if note:
        st.caption(note)
    deleted = False
    try:
        deleted = bool(executor.unrestored_deletions(executor.log_path_for_folder()))
    except Exception as err:
        log_problem("Deleted files could not be checked.", err)
    with st.container(horizontal=True, gap="small"):
        if deleted:
            if st.button("Restore deleted files back?", key="restore_deleted"):
                with st.spinner("Working…"):
                    restore_deleted()
        elif st.button("Delete Safe to remove", key="hold_go"):
            st.session_state.undo_ask = False
            st.session_state.hold_ask = True
            st.rerun()
    # The spinner takes the popup's place on the page, so the popup closes at once.
    if st.session_state.get("working") == "delete":
        st.session_state.working = ""
        with st.spinner("Working…"):
            delete_copies()
    if st.session_state.get("hold_ask") and not deleted:
        delete_dialog()


def delete_copies() -> None:
    """Remove the Safe to remove folder from the test folder. Logged for undo."""
    if not is_test_folder(st.session_state.get("folder") or ""):
        notice("warning", "Nothing was removed.")
        return
    try:
        removed = executor.delete_safe_folder(executor.log_path_for_folder())
    except Exception as err:
        log_problem("Could not delete files.", err)
        notice("error", "Those files couldn't be deleted.")
        return
    if removed is None:
        st.session_state.hold_note = "There is no Safe to remove folder."
    elif removed == 0:
        st.session_state.hold_note = "Removed the Safe to remove folder."
    elif removed == 1:
        st.session_state.hold_note = "Removed the Safe to remove folder, including 1 file."
    else:
        st.session_state.hold_note = f"Removed the Safe to remove folder, including {removed} files."
    st.rerun()


def restore_deleted() -> None:
    """Put the Safe to remove folder back. Stays on this screen."""
    if not is_test_folder(st.session_state.get("folder") or ""):
        notice("warning", "Nothing was restored.")
        return
    try:
        executor.restore_deleted_files(executor.log_path_for_folder())
    except Exception as err:
        log_problem("Could not restore files.", err)
        notice("error", "Those files couldn't be put back.")
        return
    st.session_state.hold_note = "Deleted files are back."
    st.rerun()


def show_disk() -> None:
    status = health.disk_status()
    st.subheader("Disk")
    st.write(f"Used {format_bytes(status['used'])}")
    st.caption("Space already filled on this drive.")
    st.write(f"Free {format_bytes(status['free'])}")
    st.caption("Space you can still use.")


def show_battery() -> None:
    st.subheader("Battery")
    if not st.session_state.get("battery_ready"):
        with st.spinner("Loading"):
            st.session_state.battery_percent = health.battery_health()
            st.session_state.battery_ready = True
    percent = st.session_state.get("battery_percent")
    if percent is None:
        st.write("No battery")
        st.caption("This PC did not report a battery.")
        return
    st.write(f"{percent}% of design capacity")
    st.caption("How full the battery can get, compared with when it was new.")
