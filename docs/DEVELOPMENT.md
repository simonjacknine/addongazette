# Addon Gazette development

## Repository layout

Copy [`AddonGazette/`](../AddonGazette/) into WoW Forever's `Interface/AddOns/`
directory. WoW expects `AddonGazette/AddonGazette.toc` inside the installed
folder. The repository documentation and test fixtures stay outside that folder.

| Path | Responsibility |
| --- | --- |
| [`AddonGazette.toc`](../AddonGazette/AddonGazette.toc) | Client interface, saved variable declaration, and file load order. |
| [`Core/Archive.lua`](../AddonGazette/Core/Archive.lua) | Provider registration, validation, release import, catalog metadata, subscriptions, and search. |
| [`Core/Startup.lua`](../AddonGazette/Core/Startup.lua) | WoW events and startup, account-wide database initialization, slash commands, and scheduled window refresh. |
| [`UI/Window.lua`](../AddonGazette/UI/Window.lua) | Gazette window, Daily News, catalog, search, and presentation of release notes. |
| [`UI/Launcher.lua`](../AddonGazette/UI/Launcher.lua) | Minimap icon and the Gazette panel in WoW Settings. |
| [`Dev/Demo.lua`](../AddonGazette/Dev/Demo.lua) | 20 example providers for `/gazette demo`. |
| [`docs/API.md`](API.md) | Integration guide and reference for external addon authors. |
| [`tests/`](../tests/) | Lua 5.1 tests executed through Python and Lupa, with a small WoW frame mock. |

## Runtime boundaries

The TOC loads the archive, demo fixture, and UI modules before startup.
Modules receive the technical addon name and a private namespace through
`...`. The startup code connects those modules on `ADDON_LOADED`. It creates
the account-wide database if needed and starts the archive receiver before
registering the launcher and slash commands.

`Core/Archive.lua` is the provider boundary. It exposes the versioned
`_G.AddonGazette` receiver, drains the pending-registration queue, validates
provider data, and writes accepted releases to `AddonGazetteDB`. A requested
batch is copied and validated before the archive anchor advances. The main
window reads from the archive and delegates subscription and read-state
changes back to it.

The demo uses the same validation with an in-memory archive. While it is
open, the window reads demo data and the public receiver continues to
register live providers against the saved archive. `/gazette` restores the
live view.

## Where to make changes

- For provider-facing changes, update the archive, the API reference, and a
  test for the affected contract. Verify both direct and queued registration
  when a change touches startup.
- For UI changes, check the shipped Forever (Camelot) source and shared
  templates for the corresponding controls. The main frame uses Legacy as
  its reference. The catalog uses the Spellbook's tabs, parchment, and item
  styling. Check sizing and hover states in the client.
- When moving or adding a runtime file, adjust the TOC and confirm its load
  order. The manifest test checks that every Lua file in the installed folder
  is loaded exactly once.

## Verification

From the repository root, run the Lua tests through Python and Lupa.

```sh
python -m pip install -r tests/requirements.txt
python -m unittest discover -s tests
```

Set `GAZETTE_NEXT_ADDON_DIR` to the Next! addon directory to also test the
provider against its actual localized patch notes. See the
[API test instructions](API.md#testing) for the required files.

To check the interface in-game, copy the complete addon folder, reload WoW
Forever, and run `/gazette demo`. Check the tabs, list scrolling, tooltips, and
search. Then run `/gazette` to return to the live archive. The Python tests
exercise the Lua behavior through mocked frames. In-client testing covers
rendering and layout.
