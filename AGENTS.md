# Addon Gazette

## One newspaper per addon update

Every new numeric Addon Gazette release gets the next **Travel Edition**.
Keep the player's opening preference, skip behavior, timing and quill animation.
Rebuilding a version, retagging it with the same TOC version, or updating
the website or Action leaves the edition unchanged.

The approved order after 1.5.2 is fixed. Each dated release at the top of
`CHANGELOG.md` advances the sequence by one, including minor and major bumps.

| Issue | Source in `art/editions/` | Theme |
| --- | --- | --- |
| 01 | `01-barrens` | Auf der Fährte im Brachland |
| 02 | `02-forge` | Aus der Großen Schmiede |
| 03 | `03-ashenvale` | Das Herbarium von Eschental |
| 04 | `04-wailing-caverns` | In den Höhlen des Wehklagens |
| 05 | `05-first-gold` | Das erste Goldstück |

1. Follow [the release checklist](docs/DEVELOPMENT.md#runtime-boundaries).
   Update the TOC, dated changelog entry and localized self-provider together.
   Keep the dated release history intact. Issue 01 is already staged for
   the first release after 1.5.2.
2. Run `python3 tools/build.py --sync-edition`. Commit the replacements at
   `AddonGazette/Media/TravelCover.tga`, `AddonGazette/Media/TravelSpread.tga`
   and `site/art/TravelCover.png` with that release. Keep all other editions
   outside the addon folder. Never append a suffix or keep a backup in Media.
3. Run `python3 tools/build.py` and the [verification suite](docs/DEVELOPMENT.md#verification).
   Check the installable ZIP has exactly one matching cover and spread.
   Inspect the title, fold, interruption and return to the reader in game
   when a client is available. Report any checks that still need a live client.

Before the sixth update, add the next distinct illustration set in
`art/editions/06-<theme>/`. Continue numbering without recycling or renaming
published issues. Keep the uncompressed 24-bit TGA format, 512×512 cover,
1024×512 spread, matching Studio PNG and original 96-row animated title band.
Show addon functions through original illustrations without promotional copy,
addon logos or captions.
