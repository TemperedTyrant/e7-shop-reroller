# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

source = Path(SPECPATH).parent
assets = source / "assets"
templates = [(str(assets / name), "assets") for name in ("cov.png", "mys.png", "fb.png")]

a = Analysis(
    [str(source / "appimage" / "main.py")],
    pathex=[str(source)],
    datas=templates + [(str(assets / "gui"), "assets/gui")],
    hooksconfig={"gstreamer": {"include_plugins": [
        "app", "pipewire", "videoconvert", "videoconvertscale",
    ]}},
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="e7-shop-reroller")
coll = COLLECT(exe, a.binaries, a.datas, name="e7-shop-reroller")
