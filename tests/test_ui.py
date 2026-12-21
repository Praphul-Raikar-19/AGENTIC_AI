"""Streamlit AppTest smoke tests ensuring all UI tabs render without exceptions."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "src" / "ui" / "app.py"


def test_streamlit_app_renders_all_tabs_cleanly():
    with (
        patch("httpx.Client.get", side_effect=OSError("backend offline in unit test")),
    ):
        at = AppTest.from_file(APP_PATH, default_timeout=45).run()
        assert not at.exception
        assert [m.value for m in at.metric] == ["0", "0", "0", "0"]

        for tab in [
            "Staff HITL review queue",
            "Email verification & n8n logs",
            "Policy knowledge base",
            "Submit enquiry",
        ]:
            at.get("segmented_control")[0].set_value(tab).run()
            assert not at.exception, f"UI error on tab {tab}: {at.exception}"
