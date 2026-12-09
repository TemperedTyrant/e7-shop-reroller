# Maintainer Guide — E7 Shop Reroller

This document is for developers and release maintainers. End-user installation,
configuration, and usage instructions are in [README.md](README.md).

## Offline tests (source checkout)

On Arch, install the PKGBUILD's Python runtime dependencies, then run:

```sh
python -B -m unittest discover -s tests -v
```

Tests do not launch the game or send mouse input. They cover limit arithmetic,
expected values, dynamic scaling, monitor selection, and synthetic template
matching including duplicate currency offers and Buy label states. Recognition
tests require OpenCV and report **skipped** when it is unavailable. The
[offline tests workflow](https://github.com/TemperedTyrant/e7-shop-reroller/actions/workflows/offline-tests.yml) and the platform
build workflows install the relevant dependencies. Use manual live testing to
verify capture, focus and input behavior in the game.

## Build the Windows x64 executable

Use x64 Python 3.12 on Windows 11 with Tkinter installed. Clone or extract the
source tree, then run the following from its root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r windows/requirements.txt
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\windows\build.ps1 -Python .\.venv\Scripts\python.exe
```

The executable is `dist/E7-Shop-Reroller/E7-Shop-Reroller.exe`. PyInstaller's
`--onedir` mode keeps the executable and its bundled runtime and assets in
one folder. The build launches the executable for a smoke test of Tk, the Win32
bindings, and recognition assets, then packages the folder and project license
as `dist/E7-Shop-Reroller-windows-x64.zip`. Distribute the ZIP so the runtime
and assets reach users with the EXE. The **Windows preview** workflow uses
the same build script and uploads its output as an Actions artifact.

On a clean Windows 11 x64 machine, extract the ZIP and verify startup.
Follow the [Steam and STOVE launch instructions](README.md#install-on-windows-11-x64)
when checking each client. For additional live coverage, test a minimized game,
a scaled secondary monitor, and Mystic Medal purchases. Verify that focus
loss, overlays, and resizing stop game input.

## Publish Arch Linux, Windows, and Steam Deck together

Add the new release notes to `CHANGELOG.md` under a heading such as
`## 1.4.0 — Unreleased` and merge them into `main`. Open
[Prepare and publish version](https://github.com/TemperedTyrant/e7-shop-reroller/actions/workflows/publish-version.yml) and select **Run workflow** from `main`, and enter the version without `v`.
The workflow dates the changelog entry and updates the Arch package filenames
in the README before tagging.

The workflow updates the Arch packaging version, tags the release source, and
pins its verified archive checksum in a follow-up commit. Arch Linux, Windows
x64, and Steam Deck build in parallel from the same tagged source. The Arch
build runs package checks in an Arch Linux container. The Windows and Steam
Deck builds run the offline tests and smoke-test their packaged executables.

After all three builds pass, the publishing job verifies their SHA-256
checksums and stages all six assets on a draft GitHub release. It publishes
only after all six assets are present.

| Platform | Release assets |
| --- | --- |
| Arch Linux x86-64 | `e7-shop-reroller-<version>-1-x86_64.pkg.tar.zst`, `package.sha256` |
| Windows x64 | `E7-Shop-Reroller-windows-x64.zip`, `windows.sha256` |
| Steam Deck x86-64 | `E7-Shop-Reroller-SteamDeck-x86_64.AppImage`, `steamdeck.sha256` |

If the tag exists and GitHub has no release entry for it, dispatch the same
version again. The workflow verifies and reuses the existing tag and requires the
Arch recipe on `main` to match that version. An existing release entry, including
a draft, blocks a fresh dispatch. If a failed run left a draft, inspect its
assets and compare them with the verified build artifacts before completing it.
Windows uses an unsigned EXE.

Release tags cannot safely contain their own archive SHA256 because that
would change the archive hash. For that reason, use the *post-tag* pinned
`arch/PKGBUILD.aur.template` from `main` when submitting to AUR. The tag
itself contains the placeholder that was used before the checksum existed.

The separate [Build Arch release package](https://github.com/TemperedTyrant/e7-shop-reroller/actions/workflows/arch-release-package.yml)
workflow can attach the Arch package and checksum to a published release. It
runs manually or on a release-published event. It reads the recipe from `main`,
so the recipe's version and verified source checksum must match the requested
tag. If both assets already exist, it keeps them. A release with only one of
the two assets causes the upload step to fail. The Arch build also stores
`.SRCINFO` in its Actions artifact for 30 days.

The automated release requires workflow permission to create commits and tags
on `main`. Branch rules that restrict GitHub Actions from pushing will
prevent automated release preparation; do not bypass those protections
silently. It does not submit to AUR. GitHub release packages are not a
pacman repository and do not provide automatic updates.

The build uses an official Arch Linux container. CI skips the check that all
AUR runtime dependencies are installed, because `kdotool` is not in Arch's
official repositories; the generated package retains its declared `kdotool`
dependency. The offline tests still run with system OpenCV. A real KDE
Wayland session is required for live end-to-end verification.

## Packaging files and AUR preparation

`arch/PKGBUILD` is the **local development build** and intentionally uses a
local archive and `SKIP` checksum. For a tagged source archive, use
`arch/PKGBUILD.aur.template` from the current `main` branch after its checksum is verified against the final tag.
Copy it to `PKGBUILD` when preparing an AUR submission and generate `.SRCINFO`
with `makepkg --printsrcinfo > .SRCINFO`.

## Build the Steam Deck AppImage preview

Use the **Steam Deck AppImage preview** workflow for an x86-64 build. Its
Ubuntu 22.04 job installs the system Python D-Bus and GObject bindings,
GStreamer, PipeWire's GStreamer plug-in, and Tk. The job calls
`PYTHON=/path/to/build/venv/bin/python bash appimage/build.sh dist`
from a Python environment that can import the system bindings and has
`requirements-linux.txt` and PyInstaller installed.

CI verifies the AppImage checksum, capture plug-in loading, Pause/Resume
entry point, and recognition under a 1280×800 virtual display. On a Deck,
verify both capture modes, window placement, a small supervised refresh,
and the Pause/Resume shortcut. Test the stock host permissions before
guiding users through any input daemon setup.

## Expected item counts

Expected item counts use the published Level 13 per-slot rates (Covenant
0.6602509%, Mystic 0.1700646%, Friendship 19.1772874%) and the **provisional**
probability of at least one occurrence across six slots:
shops × (1 - (1 - rate)^6). This assumes at most one offer per currency per
shop and is not a confirmed game-generation rule or a guarantee.
