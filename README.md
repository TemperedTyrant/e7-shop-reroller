# E7 Shop Reroller

![E7 Shop Reroller running on KDE Plasma Wayland](assets/showcase.gif)

An unofficial Secret Shop reroll assistant for the PC edition of E7. It detects
Covenant Bookmarks, Mystic Medals, and Friendship Points, automates selected
purchases and refreshes, and records session statistics.

**Publisher notice:** This project is not endorsed by Smilegate. The game's
published terms restrict unauthorized automation tools. Use may put your game
account at risk; review those terms before deciding whether to use the app.

## Platform compatibility

- **Windows 11 x64:** Tested with the PC client in windowed mode at about
  1300×730 client pixels. Live tests covered automatic window activation,
  paid refreshes, and Covenant Bookmark and Friendship Point purchases.
- **Arch Linux:** Tested with KDE Plasma Wayland and the PC edition of E7
  through Steam/Proton, at 1280×720 and approximately 1008×567 game content.
- **Packaged:** Prebuilt **x86-64 Arch Linux** package (`.pkg.tar.zst`).
  The instructions below are for Arch Linux and Arch-based distributions.
- **Other distributions:** KDE Wayland systems such as Fedora KDE, openSUSE,
  or Kubuntu may be compatible, but have **not been tested or packaged**.
  They require their own dependency setup; the Arch package cannot be
  installed with `dnf`, `zypper`, or `apt`.
- **Unverified display setups:** Steam Deck/SteamOS, fractional display
  scaling, and 1080p game content. The game window needs room for at least
  960×540 client pixels plus decorations.

Supervise all live runs. GNOME Wayland and X11 are not supported.

## Steam Deck AppImage preview

The preview targets **SteamOS Desktop Mode with KDE Plasma Wayland** and
uses the same controls as the Arch package. Download
`E7-Shop-Reroller-SteamDeck-x86_64.AppImage` and `steamdeck.sha256` from
a successful [Steam Deck AppImage preview](https://github.com/TemperedTyrant/e7-shop-reroller/actions/workflows/steamdeck-preview.yml)
run. Launch Epic Seven through Steam in Desktop Mode and open the Secret
Shop. From Konsole in the download folder, run

```sh
sha256sum --check steamdeck.sha256
chmod +x E7-Shop-Reroller-SteamDeck-x86_64.AppImage
./E7-Shop-Reroller-SteamDeck-x86_64.AppImage --backend-check
./E7-Shop-Reroller-SteamDeck-x86_64.AppImage
```

The AppImage bundles the runtime, `kdotool`, and `ydotool`. It uses the host's
KWin, Spectacle, and KDE screen-sharing portal. Run **Test Window Setup** and
**Test scan (read-only)** first. Select the Epic Seven window if the portal
opens a sharing picker. Live runs require a working `ydotoold` socket as on
Arch Linux.

If the diagnostic prints `/dev/uinput writable: True` and no daemon is running,
launch the bundled daemon from a separate Konsole tab as your normal user.
Keep the tab open during the run.

```sh
./E7-Shop-Reroller-SteamDeck-x86_64.AppImage --ydotoold \
    --socket-path "$XDG_RUNTIME_DIR/.ydotool_socket" --socket-perm 0600
```

If the socket is missing and `/dev/uinput` isn't writable, send the diagnostic
output before attempting a live run. If the file manager or Konsole reports a
FUSE error, set `APPIMAGE_EXTRACT_AND_RUN=1` before the AppImage command.
On the built-in display, set KDE display scale to 100% and use windowed mode
in Epic Seven. The AppImage targets at most 1120×630 game content on the
1280×800 display. A run or window test opens **Activity log** automatically on
compact screens. The text log is saved at
`~/.local/state/e7-shop-reroller/run-history/activity.log` by default.
The preview still needs physical Steam Deck verification.

## Install on Windows 11 x64

Look for `E7-Shop-Reroller-windows-x64.zip` in the
[GitHub release assets](https://github.com/TemperedTyrant/e7-shop-reroller/releases/latest).
If the release has no Windows ZIP, a preview build is available from the
[Windows preview workflow](https://github.com/TemperedTyrant/e7-shop-reroller/actions/workflows/windows-preview.yml).
Open a successful run and download its ZIP from **Artifacts**. GitHub may
require you to sign in for an Actions download.

**Unsigned executable.** Microsoft Defender SmartScreen may show a
**Windows protected your PC** warning when you first launch the app.

1. Extract the **entire** ZIP and run `E7-Shop-Reroller.exe` from the extracted
   `E7-Shop-Reroller` folder. Keep the EXE and its `_internal` folder together.
   The bundle includes the Python runtime and runs as a standard user.
2. Open the Secret Shop at the top of the list. Use a 16:9 game window with at
   least 960×540 client pixels, entirely on one monitor.
3. Run **Window setup & calibration… → Test Window Setup**. The app restores
   and activates Epic Seven. If Windows blocks activation, follow the log's
   prompt to switch manually. Keep overlays closed.
4. Run **Test scan (read-only)**. Check the log
   and annotated screenshot for the expected offers. An empty list can be valid
   if the selected items are absent from the top half.
5. For a supervised live run, set a spending limit and use **Start run**.
   The app activates Epic Seven at start and when you resume from a pause.
   Hold **Esc** to stop.

Windows measures the game's current client area in physical pixels. It uses
the existing window size and position. Covering, moving, minimizing, resizing, or
switching away from the game prevents further automation until the applicable
window checks pass. Launch both programs as your standard user.

For a released ZIP, you can verify its SHA-256 using the accompanying
`windows.sha256` file. Run the following from the folder with both downloads:

```powershell
$expected = ((Get-Content .\windows.sha256 -TotalCount 1) -split '\s+')[0]
$actual = (Get-FileHash .\E7-Shop-Reroller-windows-x64.zip -Algorithm SHA256).Hash
if ($actual -ne $expected) { throw 'Windows ZIP checksum mismatch' }
```

To upgrade, exit the app and extract the new ZIP into a fresh folder. Your
settings and history are stored under `%LOCALAPPDATA%\e7-shop-reroller`.

## Install on Arch Linux

**Recommended for Arch Linux:** Install the prebuilt package from the latest
[GitHub release](https://github.com/TemperedTyrant/e7-shop-reroller/releases/latest).

**Requirements:** x86-64 Arch Linux or an Arch-based distribution using KDE
Plasma Wayland, the PC edition of E7 through Steam/Proton, and a working
`ydotoold` input daemon.

1. **Download two files** from the release page's **Assets** section:
   - `e7-shop-reroller-1.2.0-1-x86_64.pkg.tar.zst` (the application)
   - `package.sha256` (download verification)

   Choose the package, **not** the "Source code" ZIP or tarball.

2. **Install the input tools.** `ydotool` is in Arch's official repositories;
   `kdotool` comes from the AUR:

   ```sh
   sudo pacman -S --needed ydotool
   paru -S kdotool
   ```

   The second command assumes you have [paru](https://github.com/Morganamilo/paru).
   Otherwise install `kdotool` using your usual
   [AUR build method](https://wiki.archlinux.org/title/Arch_User_Repository).

3. **Enable and start ydotool's user service** (run as your normal user,
   **without `sudo`**):

   ```sh
   systemctl --user enable --now ydotool.service
   systemctl --user status ydotool.service
   ```

   Confirm it reports **active (running)**. The service launches `ydotoold`
   and starts automatically when your user session starts. If it fails,
   inspect `journalctl --user -u ydotool.service` for input-device or
   permission errors. Avoid running the application or input daemon as root.

4. **Verify the package** in the folder containing both downloads
   (typically `~/Downloads`):

   ```sh
   cd ~/Downloads
   sha256sum --check package.sha256
   ```

   Confirm the package reports **OK**.

5. **Install the package**:

   ```sh
   sudo pacman -U ./e7-shop-reroller-1.2.0-1-x86_64.pkg.tar.zst
   ```

   Pacman resolves the other declared dependencies.

6. **Launch and calibrate.** Open **E7 Shop Reroller** from the application
   menu (or run `e7-shop-reroller`). Use **Window setup & calibration… →
   Test Window Setup** before a live run, and follow the on-screen guide
   to configure a global Pause/Resume shortcut.

**Updates:** GitHub release packages are installed manually; they do not
automatically update through pacman or an AUR helper. Download and install
the latest release package when upgrading. The package is currently unsigned,
so verify its checksum and download it from this project's official release page.

### Build from source (optional)

Developers or users who prefer local builds can use:

```sh
sudo pacman -S --needed base-devel ydotool
paru -S kdotool
git clone https://github.com/TemperedTyrant/e7-shop-reroller.git
cd e7-shop-reroller
bash arch/build-local.sh
```

Before launching a locally built installation, also run
`systemctl --user enable --now ydotool.service` as described above.
The script makes a local source archive and runs `makepkg -si`. It runs the
offline regression tests during packaging; tests are not installed with the
application.

## Usage

1. Open the Secret Shop at the top of the list.
2. Choose items and **one** limit: paid refreshes or Skystones spent.
3. Use **Window setup & calibration… → Test Window Setup** to verify geometry
   without buying or refreshing.
4. Use **Test scan (read-only)** to check detection without mouse input.
5. Select **Start run**, read the spending confirmation, and supervise the game.

On KDE the app activates, sizes and positions the game window before running.
A live session scans upper and lower items, buys selected rows, then refreshes
for 3 Skystones.
The final refreshed shop **is scanned**: 10 paid refreshes review 11 shops.

Purchase verification requires the row availability area to change and its
Buy label to become disabled (the expected `1/1` → `0/1` transition). This is
not digit OCR or independent inventory/Gold verification. Inconclusive actions
pause for manual inspection. Use **Pause** at a safe checkpoint, **Resume**
after resolving the problem, or **End session** to terminate.

### Recognition & Input

Hover over a **?** next to a setting for help.

| Setting | Meaning |
| --- | --- |
| Match threshold (`0.70`) | Minimum image-match confidence. Lower values risk false positives; higher values can miss items. |
| Input delay (`0.35 s`) | Wait after each click. The accepted range is `0.20–10 s`. Windows live tests used `0.35 s`. |
| Dialog-change score (`8.0`) | Required visual difference to recognize a Buy/Refresh dialog transition. |
| Continuous capture (KDE) | Checked uses a PipeWire window stream (fast); unchecked takes individual Spectacle screenshots (slower). |

When KDE asks what to share, select the **game window**, not the monitor.
The stream is checked against a Spectacle image before use.

### Display compatibility

On KDE, window setup targets 1280×720 content when it fits, otherwise uses a smaller
16:9 rectangle on the monitor currently containing Epic Seven. Recognition
templates scale with the measured content width. The game must fit at least
960×540 plus window decorations. Small KWin positioning adjustments are
accepted only after verified screenshot geometry; unsupported layouts stop
before sending clicks. Fractional KDE scaling and Steam Deck remain unverified.

### KDE global shortcut

Bind a **Command or Script** shortcut in **KDE System Settings → Keyboard →
Shortcuts** to `/usr/bin/e7-shop-reroller-toggle`, optionally using
`Ctrl+Alt+Shift+F12` if available. The shortcut toggles
Pause/Resume for an *active* session; it does not start a session.

KDE supports application-provided shortcuts, but this version does not claim
or overwrite any key combinations automatically.

## Data, history and exports

Linux user data is stored in XDG directories:

| Data | Default path |
| --- | --- |
| Settings | `~/.config/e7-shop-reroller/settings.json` |
| Session history | `~/.local/state/e7-shop-reroller/history.sqlite3` |
| Diagnostic folders | `~/.local/state/e7-shop-reroller/run-history/` |

The app honors XDG config/state overrides on Linux. On Windows, settings,
SQLite history and diagnostic folders are stored in
`%LOCALAPPDATA%\e7-shop-reroller`. Package upgrades preserve data.
**Session history…** lists saved runs. The existing **Export CSV/JSON** buttons
save one summary per run, including actual and expected counts for all three
currencies.

**Session details (v1.1+):** Double-click a run (or select **View details**) to
see its shop-by-shop results. New sessions store confirmed purchases, detected
offers and their outcomes, scan durations, and refresh durations. **Detailed
CSV/JSON** exports include shop information for all runs; the individual
details window can export only the selected run. CSV has one row per detected
offer and a placeholder row for empty shops; JSON nests shops and offers within
their session.

The SQLite upgrade preserves old summaries, but runs recorded before v1.1 have
no shop-level data. Their previously saved expected counts are not recalculated.
**Clear history & data…** lets you separately remove session records (including
shop details), diagnostic folders, or preferences. Deletion needs confirmation
and cannot run during an active session.

Performance statistics show elapsed time, refreshes/minute, frame count and
capture/recognition/cursor/scroll/waiting totals, with display units adapting
automatically from seconds to minutes to hours. Raw export timings remain seconds.

Expected item counts use the published Level 13 per-slot rates (Covenant
0.6602509%, Mystic 0.1700646%, Friendship 19.1772874%) and the **provisional**
probability of at least one occurrence across six slots:
shops × (1 - (1 - rate)^6). This assumes at most one offer per currency per
shop and is not a confirmed game-generation rule or a guarantee.

## Source and licensing

The shared runtime uses Python, Tkinter, and OpenCV. The KDE backend uses
PipeWire/GStreamer, Spectacle, KWin, and ydotool. The Windows backend uses
Win32 and Pillow. The original recognition templates in `assets/` remain unchanged;
transparent `assets/gui/` icons are display-only.

This is a standalone application **based on**
[Solunium/Epic-Seven-E7-Secret-Shop-Refresh](https://github.com/Solunium/Epic-Seven-E7-Secret-Shop-Refresh),
not a GitHub fork of that repository. It retains the original project's recognition
image templates and overall shop-rerolling concept; the KDE Wayland integration,
window management, GUI, run controls, session statistics and packaging were
substantially reworked for this project. Credit to the original contributors
is retained, and their GPL obligations remain applicable to any reused code.

The **application code** is distributed under the GNU General Public License
version 3 (`GPL-3.0-only`); see [LICENSE](LICENSE). You may use, inspect, modify
and redistribute covered code under its terms, including making modified
source available when distributing derivatives. The license does not grant
rights to third-party game artwork or endorse the use of automation.

## Development and contributing

Source builds, offline regression tests, Arch/AUR packaging, and the automated
release process are documented in [MAINTAINER.md](MAINTAINER.md).

Contributions and issue reports are welcome through the GitHub repository.
