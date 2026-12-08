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
tests require OpenCV; if missing, they report **skipped**. A GitHub Actions job
installs these dependencies before running the complete suite. Manual live
testing is still required for KWin, PipeWire, clicking, and actual game animations.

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

Windows live tests with the PC client covered foreground activation,
Covenant Bookmark and Friendship Point purchasing, and the full 10-refresh
limit with 11 shops reviewed. On a clean Windows 11 x64 machine, extract the
ZIP and verify startup as a standard user. For additional live coverage, test
a minimized game, a scaled secondary monitor, and Mystic Medal purchases.
Verify that focus loss, overlays, and resizing stop game input.

## Publish the Windows ZIP with a release

1. Merge the Windows changes and the unreleased changelog entry before tagging.
   The **Prepare and publish version** workflow below creates the version tag and
   publishes the Arch assets. It does not attach a Windows ZIP.
2. Build and smoke-test the Windows ZIP using that exact tag, for example
   `git switch --detach v1.2.0` in a clean checkout. If using the **Windows preview**
   workflow for the tagged build, verify the run's source commit matches the tag
   before downloading its artifact.
3. Review bundled third-party license notices before distribution. If using
   Authenticode signing, sign before creating the final ZIP and calculating its
   checksum. The current build script produces an unsigned executable. Windows
   may warn about an unrecognized executable or block it under Smart App Control.
4. Generate the Windows checksum beside the ZIP, keeping it separate from
   Arch's `package.sha256`:

   ```powershell
   $zip = 'dist/E7-Shop-Reroller-windows-x64.zip'
   $hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant()
   "$hash  E7-Shop-Reroller-windows-x64.zip" |
       Set-Content -Encoding ascii 'dist/windows.sha256'
   ```

5. Attach the ZIP and `windows.sha256` to the matching GitHub Release. If the
   repository uses immutable releases, stage both platforms' assets on a draft
   before publishing. That requires changing the current Arch-first workflow.
   Verify that both platforms' downloads appear under **Assets** and that the
   published tag exposes the corresponding source.

### One executable file

The current portable ZIP contains a real Windows EXE and needs no installer.
Shipping a single, standalone EXE would require a separate PyInstaller
`--onefile` build. It extracts its dependencies to a temporary folder at
startup. Smoke-test that build, including first launch and assets, before
publishing it as a separate download.

## Arch release builds (GitHub Actions)

**To publish a new version**, first add its release notes to `CHANGELOG.md`
under an unreleased heading such as `## 1.2.0 — Unreleased` and merge them
into `main`. Then run **Actions → Prepare and publish version → Run workflow**
from `main` and enter the version **without** `v` (for example `1.2.0`).

The workflow updates the local and AUR package versions, commits the tagged
source, computes the GitHub archive SHA256, and pins the verified checksum in
a follow-up `main` commit. A second job runs the offline tests and builds the
Arch package. **Only after the package passes verification** does it create
and publish the GitHub release with the package and checksum attached.

Release tags cannot safely contain their own archive SHA256 because that
would change the archive hash. For that reason, use the *post-tag* pinned
`arch/PKGBUILD.aur.template` from `main` when submitting to AUR. The tag
itself contains the placeholder that was used before the checksum existed.

The separate **Actions → Build Arch release package → Run workflow** remains
available to rebuild an existing published release (for example `v1.0.0`).
It also runs for independently published releases, but pushes of tags by
themselves no longer trigger it. Rebuilds refuse to replace existing assets.
GitHub Actions uses an **unsigned** `.pkg.tar.zst` and `package.sha256`;
the build artifact also includes `.SRCINFO` and is retained for 30 days.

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
