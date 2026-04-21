import pytest
from hermes.skills.ui_automation import UIAutomation


@pytest.fixture
def ui():
    return UIAutomation()


class TestUIAutomation:

    def test_available_without_display(self, ui, monkeypatch):
        monkeypatch.delenv("DISPLAY", raising=False)
        assert not ui.available

    def test_type_text_no_display(self, ui, monkeypatch):
        monkeypatch.delenv("DISPLAY", raising=False)
        r = ui.type_text("hello")
        assert r.returncode == -1
        assert "display" in r.stderr.lower() or "xdotool" in r.stderr.lower()

    def test_mouse_click_no_display(self, ui, monkeypatch):
        monkeypatch.delenv("DISPLAY", raising=False)
        r = ui.mouse_click()
        assert r.returncode == -1

    def test_key_press_no_display(self, ui, monkeypatch):
        monkeypatch.delenv("DISPLAY", raising=False)
        r = ui.key_press("Return")
        assert r.returncode == -1

    def test_screenshot_no_display(self, ui, monkeypatch):
        monkeypatch.delenv("DISPLAY", raising=False)
        r = ui.screenshot()
        assert r.returncode == -1

    def test_get_mouse_position_no_display(self, ui, monkeypatch):
        monkeypatch.delenv("DISPLAY", raising=False)
        r = ui.get_mouse_position()
        assert r.returncode == -1
