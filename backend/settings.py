from __future__ import annotations

import json
import os
import tempfile
import threading
import time

from sightwarelog import get_logger

from agents import resolve_agent
from vconstants import MAPS

_DATA_DIR = os.environ.get("VALTIX_DATA_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
_PATH = os.path.join(_DATA_DIR, "settings.json")
_LOCK = threading.RLock()
_LOG = get_logger("settings")

REGIONS = ["na", "eu", "ap", "kr", "latam", "br"]

DEFAULTS = {
    "region": "auto",
    "assistantEnabled": True,
    "assistantAutoStart": True,
    "quickLockEnabled": False,
    "quickLockPolicyAck": False,
    "rememberAgent": True,
    "preferredAgent": None,
    "perMap": {},
    "dashboardEnabled": True,
    "openDashboardOnLaunch": True,
    "hideTerminalOnLaunch": True,
    "localHistoryEnabled": True,
    "includeLiveStats": True,
    "loadArt": True,
    "autoUpdates": False,
    "soundAlerts": True,
    "startWithWindows": False,
    "windowGeometry": "",
    "lastTab": "",
    "uiTheme": "signal",
    "onboarded": False,
    "lowImpactInGame": True,
    "lastVersion": "",
}

_BOOL_KEYS = {k for k, v in DEFAULTS.items() if isinstance(v, bool)}


def _coerce(key: str, value):
    default = DEFAULTS.get(key)
    if key in _BOOL_KEYS:
        return value if isinstance(value, bool) else default
    if key == "region":
        value = str(value or "auto").strip().lower()
        return value if value in ("auto", *REGIONS) else "auto"
    if key == "uiTheme":
        value = str(value or "signal").strip().lower()
        return value if value in ("signal", "classic", "violet") else "signal"
    if key == "perMap":
        out: dict[str, str] = {}
        if isinstance(value, dict):
            for map_name, agent in value.items():
                m = str(map_name or "").strip()
                a = resolve_agent(str(agent or ""))
                if m in MAPS and a:
                    out[m] = a["name"]
        return out
    if key == "preferredAgent":
        if value in (None, ""):
            return None
        agent = resolve_agent(str(value))
        return agent["name"] if agent else None
    if key == "includeLiveStats":
        return value if isinstance(value, bool) else DEFAULTS["includeLiveStats"]
    return value if value is None or isinstance(value, type(default)) else default


_CACHE: dict = {"mtime": None, "raw": {}}


def _load_raw() -> dict:
    """Parsed settings.json, cached and invalidated on file mtime change.
    get()/all_settings() run several times per poll — re-reading the file
    each time is wasteful disk churn."""
    try:
        mtime = os.path.getmtime(_PATH)
    except OSError:
        return {}
    with _LOCK:
        if _CACHE["mtime"] == mtime:
            return _CACHE["raw"]
        try:
            with open(_PATH, encoding="utf-8") as fh:
                raw = json.load(fh)
            raw = raw if isinstance(raw, dict) else {}
        except json.JSONDecodeError:
            # Preserve malformed user settings for recovery instead of silently
            # leaving the damaged file in place until the next save.
            quarantine = f"{_PATH}.unreadable-{int(time.time())}"
            try:
                os.replace(_PATH, quarantine)
                _LOG.error("Invalid settings JSON was preserved at %s", quarantine)
            except OSError:
                _LOG.exception("Could not quarantine invalid settings file")
            raw = {}
        except OSError:
            _LOG.exception("Could not read settings file: %s", _PATH)
            raw = {}
        except Exception:
            _LOG.exception("Unexpected settings load failure")
            raw = {}
        _CACHE["mtime"] = mtime
        _CACHE["raw"] = raw
        return raw


def _migrate(raw: dict) -> dict:
    out = dict(raw)
    if "dryRun" in raw:
        out["quickLockPolicyAck"] = bool(raw.get("quickLockPolicyAck", False))
        out.pop("dryRun", None)
    if "agent" in raw:
        out.setdefault("preferredAgent", raw.get("agent"))
        out.pop("agent", None)
    if "perMap" in raw and not isinstance(raw.get("perMap"), dict):
        out.pop("perMap", None)
    for legacy in ("mode", "delay", "autoRefresh", "remoteMode",
                   "discordRpc", "telemetry", "appearOffline",
                   "instalockEnabled", "instalockPolicyAck",
                   "instalockAgent"):
        out.pop(legacy, None)
    return out


def all_settings() -> dict:
    with _LOCK:
        raw = _migrate(_load_raw())
        out = {}
        for key, default in DEFAULTS.items():
            out[key] = _coerce(key, raw.get(key, default)) if key in raw else default
        return out


def get(key: str):
    if key not in DEFAULTS:
        raise KeyError(key)
    with _LOCK:
        raw = _migrate(_load_raw())
        if key not in raw:
            return DEFAULTS[key]
        return _coerce(key, raw[key])


def update(incoming: dict) -> dict:
    incoming = incoming if isinstance(incoming, dict) else {}
    clean = {k: v for k, v in incoming.items() if k in DEFAULTS}
    with _LOCK:
        merged = all_settings()
        for key, value in clean.items():
            merged[key] = _coerce(key, value)
        os.makedirs(_DATA_DIR, exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            dir=_DATA_DIR, prefix=".settings-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(merged, fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, _PATH)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    _LOG.exception("Could not remove temporary settings file")
        try:
            _CACHE["mtime"] = os.path.getmtime(_PATH)
            _CACHE["raw"] = dict(merged)
        except OSError:
            _CACHE["mtime"] = None
        return merged


def quick_lock_allowed() -> bool:
    return bool(get("quickLockEnabled")) and bool(get("quickLockPolicyAck"))
