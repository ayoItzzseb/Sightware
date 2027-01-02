# Marvel Rivals data and attribution

This document records the source and limits of the first bundled hero catalog.

## Catalog snapshot

- Snapshot: **Season 11.5**
- Last checked: **2 January 2027**
- Unique selectable heroes: **56**
- Role-specific entries: 15 Vanguard, 27 Duelist, 13 Strategist, plus Deadpool's flexible role variants.
- Deadpool is stored once with all three roles so it is not counted three times in a saved six-hero composition.
- Cloak & Dagger and Devil Dinosaur are each represented as one selectable hero.
- Doctor Doom is not included because the snapshot was checked before its announced Season 12 playable release.

The catalog stores only hero IDs, display names and roles. It does not redistribute character portraits, logos, lore, ability text or other game artwork.

## Sources

1. Official Marvel Rivals hero pages: https://www.marvelrivals.com/heroes/
2. Official team-up reference: https://www.marvelrivals.com/heroes/teamup.html
3. Season 11.5 roster cross-check, updated 24 December 2026: https://www.exitlag.com/blog/marvel-rivals-all-characters/
4. Current hero-roster cross-check: https://www.counterwatch.gg/stats/marvel-rivals/heroes

The official site is the primary reference for the game's hero pages and role presentation. The secondary roster guide was used to cross-check the 56-hero Season 11.5 list and role counts. The catalog should be checked against the official site and latest patch notes before each roster update.

## Updating the catalog

1. Verify the current playable roster and roles against the official hero pages and current patch notes.
2. Keep one stable lowercase slug ID per selectable hero.
3. Represent a flexible hero once, with all supported roles in its roles array.
4. Do not add announced, datamined or unreleased characters.
5. Update snapshot, verified_on, source URLs and notes in backend/marvel_heroes.json.
6. Run python -I tests/smoke_marvel_rivals.py, the existing smoke suites, and the Windows package workflow.
7. Confirm the bundled catalog exists in the PyInstaller _internal directory.

## API and account integration status

This milestone does not call MarvelRivalsAPI or any other player-statistics service. No Marvel Rivals API key, NetEase login, Steam credential or Overwolf dependency is required.

Player search, player statistics, match history, leaderboards and live-match events must remain disabled until a provider is separately reviewed for:
- documented endpoint stability and authentication,
- rate limits, pricing and terms of use,
- caching and redistribution rights,
- safe user-owned credential storage,
- privacy disclosures and error/offline behavior.

Never put a shared API key in the executable, source code, default settings, test fixtures or logs.

## Rights and non-affiliation

Marvel Rivals, Marvel character names and related marks belong to their respective rights holders. Sightware is an independent community utility and is not affiliated with or endorsed by Marvel, NetEase or the game's publishers. This catalog is a minimal informational reference; do not add redistributed game artwork or copied character descriptions without verifying the relevant permissions.
