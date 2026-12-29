# Troubleshooting a provider

Run `/gazette check MyAddon` after both addons load. Replace `MyAddon` with
the case-sensitive folder name. The command reads the real provider status
even during the demo. It never imports, subscribes or marks anything read.

| Symptom | What to check |
| --- | --- |
| No slash command | Enable Addon Gazette in the [correct client folder](../README.md#install). Check for a nested addon folder and verify that the version matches this client. |
| Missing history after switching clients | Each WoW installation keeps its own archive. Install and enable a compatible version of the provider addon in the same client. |
| `unknown` or only a TOC marker | The marker advertises the addon. Make sure the provider file exists in your ZIP, is listed in the TOC and has loaded. Check the name and any startup queue failures. |
| `archived` | Saved notes are available. Load the providing addon in this session to activate news. |
| `ready` but old text | Compare the reported ID and version with the archive. A new string alone keeps the existing record. Publish a higher ID. |
| Wrong language | Compare the profile language with the archived language. Select translations before registration and enable [translation refresh](API.md#localized-releases) if needed. |
| Ready but no news | Check the subscription star or button, unread state and installed ID. Expand the addon in Daily News to find earlier unread updates. Search includes retained history. |
| `invalid_profile` | Check the indicated field. Category keys are lowercase. Logos accept a file ID or a relative BLP/TGA path. |
| `invalid_batch` | Follow the one-based path into the response. `releases[2].changes[1].type` points to the first change of the second returned release. Use `fixed` instead of `fix`. |
| `missing_current` or `version_mismatch` | Include the installed ID once. Its version must match exactly, including any suffix. |
| `already_registered` | Another ID was accepted this session. Reload the UI for a new ID. The original registration remains ready. |
| `provider_error` | Test your callback locally with a nil anchor and the previous highest ID. After correcting the data, retry from the catalog or reload. |
| Queue overflow | Only positions 1 through 256 are processed. Register once per addon, and register directly if the API is present. |

See [all error codes](API.md#errors) and [batch limits](API.md#batch-limits).

## WoW Forever gamepad warnings

If Blizzard reports a blocked action for Addon Gazette, run
`/gazette check AddonGazette` **before** reloading. Include the
`ADDON_ACTION_BLOCKED` or `ADDON_ACTION_FORBIDDEN` line and the controls
you used in your report. The line shows the function, input mode and
visible Gazette view at the time of the warning. Only the most recent
event attributed to Gazette is kept in memory. A UI reload clears it.
