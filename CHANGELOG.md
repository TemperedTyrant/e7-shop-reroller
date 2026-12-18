# Changelog

## 1.4.0 — Unreleased

- Windows retries a missed Refresh click once after verifying the same bottom
  rows twice. Paid confirmation clicks are never retried.

- Windows captures the measured game area in a reusable buffer and switches
  back to standard capture if needed. Refresh checks reuse the last frame
  from a fresh settle check after purchases. Run summaries now break down
  time spent preparing, opening the refresh dialog and loading the next shop.

- Windows now checks for stable dialogs during the input delay, verifies list
  movement after faster drags, and reuses settled frames for shop scans.
- Wait for the top rows after a refresh and rescan changing offers before
  scrolling. Recognize the bottom view even when the item artwork changes.
- New Windows settings default to a 0.20 second input delay. Existing saved
  delays are respected. Live scans avoid copying frames for unused annotations.

## 1.3.1 — 2026-12-17

- Added a short delay between consecutive purchases in the same shop view.
- If a Buy dialog fails to open, the reroller can retry the opening click once
  after two fresh scans verify the same available offer. It pauses for manual
  review if the screen is ambiguous or the retry fails.

## 1.3.0 — 2026-12-09

- Added an x86-64 Steam Deck AppImage for SteamOS Desktop Mode with KDE Plasma
  Wayland, including read-only scans, live controls, and a compact activity log.
- Improved Windows overlap detection and diagnostics for overlays. Documented
  how to launch the reroller with the Steam and STOVE clients.
- GitHub releases now include the Steam Deck AppImage and its SHA-256 checksum
  alongside the Arch package and the unsigned Windows ZIP.

## 1.2.0 — 2026-12-08

- Windows 11 x64 support for the PC client, including window activation,
  read-only scans, guarded purchases and refreshes, and session history.
- Windows capture checks verify foreground, geometry, and game transitions.
  List-settling checks run during the post-scroll wait to reduce idle time.
- Portable PyInstaller ZIP and Windows CI with regression and executable
  smoke tests. KDE Plasma Wayland and Arch packages remain supported.

## 1.1.0 — 2026-11-02

- Human-readable elapsed time, ETA, and performance timing breakdowns.
- Expected drop counts use a provisional at-least-one-per-shop model, assuming
  each currency appears at most once per shop. The assumption remains unverified.
- Detailed per-shop records for new sessions: detected offers and outcomes,
  purchases, scan duration, and refresh duration/outcome.
- Session-details viewer with purchased-versus-expected totals and per-shop drill-down.
- Detailed CSV/JSON exports for an individual run or all recorded runs, alongside
  the existing summary exports.
- Additive SQLite schema upgrade preserves existing session summaries. Older
  sessions do not gain shop details retroactively; stored expected values are
  not recalculated.
- Offline tests for duration formatting, detailed exports, and history migration.

## 1.0.0

- KDE Wayland Secret Shop automation with supervised purchasing and refresh limits.
- Automatic window activation, positioning, geometry checks and dynamic recognition scaling.
- Optional continuous PipeWire capture with Spectacle fallback.
- Purchase verification by disabled Buy-state and changed availability counter.
- Global Pause/Resume toggle, manual interventions and End session.
- Persistent session statistics, performance metrics, CSV/JSON exports and history management.
- Support for separate offers of the same currency in different shop rows.
- Local Arch PKGBUILD, desktop launcher and XDG user-data storage.
- Offline tests for geometry, limits, statistics, scaling and synthetic image matching.

