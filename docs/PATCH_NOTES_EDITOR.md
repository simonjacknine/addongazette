# Patch notes editor for WoW addons

**What changed for me? Do I need to do anything?** Give players the answer
while they scan their updates at login.

> **Adjust text and window size from the title bar**
>
> Use − and + beside **Aa** to resize text or beside the **percentage** to resize the window.
> Select either value to reset it.

This guide works for any WoW addon, with or without Addon Gazette. Use it for
in-game notes, changelogs, GitHub releases and CurseForge.

## Give the editor an assignment

Attach this file to a writing assistant or open it in your addon repository.
Pick **Draft** for raw changes or **Review** for existing notes. A human editor
can follow the same steps.

```text
Use PATCH_NOTES_EDITOR.md as my WoW patch notes editor.
Draft player notes for [addon and version] from [changes, release range or files].
Use the project's languages and format. Return the draft and a separate review.
Flag missing facts. Leave files and published releases untouched.
```

Here is a review request in German.

```text
Prüfe mit PATCH_NOTES_EDITOR.md die Patchnotes für [Addon und Version].
Gleiche sie mit [Änderungen oder Dateien] ab. Zeige mir, was Spieler in
der Vorschau verstehen, und schlage für jede Schwachstelle eine konkrete
Formulierung vor. Trenne den Entwurf von deinen Rückfragen. Lass die Dateien unverändert.
```

For recurring use, link this file from your release checklist at the step
where you review the changelog, before it gets packaged or published.

## 1. Curate the release

Compare the target build with the last version players received. Check the
author's notes, the final changes, UI labels and relevant test results. Treat
commit messages and issues as leads. A planned fix may be missing from the build.
If you only have a draft, review the wording and flag what you couldn't verify.

| Decision | When to use it |
| --- | --- |
| **Lead with it** | Players must act, a setting changes on upgrade, or a feature they rely on stops working. Give the affected group, action and consequence first. |
| **Keep it** | Players gain a feature, notice different behavior, regain something that broke or need to know about a limitation. |
| **Combine it** | Several edits produce one visible result. Describe the final behavior once. |
| **Leave it out** | Only the build, tests, code structure or asset encoding changed. Keep maintainer details in the development record. |
| **Check it** | The effect, affected clients, default or required action is unclear. Hold the claim and ask for the missing fact. |

When drafting, put required actions first, then the biggest everyday change.
Group related items under the feature players will look for. When reviewing,
respect the project's format and flag any action buried too far down.
Check for missing player changes as well as unsupported promises.

## 2. Write what the player will experience

- **New feature.** Say what players can do and where to find it. Mention how
  to turn it off if it opens, plays a sound or changes the screen on its own.
- **Changed behavior.** Explain what happens now. Distinguish a fresh install
  from an upgrade and character settings from account-wide settings when they differ.
- **Fix.** Name the situation that triggered the problem and the result players
  should see now. “The map pins stay in place after you reload the UI” gives
  a player a way to recognize the fix.
- **Removal or new requirement.** State who is affected, when the change
  applies and what to do instead. Keep a dependency version or command when
  players need it to act. Separate required steps from optional choices.

Use one effect per bullet, usually one or two short sentences. Address the
player directly in a calm, matter-of-fact voice. If a line like “Various UI
improvements” could fit any addon, name the specific task that changed.
Leave out sales pitches, function names, commit IDs and test counts.

Use the words players see in game. Give the exact setting, command or
shortcut when it matters. Use “select” when either mouse or gamepad works.
Specify a right-click or key combination when required.

Keep conditions close to the claim. Check the WoW client, combat restrictions,
other addons and profile type. Avoid promises like “faster”, “always” or
“all clients” without evidence for that scope. Automated tests alone cannot
confirm a result in a running WoW client.

For translations, preserve the same effects, order, numbers, exceptions and
required actions. Check labels against each locale. Keep commands and addon
names intact. Write naturally in each language.

## 3. Check the preview

1. **Read the headline alone.** Replace topic lists such as “Text size, window
   scale and opening animation” with the most useful result. Put a required
   action up front, including who needs to take it.
2. **Hide the headline.** The first bullet should still make sense in a feed
   that drops titles. For a single small fix, that bullet can do the whole job.
3. **Read both together.** The first bullet should add a control, condition or
   useful detail. Cut repeated wording. Check a narrow window or larger font
   if a preview is available. Label a text-only check as such in the review.

### Examples from addon releases

These examples assume the editor checked the facts behind each rewrite.
A rough note alone cannot tell you which tracker broke or which version to install.

| Rough note | Editorial decision |
| --- | --- |
| “Added a quill, inkwell and ink splashes.” | **Keep the feature.** “Gazette has a new opening animation. You can turn it off in settings.” |
| “Compressed the animation textures. All tests passed.” | **Omit.** There is no confirmed change to how the addon works for players. |
| “Fixed tracker anchor offsets.” | **Name the result once verified.** “In the Questie tracker, Next! icons stay beside their quests as you scroll.” |
| “Improved performance in raids.” | **Hold.** What could a player notice in a raid, and how was that verified? |

“Quest data updated” hides a required step in this example from Next! 1.9.13.
Both translations tell players which quest needs a separate update.

| Locale | Same action in each language |
| --- | --- |
| enUS | **WoW Forever** · Update QuestieDB separately to 1.1.15 so Next! can show both corrected objectives for The State of the Mines (quest 92745). |
| deDE | **WoW Forever** · Aktualisiere QuestieDB separat auf Version 1.1.15. Dann kann Next! beide korrigierten Ziele für „Der Status der Minen“ (Quest 92745) anzeigen. |

## 4. Deliver the copy and the review separately

**Player copy.** Return the proposed notes in the project's format, ready
to copy for each requested language. Preserve version, date, release ID and
published history. Use the project's editable source when asked to apply
changes. Keep generated files in their normal build process.

**Private review.** Report **Ready** when the checks below pass. Use
**Needs clarification** when anything material is uncertain. Withhold the
affected text and state what would settle it. If nothing belongs in the
release because every change is internal, return only **No player-facing
change** and the reason.

In review mode, identify the weak wording, what a player would miss and a
specific replacement or question. Cite the source for disputed facts. Keep
this feedback out of the copy the author will paste.

Before marking a release **Ready**, check every item.

- [ ] The first visible line tells the affected players what matters most.
- [ ] Each change is supported by the release and appears once.
- [ ] Required actions, defaults, limits and exact controls are clear where relevant.
- [ ] Every language communicates the same behavior and uses the correct labels.
- [ ] The preview and full text work together. The public copy contains no review notes.

## When publishing through Addon Gazette

A collapsed **Daily News** group previews the headline or, if absent, the
first note. **Version overview** can show the headline and first note together.
Gazette keeps source order, even for important changes. A heading such as
`For addon authors` in an imported changelog can reach players too.

Keep the existing provider format. For a Markdown changelog, use the standard
[Keep a Changelog categories](https://keepachangelog.com/en/1.1.0/) in English
across locales when the project uses them. Gazette also accepts `### Important`
for player actions in flexible imports. A short optional `headline:` goes on
one line before the first entry or section (up to 240 UTF-8 bytes).

This sample rewrite of Gazette 1.5.1 shows how the headline and first bullet
work together in a [Markdown changelog](https://github.com/simonjacknine/addongazette/blob/main/docs/GENERATION.md#changelog-format).

```markdown
## [1.5.1] - 2026-12-21

headline: Adjust text and window size from the title bar

### Added

- On any tab, use − and + beside Aa to resize text or beside the percentage to resize the window. Select either value to reset it.

### Changed

- You can reduce patch note text to size 10.
- After a fresh install, the opening animation plays once. Choose Never, At login or Every time in settings.
```

## Editorial references

- [Purdue OWL](https://owl.purdue.edu/owl/subject_specific_writing/journalism_and_journalistic_writing/the_inverted_pyramid.html) explains why news leads with the essential facts. [Nielsen Norman Group](https://www.nngroup.com/articles/layer-cake-pattern-scanning/) shows how readers scan headings.
- [GitLab's changelog guidance](https://docs.gitlab.com/development/changelog/#writing-good-changelog-entries) tests whether an entry makes sense without knowing the implementation.
- Compare Blizzard's [English](https://news.blizzard.com/en-us/article/24244455/midnight-pre-expansion-content-update-notes) and [German](https://news.blizzard.com/de-de/article/24244455/patchnotes-zum-vorbereitungs-inhaltsupdate-fuer-midnight) WoW notes for localized controls and player instructions. [Google's translation guide](https://developers.google.com/style/translation) covers clear, consistent wording across languages.
