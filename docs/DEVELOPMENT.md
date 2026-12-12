# Addon Gazette development

## Repository layout

The folder to ship is [AddonGazette](../AddonGazette/). Its
[TOC](../AddonGazette/AddonGazette.toc) declares the Forever interface,
the account-wide `AddonGazetteDB` variable and the Lua load order.

| Module | Responsibility |
| --- | --- |
| `Core/Localization.lua` | English keys and German translations for UI and sample data |
| `Core/Database.lua` | Repair of saved fields, database version and shared option defaults |
| `Core/Provider.lua` | Provider validation, parsing, text escaping and normalization |
| `Core/Archive.lua` | Registration, diagnostics, archive cache, subscriptions, unread state, cleanup and news |
| `Core/Search.lua` | Text matching, type and status filters, UTF-8 snippet boundaries and highlighting |
| `Dev/Demo.lua` | Twenty localized providers registered against an in-memory archive |
| `UI/Navigation.lua` | Page state, view history and shared dimensions |
| `UI/PatchNotes.lua` | Pooled labels, rows, actions, logos and formatted release bodies |
| `UI/Catalog.lua`, `UI/DailyNews.lua`, `UI/Search.lua` | View-specific controls and drawing |
| `UI/Window.lua` | Window creation, screen bounds, dragging, shared controls and refresh |
| `UI/Settings.lua`, `UI/Launcher.lua` | Native settings and minimap book |
| `Core/Startup.lua` | Events, registration refresh, deferred alerts and slash commands |

## Runtime boundaries

The TOC passes the technical addon name and a private namespace to each
module. On `ADDON_LOADED`, Gazette repairs saved data, binds the public
receiver and consumes the pending queue before setting up the launcher.
Registration validates a full batch before advancing the archive anchor.
Sorted lists are read-only to callers. Import and cleanup invalidate them.

The demo has its own subscriptions, read state, profiles and participants.
The public receiver, diagnostic snapshots and minimap always refer to the
live archive. Entering or leaving the demo clears view history and undo state.
Settings apply to the live account. Alert summaries wait until login and the
end of combat. They include each eligible unmuted addon once per session.

For provider changes update the [API reference](API.md), the
[template](PROVIDER_TEMPLATE.md) and tests for both load orders. Do not
reuse release IDs. When adding runtime files, update the TOC.

## Verification

From the repository root, run the Lua 5.1 tests with Python and Lupa.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

Set `GAZETTE_NEXT_ADDON_DIR` to the Next! addon directory to include its
real localized patch notes. See the [API test instructions](API.md#testing).

### In-client checklist

Use WoW Forever (Camelot) and the [installation instructions](../README.md#install).
The frame mock exercises logic. Check rendering and interaction in the game.

- Open `/gazette demo` in German and English. Check the parchment, icon
  frames, hover states, long titles, structured labels and dark text panels.
- Try small and large UI scales. Drag to both edges, reload and reset the
  window. Check scrollbars, dropdowns, wrapped titles and footer spacing.
- Subscribe with a star, search by type, open a result and go back. Switch
  pages and verify the previous position. Check collapse, read and undo.
- Return with `/gazette` and check that demo actions left live data alone.
  Verify minimap clicks, drag, settings, combat deferral and a late import.
- Test cleanup on disposable data only. Check both cancellation and confirmation.
