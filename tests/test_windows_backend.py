"""Exercise Windows safeguards with a fake desktop and no real input."""
from contextlib import nullcontext
import ctypes
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

try:
    import numpy as np
    import windows_backend
    from shop_vision import prepared_template, scan
except ModuleNotFoundError:
    np = None


class FakeDesktop:
    region = (-1280, 20, 1280, 720)
    owner = (100, 200)
    active = True
    clear = True
    owns = True
    cursor_stuck = False
    pressed = False
    cursor_pos = (0, 0)
    blank = False
    partial = False

    def __init__(self):
        self.events = []

    def find_game(self):
        return 42

    def identity(self, hwnd):
        return self.owner

    def client_region(self, hwnd):
        return self.region

    def foreground(self, hwnd):
        return self.active

    def unobscured(self, hwnd, region):
        return self.clear

    def capture(self, region):
        _, _, width, height = region
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        if not self.blank:
            frame[:, :width // 4] = 90
            template = prepared_template("cov.png", 1.5)
            h, w = template.shape[:2]
            frame[100:100+h, 540:540+w] = template
        return frame

    def owns_point(self, hwnd, point):
        return self.owns

    def move(self, point):
        self.events.append(point)
        if not self.cursor_stuck:
            self.cursor_pos = point

    def cursor(self):
        return self.cursor_pos

    def key_down(self, key):
        return self.pressed

    def buttons(self, *events):
        self.events.append(events)
        return 1 if self.partial else len(events)


@unittest.skipIf(np is None, "OpenCV and NumPy required")
class WindowsBackendTest(unittest.TestCase):
    def setUp(self):
        self.api = FakeDesktop()
        self.backend = windows_backend.WindowsBackend(self.api)
        self.point = (-800, 300)

    def setup_game(self):
        return self.backend.setup_window((0, 0, 0, 0), lambda: None, lambda _: None)

    def click(self):
        self.backend.click(self.point, lambda: None)

    def test_read_only_setup_and_recognition_on_negative_origin_monitor(self):
        measured = self.setup_game()
        self.assertEqual(measured, self.api.region)
        with TemporaryDirectory() as directory:
            output = Path(directory) / "détection.png"
            result = scan(self.backend.capture_frame, measured, .9, output,
                          selected={"covenant"}, scales=(1.5,), shop_icon_column=True)
            self.assertTrue(output.is_file())
        hit, = result["hits"]
        self.assertEqual((hit["desktop_x"], hit["desktop_y"]), (-740, 120))
        self.assertEqual(self.api.events, [])

    def test_runner_read_only_scan_with_verified_offer_never_sends_input(self):
        import secret_shop_gui as gui

        settings = {"region": (0, 0, 1280, 720), "items": {"covenant"},
                    "auto_window": True, "continuous": False, "live": False,
                    "limit_mode": "refreshes", "limit_value": 1,
                    "threshold": .9, "scales": (1.5,), "detailed": True}
        with TemporaryDirectory() as directory, patch.object(
                gui, "run_history_dir", return_value=Path(directory)), patch.object(
                gui, "record_session") as save_session, patch.object(
                self.backend, "acquire_run", return_value=nullcontext()):
            runner = gui.Runner(settings, lambda _: None, threading.Event(), lambda _: None,
                                backend=self.backend)
            runner.run()
            summary = json.loads((runner.folder / "summary.json").read_text())
            self.assertEqual(save_session.call_args.args[2], "test")
            self.assertEqual(summary["refreshes"], 0)
            self.assertEqual(summary["covenant"], 0)
            self.assertEqual([event["item"] for event in runner.shop_events], ["covenant"])
            self.assertTrue((runner.folder / "cycle-0001-top-pass-0.png").is_file())
            self.assertEqual(self.api.events, [])

    def test_rejects_unsupported_or_blank_window(self):
        for region, blank, error in [
            ((0, 0, 800, 450), False, "16:9"),
            ((0, 0, 1280, 800), False, "16:9"),
            ((0, 0, 1280, 720), True, "blank"),
        ]:
            with self.subTest(region=region):
                self.api.region, self.api.blank = region, blank
                with self.assertRaisesRegex(RuntimeError, error):
                    self.setup_game()
        self.assertEqual(self.api.events, [])

    def test_click_requires_calibration_and_in_client_target(self):
        with self.assertRaisesRegex(RuntimeError, "setup"):
            self.click()
        self.setup_game()
        self.point = (0, 300)
        with self.assertRaisesRegex(RuntimeError, "outside"):
            self.click()
        self.assertEqual(self.api.events, [])

    def test_click_refuses_focus_loss_resize_replacement_overlap_or_foreign_target(self):
        self.setup_game()
        for key, value, error in [
            ("active", False, "foreground"),
            ("region", (-1280, 25, 1280, 720), "changed size"),
            ("owner", (100, 201), "replaced"),
            ("clear", False, "overlaps"),
            ("owns", False, "does not own"),
        ]:
            with self.subTest(key=key), patch.object(self.api, key, value):
                with self.assertRaisesRegex(RuntimeError, error):
                    self.click()
        self.assertEqual(self.api.events, [])

    def test_only_clicks_at_verified_cursor_with_button_available(self):
        self.setup_game()
        with patch.object(self.api, "cursor_stuck", True):
            with self.assertRaisesRegex(RuntimeError, "Pointer"):
                self.click()
        with patch.object(self.api, "pressed", True):
            with self.assertRaisesRegex(RuntimeError, "Release"):
                self.click()
        self.assertEqual(self.api.events, [self.point, self.point])
        self.click()
        self.assertEqual(self.api.events[-2:], [self.point, (0x2, 0x4)])

    def test_capture_rechecks_focus_after_grab(self):
        self.setup_game()
        original = self.api.capture

        def interrupted(region):
            self.api.active = False
            return original(region)

        with patch.object(self.api, "capture", interrupted):
            with self.assertRaisesRegex(RuntimeError, "foreground"):
                self.backend.capture_frame(self.api.region)

    def test_focus_loss_while_moving_prevents_button_down(self):
        self.setup_game()
        move = self.api.move

        def interrupted(point):
            move(point)
            self.api.active = False

        with patch.object(self.api, "move", interrupted):
            with self.assertRaisesRegex(RuntimeError, "foreground"):
                self.click()
        self.assertEqual(self.api.events, [self.point])

    def test_partial_click_releases_button(self):
        self.setup_game()
        self.api.partial = True
        with self.assertRaisesRegex(RuntimeError, "rejected mouse input"):
            self.click()
        self.assertEqual(self.api.events, [self.point, (0x2, 0x4), (0x4,)])

    def test_drag_releases_button_on_cancellation(self):
        self.setup_game()

        def stop():
            if (0x2,) in self.api.events:
                raise InterruptedError("user stopped")

        with patch("windows_backend.time.sleep"):
            with self.assertRaises(InterruptedError):
                self.backend.drag(self.point, (-800, 500), stop)
        self.assertEqual(self.api.events, [self.point, (0x2,), (0x4,)])

    @unittest.skipUnless(sys.platform == "win32", "requires Windows")
    def test_native_abi_and_run_lock(self):
        windows_backend.use_physical_pixels()
        self.assertEqual(ctypes.sizeof(windows_backend.Input),
                         40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
        windows_backend.Win32()  # Bind the DLL entry points without sending input.
        with TemporaryDirectory() as directory, patch(
                "windows_backend.state_dir", return_value=Path(directory)):
            with self.backend.acquire_run():
                with self.assertRaisesRegex(RuntimeError, "lock"):
                    with self.backend.acquire_run():
                        self.fail("acquired a conflicting lock")
            with self.backend.acquire_run():
                pass


if __name__ == "__main__":
    unittest.main()
