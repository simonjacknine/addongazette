# Addon Gazette 1.0.0&ensp;[![Verified addons in the directory](https://simonjacknine.github.io/addongazette/addons/count.svg)](https://simonjacknine.github.io/addongazette/addons/)

**In-game patch notes for WoW Forever.** Players can follow your addon and search past updates locally.
Publish with **one Lua file and one TOC entry**. Gazette stays optional for your players.

[![Open Provider Studio](docs/images/open-studio.svg)](https://simonjacknine.github.io/addongazette/)
[![Browse the directory](docs/images/browse-directory.svg)](https://simonjacknine.github.io/addongazette/addons/)
[![List your addon](docs/images/list-addon.svg)](docs/DIRECTORY.md#list-your-addon)
[![Automate releases](docs/images/automate-releases.svg)](docs/GENERATION.md)
[![API v1](docs/images/api.svg)](docs/API.md)
[![Install](docs/images/install.svg)](#install)

<a name="for-addon-developers"></a>

## AI – Start here

Open your addon repository in your coding assistant and paste this prompt.
The [integration guide](docs/AI_START.md) covers existing builds, GitHub Actions and manual packaging.

```text
Make this WoW Forever addon share its patch notes through Addon Gazette API v1.
Follow https://raw.githubusercontent.com/simonjacknine/addongazette/main/docs/AI_START.md

Reuse my release notes, translations and build process. Preserve published release IDs.
Set up or update GazetteProvider.lua and its TOC entry. Keep Gazette optional.
If I use GitHub Actions, adapt my workflow to generate or validate the provider
and verify the packaged ZIP before upload.
Test locally. Report the changes, checks and any remaining steps.
Give me the exact /gazette check command for my addon. Leave publishing to me.
```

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
> catalog and select its star to see unread updates in **Daily News**.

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

[Five runnable examples](examples/README.md) · [Upgrade to 1.0.0](docs/MIGRATION.md) · [Validate a batch in Lua](docs/API.md#validate-a-batch)

## Install

Copy the [`AddonGazette/` folder](AddonGazette/) into
`World of Warcraft/_forever_/Interface/AddOns/`. Check that you have
`AddonGazette/AddonGazette.toc`. Enable Addon Gazette and run `/reload`.

| Open | What you get |
| --- | --- |
| `/gazette` | Open or close Gazette, or leave the demo. |
| `/gazette demo` | Explore 20 fictional addons and four content formats. |
| `/gazette check AddonGazette` | Check Gazette's own registration without changing the archive. |
| Minimap book | Left-click to toggle, middle-click for the catalog, right-click for settings. Drag to move. |

## Read your first update

1. Open `/gazette` and select **Choose addons** or **Subscribe to all**.
   You can always find **Addon Gazette** under **Utilities**.
2. Select a star to subscribe or pause. Open a card to browse versions,
   mute alerts or mark an older release unread.
3. Open **Daily News** for unread updates. Use **Search** for your local,
   account-wide archive. Search by name, version, headline or text.

<details>
<summary>Filters, reading controls and Undo</summary>

In **Daily News**, expand individual entries or show only the latest unread
version per addon. Mark a release, all eligible updates for an addon or the
expanded entries on the current page as read. **Undo** restores the last
confirmation, including after archive cleanup. Entering or leaving the demo clears Undo.

Combine search filters for addon, category, change type, subscriptions and
unread status. Open a result and press **Back** to return to the same page.

</details>

## Settings

Open **Settings → AddOns → Addon Gazette** for display, notifications and
archive cleanup. The interface and demo support English and German.
Each provider chooses the language of its notes.
**Removing older read notes can be permanent.** Automatic cleanup starts disabled.

<details>
<summary>Window position, text size and alerts</summary>

Drag the window to move it. Adjust scale, text size and page size in settings.
The default page shows five releases. With **Remember window position** off,
the window stays where you drag it until you close it or choose **Center window**.

Chat, sound and opening at login start disabled. You can mute any addon while
keeping it in the feed. After combat, Gazette only delivers alerts that were
waiting and still apply.

</details>

<details>
<summary>Archive cleanup and protected releases</summary>

Manual cleanup asks for confirmation again if the list changes.
Both modes pause during the demo and protect the 20 newest versions per addon,
the installed version, unread notes and any notes covered by Undo. If you
install a missing older version later, Gazette can recover its notes as read.
See [retention details](docs/API.md#reading-display-and-retention).

</details>

## License

[MIT](LICENSE) covers the addon, docs, examples and tools. You can modify
and redistribute the provider with your addon. Keep the included copyright
and permission notice.

[What's new](CHANGELOG.md) · [Contribute](docs/DEVELOPMENT.md) · [Back to quickstart](#publish-your-first-update)
