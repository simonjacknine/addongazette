# Publish your first update

You can add patch notes to an existing WoW addon without making
Gazette a required dependency. Players who use Gazette get a searchable history and
can opt into Daily News.

Check the [client list and install paths](../README.md#install). Keep the
Interface values your addon already supports. If you ship separate TOCs,
load the provider once in each applicable file.

## Choose a starting point

**[Existing workflow](https://simonjacknine.github.io/addongazette/#existing) · Add two steps**
to your GitHub Actions release job. Generate the provider from your changelog before
packaging, then verify the ZIP before uploading. [See both steps](GENERATION.md#add-to-an-existing-build).

- **[BigWigs Packager](https://simonjacknine.github.io/addongazette/#bigwigs)** · [Build with `-d`](BIGWIGS.md#add-gazette-to-a-release-job) between the two Gazette steps to check every ZIP, including NoLib packages, before uploading.
- **[New workflow](https://simonjacknine.github.io/addongazette/#workflow)** gives you a [complete standard ZIP workflow](GENERATION.md#set-up-once). Download the checked package from GitHub Actions and publish it when ready.

Studio defaults to `@stable`. [Preserve published IDs](GENERATION.md#migrate-a-provider)
before switching an existing provider to generation.

For a manual build, open [Provider Studio](https://simonjacknine.github.io/addongazette/).

- **[Import changelog](https://simonjacknine.github.io/addongazette/#import)** opens Markdown. Start a release with `## 1.2.3`. Use [plain lists, categories or both](GENERATION.md#changelog-format). Strict format checks are optional.
- **[Write notes](https://simonjacknine.github.io/addongazette/#write)** starts with a version and one change. To group changes, choose a note type and use **Add category**.

Check the newspaper preview, then choose **Download Lua** and **Save project**.
Keep `GazetteProject.json` with your sources. Use **Open project** and **Add release**
for the next update. The Lua file contains all published releases in the project.
The highest ID marks the installed release.

## Edit a plain-text provider

Prefer to write Lua directly? Copy [GazetteProvider.lua](https://raw.githubusercontent.com/simonjacknine/addongazette/main/examples/Basic/GazetteProvider.lua).
Edit the sample record at the top. Start with integer ID 1, the version players
will see and one string per change. Keep the adapter and the included MIT notice.

For reproducible builds, these links point to the API v1.1 snapshots of the
[starter](https://raw.githubusercontent.com/simonjacknine/addongazette/66d47ca7fdfa7018fd8f6d12f82c2a7e8090f971/examples/Basic/GazetteProvider.lua)
and the [original Forever examples](https://raw.githubusercontent.com/simonjacknine/addongazette/66d47ca7fdfa7018fd8f6d12f82c2a7e8090f971/examples/GazetteExamples.zip).
For all five clients, use the [current example ZIP](../examples/GazetteExamples.zip).

## Package and test

1. Place `GazetteProvider.lua` beside your addon's TOC in the final game ZIP.
   Add this line to the file list once per supported TOC.

   ```text
   GazetteProvider.lua
   ```

2. [Check the ZIP](https://simonjacknine.github.io/addongazette/#check) in Studio.
   The browser checks the package structure locally without executing Lua.
3. Install that build with Gazette enabled, reload and run `/gazette check MyAddon`.
   Use your exact folder name. Look for `ready` and your version, then search
   for a phrase from the release. Test your addon with Gazette disabled too.

## Share your release

Publish the tested ZIP, then [choose a badge or banner](https://simonjacknine.github.io/addongazette/#publish).
On CurseForge, use **Copy PNG URL** for the image source and **Copy CurseForge URL**
for its link. For GitHub, choose **GitHub README → Copy Markdown** to copy both at once.

[Submit your project and release links](DIRECTORY.md#list-your-addon) once.
After review, use **Provider Verified** to link to the checked version and
client in the directory.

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
