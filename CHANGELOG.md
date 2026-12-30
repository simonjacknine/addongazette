# Changelog

All notable changes to Addon Gazette are documented here.

This file follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Addon versions use three numeric components. The provider API has its own version.

## [Unreleased]

## [1.5.4] - 2026-12-30

headline: Start fresh with an empty Gazette archive

### Added

- In Settings → AddOns → Addon Gazette → Archive, select **Erase all Gazette data…** and confirm outside combat and demo mode. This permanently clears notes, subscriptions, read status and settings for all characters on this account in this WoW client.
- After you erase your data, imports pause until your next login or `/reload`. Installed addons can then supply their patch notes again.

### Changed

- The new illustrated newspaper takes you to the Great Forge. Choose **Every time** under Opening animation to see it whenever you open Gazette.
- Provider Studio and the directory now ask before saving your theme. Use **Clear saved theme** to remove a previous choice. Both pages link to privacy information and private contact instructions.
- Addon authors using GitHub release drafts can still preview them without exposing the notes. To generate a draft provider, build locally or in a private repository. Rebuild after publication to save the final release ID.

## [1.5.3] - 2026-12-29

headline: Preview updates before you subscribe

### Added

- When you first open Daily News, you can preview updates from up to three of your addons and choose which ones to follow.

### Changed

- Browse long addon lists and version histories as you scroll. Turning a page of search results now reuses your last search.
- Search ignores case for more accented letters and for Greek and Cyrillic text. In German, searching for “Neu” also finds changes labeled “Hinzugefügt”.
- When Daily News is empty, a faint illustration shows the dwarf hunter and his murloc companion leaving the campfire for their next adventure.
- Each Addon Gazette update brings a new illustrated newspaper, starting in the Barrens. Choose **Every time** in Settings to see it whenever you open Gazette.

### Fixed

- Closing the demo with X or Escape now ends it. Your login and archive cleanup settings take effect again.
- After you retry an import, withdrawn versions stay out of your unread updates.

## [1.5.2] - 2026-12-22

headline: Compare versions without leaving the list

### Changed

- In Version overview, select an entry to expand its patch notes. You can keep several entries open and close each one separately.
- You can preview up to two lines of each update. The text stays aligned when you expand it.
- In Daily News and the catalog, headings and line spacing now adjust to your text size.
- Consecutive changes of the same type share one label, such as “Fixed”.
- If an addon omits the release date, “Imported on” tells you when Gazette received the patch notes.

## [1.5.1] - 2026-12-21

### Added

- Adjust text size and window scale in the title bar on any tab. Click a value to reset it to its default.

### Changed

- You can now reduce patch note text to size 10.
- The opening animation plays once after installation. Choose Never, At login or Every time in settings.

## [1.5.0] - 2026-12-20

### Added

- Addon Gazette now has an opening animation. You can turn it off in the options.

### Changed

- Daily News remembers your selected view and shows it at the top of the list.
- You can filter the online addon directory by WoW version and download addons directly from their cards.

## [1.4.2] - 2026-12-17

### Changed

- Addon authors can mix plain notes, standard categories and custom headings
  in the same release. Provider Studio, the CLI and the GitHub Action preserve
  entry order and show each custom heading alongside its notes.
- Keep a Changelog formatting is optional. In GitHub Actions, use
  `simonjacknine/addongazette@v1.4.2` in every Gazette step. Set
  `format-check: strict` on the generation step to reject style warnings.
- The Lua provider API stays at v1.1. Players keep their saved notes and
  settings. Existing providers need no migration.

## [1.4.1] - 2026-12-17

### Fixed

- Opening Gazette in WoW Forever no longer changes the tab spacing shared
  by Blizzard's Talents and Spellbook panels.
- The window's **X** now closes Gazette directly, including during combat.
- Right-clicking the minimap icon during combat now tells you to try again
  after combat. You can still open Gazette and the catalog.
- Leaving a tab, clicking a catalog entry or dragging the minimap icon
  keeps tooltips from other controls visible.
- In WoW Forever, switching between mouse and gamepad dismisses the old
  reader menu and prevents a stale selection from marking updates as read.

## [1.4.0] - 2026-12-16

### Added

- Choose BigWigs Packager in Provider Studio or use `packager: bigwigs` in
  the GitHub Action. Prepare a generated or checked-in provider while keeping
  your existing build and client support.
- Import the current BigWigs commit changelog. Use a persistent sequence for
  short version tags, betas and backports.
- Check every matching ZIP, including NoLib variants, against the trusted
  provider and each packaged TOC. Report SHA-256 digests and missing modules.

### Changed

- Gazette is an optional CurseForge dependency by default in BigWigs builds.
  Set `optional-dependency: 'false'` to leave your relations alone. Other
  uploaders can use the Action's relation output. The addon still works
  without Gazette installed.

### Fixed

- The directory now checks WoW Forever’s Camelot TOC before the generic TOC.

## [1.3.1] - 2026-12-16

### Added

- In WoW Forever, run `/gazette check AddonGazette` before reloading the UI
  to see the last action Blizzard blocked for Gazette, the input mode and
  the view you had open.

### Fixed

- Fixed a Blizzard blocked-action warning when opening menus with a gamepad
  in WoW Forever. This covers search filters, Daily News, version history,
  subscriptions and the Daily News layout setting. Long lists open on the
  page with your current selection.

## [1.3.0] - 2026-12-15

### Added

- Click a version in the Addon Catalog to fold or expand its notes. Use
  **Version overview** to jump to a release and **Back** to return to
  your reading position.
- Mark all unread versions of one addon as read across its entire history.
  Other addons keep their unread updates.

### Changed

- Daily News and version history now give patch notes more room. Headings
  stand out, change labels sit next to the text and long lines wrap across
  the full reading area.
- Use **…** beside a version for read actions. **Mark all as read** now
  works in one click, including collapsed updates. **Undo** restores the
  notes you just marked as read.
- **Open at login** is now at the bottom left of Daily News. The **View**
  menu controls which updates are expanded.
- Open **Subscribed** in the catalog to mute alerts or pause a subscription.

## [1.2.0] - 2026-12-15

### Added

- Addon Gazette now supports Retail, Classic Era (including Hardcore),
  Burning Crusade Classic Anniversary and Mists of Pandaria Classic
  alongside WoW Forever.

### Changed

- Daily News, the Addon Catalog and the minimap icon adapt to your version
  of WoW. Each client keeps its own archive, subscriptions and settings.
- The example addons target all five clients. Each participating addon
  determines which clients it supports. Provider schemas 1 and 1.1 still work.

## [1.1.1] - 2026-12-14

### Added

- Search by Added, Changed, Deprecated, Removed, Fixed or Security. Gazette
  shows these labels in English and German.
- Withdrawn releases stay visible in history with a warning.
- Provider Studio includes a Keep a Changelog template, optional format
  checks and a Markdown download.
- Authors can generate GitHub release notes from the same changelog that
  supplies the in-game provider.

### Changed

- Provider API 1.1 preserves all six categories and the withdrawal status
  of historical releases. Update the adapter and keep existing release IDs.
- GitHub imports recognize common release headings and keep installation
  instructions out of the in-game notes.

## [1.1.0] - 2026-12-14

### Added

- Daily News groups unread updates by addon in one scrollable list. Expand
  any group to read the latest version and open earlier releases inline.
- Localized settings tooltips explain each control, including when archive
  cleanup runs and why an addon may keep more than 20 versions.

### Changed

- Automatic layout adapts to your backlog. You can choose a fixed layout
  in Settings or expand and collapse the list for one visit.
- Mark one release, a whole addon or all listed updates as read. The last
  option asks for confirmation and includes collapsed entries. Undo restores
  the last selection and your reading position.
- Long lists render nearby notes as you scroll. The demo includes 60
  releases for 20 addons with distinct versions and dates. Explore 30
  unread updates across 15 subscriptions in English or German.
- **Open at login** keeps Daily News closed after `/reload`. New patch notes
  still import and update the unread count.

### Fixed

- On Windows, the isolated provider tools inherit the calling Python
  process's UTF-8 mode when validating localized notes.

## [1.0.0] - 2026-12-13

### Added

- The [addon directory](https://simonjacknine.github.io/addongazette/addons/)
  lists checked WoW Forever releases with CurseForge downloads, original
  project images when available and copyable in-game checks. Authors can
  [submit two links](docs/DIRECTORY.md) or prepare them in the GitHub Action.
- Addon Gazette now lists its own patch notes under Utilities in English
  and German. Select its star to follow future updates in Daily News.
- New players can choose subscriptions, follow all participating addons
  or try a localized demo. The two-column catalog includes version and
  status information, a name filter and subscription stars.
- Search adds highlighted excerpts and filters for addon, category, type,
  subscriptions and unread status. Back navigation remembers page and scroll
  position across results, release history and the version overview.
- Account settings include per-addon muting, chat and sound notifications,
  text size, window position and size, folding, page size and archive cleanup.
- [Provider API v1](docs/API.md) adds structured changes, optional author
  and locale, and registration diagnostics. Existing formats and IDs still
  work. The [provider template](docs/PROVIDER_TEMPLATE.md) includes fallbacks.
- A [one-file starter](docs/QUICKSTART.md), five runnable examples and
  [Provider studio](https://simonjacknine.github.io/addongazette/) help authors
  publish updates. The adapter selects the highest published ID. The startup
  queue handles gaps, reports overflow and accepts leading `!` in folder names.
- `/gazette check MyAddon` and `GetStatus` report version, language, import
  counts, cache decisions and failed fields. The [validator and GitHub Action](docs/VALIDATION.md)
  check provider files. `Validate` checks a batch without registering it.
- Optional [translation refresh](docs/API.md#localized-releases) preserves
  read state, removed history and the previous import dates. The catalog
  shows the profile language and releases show the actual supplied language.
- [Release automation](docs/GENERATION.md) generates and previews providers
  from changelogs, release notes, annotated tags or selected Conventional
  Commits. The GitHub Action can also check the final ZIP.
- Numeric or persistent release IDs, migration from existing providers,
  translation files and history limits support automated builds.
- Provider studio imports Markdown, edits plain lists and generates
  downloadable GitHub workflows for three release sources.
- The [generator](docs/GENERATION.md) supports regional language aliases,
  optional Markdown headlines, explicit GitHub drafts and literal hotfix
  suffixes. It warns when a regional client would miss a translation.
- [Provider migration](docs/GENERATION.md#migrate-a-provider) exports a
  reviewed Lua file into translated changelogs, a release ledger, a provider
  and a workflow. Later edits to frozen history trigger a warning.
- [Reusable workflows](docs/GENERATION.md#release-and-curseforge-workflows)
  prepare a release ZIP and check it before an existing CurseForge upload.
- The [MIT license](LICENSE) covers the repository, including the examples.

### Changed

- Daily News now sorts by date, counts unread releases and lets players
  collapse entries, focus on the latest version, acknowledge one update or
  an entire addon, and undo the last confirmation. Page-wide confirmation
  uses the expanded entries captured at render time.
- The movable, scaled window uses Blizzard controls, parchment headings,
  wider cards and wrapped result rows. The minimap book offers a counter,
  glow, summary tooltip and a middle-click catalog shortcut.
- Upgrades validate saved records and preserve readable notes. History and
  news render one page at a time. Sorted versions are cached outside saved
  data and search waits briefly while typing.

### Fixed

- Switching between the demo and live archive resets the visible search
  filters. Search matches uppercase and lowercase Latin-1 letters while
  preserving accents and highlighting the original text.
- Action buttons wrap when they exceed the available width. Both ZIP
  packages store Unix file permissions of `0644` with fixed timestamps.
- Cleanup pauses in the demo, rechecks the exact selection before deletion
  and protects the last Undo. Back skips deleted notes. A downgrade can
  recover missing installed notes while preserving the highest archived ID.
- Deferred alerts recheck the original unread entries. Refreshes preserve
  temporary window positions and cancel pending clicks on refreshed rows.
  Search disables outdated results while typing.

[unreleased]: https://github.com/simonjacknine/addongazette/compare/v1.4.2...HEAD
[1.4.2]: https://github.com/simonjacknine/addongazette/compare/v1.4.1...v1.4.2
[1.4.1]: https://github.com/simonjacknine/addongazette/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/simonjacknine/addongazette/compare/v1.3.1...v1.4.0
[1.3.1]: https://github.com/simonjacknine/addongazette/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/simonjacknine/addongazette/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/simonjacknine/addongazette/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/simonjacknine/addongazette/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/simonjacknine/addongazette/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/simonjacknine/addongazette/releases/tag/v1.0.0
