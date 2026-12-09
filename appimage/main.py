"""Launch the portable Linux app and its bundled helper entry points."""
import os
import shutil
import sys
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


def show_backend_status():
    print("Session type:", os.environ.get("XDG_SESSION_TYPE", "unknown"))
    for command in ("spectacle", "kdotool", "ydotool", "ydotoold"):
        print(f"{command}: {shutil.which(command) or 'missing'}")
    socket = os.environ.get("YDOTOOL_SOCKET") or str(
        Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / ".ydotool_socket"
    )
    print(f"ydotool socket: {socket} ({'present' if Path(socket).is_socket() else 'missing'})")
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

        App().run()
    else:
        raise SystemExit("Usage: E7-Shop-Reroller.AppImage [--backend-check | --ydotoold [options] | --toggle-pause [--stop]]")


if __name__ == "__main__":
    main()
