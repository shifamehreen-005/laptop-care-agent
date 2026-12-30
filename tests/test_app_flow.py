"""End to end through the real screen: scan, approve, undo, and a slow model at start-up."""

import sys
import urllib.request
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import folders  # noqa: E402

APP = str(ROOT / "app.py")


def snapshot(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): p.read_text() for p in folder.rglob("*") if p.is_file()}


def test_scan_approve_undo(tmp_path, monkeypatch):
    folder = tmp_path / "Downloads"
    folder.mkdir()
    (folder / "setup.exe").write_text("installer")
    (folder / "electric_invoice.txt").write_text("amount due")
    (folder / "electric_invoice (1).txt").write_text("amount due")
    before = snapshot(folder)
    monkeypatch.setattr(config, "TEST_FOLDER", str(folder))
    monkeypatch.setattr(folders, "FOLDERS_PATH", tmp_path / "folders.json")

    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["warmed"] = True
    at.session_state["folder"] = str(folder)
    at.run()
    at.toggle(key="use_ai").set_value(False).run()
    at.button(key="scan").click().run()
    assert snapshot(folder) == before, "a scan must not move anything"

    at.button(key="approve").click().run()
    assert not at.exception
    assert snapshot(folder) != before
    assert len(snapshot(folder)) == len(before), "nothing is deleted on Approve"

    at.button(key="undo_done").click().run()
    at.button(key="undo_yes").click().run()
    assert snapshot(folder) == before


def test_slow_model_warning_is_not_repeated(tmp_path, monkeypatch):
    def too_slow(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(urllib.request, "urlopen", too_slow)
    monkeypatch.setattr(config, "TEST_FOLDER", str(tmp_path))
    monkeypatch.setattr(folders, "FOLDERS_PATH", tmp_path / "folders.json")

    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert any("slow to start" in c.value for c in at.caption)
    at.run()
    assert not any("slow to start" in c.value for c in at.caption)


def test_first_run_offers_practice_files_only_when_empty(tmp_path, monkeypatch):
    folder = tmp_path / "Downloads"
    monkeypatch.setattr(config, "TEST_FOLDER", str(folder))
    monkeypatch.setattr(folders, "FOLDERS_PATH", tmp_path / "folders.json")
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["warmed"] = True
    at.session_state["folder"] = str(folder)
    at.run()
    assert any(b.key == "make_practice" for b in at.button)

    folder.mkdir()
    (folder / "a.txt").write_text("x")
    at.run()
    assert not any(b.key == "make_practice" for b in at.button)


def test_new_label_sorts_after_an_ai_scan(monkeypatch):
    import streamlit as st

    from ui import labels as screen

    called = []
    monkeypatch.setattr(screen, "place_with_yours", lambda *args: called.append(True))
    monkeypatch.setattr(st, "rerun", lambda: None)
    st.session_state.update(labels=[], plan=[], files=[], scan_mode="Rules + llama3.2:1b")
    screen.create_label_now("Travel", "")
    assert called


def test_a_file_open_elsewhere_is_skipped_and_reported(tmp_path, monkeypatch):
    folder = tmp_path / "Downloads"
    folder.mkdir()
    (folder / "locked.exe").write_text("held open")
    (folder / "setup.exe").write_text("installer")
    monkeypatch.setattr(config, "TEST_FOLDER", str(folder))
    monkeypatch.setattr(folders, "FOLDERS_PATH", tmp_path / "folders.json")
    rename = Path.rename

    def locked(self, target):
        if self.name == "locked.exe":
            raise PermissionError("in use")
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", locked)

    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["warmed"] = True
    at.session_state["folder"] = str(folder)
    at.run()
    at.toggle(key="use_ai").set_value(False).run()
    at.button(key="scan").click().run()
    at.button(key="approve").click().run()

    assert not at.exception
    assert (folder / "locked.exe").is_file(), "the held file stays put"
    assert not (folder / "setup.exe").exists(), "the other file still moves"
    assert any("open in another program" in w.value for w in at.warning)
