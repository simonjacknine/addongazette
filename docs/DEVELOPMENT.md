# Addon Gazette development

See [privacy operations](PRIVACY_OPERATIONS.md) for private requests, retention,
Git identity checks and historical cleanup.

## Repository layout

The folder to ship is [AddonGazette](../AddonGazette/). Its
[TOC](../AddonGazette/AddonGazette.toc) declares the [live client interfaces](#live-clients),
the account-wide `AddonGazetteDB` variable and the Lua load order.

| Module | Responsibility |
| --- | --- |
| `Core/Localization.lua` | English keys and German translations for the main UI |
| `Core/SettingsText.lua` | Settings labels, tooltips and archive prompts for the current client locale, with an English fallback |
| `Core/Database.lua` | Repair of saved fields, database version and shared option defaults |
| `Core/Provider.lua` | Provider validation, parsing, text escaping and normalization |
| `Core/Archive.lua` | Registration, diagnostics, archive cache, subscriptions, unread state, cleanup and news |
| `Core/Search.lua` | Text matching, type and status filters, UTF-8 snippet boundaries and highlighting |
| `Dev/Demo.lua` | Twenty sample providers with English and German release histories built on demand in an in-memory archive |
| `UI/Navigation.lua` | Page state, view history and shared dimensions |
| `UI/Compat.lua` | Template and atlas checks, navigation controls, dropdowns and WoW Forever gamepad menus |
| `UI/PatchNotes.lua` | Pooled labels, rows, actions, logos and formatted release bodies |
| `UI/NewsList.lua` | Shared reader controls and version rows, Daily News row heights and reading position |
| `UI/Catalog.lua`, `UI/DailyNews.lua`, `UI/Search.lua` | View-specific controls and drawing |
| `UI/Window.lua` | Window creation, screen bounds, dragging, shared controls and refresh |
| `UI/Opening.lua` | Travel edition inkwell, quill, title strokes, page turn and handoff to the window |
| `UI/Settings.lua`, `UI/Launcher.lua` | Native settings and minimap book |
| `Core/Diagnostics.lua` | Read-only in-game provider checks in English and German |
| `GazetteProvider.lua` | Gazette's own localized releases and API v1.1 registration |
| `Core/Startup.lua` | Events, registration refresh, deferred alerts and slash commands |

## Runtime boundaries

The TOC passes the technical addon name and a private namespace to each
module. On `ADDON_LOADED`, Gazette repairs saved data, binds the public
receiver and consumes the pending queue. Before setting up the launcher,
Gazette registers its own notes through `AddonGazette.Register`. This keeps
all 256 queue slots available to other addons. The normal subscription and
language refresh rules apply to Gazette too.
Registration validates a full batch before advancing the archive anchor.
Sorted lists are read-only to callers. Import and cleanup invalidate them.
A missing installed ID below the anchor triggers a validated full fetch.
Only that ID is restored, as read, without moving the anchor. An opt-in
language change validates a full batch against retained versions, transfers
Undo references to translated records and preserves their import dates.
Cleanup compares the exact archived records at preview and confirmation.
The session's Undo set protects records from both cleanup paths. History
stores IDs so navigation skips deleted details.

The welcome screen offers only active providers with readable notes for
the installed version. Gazette itself is a separate reading option when
there are no other providers. The follow action rechecks the full selection
and redraws it if a provider joined or changed after the preview.

Daily News keeps the native scroll frame. The list stores lightweight
headers and expanded releases, estimates the height of unmeasured notes
and draws only the viewport plus a small buffer. A binary search locates
the first row. Both readers use the same layout for patch notes. Only
consecutive changes of the same type share a label. A type that returns
after another type starts a new group. The renderer keeps the original
order, including important and security notes. Labels sit in the left
margin or above the text in compact windows. The height estimate uses the
same column widths, font sizes and group boundaries as the visible rows.
Heights are cached by release and invalidated on a scale or font change.
Stable row keys restore the reading position after a refresh or Back.

Use `UI.dropdown` for option lists and `UI.readerMenu` for reader actions.
Both check the active input style whenever a menu opens. On WoW Forever,
the native gamepad UI takes control of bindings as soon as a Blizzard menu
opens. A dropdown can do this on mouse-down, before an ordinary click
handler runs. Gazette routes `OpenMenu` on its own dropdown instances to
plain buttons in this mode. Native menu generation still supplies the
closed field's text. The local list reuses up to eight buttons and starts
on the page containing the selected item.

For native reader menus on Forever, each button can supply an empty child
frame as the menu owner. Switching input hides that child and invalidates
pending actions. [Blizzard's menu manager](https://github.com/Gethe/wow-ui-source/blob/28a0b3411eda620d36866662e04400b8d27cdd2f/Interface/AddOns/Blizzard_Menu/Menu.lua#L2543-L2554)
dismisses the menu on its next update. This avoids an explicit close from
Gazette during the switch. Keep the owner check when reusing rows.

The window's X uses the same local hide path as the slash command. Only
the minimap settings shortcut checks combat lockdown. Use `UI.hideTooltip`
with the control that set the tooltip owner, including child controls.

**View** and Settings share the account's `newsLayout` preference. The header
and radio buttons show that preference even when individual rows are toggled.
Automatic chooses a layout once per opening, based on unread releases
across subscribed addons. A saved 1.0 collapse preference becomes
**Collapse all**. The former latest-only filter becomes **Automatic**.
The catalog binds a pool of cards to visible rows and a small buffer.
On long history pages, a shared font string measures the text. A binary
search selects the lines to display as the player scrolls. Search retains
one result set for paging and Back. Archive changes, subscription and
read changes, closing the window and switching archives invalidate it.

Catalog history renders one page at a time. **Patch notes** starts with all
versions open. **Version overview** starts with all previews collapsed.
Clicking a version toggles its notes in place, keeping the other rows, page
and scroll position. Only a search hit opens a single release on its own.
Folded rows keep version and date on opposite edges. The two-line preview
uses the original headline and first line, omitting a duplicated headline.
The preview, expanded headline and left-aligned text share one edge.
In compact windows the preview starts below the version number.
The date is marked as an import date when no publication date was supplied.
Returning to **Patch notes** restores the previous page, expanded rows and
scroll position. The history footer uses the selected addon's unread
archive across all pages, including
versions above the installed version after a downgrade.
Bulk actions check the exact records again on click. They apply immediately
and keep the last change available for Undo.
The public provider contract is unchanged.

The demo has its own subscriptions, read state, profiles and participants.
The public receiver, diagnostic snapshots and minimap always refer to the
live archive. Entering or leaving the demo clears view history and undo state.
X and Escape also exit the demo. Temporarily hiding UIParent leaves it open.
Settings apply to the live account. Cleanup and its settings pause during
the demo. The first successful registration queues eligible live IDs.
The first `PLAYER_ENTERING_WORLD` distinguishes a character login from a
UI reload. Only a character login allows automatic opening, including for
a late provider. Reloads still import notes, update the badge and honor
chat and sound preferences. Delivery after combat rechecks the subscription,
mute and read state of queued items.

For each release, prepend a player-facing entry in
[GazetteProvider.lua](../AddonGazette/GazetteProvider.lua) with English and
German text, the TOC version and its [numeric ID](GENERATION.md#choose-a-release-id-strategy).
Keep earlier entries intact. This module runs during Gazette startup.
The [starter](../examples/Basic/GazetteProvider.lua) supports independent addons
that may load before or after Gazette.

For every new addon version, run `python3 tools/build.py --sync-edition`
after versioning. The [edition schedule](../AGENTS.md#one-newspaper-per-addon-update)
selects one cover and spread for the game and the matching Studio cover.
The regular build checks the selection without advancing it. Keep the source
collection in `art/editions/` outside the installable addon.

Use the [patch notes editor](PATCH_NOTES_EDITOR.md) to review the in-game
notes and the release draft. Keep both short. Tell players what
changed and where to find or disable a new feature. Leave implementation
details and animation sequences in the development guide. Document workflow
and API changes in the relevant guides for addon authors.

For provider API changes update the [API reference](API.md), the
[template](PROVIDER_TEMPLATE.md) and tests for both load orders. Do not
reuse release IDs. When adding runtime files, update the TOC.

## Verification

From the repository root, run the Lua 5.1 and build tests with Python 3.10+,
Lupa, Git and Node.js 20+. The Git tests use temporary local repositories.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/ci-requirements.txt
.venv/bin/python -m unittest discover -s tests -v
node --test tests/generator.test.js
```

Set `GAZETTE_NEXT_ADDON_DIR` to the Next! addon directory to include its
real localized patch notes. See the [API test instructions](API.md#testing).

The directory browser tests run against the generated HTML entirely offline.
They use Chrome or Chromium on the system path. If neither is installed, run
`.venv/bin/python -m playwright install chromium` once. To run just the
directory checks, use `.venv/bin/python -m unittest discover -s tests -p 'test_directory*.py' -v`.

### Test BigWigs packaging locally

Set `BIGWIGS_RELEASE_SH` to the absolute path of the original
[v2.7.0 release.sh](https://github.com/BigWigsMods/packager/blob/01e8631a69c69d7654c788d152630d5fed9e3812/release.sh).
On Linux with Bash, Git and zip installed, run
`.venv/bin/python -m unittest discover -s tests -p 'test_bigwigs*.py' -v`.
The integration tests check the script's SHA-256, use disposable local
repositories and disable uploads. Two tests apply the experimental
[pre-upload patch](bigwigs-pre-upload.patch) to a temporary copy.
CI fetches the pinned script and checks its digest before running the suite.
Update the revision and checksum together in the workflow, Studio, tests
and [BigWigs guide](BIGWIGS.md) when upgrading the packager.

### Build the examples and provider editor

[Generation](GENERATION.md) uses `tools/gazette`, `tools/generate.py`,
`tools/sources.py` and `tools/history.py`. Both CLI and Studio use
`site/changelog.js`. New workflows from Provider Studio
follow tested releases through `@stable`. Authors can choose `@v1` for 1.x
updates or pin a version or commit. Existing workflows can keep their references.
Keep the six `docs/provider-*.yml` templates and all Markdown examples in sync.
The editor tests compare the three workflow downloads with their templates.
Keep third-party Action pins independent from the Gazette reference.

Run `python3 tools/build.py` from the root to build the runtime ZIP, the
example archive and `dist/pages/index.html`. Open the resulting HTML file
offline. It embeds the common adapter, scripts and CSS. The HTML under
`site/` is a template. Run `node --test tests/generator.test.js` to test the
converter. After editing the adapter in the Basic provider or the MIT
notice, run `python3 tools/build.py --sync` and commit the regenerated
examples. GitHub Pages serves the contents of `dist/pages/` from the root
of the `gh-pages` branch. The publish job updates the site after successful
checks on `main`. It never deploys pull requests or tags.

Keep the public Studio routes stable. The cover and project editor live in
`site/index.html` and `site/app.js`. Markdown (`#import`) and manual notes
(`#write`) share the same newspaper preview. The build inlines the
`automation`, `check` and `publish` sections along with their styles and scripts.
The three GitHub Actions paths share `site/workflow.js` with the CLI.
`#existing` produces two steps for an existing release job, `#bigwigs` offers
BigWigs steps and a full workflow, and `#workflow` creates a new standard ZIP workflow.
Keep the staged TOC and archive paths for existing jobs separate from the
paths in full workflow downloads. The `#check` view
reads TOCs and ZIP metadata locally. Run the CLI for provider validation,
then confirm registration in WoW. The `#publish` view reads the verified
records from the same build as the Directory. Use `?project=ID#publish` for a
specific public record. The Studio does not publish on the author's behalf.
Keep the PNG filenames under `site/badges/` stable. Studio embeds previews
for offline use, while copied links point to the public PNGs on `main`.

The cover uses PNG copies of the addon artwork in `site/art/` and reads the
quill poses from `AddonGazette/UI/Opening.lua` at build time. Keep both in
sync when changing the atlas. The SIL Open Font License notices travel
with the font data in each built page. The offline browser tests exercise
project round trips, ZIP inspection, workflow downloads and badge links.
Run them with the CI dependencies and Chromium installed.

The same build produces `dist/pages/addons/index.html`, the project artwork,
badges, public JSON and CurseForge Markdown. See [directory maintenance](DIRECTORY.md#maintain-the-list)
for the one-time integration check, artwork and discovery. Keep the original
verification version and date when an addon updates. Check the client filter,
search, empty results, missing images, both themes and narrow screens.
Verify that badge links install Gazette, each card downloads the listed
addon and lifetime partner downloads appear below the results.

### Live clients

[Client pins](../tools/clients.py) are shared by the reader build, test providers
and publisher. Check Blizzard's live feeds before shipping. The links below
use the US endpoint, which includes rows for other regions.

| Target | Product | Build checked 2026-12-22 | Interface | CurseForge type |
| --- | --- | --- | --- | --- |
| Retail | [wow](https://us.version.battle.net/v2/products/wow/versions) | 12.1.7.71586 | 120107 | 517 |
| Classic Era and Hardcore | [wow_classic_era](https://us.version.battle.net/v2/products/wow_classic_era/versions) | 1.15.9.71313 | 11509 | 67408 |
| Burning Crusade Classic Anniversary | [wow_anniversary](https://us.version.battle.net/v2/products/wow_anniversary/versions) | 2.5.6.71321 | 20506 | 73246 |
| Mists of Pandaria Classic | [wow_classic](https://us.version.battle.net/v2/products/wow_classic/versions) | 5.5.4.71317 | 50504 | 79434 |
| WoW Forever | [wowf](https://us.version.battle.net/v2/products/wowf/versions) | 1.60.1.71542 | 16001 | 88568 |

Confirm the build and fourth return value of `/dump GetBuildInfo()` on each live
client. A build-only change may keep the same Interface. When changing targets,
update the pins, reader and example TOCs, tests, installation table and this page.
Keep historical Forever pins available for read-only validation. Run
`python3 tools/build.py --test-providers` and commit the regenerated example ZIP.
The build checks all six TOCs before writing archives.

The [client model](../tests/client_mock.lua) follows the load lists in Blizzard's
[Retail minimap](https://github.com/Gethe/wow-ui-source/blob/ff5f9e75ada8a1114ee161bf83b6ae7dcf80dd32/Interface/AddOns/Blizzard_Minimap/Blizzard_Minimap.toc#L7-L8),
[Era](https://github.com/Gethe/wow-ui-source/blob/7ad9be457306c17e91c6a4dac64a4c118342c41d/Interface/AddOns/Blizzard_SharedXML/Blizzard_SharedXML_Vanilla.toc),
[Anniversary](https://github.com/Gethe/wow-ui-source/blob/2e34082919ba93651ecc0ff0e485c4b51b924307/Interface/AddOns/Blizzard_SharedXML/Blizzard_SharedXML_TBC.toc),
[Mists](https://github.com/Gethe/wow-ui-source/blob/ed79d945e8ae1d939ff3823170436f665a317092/Interface/AddOns/Blizzard_SharedXML/Shared/TabSystem/TabSystemTemplates.xml)
and [Forever](https://github.com/Gethe/wow-ui-source/blob/733304ddcbc8d5253be566457fd2e95f59985d76/Interface/AddOns/Blizzard_SharedXML/Blizzard_SharedXML.toc)
exports. The tests cover the native Classic action button frames and the
fallback controls used when atlas artwork is missing. Verify actual artwork,
input and layout in game.

### Action compatibility

Keep all existing input names, defaults, output names and meanings. Add new
behavior behind optional inputs. Preserve provider IDs, translations and
existing loader and packaging behavior. Test older workflows before tagging.
The [original public contract](../tests/action-v1.4.2.json) covers v1.4.2.
Only CI needs PyYAML. Addon authors keep the same runtime dependencies.

[Gazette Action tags](../.github/workflows/action-channels.yml) runs after
publication. It accepts public stable `vX.Y.Z` and `vX.Y.Z-hotfix` releases
starting with v1.4.2, requires successful **Provider checks** for that tag
and commit, then checks the manifest against the baseline and the live
references it would move. Keep breaking interfaces out of `stable`.
A new major can use a separate interface while keeping old callers working.

Each channel points to a reproducible, parentless Action snapshot.
It reuses the release's Git trees and files except for `.github/`, which
contains the repository's own workflows and project metadata. The Actions
token needs no permission to edit workflows. Both jobs independently derive
the snapshot SHA from the release commit, tag and timestamp. The commit
message links to the source. Full release tags still point to the source.

The highest eligible version updates `stable`. The latest version within a
major updates only its own major tag, so a later 1.x fix cannot replace a
2.x stable build. A hotfix follows its base version. The write job rechecks
the plan and pushes all changes atomically with explicit leases. Never move
a full version tag. The release builder listens only to full version tags.

To inspect or initialize an existing release, open **Actions → Gazette Action
tags → Run workflow** on `main`. Choose `check` with a released tag, inspect
the summary, then choose `promote` for that tag. An up-to-date channel needs
no writes. A separate read-only job builds a sample with `@stable` and
verifies the ZIP with `@v1`. Neither operation creates a release or uploads
to CurseForge.

### Roll back Action tags

1. Confirm which version currently serves the affected workflows. Run
   `git fetch --no-tags origin refs/tags/stable` and inspect the source
   link with `git log -1 --format=%B FETCH_HEAD`. Repeat for the relevant
   major tag. The snapshot SHA differs from the release commit SHA.
2. Run **Gazette Action tags** on `main` with `operation=check`, the earlier
   verified destination in `tag`, and the affected release in `expected`.
   Check the proposed references and commits in the run summary.
3. Repeat with `operation=rollback` and the same two tags. Only aliases
   still on the expected release can move. A rollback within one major
   can restore both `stable` and that major. A rollback across majors
   restores only `stable`. No major tag ever points at a different major.
4. Verify the remote tags again and run a workflow without uploads. If the
   older release lacks inputs or outputs used on the current channel, publish
   a compatible fix instead. This guard also applies to changed defaults.

Rollback does not edit release ZIPs, fixed tags or caller repositories.
A fresh, higher compatible release resumes automatic promotion. To restore
the latest release intentionally, use a new `promote` dispatch. Rerunning
an old release event cannot reverse a rollback.

### Publish Addon Gazette to CurseForge

1. Update `CHANGELOG.md`, the numeric TOC version and Gazette's localized
   provider. Check `python3 tools/gazette lint --strict`. Push a matching
   `vX.Y.Z` tag or `vX.Y.Z-hotfix` after merging the release commit.
   [Provider checks](../.github/workflows/providers.yml) prepares a draft with
   the verified ZIP, matching changelog section and installation instructions. Existing drafts and
   releases stay untouched. To prepare them manually, run `python3 tools/build.py`
   and `python3 tools/gazette release-notes --tag vX.Y.Z`. For a hotfix add
   `--tag-suffix=-hotfix` and name the attachment `AddonGazette-X.Y.Z-hotfix.zip`.
2. Review the attachment and player-facing Markdown. Publish the stable release.
   [Publish GitHub release to CurseForge](../.github/workflows/curseforge-publish.yml)
   checks GitHub's SHA-256, every packaged file against the tagged commit,
   the complete TOC list and every live version. It resolves one version ID
   per game version and CurseForge type, then uploads the original ZIP once
   with all five IDs and the release notes.
3. Check the Actions summary for the CurseForge file ID. Public approval
   may take longer. Check [the files page](https://www.curseforge.com/wow/addons/addon-gazette/files/all)
   for each client before announcing availability. Verify the GitHub download
   and a clean addon-manager install in every [client folder](../README.md#install).

The workflow uses the Actions secret `CF_API_TOKEN` (CurseForge Upload API)
and variables `CURSEFORGE_PROJECT_ID=1870178` and `CURSEFORGE_ENABLED=true`.
Directory discovery uses separate credentials. A missing, ambiguous or reused
game version ID stops the job before the reservation.

Under **Run workflow**, leave the tag empty to check all live IDs before
publication. Enter a stable release tag to also check its ZIP. Neither manual
mode reserves or uploads anything. Versions 1.0.0, 1.1.0 and 1.1.1 remain
read-only Forever releases. Tag pushes, drafts and prereleases skip uploads.

Each upload reserves the Git tag `curseforge/vX.Y.Z/All` first. An existing
reservation for the release, including a legacy `/Forever`, blocks upload. If the
job fails after reservation, check the CurseForge dashboard, including files
awaiting approval. Only remove that specific reservation and rerun the
failed release job after confirming CurseForge received no file.

### In-client checklist

Repeat the [installation](../README.md#install) on **every live client**, including
Forever, with an empty profile and a backed-up existing profile. Leave out-of-date
addons disabled. Record build, profile, ZIP checksum, Lua errors and results
separately from the automated tests. Also check an Era Hardcore realm. PTR and
beta clients are out of scope.

- Start with only the reader enabled. Check for no version warning and no Lua errors.
  Run `/gazette` and `/gazette check AddonGazette`.
- On a disposable profile only, extract `dist/GazetteTestProviders.zip` next
  to the reader. Both `/gazette check GazetteTestV1` and
  `/gazette check GazetteTestV11` should report `ready`. Search for `Orchid`
  and expect two results. The **Fixed** filter keeps only the schema 1.1
  entry. Subscribe to both and verify read state after `/reload`.
  The local suite also runs the two fixtures in opposite load orders.
  Remove both test folders and restore the profile after testing. Ordinary
  addon removal leaves retained notes in the archive.

- Open `/gazette demo` in German and English. Check the parchment, icon
  frames, hover states, long titles, structured labels and dark text panels.
- Run `/gazette check AddonGazette` and confirm `ready`. Look for one
  **Addon Gazette** card in **Utilities**, subscribe, read its notes and
  reload. Confirm the subscription and read state persist.
- In demo search, select **Quest Atlas** and **Fixed**. Exit the demo and
  reopen Search. Verify the default dropdown labels and live addon list.
  Repeat in the other direction and with the **Reset** button.
- Try small and large UI scales. Drag to both edges, reload and reset the
  window. Check scrollbars, dropdowns, wrapped titles and footer spacing.
- Open Gazette's own 1.4.1 notes. Check that the four fixes share one
  **Fixed** label. Switch between 80% and 100% window size, then try
  text sizes 10 and 18. Check the first and wrapped lines align, the
  version overview shows up to two preview lines, and the date stays
  aligned when marking a version as read.
- Subscribe with the star or text button, search by type, open a result and go back. Switch
  pages and verify the previous position. Check collapse, read and undo.
- Open a catalog card. Check **Subscribed** for mute and pause. Fold a
  release, open **Version overview** and expand two previews. Close one and
  verify the other stays open and all versions on that page remain listed.
  Select **Patch notes** and check the original folded release stays closed.
  Confirm the footer action leaves other addons unread, then undo it.
- In demo Daily News, verify 30 unread updates across 15 groups. Expand
  **Quest Atlas** and its four earlier updates. A sixth, already read
  release is available through version history. Use Back, scroll by
  wheel and drag to the end. Mark all as read in one click, then use Undo.
  Check all four layouts and verify history page size has no effect here.
- In **View**, select **Show latest**. Check the header, selected radio and
  Settings after reopening the window and after `/reload`. Change the layout
  in Settings and confirm the header follows. Repeat with a gamepad on Forever.
  Use **…** beside a single older version
  and verify it opens the correct menu. Scroll until the row is reused and
  check the old action cannot run. Try both languages and all five text sizes.
  When testing with Gazette and Next!, check that both latest releases and
  the two earlier-update links fit in the default window.
- On WoW Forever, start with only Gazette enabled and `/reload`. Open
  `/gazette` before opening Talents or the Spellbook. Close Gazette and
  use the Talents key binding. Check for blocked `PlayerSpellsFrame` size
  changes, then switch to the Spellbook and back. Repeat after a reload
  with Talents opened first. Verify the catalog icons, selection glow and
  filters in both orders. If a warning appears, capture
  `/gazette check AddonGazette` before reloading. See [issue #9](https://github.com/simonjacknine/addongazette/issues/9).
- Open a reader menu and close the window with the X. Repeat in combat.
  Check that the menu disappears and the window reopens. Also try Esc
  and `/gazette` with no menu or edit box focused. Right-click the minimap
  icon during combat and check for a localized hint. Settings should stay
  closed until another right-click after combat. Test the other buttons
  and drag while in combat.
- Move between a catalog card and its star. Check that the latest tooltip
  stays up and disappears on leaving its owner. Repeat while dragging the
  minimap icon and moving between tabs.
- On WoW Forever, open **…** in Daily News with the mouse, switch to
  gamepad with the menu open and immediately scroll or close the window.
  Repeat in reverse and in combat. Check the unread count, reopen the
  menu and verify that the controller still has focus without a warning.
- On WoW Forever, enable the gamepad UI and start with `/reload`. In demo
  Daily News, use the gamepad cursor to select all three **View** actions.
  Try **…** and **Subscribed** in version history. Open each Search dropdown.
  Page through **All addons**, select an addon on the last page, reopen
  and verify the same selection. Reset filters and switch out of demo.
  Try all four Daily News layouts in Settings, including their tooltips.
  Check that clicking outside or leaving the view dismisses the list.
  Open and close the game menu
  and verify that the controller still works without a blocked-action
  warning. Switch back to mouse and keyboard and check the native menus.
  See [WoWUIBugs #896](https://github.com/Stanzilla/WoWUIBugs/issues/896).
- Return with `/gazette` and check that demo actions left live data alone.
  Verify minimap clicks, drag, settings, combat deferral and a late import.
- With a new account archive, open Gazette once, skip the animation and reopen.
  Verify **Never** is selected and the introduction stays off after a reload.
  An existing archive should open without the introduction. Select **At login**
  and check the first manual or automatic open after logging in, then try
  again after zoning and after `/reload`. Neither should replay it.
- Select **Every time**. Open via the minimap, `/gazette` and login. The quill rests in the
  lower-left inkwell for half a second, then dips twice before leaving
  at 1.25 seconds. Two drops fall on the way up and spread into rounded
  splashes. The quill starts writing **Addon Gazette** at 2.48 seconds.
  The page turns from right to left between 4.75 and 6.75 seconds.
  Both stains should follow the paper until it turns
  edge-on and disappear before the inside of the page becomes visible.
  Check for seams at different UI scales and watch for a jump when the
  completed title switches to the identical printed cover. The poses in
  `UI/Opening.lua` and the tiles in `Media/TravelInk.tga` form a pair.
  `Media/TravelInkwell.tga` contains the bottle, drop and both stains.
  If it fails to load, the quill should still write the title. If the
  ink or quill texture is missing, the page should still turn.
  Click, scroll, drag or close during either phase and verify
  that the window keeps its position and opacity. Reopen immediately and
  check the animation starts again. Switch to **Never** to skip it.
- Hover over checkboxes and labels, the four Daily News layouts and the
  archive controls. Check that the cleanup tooltip changes on preview
  without moving the cursor and explains disabled controls during the demo.
- Toggle **Open at login** in the bottom left of Daily News and check
  that the options panel stays in sync in both directions. The demo shows
  **Exit demo** in its place.
- Enable **Open at login** with an unread subscription. Log in, close
  Gazette and run `/reload`. Verify it stays closed. Update the provider
  to a higher release ID, reload and check the new badge and notes. Repeat
  the reload with the same ID and verify the count stays unchanged.
- Use disposable data for cleanup. Check cancellation, changes between
  preview and confirmation, Undo, and Back from a removed search hit.
- While hovering or pressing a subscription control, load an addon that sorts before it.
  Check the tooltip, the cancelled click and a fresh click. Repeat with
  Daily News actions. Verify old search results are disabled while typing.
- Move the window with position saving disabled. Trigger an import and
  check that it stays put until close. Verify that demo mode blocks cleanup.
