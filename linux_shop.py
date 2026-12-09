#!/usr/bin/env python3
"""Read-only E7 image matching and Spectacle capture utilities.

The recognition templates originate from the project credited in README.md.
This module performs detection only; the desktop controller handles purchases.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2


from shop_vision import ITEMS, ROOT, detect, prepared_template


def capture(path: Path) -> None:
    # KDE Spectacle supports noninteractive full-screen grabs in its X11 and
    # Wayland backends when screenshot permissions permit it.
    command = ["spectacle", "--background", "--nonotify", "--fullscreen", "--output", str(path)]
    env = os.environ.copy()
    if getattr(sys, "frozen", False):
        # Spectacle belongs to the host desktop, outside the frozen runtime.
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original
    problems = []
    for attempt in range(1, 4):
        # Spectacle can delegate a capture to its already-running D-Bus service;
        # a successful subprocess exit may precede the output becoming visible.
        if path.exists():
            path.unlink()
        try:
            result = subprocess.run(command, text=True, capture_output=True,
                                    timeout=30, check=False, env=env)
            for _ in range(40):
                if path.exists() and path.stat().st_size > 1000:
                    return
                time.sleep(0.1)
            problems.append(f"attempt {attempt}: exit={result.returncode}, "
                            f"stdout={result.stdout.strip()!r}, stderr={result.stderr.strip()!r}, "
                            f"file_exists={path.exists()}")
        except (OSError, subprocess.TimeoutExpired) as err:
            problems.append(f"attempt {attempt}: {type(err).__name__}: {err}")
        time.sleep(0.5 * attempt)
    raise RuntimeError("Spectacle capture failed after 3 attempts: " + " | ".join(problems))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", type=int, nargs=4, metavar=("X", "Y", "W", "H"),
                        help="Epic Seven CONTENT bounds on the full desktop screenshot")
    parser.add_argument("--threshold", type=float, default=0.80)
    parser.add_argument("--image", type=Path, help="Analyze a saved screenshot instead of capturing")
    parser.add_argument("--output", type=Path, default=Path("shop-detection.png"))
    args = parser.parse_args()
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be between 0 and 1")

    if args.image:
        original = cv2.imread(str(args.image))
    else:
        with tempfile.TemporaryDirectory(prefix="e7-wayland-") as directory:
            screenshot = Path(directory) / "screen.png"
            capture(screenshot)
            original = cv2.imread(str(screenshot))
    if original is None:
        parser.error("Could not decode screenshot")

    if args.region:
        x, y, w, h = args.region
        if min(x, y) < 0 or min(w, h) <= 0 or x + w > original.shape[1] or y + h > original.shape[0]:
            parser.error("Region is outside screenshot bounds")
        frame = original[y:y+h, x:x+w].copy()
    else:
        frame = original.copy()

    hits, diagnostics = detect(frame, args.threshold)
    for hit in hits:
        p1 = (hit["x"], hit["y"])
        p2 = (hit["x"] + hit["width"], hit["y"] + hit["height"])
        cv2.rectangle(frame, p1, p2, (0, 255, 0), 2)
        cv2.putText(frame, f'{hit["item"]} {hit["confidence"]:.2f}',
                    (p1[0], max(15, p1[1] - 5)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (0, 255, 0), 1)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(args.output), frame):
        raise RuntimeError("Could not save annotated image")
    print(json.dumps({"hits": hits, "diagnostics": diagnostics, "output": str(args.output),
                      "image_size": [frame.shape[1], frame.shape[0]]}, indent=2))
    print("READ-ONLY: no mouse input or purchases were performed")


if __name__ == "__main__":
    main()
