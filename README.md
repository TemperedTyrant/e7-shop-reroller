# E7 Shop Reroller

![E7 Shop Reroller running on KDE Plasma Wayland](assets/showcase.gif)

An unofficial Secret Shop reroll assistant for the PC edition of E7. It detects
Covenant Bookmarks, Mystic Medals, and Friendship Points, automates selected
purchases and refreshes, and records session statistics.

**Publisher notice:** This project is not endorsed by Smilegate. The game's
published terms restrict unauthorized automation tools. Use may put your game
account at risk; review those terms before deciding whether to use the app.

## Platform compatibility

| Platform | Status |
| --- | --- |
| Windows 11 x64 | Tested with the native Epic Seven PC client in windowed mode. Live tests covered window activation, paid refreshes, and Covenant Bookmark and Friendship Point purchases. |
| Arch Linux x86-64 | Tested on KDE Plasma Wayland with Epic Seven running through Steam/Proton. A prebuilt Arch package is available. |
| Steam Deck | An AppImage targets KDE Plasma Wayland in SteamOS Desktop Mode. Live gameplay on the Deck still needs verification. |
| Other Linux distributions | KDE Plasma Wayland may work with the required dependencies. Testing and distribution-specific packages are pending. |

Use a windowed game client with at least **960×540** pixels of game content.
Allow extra room for window borders and the title bar. Fractional scaling and
1080p game content remain unverified. Linux support requires KDE Plasma Wayland.
Supervise every live run.

## Install on Steam Deck

1. In Desktop Mode, download `E7-Shop-Reroller-SteamDeck-x86_64.AppImage`
   and `steamdeck.sha256` from the latest [GitHub release](https://github.com/TemperedTyrant/e7-shop-reroller/releases/latest).
   If the release has no AppImage, use the artifacts from a successful [AppImage preview run](https://github.com/TemperedTyrant/e7-shop-reroller/actions/workflows/steamdeck-preview.yml).
2. Open Konsole in the download folder and run

   ```sh
   sha256sum --check steamdeck.sha256 && chmod +x E7-Shop-Reroller-SteamDeck-x86_64.AppImage
   ```

3. Launch Epic Seven through Steam in windowed mode and open the Secret Shop.
   Use **100% display scaling** on the Deck's built-in screen.
4. Open the AppImage, run **Test Window Setup**, then run **Test scan (read-only)**.
   If KDE asks what to share, select the Epic Seven window.

### Steam Deck troubleshooting

- Run `./E7-Shop-Reroller-SteamDeck-x86_64.AppImage --backend-check` from
  the download folder to check the KDE backend.
- If FUSE prevents launch, run
  `APPIMAGE_EXTRACT_AND_RUN=1 ./E7-Shop-Reroller-SteamDeck-x86_64.AppImage`.
- Live runs need a working `ydotoold` socket. The AppImage reuses a listening
  daemon or starts its bundled daemon if `/dev/uinput` is writable. Check
  **Activity log** for startup or input errors. The default log path is
  `~/.local/state/e7-shop-reroller/run-history/activity.log`.

## Install on Windows 11 x64

Download `E7-Shop-Reroller-windows-x64.zip` from the [GitHub release assets](https://github.com/TemperedTyrant/e7-shop-reroller/releases/latest)
and extract the entire archive. Keep `E7-Shop-Reroller.exe` and its `_internal`
folder together. Python is bundled. The executable is unsigned, so SmartScreen
may show **Windows protected your PC**.

If the release has no Windows ZIP, open a successful [Windows preview run](https://github.com/TemperedTyrant/e7-shop-reroller/actions/workflows/windows-preview.yml)
and download its ZIP under **Artifacts**. GitHub may require you to sign in.

| Epic Seven client | Launch the reroller |
| --- | --- |
| Steam | Open `E7-Shop-Reroller.exe` normally. |
| STOVE | Right-click `E7-Shop-Reroller.exe` and select **Run as administrator**. |

Keep the 16:9 game window fully visible on one monitor. If window setup reports
an overlap, close any covering window or overlay, including the Discord
overlay if enabled, then run the test again. If activation fails, follow the
activity log's prompt to switch to Epic Seven manually. Hold **Esc** to stop
a live run.

To verify a released ZIP, run the following in the folder containing the ZIP
and `windows.sha256`.

```powershell
$expected = ((Get-Content .\windows.sha256 -TotalCount 1) -split '\s+')[0]
$actual = (Get-FileHash .\E7-Shop-Reroller-windows-x64.zip -Algorithm SHA256).Hash
if ($actual -ne $expected) { throw 'Windows ZIP checksum mismatch' }
```

To upgrade, close the app and extract the new ZIP into a fresh folder.
Settings and history are stored under `%LOCALAPPDATA%\e7-shop-reroller`.

## Install on Arch Linux

**Recommended for Arch Linux:** Install the prebuilt package from the latest
[GitHub release](https://github.com/TemperedTyrant/e7-shop-reroller/releases/latest).

**Requirements:** x86-64 Arch Linux or an Arch-based distribution using KDE
Plasma Wayland, the PC edition of E7 through Steam/Proton, and a working
`ydotoold` input daemon.

1. **Download two files** from the release page's **Assets** section:
   - `e7-shop-reroller-1.3.0-1-x86_64.pkg.tar.zst` (the application)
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
   sudo pacman -U ./e7-shop-reroller-1.3.0-1-x86_64.pkg.tar.zst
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
2. Choose which items to buy and set a limit in paid refreshes or Skystones.
3. Run **Window setup & calibration… → Test Window Setup**, then
   **Test scan (read-only)**. Check the activity log and annotated screenshot.
   An empty scan is normal when the top half has none of your selected items.
4. Select **Start run**, review the spending confirmation, and supervise the session.

The app checks both halves of each shop and scans the shop after the final
paid refresh. A run with 10 paid refreshes scans 11 shops. If the app cannot
confirm a purchase or refresh from the game screen, it pauses for inspection.
Resolve the issue and select **Resume**, or choose **End session**.

### Recognition and input

| Setting | What it controls |
| --- | --- |
| Match threshold (`0.70`) | How closely an item must match its reference image. Lower values can misidentify offers. Higher values can miss them. |
| Input delay (`0.35 s`) | How long the app waits after each click. The range is `0.20–10 s`. Windows live tests used `0.35 s`. |
| Dialog-change score (`8.0`) | How much the screen must change for the app to confirm a Buy or Refresh dialog transition. |
| Continuous capture (KDE) | Uses a PipeWire stream when enabled and individual Spectacle screenshots when disabled. If KDE prompts you, share the Epic Seven window. |

On KDE, the app aims for a 1280×720 game area and uses a smaller 16:9 size
when needed. On Windows, it uses the game window's current size and position.
Run **Test Window Setup** after changing the display layout.

### KDE global shortcut

Bind a **Command or Script** shortcut in **KDE System Settings → Keyboard →
Shortcuts** to `/usr/bin/e7-shop-reroller-toggle`, optionally using
`Ctrl+Alt+Shift+F12` if available. The shortcut toggles
Pause/Resume for an *active* session; it does not start a session.

KDE supports application-provided shortcuts, but this version does not claim
or overwrite any key combinations automatically.

## Data, history and exports

Open **Session history…** to view saved runs. **Export CSV/JSON** saves one
summary per run, including actual and expected counts for all three currencies.
Double-click a run to see its individual shops, detected offers, purchase
outcomes, and timing. **Detailed CSV/JSON** exports those records for all runs.
The details window can export an individual run.

| Data | Linux default |
| --- | --- |
| Settings | `~/.config/e7-shop-reroller/settings.json` |
| Session history | `~/.local/state/e7-shop-reroller/history.sqlite3` |
| Diagnostics | `~/.local/state/e7-shop-reroller/run-history/` |

On Windows, all three are under `%LOCALAPPDATA%\e7-shop-reroller`. Linux honors
XDG config and state overrides. Upgrades preserve existing data. Runs saved
before v1.1 retain their summaries. **Clear history & data…** lets you delete
session records, diagnostics, or preferences separately.

Performance statistics show elapsed time and refreshes per minute. Exported
timings are in seconds. The [maintainer guide](MAINTAINER.md#expected-item-counts)
documents how expected item counts are calculated.

## Source and licensing

E7 Shop Reroller is based on [Solunium's Epic Seven Secret Shop Refresh](https://github.com/Solunium/Epic-Seven-E7-Secret-Shop-Refresh)
and uses its recognition templates. The desktop interface, window management,
session history, and packaging were reworked for this project.

The application code is licensed under [GPL-3.0-only](LICENSE).
Third-party game artwork remains subject to its own rights.

## Development and contributing

Source builds, offline regression tests, Arch/AUR packaging, and the automated
release process are documented in [MAINTAINER.md](MAINTAINER.md).

Contributions and issue reports are welcome through the GitHub repository.
