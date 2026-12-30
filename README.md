# Addon Gazette&ensp;[![Verified addons in the directory](https://simonjacknine.github.io/addongazette/addons/count.svg)](https://simonjacknine.github.io/addongazette/addons/)

**Patch notes belong in WoW.** Read updates from participating addons in one place.
Catch up on unread updates in **Daily News** or search past releases by version
or keyword without leaving World of Warcraft.

[![Install](docs/images/install.svg)](#install)
[![Browse the directory](docs/images/browse-directory.svg)](https://simonjacknine.github.io/addongazette/addons/)
[![Open Provider Studio](docs/images/open-studio.svg)](https://simonjacknine.github.io/addongazette/)

**Keep your GitHub Actions workflow.** [Add in-game patch notes in two steps](https://simonjacknine.github.io/addongazette/#existing)
or [choose your setup](#for-addon-developers).

Gazette keeps your subscriptions and reading history in WoW. No player telemetry.
[Privacy & private contact](https://simonjacknine.github.io/addongazette/privacy.html) · [Erase local data](docs/TROUBLESHOOTING.md#erase-local-gazette-data)

## Install

[**Download the latest Addon Gazette release**](https://github.com/simonjacknine/addongazette/releases/latest)
for Retail, Classic Era (including Hardcore), Burning Crusade Classic Anniversary,
Mists of Pandaria Classic or WoW Forever.

1. Download the `AddonGazette-*.zip` asset. Close WoW and extract it into your client's `Interface/AddOns/` folder.
2. Start WoW, enable **Addon Gazette** and type `/gazette`.
3. Open the **Addon Catalog** and select the star next to an addon to follow it in **Daily News**.

Run `/gazette demo` to explore 20 sample addons. Type `/gazette` to leave the demo.

<details>
<summary>Installation folders for each WoW client</summary>

On Retail, the installed file should be at
`World of Warcraft/_retail_/Interface/AddOns/AddonGazette/AddonGazette.toc`.
For other clients, replace `_retail_` with the folder below.

| Live client | Folder under World of Warcraft | Game version | Interface |
| --- | --- | --- | --- |
| Retail | `_retail_` | 12.1.7 | 120107 |
| Classic Era including Hardcore | `_classic_era_` | 1.15.9 | 11509 |
| Burning Crusade Classic Anniversary | `_anniversary_` | 2.5.6 | 20506 |
| Mists of Pandaria Classic | `_classic_` | 5.5.4 | 50504 |
| WoW Forever | `_forever_` | 1.60.1 | 16001 |

Each client keeps its own archive, settings and subscriptions. Participating addons
may support different clients. In-game testing is still in progress for some
[client builds](docs/DEVELOPMENT.md#live-clients).

</details>

<details>
<summary>Subscriptions, search and reading controls</summary>

### Read your first update

On your first visit, **Daily News** previews updates from up to three of your
addons. Follow all available addons or select **Choose addons** to pick them
individually. If only Gazette has notes, select **Read Gazette updates** or
**Try the demo**. To mute alerts or pause a subscription, open the addon's
page and select **Subscribed**.

**Daily News** groups unread updates by addon. Expand an addon to read its newest
release, then select an older version or expand the list of earlier updates.
Opening and scrolling leave notes unread. **Mark all as read** includes collapsed
updates. **Undo** restores your last change to read status, even after archive
cleanup. Entering or leaving the demo clears Undo.

Use **…** beside a release to mark it as read, clear the addon's unread updates
or open **Version history**. In the **Addon Catalog**, choose **Version overview**
to compare updates. Select an entry to expand its notes in place. Select it
again to close just that entry. **Patch notes** returns to the full list.
You can mark a version unread again from **…**. The footer applies to that
addon across all pages.

**Search** looks through your local, account-wide archive by addon name, version,
headline or text. Filter by category, change type, subscription or unread status.
Search for `yanked` to find withdrawn versions. **Back** returns to your results.

| Shortcut | Action |
| --- | --- |
| `/gazette` | Toggle the window or leave the demo. |
| `/gazette check AddonGazette` | Check Gazette's registration without changing the archive. |
| Minimap icon | Left-click to toggle, middle-click for the catalog, right-click outside combat for settings. Drag to move. |

</details>

<details>
<summary>Settings, notifications and archive cleanup</summary>

### Settings

Open **Settings → AddOns → Addon Gazette**. Hover over a control to see how
it works. Settings and tooltips follow your client language and fall back to
English. The rest of the interface and the demo support English and German.
Each addon chooses the language of its notes.

Use **−** and **+** beside the close button on any tab. **Aa** adjusts the
patch note text (10, 12, 14, 16 or 18). The window icon adjusts the whole window
from 80% to 120%. Click either value to reset just that setting to 14 or 100%.
Both controls stay in sync with Settings. If the window has to shrink to fit
your screen, hover over the percentage to see the actual scale.

Drag the window to move it.
With **Remember window position** off, closing the window resets its position.

The opening animation plays once when you first open a new installation.
Existing installations default to **Never**. In **Opening animation**, choose
**At login** to play it the first time you open Gazette after logging in, or
**Every time** to play it whenever you open the window. A `/reload` does
not count as a login. **Open at login** controls automatic opening separately.
Version history shows five releases per page by default.

The **Automatic** layout in **Daily News** depends on how many updates are unread.

| Unread updates | What opens |
| --- | --- |
| 1–5 | The latest unread release for each addon |
| 6–15 | The first addon |
| 16 or more | All addons start collapsed |

Choose **Show latest**, **Expand all**, **Collapse all** or **Automatic** under
**View**. The header shows your selection. Gazette remembers it across logins
and keeps it in sync with Settings. Opening or closing individual rows only
affects the current visit.

Chat, sound and **Open at login** start disabled. The login
option also appears in the Daily News footer. It opens the feed at most once
per character login. After your addon manager installs an update, `/reload`
lets Gazette pick up new notes without reopening the window.
You can mute individual addons. Alerts delayed by combat are checked again
when combat ends.

**Automatic cleanup** is off by default. When enabled, it removes
eligible older read notes the next time each addon registers, typically at login
or after `/reload`. Manual cleanup previews the affected addons before you confirm.
Deletion is permanent.

Both modes pause during the demo. They protect the 20 newest versions per addon,
the installed version, unread notes and notes covered by Undo. An addon can
therefore keep more than 20 versions. If you install a missing older version later,
Gazette can recover its notes as read. See [retention details](docs/API.md#reading-display-and-retention).

</details>

## For addon developers

**Already building a ZIP with GitHub Actions? Add just two steps.**
Keep your release job and give players a searchable changelog in WoW.
Addon Gazette stays optional for players.

[![Get the two steps](docs/images/automate-releases.svg)](https://simonjacknine.github.io/addongazette/#existing)

1. **Before packaging** · Generate `GazetteProvider.lua` from your changelog beside the staged TOC.
2. **Before upload** · Check the provider and TOC inside the finished ZIP. Publish the exact ZIP that passed.

List `GazetteProvider.lua` once in each applicable TOC. Enter your addon folder
and paths in Studio, then paste both steps into the same job.

<details>
<summary>See both YAML steps for an existing workflow</summary>

Check out a trusted tag like `v1.2.3` with a matching `## 1.2.3` changelog entry.
Use Linux with Python 3.12 and Node.js 24. Replace the sample paths or
[customize both steps in Studio](https://simonjacknine.github.io/addongazette/#existing).

**1.** Stage your addon with its final TOC version, then generate the provider.

```yaml
- name: Generate and validate patch notes
  uses: simonjacknine/addongazette@stable
  with:
    mode: generate
    source: changelog
    changelog: 'CHANGELOG.md'
    toc: 'dist/MyAddon/MyAddon.toc'
    content-locale: enUS
```

**2.** Let your existing ZIP step include the new file, then verify the archive.

```yaml
- name: Verify the provider and TOC in the ZIP
  id: gazette_check
  uses: simonjacknine/addongazette@stable
  with:
    mode: verify-zip
    toc: 'dist/MyAddon/MyAddon.toc'
    archive: 'dist/MyAddon.zip'
```

Test once with uploads off. Keep the upload after the check.
[Integration guide](docs/GENERATION.md#add-to-an-existing-build) · [Preserve existing provider IDs](docs/GENERATION.md#migrate-a-provider)

</details>

**[BigWigs Packager](https://simonjacknine.github.io/addongazette/#bigwigs)** · Get the two BigWigs steps.
Build with `-d` to skip automatic uploads. After all ZIPs pass, including NoLib,
publish the verified files separately. [BigWigs setup](docs/BIGWIGS.md)

**[New workflow](https://simonjacknine.github.io/addongazette/#workflow)** · Download a complete GitHub Actions workflow.
Build a standard ZIP from a changelog, an annotated tag or a published GitHub release. The ZIP is saved as a run artifact.

Packaging by hand? [Import a changelog](https://simonjacknine.github.io/addongazette/#import)
or [write notes](https://simonjacknine.github.io/addongazette/#write) and download the Lua file.

For help with wording, see [Writing patch notes for players](docs/PATCH_NOTES_EDITOR.md).

**Before publishing**, [check the ZIP](https://simonjacknine.github.io/addongazette/#check) and confirm your version in WoW.
Then [add the player link or badge](https://simonjacknine.github.io/addongazette/#publish) to your CurseForge page or README.
[List your addon](docs/DIRECTORY.md#list-your-addon) once to get a directory entry
and a **Provider Verified** badge after review.

<details>
<summary>Existing integrations, automatic updates and optional dependencies</summary>

New workflows use `simonjacknine/addongazette@stable`. Your next build picks up
tested releases automatically. Existing workflows can keep their version or commit SHA.
To opt in, [change only the Gazette references](docs/GENERATION.md#choose-an-action-version).
When switching from a published provider to generation, [preserve your release IDs](docs/GENERATION.md#migrate-a-provider).

BigWigs builds keep [`@project-version@` in the TOC](docs/BIGWIGS.md). Gazette adds
the optional CurseForge relation to the working metadata by default. Choose
`optional-dependency: 'false'` to preserve your existing relations only.
Custom uploaders can [include the generated relation](docs/DIRECTORY.md#optional-curseforge-dependency).

</details>

<details>
<summary>Install and test your provider</summary>

### Publish your first update

1. If you wrote or imported notes in Studio, choose **Download Lua** and **Save project**.
   Keep the JSON with your sources for the next update. If you chose GitHub Actions,
   follow the [one-time setup](docs/GENERATION.md#set-up-once) to generate the file during packaging.
2. Include `GazetteProvider.lua` beside your addon's `.toc` in the ZIP.
   Add the following line once to each applicable TOC.

   ```text
   GazetteProvider.lua
   ```

3. [Inspect the ZIP](https://simonjacknine.github.io/addongazette/#check) for the provider file and TOC entry.
   Studio checks the package structure locally. Install that ZIP, enable both addons
   and run `/reload`. Replace `MyAddon` with the exact folder name, including capitalization.

   ```text
   /gazette check MyAddon
   ```

Look for `ready` and your version. Search for a phrase from your release.
If you see `unknown`, check the folder name, TOC entry and packaged Lua file.
[Troubleshoot other results](docs/TROUBLESHOOTING.md).

### Publish your next update

In Studio, choose **Open project**, load the JSON and select **Add release**.
Keep earlier entries and give every new release or correction a higher ID.
Replace the Lua file and save your project again. The TOC stays the same.

</details>

<details>
<summary>Lua examples, API and build tools</summary>

[![API v1.1](docs/images/api.svg)](docs/API.md)

### Start with a changelog

Keep a Changelog is optional. Start each release with `## 1.2.3` and add a note.
The [flexible importer](docs/GENERATION.md#changelog-format) keeps custom headings
visible and groups opening notes under Changed when a release also uses categories.
Choose [strict checks](docs/GENERATION.md#check-the-format) to stop on formatting warnings.

The [Keep a Changelog template](examples/CHANGELOG.md) uses Added, Changed,
Deprecated, Removed, Fixed and Security. Players can filter by these categories
in game. Keep drafts in `[Unreleased]` until you move them under a dated version.

### More ways to publish

| Task | Guide |
| --- | --- |
| Write Lua by hand | [Quickstart](docs/QUICKSTART.md#edit-a-plain-text-provider) and [five runnable examples](examples/README.md) |
| Customize your provider | [API v1.1](docs/API.md) and [provider templates](docs/PROVIDER_TEMPLATE.md) |
| Work with Markdown | [Check the format](docs/GENERATION.md#check-the-format), [generate release notes](docs/GENERATION.md#generate-github-release-notes) or [export Markdown](docs/GENERATION.md#export-markdown) |
| Switch integration methods | [Preserve published release IDs](docs/GENERATION.md#migrate-a-provider) or [upgrade to API v1.1](docs/MIGRATION.md) |
| Use an existing build | [Validate a provider](docs/VALIDATION.md) or [verify a release ZIP](docs/GENERATION.md#release-and-curseforge-workflows) |

</details>

<details>
<summary>Optional · Set up Gazette with an AI coding assistant</summary>

### AI – Start here

Open your addon's repository in your coding assistant and paste this prompt.
The [integration guide](docs/AI_START.md) covers existing builds, GitHub Actions and manual packaging.

```text
Make this WoW addon share its patch notes through Addon Gazette API v1.1.
Keep my existing client support. Load the provider once in each applicable TOC.
Follow https://raw.githubusercontent.com/simonjacknine/addongazette/main/docs/AI_START.md

Reuse my release notes, translations and build process. Preserve published release IDs.
Set up or update GazetteProvider.lua and its TOC entry. Keep Gazette optional.
If I use GitHub Actions, adapt my workflow to generate or validate the provider
and verify the packaged ZIP before upload.
Test locally. Report the changes, checks and any remaining steps.
Give me the exact /gazette check command for my addon. Leave publishing to me.
```

</details>

<a id="wow-forever-directory"></a>

## Addon directory

[Browse participating addons](https://simonjacknine.github.io/addongazette/addons/) and select your WoW client.
**Install Addon Gazette** opens the reader on CurseForge. The download icon on each card downloads that addon.
Open **Details** for the first version checked on each client.

[![List your addon](docs/images/list-addon.svg)](docs/DIRECTORY.md#list-your-addon)

## License

You can modify and redistribute the provider with your addon under the
[MIT license](LICENSE). Keep the included copyright and permission notice.

[Release notes](CHANGELOG.md) · [Contributing](docs/DEVELOPMENT.md)
