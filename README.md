# Addon Gazette 1.0.0

**In-game patch notes for WoW Forever.** Browse participating addons, subscribe
to updates and search your account-wide archive. Everything runs locally.

[Install](#install) · [What's new](CHANGELOG.md) · [Provider template](docs/PROVIDER_TEMPLATE.md) · [API v1 reference](docs/API.md) · [Development](docs/DEVELOPMENT.md)

## For addon developers

Publish patch notes with **one Lua file and one TOC entry**. Your addon
continues to work without Gazette. No extra library or registration service
is required.

**Already writing a changelog?** [Automate the release build](docs/GENERATION.md)
or download a [GitHub workflow](docs/provider-generate.yml). A version tag
can generate the provider, validate its history and check the final ZIP.
If you already ship notes, [preserve your existing IDs](docs/GENERATION.md#migrate-a-provider).

[Provider studio](https://simonjacknine.github.io/addongazette/) · [Quickstart](docs/QUICKSTART.md) · [Download GazetteProvider.lua](https://raw.githubusercontent.com/simonjacknine/addongazette/main/examples/Basic/GazetteProvider.lua) · [Five example addons](examples/README.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Migration](docs/MIGRATION.md)

| Choose | Best for |
| --- | --- |
| [Automatic](docs/GENERATION.md) | Markdown, GitHub releases, annotated tags or selected Conventional Commits |
| [Basic](docs/PROVIDER_TEMPLATE.md#basic) | One list of plain-text updates |
| [Standard](docs/PROVIDER_TEMPLATE.md#standard) | Change filters, profiles and Markdown |
| [Advanced](docs/PROVIDER_TEMPLATE.md#advanced) | Localized notes or an existing changelog |

Before publishing, run [`gazette validate`](docs/VALIDATION.md) or add the
[GitHub Action](docs/VALIDATION.md#github-action) to your build. In game,
`/gazette check MyAddon` shows the installed and archived versions and languages.
Use [`AddonGazette.Validate`](docs/API.md#validate-a-batch) for data already in memory.

## Install

Copy the [`AddonGazette/`](AddonGazette/) folder into
`World of Warcraft/_forever_/Interface/AddOns/`. Check that the resulting
folder contains `AddonGazette/AddonGazette.toc`. Run `/reload` in the game.

| Open | What you get |
| --- | --- |
| `/gazette` | Toggle Gazette or return from the demo to the live catalog |
| `/gazette check MyAddon` | Check a provider by folder name without changing its archive |
| `/gazette demo` | Try all four content formats with 20 fictional addons |
| Minimap book | Left-click to toggle, middle-click for the catalog, right-click for settings. Drag to reposition. |

## Read your first update

1. Open Gazette and select **Choose addons** or **Subscribe to all**.
   The catalog includes **Addon Gazette** under **Utilities**, even if
   you have no other participating addons. Run `/gazette check AddonGazette`
   to check its registration. Select **Try the demo** to explore sample updates.
2. Select a star to subscribe or pause. Open the card to browse versions,
   mute alerts for that addon or mark an older release unread.
3. In **Daily News**, expand individual entries or show only the latest
   unread version per addon. Mark a release, all eligible updates for an
   addon or the expanded entries on the current page as read. **Undo**
   restores the last confirmation, including after archive cleanup. Entering
   or leaving the demo clears Undo.
4. Search the archive by name, version, headline or text. Combine filters
   for addon, category, change type, subscriptions and unread status. Open
   a result and press **Back** to return to the same page.

## Settings

Drag the window to move it. Use **Settings → AddOns → Addon Gazette** for
window scale, text size, position, page size and notifications. The default
page shows five releases. Chat, sound, opening at login and automatic archive
cleanup start disabled. You can mute any addon while keeping it in the feed.
After combat, Gazette only delivers alerts that were waiting and still apply.
With **Remember window position** off, the window stays where you drag it
until you close it or choose **Center window**.

Manual cleanup asks for confirmation again if the list of releases changes.
Both cleanup modes pause during the demo and protect the 20 newest versions
per addon, the installed version, unread notes and any notes covered by Undo.
**Removing older read notes can be permanent.** If you later install a
missing older version, Gazette can recover its notes from that addon as read.
See [retention details](docs/API.md#reading-display-and-retention).

The interface and demo support German and English. Providers choose the
language of their own notes.

## License

[MIT](LICENSE) applies to the addon, documentation, examples and tools.
You can modify and redistribute the provider with your addon. Keep the
included copyright and permission notice.
