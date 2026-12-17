"""Windows 11 client measurement, foreground capture, and guarded mouse input."""
import ctypes as ct
from ctypes import wintypes as wt
from contextlib import ExitStack, contextmanager
import struct
import time

import cv2
import numpy as np

from session_history import state_dir


WINDOW_TITLE = "epic seven"
HANDOFF_SECONDS = 10
SW_RESTORE = 9
# Keep down/up on separate game frames and preserve all verified drag points.
POINTER_SETTLE = .035
BUTTON_HOLD = .065
DRAG_STEP_DELAY = .020
VK_LBUTTON = 0x01
VK_ESCAPE = 0x1B
PMV2 = -4
LEFT_DOWN = 0x0002
LEFT_UP = 0x0004
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
LWA_ALPHA = 0x00000002


class MonitorInfo(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("monitor", wt.RECT),
                ("work", wt.RECT), ("flags", wt.DWORD)]


class MouseInput(ct.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("data", wt.DWORD),
                ("flags", wt.DWORD), ("time", wt.DWORD),
                ("extra", ct.c_size_t)]


class Input(ct.Structure):
    # MOUSEINPUT is the largest member of the native INPUT union.
    _fields_ = [("type", wt.DWORD), ("mouse", MouseInput)]


def use_physical_pixels():
    """Set DPI awareness before importing Tk or measuring desktop geometry."""
    user = ct.WinDLL("user32", use_last_error=True)
    user.SetProcessDpiAwarenessContext.argtypes = (ct.c_void_p,)
    user.GetThreadDpiAwarenessContext.restype = ct.c_void_p
    user.AreDpiAwarenessContextsEqual.argtypes = (ct.c_void_p, ct.c_void_p)
    if not user.SetProcessDpiAwarenessContext(PMV2):
        if not user.AreDpiAwarenessContextsEqual(user.GetThreadDpiAwarenessContext(), PMV2):
            raise RuntimeError("E7 Shop Reroller requires per-monitor V2 DPI awareness")


def _windows_error(operation):
    error = ct.WinError(ct.get_last_error())
    return RuntimeError(f"{operation} failed: {error}")


def _overlaps(rect, region):
    x, y, w, h = region
    return (max(rect.left, x) < min(rect.right, x + w) and
            max(rect.top, y) < min(rect.bottom, y + h))


class Win32:
    def __init__(self):
        self.user = ct.WinDLL("user32", use_last_error=True)
        self.dwm = ct.WinDLL("dwmapi", use_last_error=True)
        self.enum_callback = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        self._bind(self.dwm, "DwmGetWindowAttribute", wt.LONG,
                   wt.HWND, wt.DWORD, ct.c_void_p, wt.DWORD)
        signatures = (
            ("EnumWindows", wt.BOOL, self.enum_callback, wt.LPARAM),
            ("IsWindowVisible", wt.BOOL, wt.HWND),
            ("IsIconic", wt.BOOL, wt.HWND),
            ("GetWindowTextW", ct.c_int, wt.HWND, wt.LPWSTR, ct.c_int),
            ("GetClassNameW", ct.c_int, wt.HWND, wt.LPWSTR, ct.c_int),
            ("GetWindowThreadProcessId", wt.DWORD, wt.HWND, ct.POINTER(wt.DWORD)),
            ("GetClientRect", wt.BOOL, wt.HWND, ct.POINTER(wt.RECT)),
            ("ClientToScreen", wt.BOOL, wt.HWND, ct.POINTER(wt.POINT)),
            ("MonitorFromWindow", wt.HANDLE, wt.HWND, wt.DWORD),
            ("GetMonitorInfoW", wt.BOOL, wt.HANDLE, ct.POINTER(MonitorInfo)),
            ("GetForegroundWindow", wt.HWND),
            ("SetForegroundWindow", wt.BOOL, wt.HWND),
            ("ShowWindowAsync", wt.BOOL, wt.HWND, ct.c_int),
            ("GetWindow", wt.HWND, wt.HWND, wt.UINT),
            ("GetWindowRect", wt.BOOL, wt.HWND, ct.POINTER(wt.RECT)),
            ("GetLayeredWindowAttributes", wt.BOOL, wt.HWND,
             ct.POINTER(wt.DWORD), ct.POINTER(wt.BYTE), ct.POINTER(wt.DWORD)),
            ("WindowFromPoint", wt.HWND, wt.POINT),
            ("GetAncestor", wt.HWND, wt.HWND, wt.UINT),
            ("GetCursorPos", wt.BOOL, ct.POINTER(wt.POINT)),
            ("SetCursorPos", wt.BOOL, ct.c_int, ct.c_int),
            ("GetAsyncKeyState", wt.SHORT, ct.c_int),
            ("SendInput", wt.UINT, wt.UINT, ct.POINTER(Input), ct.c_int),
            ("GetThreadDpiAwarenessContext", ct.c_void_p),
            ("AreDpiAwarenessContextsEqual", wt.BOOL, ct.c_void_p, ct.c_void_p),
        )
        for name, result, *args in signatures:
            self._bind(self.user, name, result, *args)

    @staticmethod
    def _bind(dll, name, result, *args):
        function = getattr(dll, name)
        function.argtypes = args
        function.restype = result

    def title(self, hwnd):
        title = ct.create_unicode_buffer(512)
        self.user.GetWindowTextW(hwnd, title, len(title))
        return title.value.strip().casefold()

    def identity(self, hwnd):
        pid = wt.DWORD()
        thread = self.user.GetWindowThreadProcessId(hwnd, ct.byref(pid))
        return thread, pid.value

    def find_game(self):
        found = []

        @self.enum_callback
        def visit(hwnd, _):
            if self.user.IsWindowVisible(hwnd) and self.title(hwnd) == WINDOW_TITLE:
                found.append(hwnd)
            return True

        if not self.user.EnumWindows(visit, 0):
            raise _windows_error("EnumWindows")
        if len(found) != 1:
            raise RuntimeError(f"Expected one Epic Seven window, found {len(found)}")
        return found[0]

    def cloaked(self, hwnd):
        value = wt.DWORD()
        if self.dwm.DwmGetWindowAttribute(
                hwnd, DWMWA_CLOAKED, ct.byref(value), ct.sizeof(value)) != 0:
            return False
        return bool(value.value)

    def client_region(self, hwnd):
        if not self.user.AreDpiAwarenessContextsEqual(
                self.user.GetThreadDpiAwarenessContext(), PMV2):
            raise RuntimeError("Window measurements require per-monitor V2 DPI awareness")
        if (self.title(hwnd) != WINDOW_TITLE or not self.user.IsWindowVisible(hwnd) or
                self.user.IsIconic(hwnd) or self.cloaked(hwnd)):
            raise RuntimeError("Epic Seven is closed, minimized, or hidden")
        rect, origin = wt.RECT(), wt.POINT()
        if not self.user.GetClientRect(hwnd, ct.byref(rect)):
            raise _windows_error("GetClientRect")
        if not self.user.ClientToScreen(hwnd, ct.byref(origin)):
            raise _windows_error("ClientToScreen")
        w, h = rect.right, rect.bottom
        # A desktop crop crossing monitors can include off-screen pixels.
        info = MonitorInfo(size=ct.sizeof(MonitorInfo))
        monitor = self.user.MonitorFromWindow(hwnd, 0)
        if not monitor or not self.user.GetMonitorInfoW(monitor, ct.byref(info)):
            raise RuntimeError("Epic Seven must be entirely on one monitor")
        bounds = info.monitor
        if not (bounds.left <= origin.x <= bounds.right - w and
                bounds.top <= origin.y <= bounds.bottom - h):
            raise RuntimeError("Epic Seven must be entirely on one monitor")
        return origin.x, origin.y, w, h

    def foreground(self, hwnd):
        return self.user.GetForegroundWindow() == hwnd and not self.user.IsIconic(hwnd)

    def activate(self, hwnd):
        if self.user.IsIconic(hwnd):
            self.user.ShowWindowAsync(hwnd, SW_RESTORE)
        self.user.SetForegroundWindow(hwnd)

    def visible_bounds(self, hwnd):
        rect = wt.RECT()
        # DWM returns physical pixels and excludes the invisible resize frame.
        if self.dwm.DwmGetWindowAttribute(
                hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ct.byref(rect), ct.sizeof(rect)) == 0:
            return rect
        if self.user.GetWindowRect(hwnd, ct.byref(rect)):
            return rect
        return None

    def fully_transparent(self, hwnd):
        """Trust only explicit window-wide zero opacity reported by Windows."""
        alpha = wt.BYTE()
        flags = wt.DWORD()
        return (bool(self.user.GetLayeredWindowAttributes(
                    hwnd, None, ct.byref(alpha), ct.byref(flags)))
                and bool(flags.value & LWA_ALPHA) and alpha.value == 0)

    def overlapping_window(self, hwnd, region):
        # GW_HWNDPREV walks windows above the target in Z order.
        seen = {hwnd}
        while other := self.user.GetWindow(hwnd, 3):
            if other in seen:
                return "could not verify Windows window order"
            seen.add(other)
            hwnd = other
            if (not self.user.IsWindowVisible(other) or self.user.IsIconic(other)
                    or self.cloaked(other)):
                continue
            rect = self.visible_bounds(other)
            if rect is not None and not _overlaps(rect, region):
                continue
            if self.fully_transparent(other):
                continue
            name = ct.create_unicode_buffer(256)
            self.user.GetClassNameW(other, name, len(name))
            _, pid = self.identity(other)
            bounds = (rect.left, rect.top, rect.right, rect.bottom) if rect is not None else "unavailable"
            return f"class {name.value or 'unknown'}, PID {pid}, bounds {bounds}"
        return None

    @contextmanager
    def region_capture(self, region):
        """Reuse one top-down DIB on the run thread, even on negative-origin monitors."""
        x, y, width, height = region
        gdi = ct.WinDLL("gdi32", use_last_error=True)
        handle, integer = wt.HANDLE, ct.c_int
        self._bind(self.user, "GetDC", handle, wt.HWND)
        self._bind(self.user, "ReleaseDC", integer, wt.HWND, handle)
        self._bind(gdi, "CreateCompatibleDC", handle, handle)
        self._bind(gdi, "DeleteDC", wt.BOOL, handle)
        self._bind(gdi, "CreateDIBSection", handle, handle, ct.c_void_p, wt.UINT,
                   ct.POINTER(ct.c_void_p), handle, wt.DWORD)
        self._bind(gdi, "SelectObject", handle, handle, handle)
        self._bind(gdi, "DeleteObject", wt.BOOL, handle)
        self._bind(gdi, "BitBlt", wt.BOOL, handle, integer, integer, integer, integer,
                   handle, integer, integer, wt.DWORD)
        self._bind(gdi, "GdiFlush", wt.BOOL)
        with ExitStack() as resources:
            screen = self.user.GetDC(None)
            if not screen:
                raise _windows_error("GetDC")
            resources.callback(self.user.ReleaseDC, None, screen)
            memory = gdi.CreateCompatibleDC(screen)
            if not memory:
                raise _windows_error("CreateCompatibleDC")
            resources.callback(gdi.DeleteDC, memory)
            # BITMAPINFOHEADER: negative height gives scan lines in display order.
            header = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
            bits = ct.c_void_p()
            bitmap = gdi.CreateDIBSection(screen, header, 0, ct.byref(bits), None, 0)
            if not bitmap:
                raise _windows_error("CreateDIBSection")
            resources.callback(gdi.DeleteObject, bitmap)
            original = gdi.SelectObject(memory, bitmap)
            if not original:
                raise _windows_error("SelectObject")
            resources.callback(gdi.SelectObject, memory, original)
            buffer = (ct.c_ubyte * (width * height * 4)).from_address(bits.value)
            pixels = np.ctypeslib.as_array(buffer).reshape(height, width, 4)

            def grab():
                # SRCCOPY | CAPTUREBLT includes layered windows like ImageGrab.
                if not gdi.BitBlt(memory, 0, 0, width, height, screen, x, y, 0x40CC0020):
                    raise _windows_error("BitBlt")
                if not gdi.GdiFlush():
                    raise _windows_error("GdiFlush")
                # Each comparison needs its own snapshot after the next BitBlt.
                return cv2.cvtColor(pixels, cv2.COLOR_BGRA2BGR)

            yield grab

    def capture(self, region):
        from PIL import ImageGrab
        x, y, w, h = region
        try:
            image = ImageGrab.grab((x, y, x + w, y + h), all_screens=True,
                                   include_layered_windows=True)
        except OSError as error:
            raise RuntimeError(f"Windows screen capture failed: {error}") from error
        return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)

    def owns_point(self, hwnd, point):
        target = self.user.WindowFromPoint(wt.POINT(*point))
        return bool(target and self.user.GetAncestor(target, 2) == hwnd)  # GA_ROOT

    def cursor(self):
        point = wt.POINT()
        if not self.user.GetCursorPos(ct.byref(point)):
            raise _windows_error("GetCursorPos")
        return point.x, point.y

    def move(self, point):
        if not self.user.SetCursorPos(*point):
            raise _windows_error("SetCursorPos")

    def key_down(self, key):
        return bool(self.user.GetAsyncKeyState(key) & 0x8000)

    def buttons(self, *flags):
        events = (Input * len(flags))(*(Input(0, MouseInput(flags=flag)) for flag in flags))
        return self.user.SendInput(len(events), events, ct.sizeof(Input))


class WindowsBackend:
    label = "Windows 11"
    supports_stream = False
    measured_geometry = True
    require_settle = True
    stop_hint = "Epic Seven will be brought forward. Hold Esc to stop."

    def __init__(self, api=None):
        self.api = Win32() if api is None else api
        self.hwnd = None
        self.identity = None
        self.region = None
        self._capture_stack = None
        self._grab = None

    @contextmanager
    def _capture_session(self):
        with ExitStack() as stack:
            self._capture_stack = stack
            try:
                yield
            finally:
                self._grab = None
                self._capture_stack = None

    def _fallback(self, error):
        self._grab = None
        self._capture_stack.close()
        self._log(f"Using standard Windows capture for this run ({error})")

    def setup_window(self, region, stop_check, log):
        stop_check()
        if self.hwnd is None:
            self.hwnd = self.api.find_game()
            self.identity = self.api.identity(self.hwnd)
        self._focus_window(stop_check, log)
        measured = self.api.client_region(self.hwnd)
        if self.region is not None and measured != self.region:
            raise RuntimeError("Epic Seven moved or changed size; start a new session")
        _, _, width, height = measured
        if width < 960 or height < 540 or abs(width * 9 / (height * 16) - 1) > .02:
            raise RuntimeError("Use a 16:9 Epic Seven window of at least 960×540")
        stop_check()
        if self._capture_stack is not None and self.region is None and hasattr(self.api, "region_capture"):
            self._log = log
            try:
                self._grab = self._capture_stack.enter_context(self.api.region_capture(measured))
            except (AttributeError, OSError, RuntimeError) as error:
                self._fallback(error)
        self.capture_frame(measured)
        self.region = measured
        log(f"Verified Epic Seven client pixels {measured}")
        return measured

    def _focus_window(self, stop_check, log):
        self._verify_identity()
        if self.api.foreground(self.hwnd):
            return
        # The caller is usually the foreground app after Start, Test, or Resume.
        # Allow an asynchronously restored window time to become active.
        for _ in range(5):
            stop_check()
            self._verify_identity()
            self.api.activate(self.hwnd)
            time.sleep(.12)
            if self.api.foreground(self.hwnd):
                log("Epic Seven activated and verified as the foreground window")
                return
        log(f"Windows denied automatic focus. Switch to Epic Seven within {HANDOFF_SECONDS} seconds.")
        deadline = time.monotonic() + HANDOFF_SECONDS
        while not self.api.foreground(self.hwnd):
            stop_check()
            self._verify_identity()
            if time.monotonic() >= deadline:
                raise RuntimeError("Epic Seven must be the foreground window")
            time.sleep(.1)

    def _verify_identity(self):
        if (self.hwnd is None or not all(self.identity) or
                self.api.identity(self.hwnd) != self.identity):
            raise RuntimeError("The selected Epic Seven window disappeared or was replaced")

    def _verify(self, region):
        self._verify_identity()
        if not self.api.foreground(self.hwnd):
            raise RuntimeError("Epic Seven must be the foreground window")
        if self.api.client_region(self.hwnd) != region:
            raise RuntimeError("Epic Seven moved or changed size; recheck window setup")
        blocker = self.api.overlapping_window(self.hwnd, region)
        if blocker is not None:
            raise RuntimeError(f"Another window overlaps Epic Seven ({blocker})")

    def capture_frame(self, region):
        if self.region is not None and self.region != region:
            raise RuntimeError("Epic Seven moved or changed size; recheck window setup")
        while True:
            self._verify(region)
            try:
                frame = self._grab() if self._grab is not None else self.api.capture(region)
            except (OSError, RuntimeError) as error:
                if self._grab is None:
                    raise
                self._fallback(error)
                continue
            self._verify(region)
            if frame.shape == (region[3], region[2], 3) and float(cv2.meanStdDev(frame)[1].mean()) >= 8:
                return frame
            reason = "Epic Seven capture is blank or has unexpected dimensions"
            if self._grab is None:
                raise RuntimeError(reason)
            self._fallback(reason)

    def stop_pressed(self):
        return self.api.key_down(VK_ESCAPE)

    def _verify_target(self, point, stop_check):
        stop_check()
        if self.region is None:
            raise RuntimeError("Verify Epic Seven window setup before input")
        x, y, w, h = self.region
        if not (x <= point[0] < x + w and y <= point[1] < y + h):
            raise RuntimeError(f"Input target {point} is outside the measured game client")
        self._verify(self.region)
        if not self.api.owns_point(self.hwnd, point):
            raise RuntimeError(f"Epic Seven does not own the input target {point}")

    def _move_verified(self, point, stop_check):
        self._verify_target(point, stop_check)
        self.api.move(point)
        self._verify_target(point, stop_check)
        if self.api.cursor() != point:
            raise RuntimeError(f"Pointer did not stay at {point}")

    def _press_at(self, point, stop_check):
        self._move_verified(point, stop_check)
        time.sleep(POINTER_SETTLE)
        self._verify_target(point, stop_check)
        if self.api.cursor() != point:
            raise RuntimeError(f"Pointer did not stay at {point}")
        if self.api.key_down(VK_LBUTTON):
            raise RuntimeError("Release the left mouse button before continuing")
        if self.api.buttons(LEFT_DOWN) != 1:
            raise RuntimeError("Windows rejected mouse input. Use a standard-user game session.")

    def _release(self):
        if self.api.buttons(LEFT_UP) != 1:
            raise RuntimeError("Windows rejected mouse release. Release the button manually.")

    def click(self, point, stop_check):
        # The game polls input across frames. A single down/up batch can be missed.
        self._press_at(point, stop_check)
        try:
            time.sleep(BUTTON_HOLD)
            self._verify_target(point, stop_check)
            if self.api.cursor() != point:
                raise RuntimeError("Pointer moved during the shop click")
        finally:
            self._release()

    def drag(self, start, end, stop_check):
        self._verify_target(end, stop_check)
        self._press_at(start, stop_check)
        point = start
        try:
            time.sleep(BUTTON_HOLD)
            for step in range(1, 13):
                time.sleep(DRAG_STEP_DELAY)
                if self.api.cursor() != point:
                    raise RuntimeError("Pointer moved during the shop drag")
                point = tuple(round(a + (b - a) * step / 12) for a, b in zip(start, end))
                self._move_verified(point, stop_check)
            time.sleep(POINTER_SETTLE)
            self._verify_target(end, stop_check)
        finally:
            # Release even on cancellation or a focus change after button-down.
            self._release()

    @contextmanager
    def _run_lock(self):
        import msvcrt

        directory = state_dir()
        directory.mkdir(parents=True, exist_ok=True)
        # Windows releases a byte-range lock when the owning process closes.
        with (directory / "active-run.lock").open("a+b") as handle:
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as err:
                raise RuntimeError("Could not lock the run state; another session may be active") from err
            with self._capture_session():
                yield

    def acquire_run(self):
        return self._run_lock()
