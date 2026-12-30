"""Shared shop recognition and cropped-frame diagnostics."""
import time
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np


ROOT = Path(__file__).resolve().parent
ITEMS = {"covenant": "cov.png", "mystic": "mys.png", "friendship": "fb.png"}


@lru_cache(maxsize=64)
def prepared_template(filename, scale):
    """Load/resize each source template once per process, not per screenshot."""
    template = read_image(ROOT / "assets" / filename)
    if template is None:
        raise FileNotFoundError(filename)
    return cv2.resize(template, None, fx=scale, fy=scale,
                      interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)


def detect(frame, threshold: float, selected=None, scales=None, search_box=None):
    """Find shop items; an optional (x,y,w,h) box constrains matching.

    Box coordinates are within `frame`; returned hits remain in full-frame
    coordinates so downstream click calculations do not change.
    """
    hits = []
    diagnostics = []
    if search_box is not None:
        ox, oy, sw, sh = search_box
        if ox < 0 or oy < 0 or sw <= 0 or sh <= 0 or ox+sw > frame.shape[1] or oy+sh > frame.shape[0]:
            raise ValueError("Invalid template search region")
        search_frame = frame[oy:oy+sh, ox:ox+sw]
    else:
        ox = oy = 0
        search_frame = frame
    for label, filename in ITEMS.items():
        if selected is not None and label not in selected:
            continue
        best = (-1.0, (0, 0), 0, 0, 1.0)
        row_hits = []
        # Original template sizes correspond to a small Windows game window.
        # Steam/Proton can render the same icons larger (or smaller).
        for scale in (scales if scales is not None else [0.5 + i * 0.2 for i in range(11)]):
            resized = prepared_template(filename, scale)
            h, w = resized.shape[:2]
            if h > search_frame.shape[0] or w > search_frame.shape[1]:
                continue
            scores = cv2.matchTemplate(search_frame, resized, cv2.TM_CCOEFF_NORMED)
            _, score, _, xy = cv2.minMaxLoc(scores)
            if score > best[0]:
                best = (float(score), (xy[0] + ox, xy[1] + oy), w, h, scale)
            # Multiple offers of the same currency must remain separate hits.
            # Suppress nearby template peaks before collecting another row.
            for _ in range(12):
                if score < threshold:
                    break
                row_hits.append((float(score), xy[0] + ox, xy[1] + oy, w, h, scale))
                px, py = xy
                x0, x1 = max(0, px - w // 2), min(scores.shape[1], px + w // 2 + 1)
                y0, y1 = max(0, py - h // 2), min(scores.shape[0], py + h // 2 + 1)
                scores[y0:y1, x0:x1] = -1
                _, score, _, xy = cv2.minMaxLoc(scores)
        score, xy, w, h, scale = best
        diagnostics.append({"item": label, "best_confidence": round(score, 3),
                            "scale": round(scale, 2), "x": xy[0], "y": xy[1]})
        # Non-maximum suppression across scales: one result per shop row.
        for confidence, hx, hy, hw, hh, hs in sorted(row_hits, reverse=True):
            if any(v["item"] == label and abs(v["y"] - hy) < hh * .65
                   and abs(v["x"] - hx) < hw * .65 for v in hits):
                continue
            hits.append({"item": label, "confidence": round(confidence, 3),
                         "x": hx, "y": hy, "scale": round(hs, 2),
                         "width": hw, "height": hh})
    return hits, diagnostics


def scan(capture_frame, region, threshold, output, selected=None, scales=None, include_frame=False,
         shop_icon_column=False):
    started = time.perf_counter()
    frame = capture_frame(region)
    capture_ms = round((time.perf_counter() - started) * 1000)
    x, y, w, h = region
    if frame.shape[:2] != (h, w):
        raise RuntimeError("Captured game bounds changed; stopping")
    # Live scans only need the clean frame. Copy pixels only for annotated output.
    annotated = frame.copy() if output is not None else None
    matching_started = time.perf_counter()
    # On the calibrated PC client the item images occupy a narrow column.
    # Limit template matching to it; this does not change screenshot/dialog
    # data, returned coordinates, or the read-only diagnostic CLI behavior.
    search_box = None
    if shop_icon_column:
        search_box = (round(w * .36), round(h * .03),
                      round(w * .22), round(h * .93))
    hits, diagnostics = detect(frame, threshold, selected=selected, scales=scales,
                               search_box=search_box)
    match_ms = round((time.perf_counter() - matching_started) * 1000)
    for hit in hits:
        left, top = hit["x"], hit["y"]
        if annotated is not None:
            cv2.rectangle(annotated, (left, top), (left + hit["width"], top + hit["height"]),
                          (0, 255, 0), 2)
        hit["desktop_x"] = left + x
        hit["desktop_y"] = top + y
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        if not write_image(output, annotated):
            raise RuntimeError(f"Cannot write {output}")
    result = {"hits": hits, "diagnostics": diagnostics,
              "output": str(output) if output is not None else None,
              "capture_ms": capture_ms, "match_ms": match_ms}
    if include_frame:
        result["frame"] = frame
    return result



def read_image(path, flags=cv2.IMREAD_COLOR):
    """Use Python file I/O so OpenCV works with Unicode Windows paths."""
    try:
        source = np.frombuffer(path.read_bytes(), dtype=np.uint8)
    except OSError:
        return None
    return cv2.imdecode(source, flags) if source.size else None


def write_image(path, frame):
    encoded, buffer = cv2.imencode(path.suffix, frame)
    if encoded:
        path.write_bytes(buffer.tobytes())
    return encoded
