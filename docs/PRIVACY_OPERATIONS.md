# Privacy operations

The [public privacy notice](https://simonjacknine.github.io/addongazette/privacy.html)
is built from [site/privacy.html](../site/privacy.html). Check the notice when
data sources, sharing, permissions or retention change. Keep request details
out of public branches, workflow output, test fixtures and support issues.

## Respond to a private request

1. Check invitations to a separate private repository such as
   `gazette-contact` regularly and before the GitHub invitation expires.
   Verify the sender, repository visibility and access list. Use GitHub's
   issue view. Do not fetch code, run workflows, use attachments or request
   access to an existing project. Ask for the minimum information needed to
   locate the listing and confirm the requester's connection to the project.
2. Reply in the private issue. Acknowledge receipt, record the deadline
   privately and assess all applicable rights. For GDPR requests act without
   undue delay and normally within one month. Notify the person within that
   month if a lawful extension is needed, with reasons and the new deadline.
   Explain any refusal, available remedies and how to complain.
3. For objections, pause the relevant check where appropriate. Apply the
   [discovery exclusions](DIRECTORY.md#excluding-projects-from-discovery)
   in the repository secret and local environment. Protect all aliases needed
   for matching. Avoid logging the list, including in command history. A
   public GitHub comment is not an exclusion list.
4. For a removal, delete the project entry, unused image and matching
   download record. Remove the watch ID, rebuild and check the rendered
   HTML, JSON, badge links, CurseForge list and any separately posted copies.
   An archived listing remains public. Check discovery summaries, issues,
   comments, old artifacts and the local review folder separately. Redact
   affected content where authorized and follow up with GitHub for copies
   you cannot remove. Keep the requester informed of remaining copies.
5. Verify the next scheduled check and deployed site. Tell the requester
   what changed and which identifiers remain for suppression. Leave the
   temporary repository after the exchange. Dispose of working notes unless
   a documented legal obligation requires them. The requester controls their
   own repository and can remove it and any saved notifications.

## Public sources and legal review

The purpose of discovery is to identify compatible releases and make the
directory accurate. Match public project metadata against the actual ZIP.
Use aggregate reporting for coverage, short-lived fingerprint handoffs for
duplicate control and local evidence for verification. A marker can produce
a false positive. A link, handle or fingerprint may identify a person.

Before adding a source or disclosing personal data, document the purpose,
necessity, less intrusive alternatives, reasonable expectations, risks and
objections. Evaluate the lawful basis and information duties for direct and
indirect collection. For indirect collection under GDPR Article 14 this may
require individual notice by first communication or disclosure, generally
within one month. Public availability alone is no exemption. Record any
applicable exception and the safeguards privately. Confirm the operator
identity, contact options, GitHub service terms, transfer safeguards and
applicable publisher disclosure requirements with the actual operator.

| Data | Retention and review |
| --- | --- |
| Local WoW archive | Player controls cleanup and erasure. Explain client backups and reimports. |
| Browser | The selected theme persists only by request. Clear saved theme also removes the earlier preference. |
| Local discovery | Clear review files after use. Cached checks expire on the first scan after 14 days. |
| Public monitoring | Watch only until the specified date. Remove expired rows. Keep exclusions only while needed. Check both every quarter. |
| GitHub Actions | Review references and the tag handoff expire after one day. Website build artifacts expire after two. Logs and summary retention are separate GitHub settings. |
| Directory and GitHub | Review listings and objections on change. Git history, messages, external mirrors and older builds have their own retention. |

If a disclosure is reported, restrict access promptly. Preserve only necessary
evidence privately, revoke exposed credentials, assess impact and any applicable
notification deadlines, and record the disposition. Avoid quoting the sensitive
material in commit messages or in a public report.

## Maintainer Git identity

The following setup is specific to SimonJackNine's clones. Contributors
should use their own identity. Git worktrees normally share local configuration
and hooks. A separate clone needs its own setup. Check for an existing hook
manager and never overwrite unrelated hooks.

```sh
git config --local user.name SimonJackNine
git config --local user.email 44604276+simonjacknine@users.noreply.github.com
python3 tools/maintainer_guard.py
```

With a normal Git hooks directory and no existing hooks, install the two
reviewed, standalone copies. This avoids executing changing branch contents
as hooks. Check any changes to the guard before refreshing the copies.

```sh
hooks=$(git rev-parse --git-path hooks)
test ! -e "$hooks/pre-commit" && install -m 700 tools/maintainer_guard.py "$hooks/pre-commit"
test ! -e "$hooks/pre-push" && install -m 700 tools/maintainer_guard.py "$hooks/pre-push"
```

The pre-commit check validates the active committer and requires a GitHub
noreply address for the author. Pre-push checks raw author and committer fields
across outgoing commits and annotated tag metadata. Inspect flagged commits
privately. Review co-author trailers, license headers, screenshots and staged
files separately. Bypassing hooks, publishing through other clones or using
hosted editors can bypass these checks. Review the
[account email settings](https://github.com/settings/emails) and
[push protection](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/blocking-command-line-pushes-that-expose-your-personal-email-address)
separately. Never print real identities in public CI.

## Historical cleanup decision

A present-day edit and a mailmap leave earlier objects intact. For a requested
historical removal, first inventory all branches, tags, Pages history, copies of
templates, signed objects, PR references and downstream SHA pins. Assess
[GitHub's removal process](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository)
before any rewrite. Agree the affected refs, protected releases, coordination
window and rollback plan with the owner. In a separate offline mirror, verify
identity and content changes, integrity, current files and consumer references.
Do not republish a historical tag, replace a released asset or reuse a
CurseForge upload reservation as a side effect of cleanup. A rewrite needs
separate approval and cannot erase outside copies.
