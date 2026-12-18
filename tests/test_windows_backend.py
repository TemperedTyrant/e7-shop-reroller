"""Exercise Windows safeguards with a fake desktop and no real input."""
from contextlib import nullcontext
import ctypes
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import Mock, patch

try:
    import numpy as np
    import windows_backend
    from shop_vision import prepared_template, scan
except ModuleNotFoundError:
    np = None


def paint_buy_rows(frame, centers):
    h, w = frame.shape[:2]
    for center in centers:
        frame[round(h*(center-.03)):round(h*(center+.03)),
              round(w*.83):round(w*.97)] = (20, 70, 10)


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
    can_activate = True

    def __init__(self):
        self.events = []
        self.activation_requests = []

    def find_game(self):
        return 42

    def identity(self, hwnd):
        return self.owner

    def client_region(self, hwnd):
        return self.region

    def foreground(self, hwnd):
        return self.active

    def activate(self, hwnd):
        self.activation_requests.append(hwnd)
        if self.can_activate:
            self.active = True

    def overlapping_window(self, hwnd, region):
        return None if self.clear else "class TestOverlay, PID 321, bounds (-1000, 100, -800, 300)"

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
        return len(events)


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
        self.api.active = False
        measured = self.setup_game()
        self.assertEqual(self.api.activation_requests, [42])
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

    @unittest.skipUnless(sys.platform == "win32", "requires Windows GDI")
    def test_native_capture_returns_independent_bgr_frames(self):
        with windows_backend.Win32().region_capture((0, 0, 64, 48)) as grab:
            first = grab()
            second = grab()
        self.assertEqual(first.shape, (48, 64, 3))
        self.assertEqual(first.dtype, np.uint8)
        self.assertFalse(np.shares_memory(first, second))

    def test_capture_session_reuses_buffer_and_falls_back_on_blank(self):
        frame = self.api.capture(self.api.region)
        grab = Mock(side_effect=[frame, frame, np.zeros_like(frame)])
        self.api.region_capture = Mock(return_value=nullcontext(grab))
        with patch.object(self.api, "capture", wraps=self.api.capture) as fallback:
            with self.backend._capture_session():
                region = self.setup_game()
                self.setup_game()
                self.api.region_capture.assert_called_once_with(region)
                fallback.assert_not_called()
                np.testing.assert_array_equal(self.backend.capture_frame(region), frame)
                self.backend.capture_frame(region)
                self.assertEqual(fallback.call_count, 2)
                self.assertEqual(grab.call_count, 3)
        self.assertIsNone(self.backend._grab)

    def test_capture_failure_uses_guarded_fallback(self):
        self.api.region_capture = Mock(return_value=nullcontext(Mock(side_effect=RuntimeError("BitBlt"))))
        with self.backend._capture_session(), patch.object(
                self.api, "capture", wraps=self.api.capture) as fallback:
            self.setup_game()
            fallback.assert_called_once_with(self.api.region)
            self.api.blank = True
            with self.assertRaisesRegex(RuntimeError, "blank"):
                self.backend.capture_frame(self.api.region)

    def test_focus_loss_during_native_capture_never_uses_fallback(self):
        frame = self.api.capture(self.api.region)

        def grab():
            self.api.active = False
            return frame

        self.api.region_capture = Mock(return_value=nullcontext(grab))
        with self.backend._capture_session(), patch.object(self.api, "capture") as fallback:
            with self.assertRaisesRegex(RuntimeError, "foreground"):
                self.setup_game()
            fallback.assert_not_called()
        self.assertIsNone(self.backend._grab)

    def test_focus_denied_stops_before_capture_or_input(self):
        self.api.active = False
        self.api.can_activate = False
        with patch("windows_backend.HANDOFF_SECONDS", 0), patch(
                "windows_backend.time.sleep"), patch.object(self.api, "capture") as capture:
            with self.assertRaisesRegex(RuntimeError, "foreground"):
                self.setup_game()
        capture.assert_not_called()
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
            ("clear", False, "overlaps.*TestOverlay.*321"),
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
        self.assertEqual(self.api.events[-3:], [self.point, (0x2,), (0x4,)])

    def test_native_overlap_uses_visible_desktop_bounds(self):
        api = windows_backend.Win32.__new__(windows_backend.Win32)
        api.user = Mock()
        api.dwm = Mock()
        api.user.GetWindow.side_effect = lambda hwnd, _: 99 if hwnd == 42 else 0
        api.user.IsWindowVisible.return_value = True
        api.user.IsIconic.return_value = False
        api.user.GetLayeredWindowAttributes.return_value = False
        api.cloaked = Mock(return_value=False)
        api.identity = Mock(return_value=(20, 321))
        region = (-1024, 0, 1024, 576)

        def frame(left, result=0):
            def write_bounds(hwnd, attr, rect_ptr, size):
                self.assertEqual(attr, windows_backend.DWMWA_EXTENDED_FRAME_BOUNDS)
                rect = rect_ptr._obj
                rect.left, rect.top, rect.right, rect.bottom = left, 20, 500, 200
                return result
            return write_bounds

        # The visible frame abuts the game but its invisible resize border overlaps.
        api.dwm.DwmGetWindowAttribute.side_effect = frame(0)
        self.assertIsNone(api.overlapping_window(42, region))
        api.user.GetWindowRect.assert_not_called()

        api.dwm.DwmGetWindowAttribute.side_effect = frame(-2)
        self.assertIn("PID 321", api.overlapping_window(42, region))

        # With no DWM metadata, the safety check still uses the legacy rectangle.
        api.dwm.DwmGetWindowAttribute.side_effect = frame(0, result=1)

        def legacy(hwnd, rect_ptr):
            rect_ptr._obj.left, rect_ptr._obj.top = -8, 20
            rect_ptr._obj.right, rect_ptr._obj.bottom = 500, 200
            return True

        api.user.GetWindowRect.side_effect = legacy
        self.assertIn("(-8, 20, 500, 200)", api.overlapping_window(42, region))
        api.user.GetWindowRect.side_effect = None
        api.user.GetWindowRect.return_value = False
        self.assertIn("bounds unavailable", api.overlapping_window(42, region))

    def test_overlap_skips_only_windows_with_confirmed_zero_opacity(self):
        api = windows_backend.Win32.__new__(windows_backend.Win32)
        api.user = Mock()
        api.user.GetWindow.side_effect = lambda hwnd, _: 99 if hwnd == 42 else 0
        api.user.IsWindowVisible.return_value = True
        api.user.IsIconic.return_value = False
        api.cloaked = Mock(return_value=False)
        api.identity = Mock(return_value=(20, 321))
        api.visible_bounds = Mock(return_value=windows_backend.wt.RECT(0, 0, 100, 100))

        def attributes(success, flags, alpha):
            def query(hwnd, color, alpha_out, flags_out):
                alpha_out._obj.value = alpha
                flags_out._obj.value = flags
                return success
            return query

        for success, flags, alpha, expected_clear in [
                (True, windows_backend.LWA_ALPHA, 0, True),
                (True, windows_backend.LWA_ALPHA, 1, False),
                (True, 1, 0, False),  # Color key alone does not prove transparency.
                (False, windows_backend.LWA_ALPHA, 0, False)]:
            with self.subTest(success=success, flags=flags, alpha=alpha):
                api.user.GetLayeredWindowAttributes.side_effect = attributes(success, flags, alpha)
                blocker = api.overlapping_window(42, (0, 0, 100, 100))
                self.assertEqual(blocker is None, expected_clear)

    def test_native_cursor_errors_identify_the_failing_operation(self):
        api = windows_backend.Win32.__new__(windows_backend.Win32)
        api.user = Mock()
        api.user.GetCursorPos.return_value = False
        api.user.SetCursorPos.return_value = False
        with patch.object(ctypes, "get_last_error", return_value=5, create=True), patch.object(
                ctypes, "WinError", return_value=PermissionError("[WinError 5] Access is denied"),
                create=True):
            with self.assertRaisesRegex(RuntimeError, r"GetCursorPos.*WinError 5"):
                api.cursor()
            with self.assertRaisesRegex(RuntimeError, r"SetCursorPos.*WinError 5"):
                api.move((10, 20))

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

    def test_click_holds_button_across_frames(self):
        self.setup_game()

        def sleep(seconds):
            if seconds == windows_backend.BUTTON_HOLD:
                self.assertEqual(self.api.events, [self.point, (0x2,)])

        with patch("windows_backend.time.sleep", side_effect=sleep) as delay:
            self.click()
        self.assertIn(unittest.mock.call(windows_backend.BUTTON_HOLD), delay.call_args_list)
        self.assertEqual(self.api.events, [self.point, (0x2,), (0x4,)])

    def test_click_releases_button_when_cancelled_while_held(self):
        self.setup_game()

        def stop():
            if (0x2,) in self.api.events:
                raise InterruptedError("user stopped")

        with patch("windows_backend.time.sleep"):
            with self.assertRaises(InterruptedError):
                self.backend.click(self.point, stop)
        self.assertEqual(self.api.events, [self.point, (0x2,), (0x4,)])

    def test_drag_releases_button_on_cancellation(self):
        self.setup_game()

        def stop():
            if (0x2,) in self.api.events:
                raise InterruptedError("user stopped")

        with patch("windows_backend.time.sleep"):
            with self.assertRaises(InterruptedError):
                self.backend.drag(self.point, (-800, 500), stop)
        self.assertEqual(self.api.events, [self.point, (0x2,), (0x4,)])

    def test_scroll_settle_samples_during_delay_and_checks_late_motion(self):
        from secret_shop_gui import Runner

        still = np.random.default_rng(42).integers(0, 256, (60, 100, 3), dtype=np.uint8)
        moved = np.roll(still, -20, axis=0)
        clock = [0.0]

        def advance(seconds):
            clock[0] += seconds

        with TemporaryDirectory() as directory, patch(
                "secret_shop_gui.run_history_dir", return_value=Path(directory)), patch(
                "secret_shop_gui.time.monotonic", side_effect=lambda: clock[0]):
            runner = Runner({"region": (0, 0, 100, 60), "live": True, "delay": .35},
                            lambda _: None, threading.Event(), lambda _: None,
                            backend=self.backend)
            runner.pause = advance
            # An ignored drag can leave a perfectly still top view well past the delay.
            runner.raw = Mock(side_effect=[still] * 9 + [moved] * 3)
            with patch.object(self.backend, "drag"):
                runner.scroll(True)
            self.assertEqual(runner.raw.call_count, 12)
            self.assertTrue(runner.shop_still)

            for distance in (0, -4, 20):
                with self.subTest(distance=distance), patch.object(self.backend, "drag"):
                    runner.raw = Mock(side_effect=[still] + [np.roll(still, distance, axis=0)] * 50)
                    with self.assertRaisesRegex(RuntimeError, "after-scroll"):
                        runner.scroll(True)
                    self.assertFalse(runner.shop_still)

    def test_ready_shop_reuses_one_frame_and_rechecks_without_another_click(self):
        from secret_shop_gui import Runner

        settings = {"region": self.api.region, "items": {"friendship"}, "live": True,
                    "threshold": .9, "scales": (1.5,), "delay": .20, "detailed": False,
                    "min_change": 8, "limit_mode": "refreshes", "limit_value": 1}
        before = self.api.capture(self.api.region)
        dialog = np.full_like(before, 40)
        shop = before.copy()
        shop[:, 520:690] = 125
        paint_buy_rows(shop, (.229, .430, .631, .832))
        stale = before.copy()
        stale[:, 520:690] = 90
        paint_buy_rows(stale, (.127, .329, .530, .731, .932))
        clock = [0.0]
        clicks = []

        def advance(seconds):
            clock[0] += seconds

        def click(point, check):
            clicks.append(clock[0])

        with TemporaryDirectory() as directory, patch(
                "secret_shop_gui.run_history_dir", return_value=Path(directory)), patch(
                "secret_shop_gui.time.monotonic", side_effect=lambda: clock[0]), patch.object(
                self.backend, "click", side_effect=click), patch.object(
                self.backend, "capture_frame", side_effect=[
                    before, dialog, dialog, dialog, stale, stale, stale,
                    shop, shop, shop, shop]) as capture:
            runner = Runner(settings, lambda _: None, threading.Event(), lambda _: None,
                            backend=self.backend)
            runner.pause = advance
            runner.shop_still = True
            runner.shop_details.append({})
            runner.icon_column = Mock(wraps=runner.icon_column)
            runner.refresh()
            self.assertEqual(runner.icon_column.call_count, 4)  # Original and three top frames.
            timings = runner.shop_details[-1]["refresh_timing_ms"]
            self.assertEqual(timings, {"prepare": 0, "open_dialog": 200, "confirm_to_shop": 470})
            self.assertTrue(runner.shop_still)
            self.assertEqual(capture.call_count, 10)
            self.assertEqual(runner.counts["refreshes"], 1)
            self.assertEqual(len(clicks), 2)
            self.assertGreaterEqual(clicks[1] - clicks[0], settings["delay"])
            self.assertLess(clicks[1] - clicks[0], .30)
            runner.shop_half("top")
            self.assertEqual(capture.call_count, 11)
            self.assertEqual(runner.frames_captured, 11)
            self.assertEqual(len(clicks), 2)

    def test_recognizes_bottom_when_item_art_changes_during_drag(self):
        from secret_shop_gui import Runner

        for w, h in ((1192, 670), (1280, 720)):
            with self.subTest(width=w):
                top = np.zeros((h, w, 3), dtype=np.uint8)
                bottom = top.copy()
                paint_buy_rows(top, (.229, .430, .631, .832))
                paint_buy_rows(bottom, (.127, .329, .530, .731, .932))
                self.assertEqual(Runner.shop_position(top), "top")
                self.assertEqual(Runner.shop_position(bottom), "bottom")
                self.assertFalse(Runner.scrolled_down(top, bottom))
                with TemporaryDirectory() as directory, patch(
                        "secret_shop_gui.run_history_dir", return_value=Path(directory)):
                    runner = Runner({"region": (0, 0, w, h), "live": True},
                                    lambda _: None, threading.Event(), lambda _: None,
                                    backend=self.backend)
                    runner.raw = Mock(return_value=bottom)
                    runner.pause = Mock()
                    runner.wait_for_shop_still("after-scroll", before_drag=top)
                    self.assertTrue(runner.shop_still)

    def test_vanishing_friendship_offer_restarts_top_scan_before_input(self):
        from secret_shop_gui import Runner

        settings = {"region": self.api.region, "live": True, "items": {"friendship"},
                    "threshold": .9, "scales": (1.5,), "detailed": False}
        old = self.api.capture(self.api.region)
        icon = prepared_template("fb.png", 1.5)
        height, width = icon.shape[:2]
        old[454:454+height, 552:552+width] = icon
        new = self.api.capture(self.api.region)
        with TemporaryDirectory() as directory, patch(
                "secret_shop_gui.run_history_dir", return_value=Path(directory)), patch.object(
                self.backend, "capture_frame", return_value=new) as capture:
            runner = Runner(settings, lambda _: None, threading.Event(), lambda _: None,
                            backend=self.backend)
            runner.pause = Mock()
            runner.latest_frame = old
            runner.shop_still = True
            runner.shop_half("top")
            self.assertEqual(capture.call_count, 5)
            self.assertEqual(self.api.events, [])
            self.assertEqual(runner.shop_events, [])

    def test_missed_refresh_retries_only_the_opener_on_unchanged_bottom(self):
        from secret_shop_gui import Runner, TransitionTimeout

        bottom = self.api.capture(self.api.region)
        paint_buy_rows(bottom, (.127, .329, .530, .731, .932))
        changed = bottom.copy()
        changed[:, 520:690] = 180
        dialog = np.full_like(bottom, 40)
        settings = {"region": self.api.region, "live": True, "min_change": 8,
                    "limit_mode": "refreshes", "limit_value": 1, "detailed": False}
        for score, last, twice, expected in [
                (5.6, bottom, False, 3), (5.6, bottom, True, 2),
                (5.6, changed, False, 1), (5.6, dialog, False, 1), (8, bottom, False, 1)]:
            with self.subTest(score=score, expected=expected), TemporaryDirectory() as directory, patch(
                    "secret_shop_gui.run_history_dir", return_value=Path(directory)):
                runner = Runner(settings, lambda _: None, threading.Event(), lambda _: None,
                                backend=self.backend)
                runner.shop_still = True
                runner.pause = Mock()
                runner.click = Mock()
                runner.raw = Mock(side_effect=[bottom, bottom, last])
                missed = TransitionTimeout("refresh-dialog", 2.5, score)
                runner.wait_for_change = Mock(side_effect=[missed, missed if twice else dialog, changed])
                if expected == 3:
                    runner.refresh()
                    first, retry, confirm = runner.click.call_args_list
                    self.assertEqual(first, retry)
                    self.assertNotEqual(first, confirm)
                    self.assertEqual(runner.counts["refreshes"], 1)
                else:
                    with self.assertRaises(TransitionTimeout):
                        runner.refresh()
                    self.assertEqual(runner.counts["refreshes"], 0)
                self.assertEqual(runner.click.call_count, expected)

    def test_unchanged_shop_after_confirmation_never_retries_refresh(self):
        from secret_shop_gui import Runner, TransitionTimeout

        shop = np.full((60, 100, 3), 100, dtype=np.uint8)
        dialog = np.full_like(shop, 40)
        settings = {"region": (0, 0, 100, 60), "live": True, "delay": .20, "min_change": 8,
                    "limit_mode": "refreshes", "limit_value": 1, "detailed": False}
        clock = [0.0]

        def advance(seconds):
            clock[0] += seconds

        with TemporaryDirectory() as directory, patch(
                "secret_shop_gui.run_history_dir", return_value=Path(directory)), patch(
                "secret_shop_gui.time.monotonic", side_effect=lambda: clock[0]), patch.object(
                self.backend, "click") as click:
            runner = Runner(settings, lambda _: None, threading.Event(), lambda _: None,
                            backend=self.backend)
            runner.pause = advance
            runner.shop_still = True
            runner.raw = Mock(side_effect=[shop] + [dialog] * 3 + [shop] * 60)
            with self.assertRaisesRegex(TransitionTimeout, "after-refresh"):
                runner.refresh()
            self.assertEqual(click.call_count, 2)
            self.assertFalse(runner.shop_still)
            self.assertEqual(runner.counts["refreshes"], 0)

    def test_missed_second_buy_recovers_once_without_replaying_first_purchase(self):
        from secret_shop_gui import Runner

        shop = self.api.capture(self.api.region)
        shop[260:380, 530:660] = shop[100:220, 530:660]
        shop[100:220, 530:660] = 0
        friend = prepared_template("fb.png", 1.5)
        height, width = friend.shape[:2]
        shop[100:100+height, 540:540+width] = friend
        shop[:, 1160:1240] = 255
        settings = {"region": self.api.region, "items": {"covenant", "friendship"},
                    "live": True, "threshold": .9, "scales": (1.5,), "delay": .35,
                    "detailed": False, "min_change": 8}
        clicks = []
        first, second, confirm = (-128, 181), (-128, 341), (-576, 524)
        clock = [0.0]

        def capture(region):
            if len(clicks) in (1, 4):
                return np.full_like(shop, 45)
            return shop.copy()

        def click(point, check):
            clicks.append(point)
            if len(clicks) in (2, 5):
                row = 161 if len(clicks) == 2 else 321
                shop[row-20:row+20, 1080:1240] = 120

        with TemporaryDirectory() as directory, patch(
                "secret_shop_gui.run_history_dir", return_value=Path(directory)), patch(
                "secret_shop_gui.time.monotonic", side_effect=lambda: clock[0]), patch.object(
                self.backend, "capture_frame", side_effect=capture), patch.object(
                self.backend, "click", side_effect=click):
            runner = Runner(settings, lambda _: None, threading.Event(), lambda _: None,
                            backend=self.backend)
            def advance(seconds):
                clock[0] += seconds
            runner.pause = advance
            runner.intervene = Mock(side_effect=AssertionError("Unexpected manual pause"))
            runner.shop_half("top")

        self.assertEqual(clicks, [first, confirm, second, second, confirm])
        self.assertEqual(runner.counts, {"friendship": 1, "covenant": 1, "mystic": 0, "refreshes": 0})
        self.assertEqual([e["outcome"] for e in runner.shop_events], ["purchased", "purchased"])

    def test_missed_buy_refuses_unsafe_or_repeated_retries(self):
        from secret_shop_gui import Runner, TransitionTimeout

        frame = self.api.capture(self.api.region)
        frame[:, 1160:1240] = 255
        hit = {"item": "covenant", "x": 540, "y": 100, "desktop_y": 120, "confidence": .95}
        settings = {"region": self.api.region, "live": True, "min_change": 8, "detailed": False}
        good = {"frame": frame, "hits": [hit]}
        sold = frame.copy()
        sold[:, 1160:1240] = 120
        for case in ("sold", "moved", "dialog", "pause", "capture", "twice"):
            with self.subTest(case=case), TemporaryDirectory() as directory, patch(
                    "secret_shop_gui.run_history_dir", return_value=Path(directory)):
                runner = Runner(settings, lambda _: None, threading.Event(), lambda _: None,
                                backend=self.backend)
                runner.pause = Mock()
                runner.click = Mock()
                runner.wait_for_change = Mock(side_effect=TransitionTimeout(
                    "dialog-top-covenant", 2.5, 12 if case == "dialog" else 4))
                last = good
                if case == "sold":
                    last = {"frame": sold, "hits": [hit]}
                if case == "moved":
                    last = {"frame": frame, "hits": [dict(hit, y=260)]}
                if case == "pause":
                    runner.pause_requested.set()
                if case == "capture":
                    last = RuntimeError("focus lost")
                runner.screen = Mock(side_effect=[good, last])
                with self.assertRaises(RuntimeError):
                    runner.purchase(hit, "top", frame)
                self.assertEqual(runner.click.call_count, 2 if case == "twice" else 1)
                self.assertEqual(sum(runner.counts.values()), 0)

    def test_refresh_reuses_settle_check_until_game_input(self):
        from secret_shop_gui import Runner

        frame = np.zeros((60, 100, 3), dtype=np.uint8)
        with TemporaryDirectory() as directory, patch(
                "secret_shop_gui.run_history_dir", return_value=Path(directory)):
            runner = Runner({"region": (0, 0, 100, 60), "live": True, "delay": .35,
                             "limit_mode": "refreshes", "limit_value": 2, "detailed": False},
                            lambda _: None, threading.Event(), lambda _: None,
                            backend=self.backend)
            runner.shop_still = True
            runner.pause = Mock()
            runner.raw = Mock(return_value=frame)
            settled = frame.copy()
            runner.wait_for_shop_still = Mock(return_value=settled)
            runner.wait_for_change = Mock(return_value=frame)
            with patch.object(self.backend, "click"):
                runner.refresh()
                runner.wait_for_shop_still.assert_not_called()
                self.assertFalse(runner.shop_still)
                runner.refresh()

        runner.wait_for_shop_still.assert_called_once_with("before-refresh")
        runner.raw.assert_called_once_with("before-refresh")
        self.assertIs(runner.wait_for_change.call_args_list[0].args[0], frame)
        self.assertIs(runner.wait_for_change.call_args_list[2].args[0], settled)
        self.assertEqual(runner.counts["refreshes"], 2)

    def test_refresh_waits_for_stable_dialog_and_reopened_shop(self):
        from secret_shop_gui import Runner

        before = np.full((60, 100, 3), 100, dtype=np.uint8)
        transient = np.full_like(before, 120)
        dialog = np.full_like(before, 40)
        reopening = np.full_like(before, 65)
        shop = before.copy()
        shop[25:45, 40:70] = 160
        paint_buy_rows(shop, (.229, .430, .631, .832))
        with TemporaryDirectory() as directory, patch(
                "secret_shop_gui.run_history_dir", return_value=Path(directory)):
            runner = Runner({"region": (0, 0, 100, 60), "live": True,
                             "limit_mode": "refreshes", "limit_value": 1, "min_change": 8},
                            lambda _: None, threading.Event(), lambda _: None,
                            backend=self.backend)
            runner.save_frame = Mock()
            runner.wait_for_shop_still = Mock(return_value=None)
            runner.pause = Mock()
            runner.latest_frame = dialog  # A stale frame must not become the baseline.
            runner.raw = Mock(side_effect=[
                before, transient, before, dialog, dialog, dialog,
                reopening, reopening, reopening, shop, shop, shop,
            ])

            def click(point):
                count = 1 if point == (20, 54) else 6
                self.assertEqual(runner.raw.call_count, count)

            runner.click = Mock(side_effect=click)
            runner.refresh()

        self.assertEqual(runner.click.call_count, 2)
        self.assertEqual(runner.raw.call_count, 12)
        self.assertEqual(runner.counts["refreshes"], 1)
        runner.wait_for_shop_still.assert_called_once_with("before-refresh")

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
