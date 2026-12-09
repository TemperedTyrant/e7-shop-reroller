"""Launch the portable Linux app and its bundled helper entry points."""
import errno
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path


def check_capture_plugins():
    import dbus
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import Gst

    Gst.init(None)
    required = ("pipewiresrc", "videoconvert", "appsink")
    missing = [name for name in required if Gst.ElementFactory.find(name) is None]
    if missing:
        raise RuntimeError("Missing bundled capture plugins: " + ", ".join(missing))


def input_socket_path():
    return Path(os.environ.get("YDOTOOL_SOCKET") or
                Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / ".ydotool_socket")


def probe_input_socket(path):
    # A stale filesystem socket passes is_socket(). A datagram connect
    # checks whether the daemon is listening without sending any input.
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        client.connect(str(path))


@contextmanager
def managed_input_daemon(log):
    path = input_socket_path()
    os.environ["YDOTOOL_SOCKET"] = str(path)
    try:
        probe_input_socket(path)
    except OSError as err:
        retryable = err.errno in (errno.ENOENT, errno.ECONNREFUSED)
        if not retryable or (path.exists() and not path.is_socket()):
            log(f"Input daemon socket unavailable at {path}: {err}")
            yield
            return
    else:
        log(f"Input daemon is listening at {path}")
        yield
        return

    if not os.access("/dev/uinput", os.W_OK):
        log("Live input unavailable: /dev/uinput is not writable and no daemon is listening.")
        yield
        return
    with tempfile.TemporaryFile() as diagnostics:
        try:
            daemon = subprocess.Popen(["ydotoold", "--socket-path", str(path),
                                       "--socket-perm", "0600"],
                                      stdout=diagnostics, stderr=subprocess.STDOUT)
        except OSError as err:
            log(f"Could not start the bundled input daemon: {err}")
            yield
            return
        try:
            deadline = time.monotonic() + 5
            while daemon.poll() is None and time.monotonic() < deadline:
                try:
                    probe_input_socket(path)
                except OSError:
                    time.sleep(.1)
                else:
                    log(f"Input daemon is listening at {path}")
                    break
            else:
                diagnostics.seek(0)
                detail = diagnostics.read(4096).decode("utf-8", errors="replace").strip()
                log(f"Input daemon startup failed at {path}: {detail or 'no listener after startup'}")
            yield
        finally:
            if daemon.poll() is None:
                daemon.terminate()
                try:
                    daemon.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    daemon.kill()
                    daemon.wait()


def show_backend_status():
    print("Session type:", os.environ.get("XDG_SESSION_TYPE", "unknown"))
    for command in ("spectacle", "kdotool", "ydotool", "ydotoold"):
        print(f"{command}: {shutil.which(command) or 'missing'}")
    path = input_socket_path()
    try:
        probe_input_socket(path)
    except OSError as err:
        print(f"ydotool socket: {path} (unavailable: {err})")
    else:
        print(f"ydotool socket: {path} (listening)")
    print("/dev/uinput writable:", os.access("/dev/uinput", os.W_OK))
    check_capture_plugins()
    print("Bundled capture plugins: OK")


def main():
    args = sys.argv[1:]
    if args == ["--pipewire-helper"]:
        import pipewire_helper
    elif args in (["--toggle-pause"], ["--toggle-pause", "--stop"]):
        del sys.argv[1]
        import stop_shop
    elif args == ["--backend-check"]:
        show_backend_status()
    elif args == ["--smoke-test"]:
        from secret_shop_gui import App, smoke_test

        check_capture_plugins()
        smoke_test()
        app = App()
        try:
            app.show_activity_log()
            app.root.update()
            if app.logbox.winfo_height() < 100:
                raise RuntimeError("Activity log is clipped on a 1280×800 desktop")
            app.log("AppImage smoke test")
            if "AppImage smoke test" not in app.activity_log.read_text(encoding="utf-8"):
                raise RuntimeError("Activity log was not written")
        finally:
            app.root.destroy()
        print("AppImage smoke test passed")
    elif not args:
        from secret_shop_gui import App

        app = App()
        with managed_input_daemon(app.log):
            app.run()
    else:
        raise SystemExit("Usage: E7-Shop-Reroller.AppImage [--backend-check | --ydotoold [options] | --toggle-pause [--stop]]")


if __name__ == "__main__":
    main()
