"""Check AppImage socket readiness without generating mouse input."""
import errno
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from appimage.main import managed_input_daemon, probe_input_socket


@unittest.skipUnless(os.name == "posix", "requires Linux Unix sockets")
class AppImageInputTest(unittest.TestCase):
    def test_listener_is_reused_without_starting_daemon(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket(
                socket.AF_UNIX, socket.SOCK_DGRAM) as listener:
            path = str(Path(folder) / "input.sock")
            listener.bind(path)
            with patch.dict(os.environ, {"YDOTOOL_SOCKET": path}), patch(
                    "appimage.main.subprocess.Popen") as start:
                with managed_input_daemon(Mock()):
                    pass
                start.assert_not_called()

    def test_stale_socket_is_detected_and_owned_daemon_is_stopped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "input.sock")
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as listener:
                listener.bind(path)
            self.assertTrue(Path(path).is_socket())
            with self.assertRaises(OSError) as error:
                probe_input_socket(path)
            self.assertEqual(error.exception.errno, errno.ECONNREFUSED)
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as replacement:
                daemon = Mock()
                daemon.poll.return_value = None

                def start_daemon(*args, **kwargs):
                    os.unlink(path)
                    replacement.bind(path)
                    return daemon

                with patch.dict(os.environ, {"YDOTOOL_SOCKET": path}), patch(
                        "appimage.main.os.access", return_value=True), patch(
                        "appimage.main.subprocess.Popen", side_effect=start_daemon) as start:
                    with managed_input_daemon(Mock()):
                        probe_input_socket(path)
                        daemon.terminate.assert_not_called()
                    start.assert_called_once()
                    daemon.terminate.assert_called_once()
                    daemon.wait.assert_called_once_with(timeout=2)
