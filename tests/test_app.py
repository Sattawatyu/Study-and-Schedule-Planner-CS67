"""Smoke tests: the page runs on an empty database and with the bundled demo profile."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("CS_PLANNER_DB", str(tmp_path / "t.db"))


def test_empty_database_shows_welcome():
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception
    assert len(at.tabs) == 0


def test_create_profile_opens_all_tabs():
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.sidebar.text_input[0].input("Mali")
    next(b for b in at.sidebar.button if "สร้างโปรไฟล์" in b.label).click()
    at.run()
    assert not at.exception
    assert len(at.tabs) == 6
    assert at.metric[0].label == "GPAX"
