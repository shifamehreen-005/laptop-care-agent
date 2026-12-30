"""Open file must never start a program."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ui.preview import can_open  # noqa: E402


def test_programs_and_scripts_cannot_be_opened():
    for name in ("setup.exe", "tool.MSI", "run.bat", "fix.ps1", "old.scr", "page.hta", "link.lnk"):
        assert not can_open(Path(name)), name


def test_documents_and_pictures_can():
    for name in ("notes.txt", "bill.pdf", "cat.JPG", "report.docx", "sheet.xlsx"):
        assert can_open(Path(name)), name
