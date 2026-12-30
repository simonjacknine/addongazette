# Addon Gazette

## Protect maintainer and requester data

Use the [local identity checks](docs/PRIVACY_OPERATIONS.md#maintainer-git-identity)
for SimonJackNine’s commits. Keep personal contact data, private requests,
raw discovery evidence and draft notes out of commits, public issues and
workflow output. Use synthetic values in tests.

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

## Patch notes for every release

For **every release**, including hotfixes, read and apply the
[Patch Notes Editor](docs/PATCH_NOTES_EDITOR.md) before preparing the
release commit or tag. Apply it in review mode when the notes already
exist, including when resuming a draft for publication.

1. Compare the release candidate with the last published version. Draft or
   review the player-facing changes in `CHANGELOG.md` and the English and
   German entries in `AddonGazette/GazetteProvider.lua`. Preserve published history.
2. Read the headline and first note separately. **Daily News** previews the
   headline or falls back to the first note. Check how they read together in
   **Version overview**. Verify that both languages describe the same effects
   and any required player actions.
3. Follow the [release checklist](docs/DEVELOPMENT.md#publish-addon-gazette-to-curseforge).
   Check the rendered GitHub draft against the reviewed notes before publishing
   to GitHub and CurseForge. Repeat the review if the changes or wording differ.

Report the editor's verdict to the maintainer only. Keep review comments out
of public notes. Flag unsupported claims and omit purely internal changes.

## JackNine development workflow

Apply the versioned [JackNine Development Standard](docs/DEVELOPMENT_WORKFLOW.md) on every task, including when Superpowers is unavailable. Follow existing project-specific checks and release instructions. Default to **local iteration** on a scoped branch/worktree: implement, test, prepare local test artifacts and keep local checkpoints/commits as appropriate. Do not push, open a PR or request a remote review merely because a task or chat turn is finished. **GitHub delivery** begins only on explicit maintainer handover for the scoped work, including a task explicitly requested through PR/merge. Feedback or local acceptance alone is not handover. Audit the entire outgoing history and current diff before pushing. AI may merge only after authorized handover, authenticated Codex Code Review of the exact current PR head without unresolved blocking findings, all required checks passing, and no required in-game/manual test or other human approval outstanding. Recheck after changes; never bypass protections. Do not publish, tag or upload a release without explicit maintainer authorization. Keep private captures, credentials and unrelated local data out of Git and release artifacts.
