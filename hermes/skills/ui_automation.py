"""
SKILL: UI_AUTOMATION — keyboard/mouse simulation and window interaction via xdotool.
Falls back gracefully when no display is available (headless/server environments).
"""

import logging
import shutil
from hermes.skills.shell_execution import executor, ShellResult

logger = logging.getLogger("hermes.skills.ui")

_XDOTOOL = shutil.which("xdotool")
_WMCTRL  = shutil.which("wmctrl")


def _no_display() -> ShellResult:
    from hermes.skills.shell_execution import ShellResult
    return ShellResult(
        command="",
        returncode=-1,
        stdout="",
        stderr="No display available (DISPLAY not set or xdotool not installed)",
    )


class UIAutomation:

    @property
    def available(self) -> bool:
        import os
        return bool(_XDOTOOL and os.environ.get("DISPLAY"))

    # ─────────────────────────── keyboard
    def type_text(self, text: str, delay_ms: int = 50) -> ShellResult:
        if not self.available:
            return _no_display()
        safe = text.replace("'", r"'\''")
        return executor.run(f"xdotool type --delay {delay_ms} '{safe}'")

    def key_press(self, key: str) -> ShellResult:
        """Press a key by name, e.g. 'Return', 'ctrl+c', 'alt+F4'."""
        if not self.available:
            return _no_display()
        return executor.run(f"xdotool key {key}")

    def key_down(self, key: str) -> ShellResult:
        if not self.available:
            return _no_display()
        return executor.run(f"xdotool keydown {key}")

    def key_up(self, key: str) -> ShellResult:
        if not self.available:
            return _no_display()
        return executor.run(f"xdotool keyup {key}")

    # ─────────────────────────── mouse
    def mouse_move(self, x: int, y: int) -> ShellResult:
        if not self.available:
            return _no_display()
        return executor.run(f"xdotool mousemove {x} {y}")

    def mouse_click(self, button: int = 1) -> ShellResult:
        """Click mouse button (1=left, 2=middle, 3=right)."""
        if not self.available:
            return _no_display()
        return executor.run(f"xdotool click {button}")

    def mouse_move_click(self, x: int, y: int, button: int = 1) -> ShellResult:
        if not self.available:
            return _no_display()
        return executor.run(f"xdotool mousemove {x} {y} click {button}")

    def mouse_scroll(self, direction: str = "up", clicks: int = 3) -> ShellResult:
        """Scroll up (button 4) or down (button 5)."""
        if not self.available:
            return _no_display()
        btn = 4 if direction == "up" else 5
        cmds = " ".join(f"click {btn}" for _ in range(clicks))
        return executor.run(f"xdotool {cmds}")

    # ─────────────────────────── window management
    def list_windows(self) -> ShellResult:
        if not _WMCTRL:
            return executor.run("xdotool search --onlyvisible --name ''")
        return executor.run("wmctrl -l")

    def focus_window(self, title_pattern: str) -> ShellResult:
        if not self.available:
            return _no_display()
        if _WMCTRL:
            return executor.run(f"wmctrl -a '{title_pattern}'")
        return executor.run(f"xdotool search --name '{title_pattern}' windowfocus --sync")

    def close_window(self, title_pattern: str) -> ShellResult:
        if not self.available:
            return _no_display()
        if _WMCTRL:
            return executor.run(f"wmctrl -c '{title_pattern}'")
        return executor.run(
            f"xdotool search --name '{title_pattern}' windowclose"
        )

    def screenshot(self, output: str = "/tmp/hermes_screenshot.png") -> ShellResult:
        """Capture a screenshot using scrot or import."""
        if not self.available:
            return _no_display()
        scrot = shutil.which("scrot")
        imp   = shutil.which("import")
        if scrot:
            return executor.run(f"scrot '{output}'")
        if imp:
            return executor.run(f"import -window root '{output}'")
        return ShellResult("", -1, "", "No screenshot tool found (install scrot)")

    def get_mouse_position(self) -> ShellResult:
        if not self.available:
            return _no_display()
        return executor.run("xdotool getmouselocation")

    def get_active_window(self) -> ShellResult:
        if not self.available:
            return _no_display()
        return executor.run("xdotool getactivewindow getwindowname")


ui = UIAutomation()
