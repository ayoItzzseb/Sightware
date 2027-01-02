"""Headless tests for the offline Marvel Rivals integration.

Run with: python -I tests/smoke_marvel_rivals.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BACKEND))

_TEMP_DATA = tempfile.TemporaryDirectory(prefix="sightware-marvel-")
os.environ["VALTIX_DATA_DIR"] = _TEMP_DATA.name
os.environ["SIGHTWARE_LOG_DIR"] = str(Path(_TEMP_DATA.name) / "logs")

import marvel_rivals as marvel  # noqa: E402


def check(name: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(name)
    print(f"[OK] {name}")


def expect_error(name: str, fn, error_type) -> None:
    try:
        fn()
    except error_type:
        print(f"[OK] {name}")
        return
    raise AssertionError(name)


def main() -> int:
    heroes = marvel.list_heroes()
    info = marvel.catalog_info()
    ids = [hero["id"] for hero in heroes]
    check("catalog contains 56 unique playable heroes",
          info["hero_count"] == 56 and len(ids) == len(set(ids)) == 56)
    check("catalog has the Season 11.5 snapshot metadata",
          info["snapshot"] == "Season 11.5"
          and info["verified_on"] == "2027-01-02")
    check("role-specific roster counts match the snapshot",
          sum(hero["roles"] == ["Vanguard"] for hero in heroes) == 15
          and sum(hero["roles"] == ["Duelist"] for hero in heroes) == 27
          and sum(hero["roles"] == ["Strategist"] for hero in heroes) == 13)
    check("Deadpool is one flexible hero entry",
          len([hero for hero in heroes if hero["id"] == "deadpool"]) == 1
          and marvel.get_hero("deadpool")["roles"]
          == ["Vanguard", "Duelist", "Strategist"])
    check("search is case-insensitive",
          [hero["name"] for hero in marvel.search_heroes("spider")]
          == ["Spider-Man"])
    check("role filters include only matching heroes",
          all("Strategist" in hero["roles"]
              for hero in marvel.search_heroes(role="Strategist")))
    check("unknown role filters safely fall back to all heroes",
          len(marvel.search_heroes(role="invalid")) == 56)

    profiles = [marvel.get_hero_profile(hero_id) for hero_id in ids]
    check("all 56 heroes have a profile",
          len(profiles) == 56 and all(profile is not None for profile in profiles))
    check("profile summaries and focus tags are populated",
          all(20 <= len(profile["summary"]) <= 180
              and profile["focus_tags"]
              and all(isinstance(tag, str) and tag for tag in profile["focus_tags"])
              for profile in profiles))
    check("profiles retain the hero's authoritative roles",
          all(profile["roles"] == marvel.get_hero(profile["hero_id"])["roles"]
              for profile in profiles))
    check("profile Team-Up options resolve to named partner heroes",
          all(len(profile["team_ups"]) >= 2
              and all(item["partner_id"] in ids and item["partner_name"]
                      for item in profile["team_ups"])
              for profile in profiles))
    check("profile catalog count is included in metadata",
          info["profile_count"] == 56)
    profile_copy = marvel.get_hero_profile("angela")
    profile_copy["focus_tags"].append("invalid")
    profile_copy["team_ups"].clear()
    check("hero profiles return defensive copies",
          "invalid" not in marvel.get_hero_profile("angela")["focus_tags"]
          and len(marvel.get_hero_profile("angela")["team_ups"]) == 3)

    with tempfile.TemporaryDirectory(prefix="sightware-hero-profile-") as folder:
        malformed = Path(folder) / "malformed.json"
        malformed.write_text("[]", encoding="utf-8")
        original_path = marvel._profile_catalog_path
        marvel._profile_catalog_path = lambda: malformed
        try:
            expect_error("non-object hero profile catalog is rejected cleanly",
                         marvel._load_profile_catalog, marvel.CatalogError)
            payload = {
                "schema_version": 1,
                "count": len(marvel._HERO_PROFILES),
                "profiles": [
                    dict(profile, focus_tags=[[]])
                    if index == 0 else dict(profile)
                    for index, profile in enumerate(marvel._HERO_PROFILES)
                ],
            }
            malformed.write_text(
                __import__("json").dumps(payload), encoding="utf-8")
            expect_error("nested non-string profile tags are rejected cleanly",
                         marvel._load_profile_catalog, marvel.CatalogError)
        finally:
            marvel._profile_catalog_path = original_path

    team_ups = marvel.list_team_ups()
    team_up_ids = [item["id"] for item in team_ups]
    owned_counts = {hero_id: 0 for hero_id in ids}
    for item in team_ups:
        owned_counts[item["hero_id"]] += 1
    check("Team-Up catalog contains 112 unique pairings",
          len(team_ups) == 112 and len(team_up_ids) == len(set(team_up_ids)))
    check("every hero has exactly two listed Team-Ups",
          all(count == 2 for count in owned_counts.values()))
    check("Team-Up references resolve to valid and distinct heroes",
          all(item["hero_id"] in owned_counts
              and item["partner_id"] in owned_counts
              and item["hero_id"] != item["partner_id"]
              for item in team_ups))
    check("catalog metadata includes Team-Up count",
          info["team_up_count"] == 112)
    check("Team-Up search matches the pairing name",
          [item["name"] for item in marvel.search_team_ups("Asgardians")]
          == ["Asgardians of the Galaxy"])
    angela_pairs = marvel.search_team_ups(hero_id="angela")
    check("hero filter includes owned and partner pairings",
          len(angela_pairs) == 3
          and {item["name"] for item in angela_pairs}
          == {"Asgardians of the Galaxy", "Divine Armory", "Odin's Unacknowledged"})
    available = marvel.get_available_team_ups(["angela", "star-lord"])
    check("composition matching lists the correct available Team-Up",
          len(available) == 1
          and available[0]["name"] == "Asgardians of the Galaxy")
    check("a partial pair is not listed as available",
          marvel.get_available_team_ups(["angela"]) == [])
    check("empty composition returns no available Team-Ups",
          marvel.get_available_team_ups([]) == [])

    with tempfile.TemporaryDirectory(prefix="sightware-teamup-catalog-") as folder:
        malformed = Path(folder) / "malformed.json"
        malformed.write_text("[]", encoding="utf-8")
        original_path = marvel._teamup_catalog_path
        marvel._teamup_catalog_path = lambda: malformed
        try:
            expect_error("non-object Team-Up catalog is rejected cleanly",
                         marvel._load_teamup_catalog, marvel.CatalogError)
        finally:
            marvel._teamup_catalog_path = original_path

    defensive = marvel.list_heroes()
    defensive[0]["roles"].append("invalid")
    check("catalog results are defensive copies",
          "invalid" not in marvel.get_hero(defensive[0]["id"])["roles"])

    sample = ["adam-warlock", "angela", "black-cat"]
    saved = marvel.save_team("Practice group", sample)
    check("team save creates a stable ID and preserves hero order",
          bool(saved["id"]) and saved["hero_ids"] == sample)
    listed = marvel.list_teams()
    check("saved team can be loaded from local storage",
          len(listed) == 1 and listed[0]["name"] == "Practice group"
          and listed[0]["hero_ids"] == sample)

    edited_ids = ["adam-warlock", "angela", "black-cat", "deadpool"]
    updated = marvel.save_team("Updated group", edited_ids, saved["id"])
    check("saving with an existing ID updates rather than duplicates",
          updated["id"] == saved["id"] and len(marvel.list_teams()) == 1
          and marvel.list_teams()[0]["name"] == "Updated group")
    check("team validation permits six distinct heroes",
          len(marvel.validate_hero_ids(ids[:6])) == 6)
    expect_error("empty teams cannot be saved",
                 lambda: marvel.save_team("Empty", []), ValueError)
    expect_error("teams cannot contain more than six heroes",
                 lambda: marvel.validate_hero_ids(ids[:7]), ValueError)
    expect_error("duplicate heroes are rejected",
                 lambda: marvel.validate_hero_ids([ids[0], ids[0]]), ValueError)
    expect_error("unknown hero IDs are rejected",
                 lambda: marvel.validate_hero_ids(["not-a-real-hero"]), ValueError)
    expect_error("blank team names are rejected",
                 lambda: marvel.save_team("   ", sample), ValueError)
    expect_error("overlong team names are rejected",
                 lambda: marvel.save_team("x" * 49, sample), ValueError)

    check("team deletion removes only the selected ID",
          marvel.delete_team(saved["id"]) and marvel.list_teams() == [])
    check("deleting an unknown ID is a no-op",
          not marvel.delete_team("missing-id"))

    bad = b"{this is not valid json"
    marvel._TEAM_PATH.parent.mkdir(parents=True, exist_ok=True)
    marvel._TEAM_PATH.write_bytes(bad)
    expect_error("corrupt store is reported and preserved",
                 marvel.list_teams, marvel.TeamStoreError)
    expect_error("save refuses to overwrite a corrupt store",
                 lambda: marvel.save_team("Should not replace", sample),
                 marvel.TeamStoreError)
    check("corrupt store bytes remain untouched",
          marvel._TEAM_PATH.read_bytes() == bad)
    check("failed writes leave no temporary files",
          not list(marvel._TEAM_PATH.parent.glob(".marvel-rivals-teams-*.tmp")))

    print("\nAll Marvel Rivals integration checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
