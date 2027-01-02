<div align="center">

# Sightware

**Live VALORANT scoreboard, crosshair overlay, and display workspace in one
local-first native Windows app. No web dashboard, browser, or hosted server.**

Live Board · Performance · Encounters · Sessions · Collection ·
**Crosshair Overlay** · **Display (ChromaDesk)**

<img src="docs/live-board.png" alt="Sightware Live Board (demo data)" width="90%">

</div>

---

Sightware is a ground-up native tkinter rebuild of the old Flask + web dashboard
*plus* two built-in power tools:

- **Crosshair Overlay** — a fully featured crosshair editor and a
  click-through always-on-top overlay for borderless-windowed games.
- **Display workspace** — ChromaDesk's monitor controls: resolution modes,
  NVIDIA Digital Vibrance, desktop saturation, and display profiles.

Your settings, match history, sessions, crosshair presets, and display profiles
are stored locally. By default, live game data is read from your own Riot client
session (the same local API the game UI uses). If a Riot API key is configured
(including when using official data mode), Sightware can also request account
and match data from `api.riotgames.com`. Public game metadata and artwork are
downloaded from `valorant-api.com`; optional update checks and source updates
contact GitHub. The overlay and display tools never access game processes.

- **Marvel Rivals workspace (offline integration)** — 56 searchable hero profiles with role context and broad kit-focus references, a Season 11.5 Team-Up planner with all 112 pairings, six-hero composition pairing detection, and locally saved teams. It does not connect to player accounts, external statistics APIs or live game events.

---

## 🚀 Download and install (Windows 10 / 11)

**For most users, download the Windows package from
[GitHub Releases](https://github.com/ayoItzzseb/Sightware/releases).**

1. Download the `Sightware-v5.0.0-windows.zip` release asset (or the
   corresponding Windows package attached to the latest release).
2. Extract the ZIP to a folder where you want to keep Sightware.
3. Open the extracted folder and launch `Sightware.exe`.

The Windows package is a PyInstaller **onedir** build. It includes the
application runtime, so **Python is not required** on the target PC. Keep the
entire extracted `Sightware` folder together: do not move or distribute only
`Sightware.exe`.

> **Windows security notice:** Sightware's packaged executable is currently
> unsigned. Windows Smart App Control or antivirus software may warn about or
> block a newly built executable. Only run software you trust, and obtain
> releases from this official repository.

### Alternative: run from source

Use this route if you want to work with the source code or prefer a Python
installation.

**Requirements**

| Requirement | Notes |
|---|---|
| **Windows 10 or 11 (64-bit)** | Display and overlay features are Windows-only |
| **Python 3.12+** | [python.org](https://www.python.org/downloads/); enable **Add python.exe to PATH** |
| **VALORANT** | Optional; without it, Sightware runs on clearly labelled demo data |
| **NVIDIA GPU + driver** | Optional; required only for NVIDIA Digital Vibrance |

**Steps**

1. Download or clone this repository.
2. *(Optional)* Copy `.env.example` to `.env` to set a Riot API key,
   choose a data source, or adjust rate limiting. Environment variables
   already set in Windows take precedence.
3. Double-click `install.bat`. It checks Python, installs the pinned
   dependencies, verifies the installation, and offers to launch.
4. Double-click `start.bat` whenever you want to run Sightware
   (or use `python run.py --console` in a terminal for debug logging).

### Build the Windows package yourself

Developers can build the same PyInstaller onedir layout locally:

1. Install Python 3.12+ and the source dependencies using `install.bat`.
2. Run `build.bat`.
3. Find the packaged application in `dist\\Sightware\\`.

The build script installs PyInstaller at build time. Distribute the complete
`dist\\Sightware\\` folder, not only the executable. Python is not needed
on the target PC.

### First run and data storage

- With VALORANT open, the Live Board goes **LIVE · LOCAL CLIENT** and shows
  your real lobby. Without it, Sightware runs on demo data so you can explore
  everything.
- When running from source, user data is created under `backend\\data\\`.
  Packaged onedir builds keep data in `data\\` beside `Sightware.exe`,
  with logs in `logs\\`. Back up these folders if you want to preserve your
  history, sessions, crosshair library, and display profiles.

---

## ✨ Features

| Tab | What it does |
|---|---|
| **Live Board** | Full scoreboard: ranks, RR, peak rank, account level, party color chips, per-map win probability, agent portraits, smurf radar tags, K/D · HS% · WR recent form. Agent Select pick-advisor banner with your preferred pick and a stats-based recommendation. The final match scoreboard card fills in when Riot publishes the match, fully sortable. |
| **Performance** | RR history chart with hover tooltips, win-rate / net-RR / personal-best cards, next-rank progress bar, per-agent and per-map splits, weekday/daypart schedule, promotion and demotion log, last 60 matches (click for a full match report with round timeline), per-match notes/tags/bookmarks, play-calendar heatmap, multi-account switcher. |
| **Encounters** | Local smurf radar: players encountered in 2+ games, W–L with/against, top agent, K/D and HS%, rank/peak, last seen. |
| **Sessions** | Session tracker with goals (+RR, reach rank, N matches, stop-loss), live goal progress, and an archive with outcomes. |
| **Collection** | Skin collection value (VP + approximate USD), wallet, rarity breakdown, top skins, recent acquisitions. Inventory data is read locally from your client; public item metadata and artwork may be downloaded. |
| **Crosshair** | Crosshair overlay with cross / circle / dot editor, per-line toggles, outline and alpha, 32×32 pixel-art editor, PNG image crosshairs, preset library with one-click **Simple Sight import**, quickload hotkeys (F1–F4), hide/show hotkey (F10), aim-down-sights mode, optional gamepad bindings, and per-app visibility whitelist. Live preview mirrors the overlay rendering. |
| **Display** | ChromaDesk integration: per-monitor resolution modes (with Windows' own 15-second apply-or-revert confirmation), NVIDIA Digital Vibrance, whole-desktop saturation via the Magnification API, manual display profiles, and restore-on-exit. |
| **Marvel Rivals** | Offline reference for 56 hero profiles with role context, high-level kit-focus categories and per-hero Team-Up options, plus all 112 Season 11.5 pairings, search filters, available-pair detection in the six-hero team builder, and saved local compositions. Pairings are eligible options, not automatically equipped loadouts. Player statistics and match history are not connected. |

Plus: Settings dialog with every switch, queue and match alerts with toasts
and sounds, dark title bar, window/tab memory, and a two-press **Quit
Sightware** flow.

---

## 🖼️ Screenshots

<div align="center">

**Crosshair Overlay — editor with live preview and preset library**

<img src="docs/crosshair.png" alt="Sightware Crosshair tab" width="90%">

**Display workspace — ChromaDesk engine (resolution, vibrance, saturation)**

<img src="docs/display.png" alt="Sightware Display tab" width="90%">

</div>

*(The Live Board shown above uses built-in demo data. You do not need
VALORANT installed to explore demo mode.)*

---

## 🎯 Crosshair overlay and anti-cheat

The overlay was designed to be as passive as possible:

- **No hooks** — hotkeys are read with passive `GetAsyncKeyState` polling;
  nothing is installed into the input pipeline.
- **No process access** — Sightware does not open handles to game processes,
  read game memory, or capture game frames.
- **A transparent overlay window** — a topmost layered window draws its own
  pixels; clicks pass through to the game.
- **Display tools** use Windows display APIs and the NVIDIA driver only.

No third-party tool can be guaranteed compatible with every anti-cheat.
Use overlays at your own discretion.

> **Borderless windowed required:** exclusive-fullscreen games may hide
> topmost overlays. Use **borderless windowed** mode if the crosshair is not
> visible.

---

## 🔒 Privacy

Sightware is local-first. Settings, history, statistics, sessions, the
crosshair library, and display profiles are stored on your PC. Live VALORANT
data is read from your own local Riot client session by default. Public game
metadata and artwork may be requested from `valorant-api.com`; if you configure
a Riot API key or choose official data mode, Sightware can also contact Riot's
official API. GitHub is contacted for version checks and source updates.
Sightware does not send telemetry or upload your local history, settings, or
crosshair library.

---

## 🧪 Tests and CI

Run the checks from the repository root:

```powershell
python -I tests\smoke_core.py
python -I tests\smoke_regressions.py
python -I tests\smoke_gui.py
python -I tests\smoke_crosshair.py
python -I tests\smoke_display.py
```

The core and regression checks are headless. The GUI, crosshair, and display
smoke tests require a Windows desktop session; the crosshair and display
checks exercise Windows-specific APIs.

The GitHub Actions **Windows smoke checks** workflow runs Python compilation,
the headless core and regression checks, builds the PyInstaller onedir package,
verifies the executable and bundled version, and uploads the build artifact.
It does not replace interactive testing on a normal Windows desktop.

---

## 🏗️ Architecture

```
run.py                    entry point (puts backend/ on sys.path)
backend/                  flat domain modules (Riot client, live match,
                          history, encounter log, session tracker, inventory)
  crosshair_*             overlay engine: store / render / input / overlay
  display_engine.py       ChromaDesk: display modes, NVAPI, magnification,
                          profiles
gui/                      tkinter app: theme, widgets, tabs/, dialogs
tests/                    headless and Windows desktop smoke tests
install.bat / start.bat / build.bat
Sightware.spec             PyInstaller spec for the onedir Windows package
```

Tab UIs are plain `tk.Frame` instances registered in `gui/app.py`; heavy
work runs on worker threads and reaches the UI through a thread-safe queue.

---

## 📜 License and disclaimer

Released under the **GPL-3.0** license (see [LICENSE](LICENSE)). Includes the
ChromaDesk display engine by the same author.

VALORANT is a trademark of Riot Games, Inc. Sightware is an independent local
utility, not affiliated with or endorsed by Riot Games. Use of in-game
overlays is at your own discretion.
