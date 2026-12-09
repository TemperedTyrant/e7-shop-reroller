"""Desktop operations used by the shared GUI and session runner."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from shop_vision import read_image


def desktop_backend():
    if sys.platform == "win32":
        from windows_backend import WindowsBackend
        return WindowsBackend()
    if sys.platform.startswith("linux"):
        return LinuxBackend()
    raise RuntimeError("Supported desktops are Windows 11 and KDE Plasma Wayland")


class LinuxBackend:
    label = "KDE Plasma · Wayland"
    supports_stream = True
    measured_geometry = False
    require_settle = False
    stop_hint = "Keep the Pause/Resume shortcut accessible."

    def setup_window(self, region, stop_check, log):
        from window_setup import setup_window
        appimage = bool(getattr(sys, "frozen", False) and os.environ.get("APPIMAGE"))
        return setup_window(region, stop_check=stop_check, log=log, compact_display=appimage)

    def capture_frame(self, region):
        from linux_shop import capture
        x, y, w, h = region
        with TemporaryDirectory(prefix="e7-scan-") as folder:
            path = Path(folder) / "desktop.png"
            capture(path)
            desktop = read_image(path)
        if desktop is None:
            raise RuntimeError("Could not read desktop capture")
        if (x < 0 or y < 0 or min(w, h) <= 0 or
                x + w > desktop.shape[1] or y + h > desktop.shape[0]):
            raise RuntimeError("Game region is outside the captured desktop")
        return desktop[y:y+h, x:x+w].copy()

    def open_stream(self, region, log, stop_check):
        from continuous_capture import ContinuousCapture
        log("Opening KDE PipeWire sharing picker; select the Epic Seven window")
        stream = ContinuousCapture(region, log, stop_check)
        try:
            if self.setup_window(region, stop_check, log) != region:
                raise RuntimeError("Epic Seven geometry changed after PipeWire calibration")
        except BaseException:
            stream.close()
            raise
        log("CONTINUOUS CAPTURE ACTIVE (verified Epic Seven stream)")
        return stream

    def click(self, point, stop_check):
        from wayland_cycle import position_cursor, ydo
        position_cursor(point, stop_check=stop_check)
        stop_check()
        ydo("click", "0xC0")

    def drag(self, start, end, stop_check):
        from wayland_cycle import drag
        drag(start, end, stop_check=stop_check)

    def stop_pressed(self):
        return False

    def acquire_run(self):
        return None
