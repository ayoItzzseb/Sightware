"""Persistent user-authored notes for the encounter tracker.

Notes live beside the other local backend data. Writes are atomic, bounded and
protected by a lock so the GUI never truncates the previous file on failure.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from pathlib import Path

from sightwarelog import get_logger

_DATA_DIR = Path(os.environ.get("VALTIX_DATA_DIR") or
                 (Path(__file__).resolve().parent / "data"))
_PATH = _DATA_DIR / "encounter-notes.json"
# Older GUI builds resolved this path relative to gui/tabs, which could create
# a separate gui/backend/data folder. Read it as a migration source only.
_LEGACY_PATH = Path(__file__).resolve().parents[1] / "gui" / "backend" / "data" / "encounter-notes.json"
_LOCK = threading.RLock()
_LOG = get_logger("encounter_notes")
_MAX_NOTES = 5000
_MAX_KEY = 128
_MAX_NOTE = 1000


def _normalise(raw: object) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for key, value in raw.items():
        name = str(key or "").strip().lower()[:_MAX_KEY]
        if not name or not isinstance(value, str):
            continue
        note = value.strip()[:_MAX_NOTE]
        if note:
            out[name] = note
    if len(out) > _MAX_NOTES:
        out = dict(list(out.items())[-_MAX_NOTES:])
    return out


def _read(path: Path) -> dict[str, str]:
    try:
        with path.open("r", encoding="utf-8") as fh:
            return _normalise(json.load(fh))
    except FileNotFoundError:
        return {}
    except Exception:
        _LOG.exception("Could not read encounter notes from %s", path)
        try:
            path.replace(path.with_name(
                path.name + f".unreadable-{time.time_ns()}"))
        except OSError:
            _LOG.exception("Could not preserve unreadable encounter notes")
        return {}


def _write(notes: dict[str, str]) -> bool:
    temp_name = None
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            dir=str(_DATA_DIR), prefix=".encounter-notes-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(notes, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temp_name, _PATH)
        return True
    except Exception:
        _LOG.exception("Could not save encounter notes")
        return False
    finally:
        if temp_name and os.path.exists(temp_name):
            try:
                os.remove(temp_name)
            except OSError:
                _LOG.exception("Could not remove temporary encounter-notes file")


_STORE = _read(_PATH)
if not _STORE and _LEGACY_PATH != _PATH and _LEGACY_PATH.exists():
    _STORE = _read(_LEGACY_PATH)
    if _STORE:
        with _LOCK:
            _write(_STORE)


def all() -> dict[str, str]:
    with _LOCK:
        return dict(_STORE)


def get(key: str | None) -> str:
    name = str(key or "").strip().lower()[:_MAX_KEY]
    if not name:
        return ""
    with _LOCK:
        return _STORE.get(name, "")


def set_note(key: str | None, note: str | None) -> bool:
    name = str(key or "").strip().lower()[:_MAX_KEY]
    if not name:
        return False
    value = str(note or "").strip()[:_MAX_NOTE]
    with _LOCK:
        updated = dict(_STORE)
        if value:
            updated[name] = value
        else:
            updated.pop(name, None)
        if len(updated) > _MAX_NOTES:
            updated = dict(list(updated.items())[-_MAX_NOTES:])
        if not _write(updated):
            return False
        _STORE.clear()
        _STORE.update(updated)
        return True
