# Addon Gazette changes

## 1.1.0

- Daily News groups unread updates by addon in one scrollable list. Expand
  any group to read the latest version and open earlier releases inline.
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
- Localized settings tooltips explain each control, including when archive
  cleanup runs and why an addon may keep more than 20 versions.
- On Windows, the isolated provider tools inherit the calling Python
  process's UTF-8 mode when validating localized notes.

## 1.0.0

- The [addon directory](https://simonjacknine.github.io/addongazette/addons/)
  lists checked WoW Forever releases with CurseForge downloads, original
  project images when available and copyable in-game checks. Authors can
  [submit two links](docs/DIRECTORY.md) or prepare them in the GitHub Action.
- Addon Gazette now lists its own patch notes under Utilities in English
  and German. Select its star to follow future updates in Daily News.
- Daily News now sorts by date, counts unread releases and lets players
  collapse entries, focus on the latest version, acknowledge one update or
  an entire addon, and undo the last confirmation. Page-wide confirmation
  uses the expanded entries captured at render time.
- New players can choose subscriptions, follow all participating addons
  or try a localized demo. The two-column catalog includes version and
  status information, a name filter and subscription stars.
- Search adds highlighted excerpts and filters for addon, category, type,
  subscriptions and unread status. Back navigation remembers page and scroll
  position across results, release history and the version overview.
- Switching between the demo and live archive resets the visible search
  filters. Search matches uppercase and lowercase Latin-1 letters while
  preserving accents and highlighting the original text.
- Action buttons wrap when they exceed the available width. Both ZIP
  packages store Unix file permissions of `0644` with fixed timestamps.
- The movable, scaled window uses Blizzard controls, parchment headings,
  wider cards and wrapped result rows. The minimap book offers a counter,
  glow, summary tooltip and a middle-click catalog shortcut.
- Account settings include per-addon muting, chat and sound notifications,
  text size, window position and size, folding, page size and archive cleanup.
- Upgrades validate saved records and preserve readable notes. History and
  news render one page at a time. Sorted versions are cached outside saved
  data and search waits briefly while typing.
- Cleanup pauses in the demo, rechecks the exact selection before deletion
  and protects the last Undo. Back skips deleted notes. A downgrade can
  recover missing installed notes while preserving the highest archived ID.
- Deferred alerts recheck the original unread entries. Refreshes preserve
  temporary window positions and cancel pending clicks on refreshed rows.
  Search disables outdated results while typing.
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
