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
session (the same local API the game UI uses). If a Riot API key is configured (including when using official data mode),
Sightware can also request account and match data from `api.riotgames.com`. Public game metadata and artwork are downloaded from
`valorant-api.com`; optional update checks and source updates contact GitHub.
The overlay and display tools never access game processes.

---

## 🚀 Install (Windows 10 / 11)

### What you need

| Requirement | Notes |
|---|---|
| **Windows 10 or 11** (64-bit) | Display & overlay features are Windows-only |
| **Python 3.12+** | [python.org](https://www.python.org/downloads/) — tick **"Add python.exe to PATH"** during install |
| **VALORANT** (optional) | Without it, Sightware runs on clearly-labelled demo data |
| **NVIDIA GPU + driver** (optional) | Only needed for Digital Vibrance; everything else works on any GPU |

### Steps

1. **Download or clone this repository** to any folder, e.g. `C:\Tools\Sightware`.

2. *(Optional)* Copy `.env.example` to `.env` to set a Riot API key,
   choose a data source, or adjust rate limiting. The app loads this file at
   startup; environment variables already set in Windows take precedence.

3. **Double-click `install.bat`.** It checks your Python version, installs
   the pinned packages (`requests`, `python-dotenv`, `tzdata`, `rich`,
   `pillow` — five, that is it), verifies the install, and offers to launch.

4. **Double-click `start.bat`** to run Sightware any time
   (or `python run.py --console` in a terminal for debug logging).

5. *(Optional)* ⚙ **Settings** → *Start with Windows* adds Sightware to your
   Startup folder.

> **Prefer a packaged Windows app?** Run `build.bat` — it produces the
> PyInstaller `onedir` distribution in `dist\Sightware\`. The folder contains
> `Sightware.exe` and its runtime files; distribute the entire folder, not only
> the executable. Python is not needed on the target PC. Note: on PCs with
> **Smart App Control** enabled, unsigned freshly built executables can be
> blocked; run from source (steps 2–4), or distribute a signed build.

### First run

- With VALORANT open, the Live Board goes **LIVE · LOCAL CLIENT** and shows
  your real lobby. Without it, Sightware runs on demo data so you can explore
  everything.
- Data (history, sessions, crosshair library, display profiles) is created on
  first run under `backend\data\` when running from source. Packaged `onedir`
  builds keep it in `data\` beside `Sightware.exe` (with logs in `logs\`).
  These folders are yours: back them up; share crosshair presets with friends.

---

## ✨ Features

| Tab | What it does |
|---|---|
| **Live Board** | Full scoreboard: ranks, RR, peak rank, account level, party color chips, per-map win probability, agent portraits, smurf radar tags, K/D · HS% · WR recent form. Agent Select pick-advisor banner with your preferred pick and a stats-based recommendation. The FINAL match scoreboard card fills in the moment Riot publishes the match, fully sortable. |
| **Performance** | RR history chart with hover tooltips, win-rate / net-RR / personal-best cards, next-rank progress bar, per-agent & per-map splits, weekday/daypart schedule, promotion & demotion log, last 60 matches (click → full match report with round timeline), per-match notes/tags/bookmarks, play-calendar heatmap, multi-account switcher. |
| **Encounters** | Local smurf radar: everyone you played with or against (2+ games), W–L with/against, top agent, K/D & HS% alongside, rank/peak, last seen. |
| **Sessions** | Session tracker with goals (+RR, reach rank, N matches, stop-loss), live goal progress, archive with outcomes. |
| **Collection** | Skin collection value (VP + USD approx), wallet, rarity breakdown, top skins, recent acquisitions — inventory data is read locally from your client; public item metadata/artwork may be downloaded. |
| **Crosshair** | Full crosshair overlay: cross / circle / dot editor with per-line toggles, outline and alpha, a 32×32 pixel-art editor, PNG image crosshairs, preset library with one-click **Simple Sight import**, quickload hotkeys (F1–F4), hide/show hotkey (F10), aim-down-sights mode (hold MOUSE RIGHT to hide the crosshair or switch to a second one), optional gamepad bindings, per-app visibility whitelist. Live preview mirrors the overlay exactly; rendering is antialiased. |
| **Display** | ChromaDesk integrated: per-monitor resolution modes (favorites + Windows' own 15-second apply-or-revert confirmation), NVIDIA Digital Vibrance, whole-desktop saturation (0–300 % via the Magnification API), manual display profiles, restore-on-exit. |

Plus: ⚙ Settings dialog with every switch, queue & match alerts with toasts
and sounds, dark title bar, window/tab memory, and a two-press **Quit Sightware**.

---

## 🖼️ Screenshots

<div align="center">

**Crosshair Overlay — editor with live preview and preset library**

<img src="docs/crosshair.png" alt="Crosshair tab" width="90%">

**Display workspace — ChromaDesk engine (resolution, vibrance, saturation)**

<img src="docs/display.png" alt="Display tab" width="90%">

</div>

*(Live Board shown above is the built-in demo mode — no VALORANT needed for a
tour.)*

---

## 🎯 Crosshair overlay and anti-cheat (read this)

The overlay was designed **from the ground up to be as passive as possible**:

- **No hooks** — hotkeys are read with passive `GetAsyncKeyState` polling;
  nothing is installed into the input pipeline.
- **No process access** — Sightware never opens a handle to any game process,
  reads no memory, captures no frames.
- **A plain see-through window** — the overlay is a topmost layered window
  that only draws its own pixels; clicks pass straight through to your game.
- **Display tools** use Windows display APIs and the NVIDIA driver only.

That is the same category as common commercial crosshair overlays. Still, be
aware: **no third-party tool can be guaranteed with any anti-cheat**, and you
use it at your own discretion.

> **Borderless windowed required:** exclusive-fullscreen games own the whole
> display surface and hide *any* topmost overlay. Run VALORANT in
> **borderless windowed** mode to see the crosshair.

---

## 🔒 Privacy

Sightware is local-first. Settings, history, statistics, sessions, the crosshair
library and display profiles live on this PC. Live VALORANT data is read from
your own local Riot client session. Public game metadata and artwork can be
requested from `valorant-api.com`; if you configure a Riot API key or choose
official data mode, Sightware can also contact Riot's official API. GitHub is
contacted for version checks and source updates. Sightware does not send
telemetry or upload your local history,
settings, or crosshair library.

---

## 🧪 Tests

```text
python -I tests\smoke_core.py       # offline service/data checks
python -I tests\smoke_gui.py        # full app: every tab builds, boards flow
python -I tests\smoke_crosshair.py  # overlay engine, click-through, editor
python -I tests\smoke_display.py    # display engine, profiles, revert flow
```

The core test is headless and offline. The other three require a Windows
desktop session; the crosshair and display checks exercise Windows-specific APIs.

---

## 🏗️ Architecture

```
run.py                  entry point (puts backend/ on sys.path)
backend/                flat domain modules (riot_client, live_match, history,
                        encounter_log, session_tracker, inventory, ...)
  crosshair_*           overlay engine: store / render / input / overlay
  display_engine.py     ChromaDesk: display modes, NVAPI, magnification, profiles
gui/                    tkinter app: theme, widgets, tabs/, dialogs
tests/                  smoke tests (core checks are offline)
install.bat / start.bat / build.bat
Sightware.spec             PyInstaller spec for build.bat
```

Tab UIs are plain `tk.Frame`s registered in `gui/app.py`; heavy work runs on
worker threads and reaches the UI through a thread-safe queue.

---

## 📜 License and disclaimer

Released under the **GPL-3.0** license (see `LICENSE`). Includes the
ChromaDesk display engine by the same author.

VALORANT is a trademark of Riot Games, Inc. Sightware is an independent local
utility, not affiliated with or endorsed by Riot Games. Use of in-game
overlays is at your own discretion.
