# Publish your first update

You can add patch notes to an existing WoW Forever addon without making
Gazette a dependency. Players who use Gazette get a searchable history and
can opt into Daily News.

## Choose a starting point

**Already writing release notes?** Choose **Import changelog** in
[Provider studio](https://simonjacknine.github.io/addongazette/) to start
from a Markdown file. Choose **Use template** for a
[Keep a Changelog example](../examples/CHANGELOG.md). **Check format**
shows warnings before you import. To automate every release, choose
**GitHub workflow** and follow the [one-time setup](GENERATION.md#set-up-once).
If your addon has published Gazette releases, [migrate your IDs](GENERATION.md#migrate-a-provider)
before switching to automation.

For a visual editor, use [Provider studio](https://simonjacknine.github.io/addongazette/).
Choose **Start fresh**, fill in your release and optional addon profile, and
download the Lua file. Follow steps 2 and 4 below. Save the project JSON
beside your sources. Open it again and choose **Add release** next time.
All editing happens in your browser. The preview illustrates the selected
release. The download includes every release and uses the highest ID.
Choose plain notes or structured changes with automatic text fallbacks.

## Edit a plain-text provider

1. Save [GazetteProvider.lua](https://raw.githubusercontent.com/simonjacknine/addongazette/main/examples/Basic/GazetteProvider.lua) next to your addon's TOC. Keep the included MIT notice.
2. Add the line below to the file list in your TOC. Add the file to your release ZIP too.

   ```text
   GazetteProvider.lua
   ```

3. Edit the sample record at the top. Choose an integer ID starting at 1,
   the version players will see, and one string per line. Leave the adapter below it alone.
4. With both addons enabled, reload and run `/gazette check MyAddon`.
   Use your exact folder name. Check the version and find a distinctive phrase
   in **Search**. Select the star on your card to see unread updates.

For reproducible builds, these links point to the API v1.1 snapshots of the
[starter](https://raw.githubusercontent.com/simonjacknine/addongazette/221bd860a4e6a4b886426f1d56a4bb76822fb17a/examples/Basic/GazetteProvider.lua)
and the [five example addons](https://raw.githubusercontent.com/simonjacknine/addongazette/221bd860a4e6a4b886426f1d56a4bb76822fb17a/examples/GazetteExamples.zip).
The links on the project home page follow the latest source.

## Next release

Keep the first record and [add a second](API.md#quickstart). Give each
published update a higher ID, including any correction you want existing
readers to receive. Reordering the list is safe. Keep drafts out of the list.
The starter uses the highest ID as the installed version.

You can add `## X-AddonGazette: 1` to your TOC metadata if you want a
catalog listing before the addon loads. Registration still requires the Lua file.

Check a standalone provider locally with [gazette validate](VALIDATION.md)
or use the [GitHub Action](VALIDATION.md#github-action) in your build.

[Choose another format](PROVIDER_TEMPLATE.md) · [Troubleshooting](TROUBLESHOOTING.md) · [API v1.1](API.md)
