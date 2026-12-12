# Moving an existing provider to 1.0.0

Moving to automatic release builds? [Export your current provider](GENERATION.md#migrate-a-provider)
with `gazette migrate`. Review the detected file before allowing it to run.
This keeps the source untouched and prepares a ledger, translated changelogs,
a replacement provider and a workflow for review.

1. Keep the technical folder name, API version 1, schema version 1 and existing numeric IDs. Gaps are allowed. Keep the ID of each translation aligned.
2. Continue serving your existing format. To add type filtering, supply `changes` on new releases. Use the [structured adapter](../examples/Structured/GazetteProvider.lua) to derive a plain text fallback, or provide it yourself.
3. Keep your full profile when updating a field. Omission retains a stored profile. A supplied profile replaces it.
4. Keep `getReleases(nil)` working even after the initial import. Gazette uses this call to restore a missing installed version after a downgrade.
5. Check optional capabilities before using them. Old receivers may not have a `features` table. Keep the queue path if Gazette has yet to initialize.
6. Verify fresh install, upgrade, reload and downgrade with test data. Review [diagnostics](API.md#diagnostics) and compare the old and new archives before shipping.

For translated notes, keep existing language selection or opt in to
[translation refresh](API.md#localized-releases). Set `profile.locale` to
the selected language and `profile.refreshLocale = true`. Supply a release
`locale` for exceptions. This works with existing account data.

If your data includes future releases, use an explicit installed ID as in
[ExistingChangelog](../examples/ExistingChangelog/GazetteProvider.lua).
The Basic adapter treats the highest ID in its input as installed.
