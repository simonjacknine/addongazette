# Addon Gazette 1.3.1&ensp;[![Verified addons in the directory](https://simonjacknine.github.io/addongazette/addons/count.svg)](https://simonjacknine.github.io/addongazette/addons/)

**In-game patch notes for [five live WoW clients](#install).** Players can follow your addon and search past updates locally.
Publish with **one Lua file and one TOC entry**. Gazette stays optional for your players.

[![Open Provider Studio](docs/images/open-studio.svg)](https://simonjacknine.github.io/addongazette/)
[![Browse the directory](docs/images/browse-directory.svg)](https://simonjacknine.github.io/addongazette/addons/)
[![List your addon](docs/images/list-addon.svg)](docs/DIRECTORY.md#list-your-addon)
[![Automate releases](docs/images/automate-releases.svg)](docs/GENERATION.md)
[![API v1.1](docs/images/api.svg)](docs/API.md)
[![Install](docs/images/install.svg)](#install)

<a name="for-addon-developers"></a>

## AI – Start here

Open your addon repository in your coding assistant and paste this prompt.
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

## Start with a changelog

**[Provider API v1.1](docs/API.md#structured-changes) follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) for structured patch notes.**
Players can filter updates by Added, Changed, Deprecated, Removed, Fixed and
Security, just as you group them in Markdown.

[Copy the template](examples/CHANGELOG.md), edit the entries and keep upcoming
work in `[Unreleased]`. Move it under a dated version when you ship.
[Import it in Studio](https://simonjacknine.github.io/addongazette/) or
[automate each tag](docs/GENERATION.md). Published a provider before?
[Keep the original IDs](docs/GENERATION.md#migrate-a-provider).

[Check the format](docs/GENERATION.md#check-the-format) · [Generate release notes](docs/GENERATION.md#generate-github-release-notes) · [Export Markdown](docs/GENERATION.md#export-markdown)

## Publish your first update

1. **Create your notes.** In Provider Studio, choose **Start fresh** to clear the sample.
   Enter your version and one change. Download `GazetteProvider.lua`.
   Use **Save project** to keep the JSON for next time.

2. **Add the file.** Place the Lua file next to your addon's `.toc` file. Include both
   in your ZIP. Add this line once to the TOC.

   ```text
   GazetteProvider.lua
   ```

3. **Check in game.** Enable both addons and run `/reload`. Replace `MyAddon`
   with your exact folder name, including capitalization.

   ```text
   /gazette check MyAddon
   ```

> [!TIP]
> **Look for `ready` and your version.** Open `/gazette`, find your addon in the
> catalog and select the star or **Subscribe** to see unread updates in **Daily News**.

Seeing `unknown`? Check the folder name, TOC entry and Lua file in your ZIP.
[Diagnose other results](docs/TROUBLESHOOTING.md)

<details>
<summary>Preview sample patch notes in Provider Studio</summary>

<img src="docs/images/provider-studio.png" width="460" alt="Provider Studio showing a fictional Quest Atlas release with New, Improved and Fixed changes.">

</details>

## Publish your next update

In Provider Studio, choose **Open project**, load your JSON and select **Add release**.
Keep earlier entries. Use a **higher release ID** for each new update, including corrections.
Replace the Lua file and save your project again. The TOC stays the same.

## More ways to publish

| I want to… | Start here |
| --- | --- |
| Write notes directly in Lua | Save the [starter file](https://raw.githubusercontent.com/simonjacknine/addongazette/main/examples/Basic/GazetteProvider.lua) and [edit the sample](docs/QUICKSTART.md#edit-a-plain-text-provider). |
| Reuse `CHANGELOG.md` | Choose **Import changelog** in Studio for a one-time import or [generate on each release](docs/GENERATION.md#set-up-once). |
| Use GitHub releases or annotated tags | [Choose a release source](docs/GENERATION.md#other-release-sources) for your build. |
| Migrate an existing provider | [Export changelogs, IDs and a workflow](docs/GENERATION.md#migrate-a-provider) from your existing Lua file. |
| Connect a release or CurseForge pipeline | [Use the packaging and ZIP checks](docs/GENERATION.md#release-and-curseforge-workflows) in your existing jobs. |
| Check a provider I already have | [Run the CLI locally](docs/VALIDATION.md#local-check) or [validate in GitHub Actions](docs/VALIDATION.md#github-action). |
| Add filters, Markdown or a profile | [Compare the examples](docs/PROVIDER_TEMPLATE.md#standard) or [set up a profile](docs/API.md#addon-profile). |
| Translate notes or reuse a Lua changelog | See the [translation example](examples/Localized/GazetteProvider.lua) or [Lua adapter](examples/ExistingChangelog/GazetteProvider.lua). |

[Five runnable examples](examples/README.md) · [Upgrade to API v1.1](docs/MIGRATION.md) · [Validate a batch in Lua](docs/API.md#validate-a-batch)

## Install

**[Download Addon Gazette 1.3.1](https://github.com/simonjacknine/addongazette/releases/download/v1.3.1/AddonGazette-1.3.1.zip)** for all five clients.
Close the game and extract the ZIP into
`Interface/AddOns/` in each client folder you use. For example, on Retail you should have
`World of Warcraft/_retail_/Interface/AddOns/AddonGazette/AddonGazette.toc`.
Start the game, enable Addon Gazette and type `/gazette`.

| Live client | Folder under World of Warcraft | Game version | Interface |
| --- | --- | --- | --- |
| Retail | `_retail_` | 12.1.7 | 120107 |
| Classic Era including Hardcore | `_classic_era_` | 1.15.9 | 11509 |
| Burning Crusade Classic Anniversary | `_anniversary_` | 2.5.6 | 20506 |
| Mists of Pandaria Classic | `_classic_` | 5.5.4 | 50504 |
| WoW Forever | `_forever_` | 1.60.1 | 16001 |

In-game testing is still in progress for some [client builds](docs/DEVELOPMENT.md#live-clients).
Gazette works on its own and includes its own patch notes. Each client stores its own
archive, settings and subscriptions. Each provider addon has its own client support.
The [directory](docs/DIRECTORY.md) checks each WoW Forever integration once.
**Verified since** shows the version we first checked. CurseForge supplies the current download.

| Open | What you get |
| --- | --- |
| `/gazette` | Open or close Gazette, or leave the demo. |
| `/gazette demo` | Explore 20 fictional addons and four content formats. |
| `/gazette check AddonGazette` | Check Gazette's own registration without changing the archive. |
| Minimap book | Left-click to toggle, middle-click for the catalog, right-click for settings. Drag to move. |

## Read your first update

1. Open `/gazette` and select **Choose addons** or **Subscribe to all**.
   You can always find **Addon Gazette** under **Utilities**.
2. Select a star to follow or pause an addon. Inside a card, choose **Subscribe**
   to follow it. **Subscribed** opens a menu to mute alerts or pause the subscription.
3. Open **Daily News** for unread updates. Use **Search** for your local,
   account-wide archive. Search by name, version, headline or text.
   Filter by Added, Changed, Deprecated, Removed, Fixed or Security.
   Search for `yanked` to find withdrawn versions in the archive.

<details>
<summary>Daily News, reading controls and Undo</summary>

**Daily News** groups unread releases by addon in one scrolling list. Click
an addon to read its newest unread release. Click a single older version
directly or expand the count to choose among several earlier updates.
Use **…** beside any version to mark it as read, clear the addon's unread
updates or open **Version history**. History also includes read notes.
**Back** returns to your reading position.

Open an addon in the **Addon Catalog** to read its patch notes in order,
newest first. Click a version to fold its text or choose **Version overview**
to jump to one release. Use **…** to mark a version read or unread. The
footer in this view marks updates for just this addon, across all pages.

Opening and scrolling leave notes unread. **Mark all as read** takes effect
immediately and includes collapsed updates. **Undo** restores the notes
from your last action, even after archive cleanup. Entering or leaving the
demo clears Undo.

Run `/gazette demo` and select **Daily News** to explore 30 unread updates
across 15 subscriptions. Open **Quest Atlas** to try five unread updates,
then select **Version history** to find a sixth, already read release.

Combine search filters for addon, category, change type, subscriptions and
unread status. Open a result and press **Back** to return to the same page.

</details>

## Settings

Open **Settings → AddOns → Addon Gazette** for display, notifications and
archive cleanup. Hover over a control, its checkbox label or a Daily News
layout to see how it works. Settings and tooltips follow your client language
and fall back to English. The rest of the interface and the demo support
English and German. Each provider chooses the language of its notes.

<details>
<summary>Window position, text size and alerts</summary>

**Automatic** adapts Daily News when you open it. With up to five unread
updates, each addon shows its latest. With six to fifteen, the first addon
opens. Larger backlogs start collapsed. Choose **Expand latest updates**,
**Collapse all** or **Expand all** for a fixed starting layout. The **View**
menu lets you show the latest updates, expand all or collapse all for
this visit. The **Open at login** checkbox at the bottom left of Daily News
shares its setting with the options panel.

Drag the window to move it. Adjust scale and text size in settings. Version
history shows five releases per page by default. With **Remember window position** off,
the window stays where you drag it until you close it or choose **Center window**.

Chat, sound and opening at login start disabled. **Open at login** opens
Daily News at most once after a character login. A UI reload keeps the window
closed. Once your addon manager has finished installing an update, `/reload`
lets Gazette import the notes when the addon registers its new release ID.
Your minimap count, chat alerts and sound still follow your settings.
You can mute any addon while keeping it in the feed. After combat, Gazette
only delivers alerts that were waiting and still apply.

</details>

<details>
<summary>Archive cleanup and protected releases</summary>

**Automatic cleanup is off by default.** Turning it on deletes nothing immediately.
When an addon registers with Gazette, usually at login or after `/reload`,
Gazette permanently removes that addon's eligible older read notes.
Manual cleanup previews the affected addons across your account before
you confirm. If the selection changes, Gazette asks for confirmation again.

Both modes pause during the demo and protect the 20 newest versions per addon,
the installed version, unread notes and any notes covered by Undo. An addon
can therefore keep more than 20 versions. If you install a missing older
version later, Gazette can recover its notes as read.
See [retention details](docs/API.md#reading-display-and-retention).

</details>

## License

[MIT](LICENSE) covers the addon, docs, examples and tools. You can modify
and redistribute the provider with your addon. Keep the included copyright
and permission notice.

[What's new](CHANGELOG.md) · [Contribute](docs/DEVELOPMENT.md) · [Back to quickstart](#publish-your-first-update)
