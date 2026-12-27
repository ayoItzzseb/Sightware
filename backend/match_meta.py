from __future__ import annotations


import json
import os
import tempfile
import threading
import time

from sightwarelog import get_logger

_DATA_DIR = os.environ.get("VALTIX_DATA_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
_PATH = os.path.join(_DATA_DIR, "match_meta.json")
_LOCK = threading.RLock()
_LOG = get_logger("match_meta")
_PRESERVE_SOURCE = False


def _load() -> dict:
    global _PRESERVE_SOURCE
    try:
        with open(_PATH, encoding="utf-8") as fh:
            raw = json.load(fh)
        if isinstance(raw, dict) and raw.get("version") == 1 and isinstance(raw.get("accounts"), dict):
            return raw
        version = raw.get("version") if isinstance(raw, dict) else None
        if isinstance(version, int) and not isinstance(version, bool) and version > 1:
            _PRESERVE_SOURCE = True
            _LOG.error("Match metadata uses unsupported future version %s; preserving original file", version)
            return {"version": 1, "accounts": {}}
        raise ValueError("Match metadata has an unsupported structure.")
    except FileNotFoundError:
        return {"version": 1, "accounts": {}}
    except Exception:
        _LOG.exception("Match metadata could not be read; preserving the unreadable file")
        try:
            os.replace(_PATH, f"{_PATH}.unreadable-{time.time_ns()}")
        except OSError:
            _LOG.exception("Could not quarantine the unreadable match metadata file")
    return {"version": 1, "accounts": {}}


def _save() -> None:
    if _PRESERVE_SOURCE:
        return
    try:
        os.makedirs(_DATA_DIR, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=_DATA_DIR, prefix=".match-meta-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(_STORE, fh, ensure_ascii=False, separators=(",", ":"))
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, _PATH)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
    except Exception:
        _LOG.exception("Failed to persist match metadata")


_STORE = _load()


def get_all(puuid: str | None) -> dict:
    if not puuid:
        return {}
    with _LOCK:
        return {key: dict(value) for key, value in _STORE.setdefault("accounts", {}).get(str(puuid), {}).items()}


def get_one(puuid: str | None, match_id: str) -> dict:
    default = {"note": "", "tags": [], "bookmarked": False}
    if not puuid or not match_id:
        return default
    with _LOCK:
        return dict(_STORE.setdefault("accounts", {}).get(str(puuid), {})
                    .get(match_id, default))


def update(puuid: str | None, match_id: str, payload: object) -> dict:
    if not puuid or not match_id:
        return {"ok": False, "message": "An active account and match are required."}
    body = payload if isinstance(payload, dict) else {}
    note = str(body.get("note") or "").strip()[:500]
    tags = []
    for raw in body.get("tags") or []:
        tag = str(raw).strip()[:24]
        if tag and tag.lower() not in {item.lower() for item in tags}:
            tags.append(tag)
        if len(tags) == 5:
            break
    meta = {"note": note, "tags": tags, "bookmarked": bool(body.get("bookmarked")),
            "updatedAt": int(time.time())}
    with _LOCK:
        account = _STORE.setdefault("accounts", {}).setdefault(str(puuid), {})
        if note or tags or meta["bookmarked"]:
            account[match_id] = meta
        else:
            account.pop(match_id, None)
        _save()
    return {"ok": True, "matchId": match_id, "meta": meta}
