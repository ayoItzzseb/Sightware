"""Offline Marvel Rivals catalog and local team-composition storage.

This first integration milestone deliberately does not connect to player APIs,
game processes, or Overwolf. Hero references and team compositions work offline.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

_DATA_DIR = Path(
    os.environ.get("VALTIX_DATA_DIR")
    or (Path(__file__).resolve().parent / "data")
)
_TEAM_PATH = _DATA_DIR / "marvel_rivals_teams.json"
_CATALOG_NAME = "marvel_heroes.json"
_LOCK = threading.RLock()
_MAX_TEAM_SIZE = 6
_MAX_TEAM_NAME = 48
_ALLOWED_ROLES = {"Vanguard", "Duelist", "Strategist"}


class MarvelRivalsError(Exception):
    """Base error for the local Marvel Rivals integration."""


class CatalogError(MarvelRivalsError):
    """The bundled hero catalog is missing or invalid."""


class TeamStoreError(MarvelRivalsError):
    """Saved team data could not be read or safely updated."""


def _catalog_path() -> Path:
    frozen_root = getattr(__import__("sys"), "_MEIPASS", None)
    if frozen_root:
        candidate = Path(frozen_root) / _CATALOG_NAME
        if candidate.is_file():
            return candidate
    return Path(__file__).resolve().with_name(_CATALOG_NAME)


def _load_catalog() -> dict:
    path = _catalog_path()
    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError(f"Could not load the bundled hero catalog: {exc}") from exc

    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise CatalogError("The bundled hero catalog has an unsupported format.")
    records = payload.get("heroes")
    if not isinstance(records, list) or not records:
        raise CatalogError("The bundled hero catalog is empty.")

    seen: set[str] = set()
    clean: list[dict] = []
    for item in records:
        if not isinstance(item, dict):
            raise CatalogError("The hero catalog contains an invalid entry.")
        hero_id = str(item.get("id") or "").strip()
        name = str(item.get("name") or "").strip()
        roles = item.get("roles")
        if (not hero_id or not name or hero_id in seen
                or not isinstance(roles, list) or not roles
                or any(role not in _ALLOWED_ROLES for role in roles)):
            raise CatalogError("The hero catalog contains an invalid or duplicate hero.")
        seen.add(hero_id)
        clean.append({"id": hero_id, "name": name, "roles": list(dict.fromkeys(roles))})
    clean.sort(key=lambda hero: hero["name"].casefold())
    return {
        "schema_version": 1,
        "snapshot": str(payload.get("snapshot") or "Unknown"),
        "verified_on": str(payload.get("verified_on") or ""),
        "sources": list(payload.get("sources") or []),
        "notes": list(payload.get("notes") or []),
        "heroes": clean,
    }


_CATALOG = _load_catalog()
_HERO_BY_ID = {hero["id"]: hero for hero in _CATALOG["heroes"]}


def list_heroes() -> list[dict]:
    """Return a defensive copy of the bundled hero catalog."""
    return [
        {"id": hero["id"], "name": hero["name"], "roles": list(hero["roles"])}
        for hero in _CATALOG["heroes"]
    ]


def get_hero(hero_id: str) -> dict | None:
    hero = _HERO_BY_ID.get(str(hero_id or "").strip())
    if hero is None:
        return None
    return {"id": hero["id"], "name": hero["name"], "roles": list(hero["roles"])}


def search_heroes(query: str = "", role: str = "All") -> list[dict]:
    """Search hero names and filter by role, returning sorted catalog entries."""
    needle = str(query or "").strip().casefold()
    selected_role = str(role or "All").strip()
    if selected_role not in {"All", *_ALLOWED_ROLES}:
        selected_role = "All"
    matches = []
    for hero in _CATALOG["heroes"]:
        if selected_role != "All" and selected_role not in hero["roles"]:
            continue
        if needle and needle not in hero["name"].casefold():
            continue
        matches.append({
            "id": hero["id"],
            "name": hero["name"],
            "roles": list(hero["roles"]),
        })
    return matches


def catalog_info() -> dict:
    """Return snapshot metadata and unique playable-hero/role counts."""
    return {
        "snapshot": _CATALOG["snapshot"],
        "verified_on": _CATALOG["verified_on"],
        "hero_count": len(_CATALOG["heroes"]),
        "role_count": len(_ALLOWED_ROLES),
        "flexible_hero_count": sum(
            1 for hero in _CATALOG["heroes"] if len(hero["roles"]) > 1),
        "team_up_count": len(_TEAM_UPS),
        "profile_count": len(_HERO_PROFILES),
    }


def validate_hero_ids(hero_ids: Any) -> list[str]:
    """Validate a saved composition and return its normalized hero IDs."""
    if not isinstance(hero_ids, (list, tuple)):
        raise ValueError("A team must contain a list of heroes.")
    normalized = [str(value or "").strip() for value in hero_ids]
    if not normalized:
        raise ValueError("Add at least one hero before saving a team.")
    if len(normalized) > _MAX_TEAM_SIZE:
        raise ValueError(f"A team can contain at most {_MAX_TEAM_SIZE} heroes.")
    if any(not value for value in normalized):
        raise ValueError("A team contains an empty hero selection.")
    if len(set(normalized)) != len(normalized):
        raise ValueError("A hero can only appear once in a team.")
    unknown = [value for value in normalized if value not in _HERO_BY_ID]
    if unknown:
        raise ValueError(f"Unknown hero ID: {unknown[0]}")
    return normalized


def _clean_stored_team(item: Any) -> dict:
    if not isinstance(item, dict):
        raise TeamStoreError("Saved team data contains an invalid entry.")
    team_id = str(item.get("id") or "").strip()
    name = str(item.get("name") or "").strip()
    hero_ids = item.get("hero_ids")
    if not team_id or not name or len(name) > _MAX_TEAM_NAME:
        raise TeamStoreError("Saved team data contains an invalid ID or name.")
    try:
        hero_ids = validate_hero_ids(hero_ids)
    except ValueError as exc:
        raise TeamStoreError(f"Saved team '{name}' is invalid: {exc}") from exc
    if any(ord(char) < 32 for char in name):
        raise TeamStoreError("Saved team names cannot contain control characters.")
    try:
        created_at = int(item.get("created_at") or 0)
        updated_at = int(item.get("updated_at") or 0)
    except (TypeError, ValueError, OverflowError) as exc:
        raise TeamStoreError(f"Saved team '{name}' has invalid timestamps.") from exc
    return {
        "id": team_id,
        "name": name,
        "hero_ids": hero_ids,
        "created_at": created_at,
        "updated_at": updated_at,
    }


def _read_teams_unlocked() -> list[dict]:
    if not _TEAM_PATH.exists():
        return []
    try:
        with _TEAM_PATH.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        # Never replace unreadable user data with an empty store.
        raise TeamStoreError(
            f"Could not read saved teams; the existing file was left untouched: {exc}"
        ) from exc
    if (not isinstance(payload, dict) or payload.get("schema_version") != 1
            or not isinstance(payload.get("teams"), list)):
        raise TeamStoreError(
            "Saved teams use an unsupported format; the existing file was left untouched."
        )
    teams = [_clean_stored_team(item) for item in payload["teams"]]
    ids = [team["id"] for team in teams]
    if len(ids) != len(set(ids)):
        raise TeamStoreError("Saved teams contain duplicate IDs.")
    return teams


def _write_teams_unlocked(teams: list[dict]) -> None:
    payload = {"schema_version": 1, "teams": teams}
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            dir=str(_DATA_DIR), prefix=".marvel-rivals-teams-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, _TEAM_PATH)
        finally:
            if os.path.exists(temp_name):
                try:
                    os.remove(temp_name)
                except OSError:
                    pass
    except OSError as exc:
        raise TeamStoreError(f"Could not save teams: {exc}") from exc


def list_teams() -> list[dict]:
    with _LOCK:
        return [dict(team, hero_ids=list(team["hero_ids"]))
                for team in _read_teams_unlocked()]


def save_team(name: str, hero_ids: Any, team_id: str | None = None) -> dict:
    clean_name = str(name or "").strip()
    if not clean_name:
        raise ValueError("Enter a name for this team.")
    if any(ord(char) < 32 for char in clean_name):
        raise ValueError("Team names cannot contain control characters.")
    if len(clean_name) > _MAX_TEAM_NAME:
        raise ValueError(f"Team names must be {_MAX_TEAM_NAME} characters or fewer.")
    clean_ids = validate_hero_ids(hero_ids)

    with _LOCK:
        teams = _read_teams_unlocked()
        now = int(time.time())
        if team_id:
            existing = next((team for team in teams if team["id"] == team_id), None)
            if existing is None:
                raise ValueError("The selected saved team no longer exists.")
            existing.update(name=clean_name, hero_ids=clean_ids, updated_at=now)
            saved = existing
        else:
            saved = {
                "id": uuid.uuid4().hex,
                "name": clean_name,
                "hero_ids": clean_ids,
                "created_at": now,
                "updated_at": now,
            }
            teams.append(saved)
        _write_teams_unlocked(teams)
        return dict(saved, hero_ids=list(saved["hero_ids"]))


def delete_team(team_id: str) -> bool:
    key = str(team_id or "").strip()
    if not key:
        return False
    with _LOCK:
        teams = _read_teams_unlocked()
        remaining = [team for team in teams if team["id"] != key]
        if len(remaining) == len(teams):
            return False
        _write_teams_unlocked(remaining)
        return True



_TEAMUP_CATALOG_NAME = "marvel_team_ups.json"


def _teamup_catalog_path() -> Path:
    """Resolve the Team-Up data in source and PyInstaller layouts."""
    frozen_root = getattr(__import__("sys"), "_MEIPASS", None)
    if frozen_root:
        candidate = Path(frozen_root) / _TEAMUP_CATALOG_NAME
        if candidate.is_file():
            return candidate
    return Path(__file__).resolve().with_name(_TEAMUP_CATALOG_NAME)


def _load_teamup_catalog() -> list[dict]:
    path = _teamup_catalog_path()
    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError(f"Could not load the bundled Team-Up catalog: {exc}") from exc

    if not isinstance(payload, dict):
        raise CatalogError("The bundled Team-Up catalog has an unsupported format.")
    records = payload.get("team_ups")
    if (payload.get("schema_version") != 1 or not isinstance(records, list)
            or len(records) != 112 or payload.get("count") != len(records)):
        raise CatalogError("The bundled Team-Up catalog has an unsupported format.")

    clean: list[dict] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    owned_counts = {hero_id: 0 for hero_id in _HERO_BY_ID}
    for item in records:
        if not isinstance(item, dict):
            raise CatalogError("The Team-Up catalog contains an invalid entry.")
        teamup_id = str(item.get("id") or "").strip()
        name = str(item.get("name") or "").strip()
        hero_id = str(item.get("hero_id") or "").strip()
        partner_id = str(item.get("partner_id") or "").strip()
        if (not teamup_id or not name or teamup_id in seen_ids
                or name.casefold() in seen_names
                or hero_id not in _HERO_BY_ID
                or partner_id not in _HERO_BY_ID
                or hero_id == partner_id):
            raise CatalogError("The Team-Up catalog contains an invalid or duplicate pairing.")
        seen_ids.add(teamup_id)
        seen_names.add(name.casefold())
        owned_counts[hero_id] += 1
        clean.append({
            "id": teamup_id,
            "name": name,
            "hero_id": hero_id,
            "partner_id": partner_id,
        })

    if any(count != 2 for count in owned_counts.values()):
        raise CatalogError("Every hero must have exactly two Team-Up entries.")
    clean.sort(key=lambda item: item["name"].casefold())
    return clean


_TEAM_UPS = _load_teamup_catalog()
_TEAM_UP_BY_ID = {item["id"]: item for item in _TEAM_UPS}


def list_team_ups() -> list[dict]:
    """Return all Team-Ups as defensive copies."""
    return [dict(item) for item in _TEAM_UPS]


def search_team_ups(query: str = "", hero_id: str = "All") -> list[dict]:
    """Search Team-Up names or participants, optionally filtering to one hero."""
    needle = str(query or "").strip().casefold()
    selected_hero = str(hero_id or "All").strip()
    if selected_hero != "All" and selected_hero not in _HERO_BY_ID:
        return []
    matches = []
    for item in _TEAM_UPS:
        hero_name = _HERO_BY_ID[item["hero_id"]]["name"]
        partner_name = _HERO_BY_ID[item["partner_id"]]["name"]
        if selected_hero != "All" and selected_hero not in (
                item["hero_id"], item["partner_id"]):
            continue
        if needle and not any(
                needle in value.casefold()
                for value in (item["name"], hero_name, partner_name)):
            continue
        matches.append(dict(item))
    return matches


def get_available_team_ups(hero_ids: Any) -> list[dict]:
    """Return Team-Ups made available by including both required heroes.

    This reports eligible pairings, not equipped loadouts. Players still choose
    which Team-Up loadout to equip in the game.
    """
    if hero_ids is None:
        return []
    if not isinstance(hero_ids, (list, tuple)):
        raise ValueError("A team must contain a list of heroes.")
    if not hero_ids:
        return []
    selected = set(validate_hero_ids(hero_ids))
    return [
        dict(item) for item in _TEAM_UPS
        if item["hero_id"] in selected and item["partner_id"] in selected
    ]



_PROFILE_CATALOG_NAME = "marvel_hero_profiles.json"
_ALLOWED_PROFILE_TAGS = {
    "frontline", "protection", "mobility", "healing", "team-support",
    "recovery", "space-control", "area-control", "disruption",
    "transformation", "sustain", "constructs", "stealth", "awareness",
    "utility", "flexible-role", "agility", "positioning",
}


def _profile_catalog_path() -> Path:
    """Resolve the hero-profile data in source and PyInstaller layouts."""
    frozen_root = getattr(__import__("sys"), "_MEIPASS", None)
    if frozen_root:
        candidate = Path(frozen_root) / _PROFILE_CATALOG_NAME
        if candidate.is_file():
            return candidate
    return Path(__file__).resolve().with_name(_PROFILE_CATALOG_NAME)


def _load_profile_catalog() -> list[dict]:
    path = _profile_catalog_path()
    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError(f"Could not load the bundled hero profiles: {exc}") from exc

    if not isinstance(payload, dict):
        raise CatalogError("The bundled hero-profile catalog has an unsupported format.")
    records = payload.get("profiles")
    if (payload.get("schema_version") != 1 or not isinstance(records, list)
            or len(records) != len(_HERO_BY_ID)
            or payload.get("count") != len(records)):
        raise CatalogError("The bundled hero-profile catalog has an unsupported format.")

    clean: list[dict] = []
    seen: set[str] = set()
    for item in records:
        if not isinstance(item, dict):
            raise CatalogError("The hero-profile catalog contains an invalid entry.")
        hero_id = str(item.get("hero_id") or "").strip()
        summary = str(item.get("summary") or "").strip()
        tags = item.get("focus_tags")
        if (hero_id not in _HERO_BY_ID or hero_id in seen
                or len(summary) < 20 or len(summary) > 180
                or any(ord(char) < 32 for char in summary)
                or not isinstance(tags, list) or not tags
                or any(not isinstance(tag, str) or tag not in _ALLOWED_PROFILE_TAGS
                       for tag in tags)
                or len(tags) != len(set(tags))):
            raise CatalogError("The hero-profile catalog contains an invalid or duplicate profile.")
        seen.add(hero_id)
        clean.append({
            "hero_id": hero_id,
            "summary": summary,
            "focus_tags": list(tags),
        })
    if seen != set(_HERO_BY_ID):
        raise CatalogError("The hero-profile catalog does not cover the full hero roster.")
    clean.sort(key=lambda item: _HERO_BY_ID[item["hero_id"]]["name"].casefold())
    return clean


_HERO_PROFILES = _load_profile_catalog()
_HERO_PROFILE_BY_ID = {item["hero_id"]: item for item in _HERO_PROFILES}


def get_hero_profile(hero_id: str) -> dict | None:
    """Return a hero profile with its role and all associated Team-Up options."""
    key = str(hero_id or "").strip()
    hero = _HERO_BY_ID.get(key)
    profile = _HERO_PROFILE_BY_ID.get(key)
    if hero is None or profile is None:
        return None
    pairings = search_team_ups(hero_id=key)
    team_ups = []
    for item in pairings:
        other_id = (
            item["partner_id"] if item["hero_id"] == key else item["hero_id"]
        )
        team_ups.append({
            "id": item["id"],
            "name": item["name"],
            "partner_id": other_id,
            "partner_name": _HERO_BY_ID[other_id]["name"],
        })
    return {
        "hero_id": key,
        "name": hero["name"],
        "roles": list(hero["roles"]),
        "summary": profile["summary"],
        "focus_tags": list(profile["focus_tags"]),
        "team_ups": team_ups,
    }
