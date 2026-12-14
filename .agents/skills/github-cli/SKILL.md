---
name: github-cli
description: Publish approved branches and create or reuse verified PRs using gh.
---

# GitHub CLI

## Ready

- Require passed readiness gates and a finished step-8 retrospective. Publish implementation and retrospective commits together.
- Check `gh auth status`, git status, branch, HEAD, and remotes. Confirm repository, base (normally `main`), tested implementation hash, and publication hash; ask about ambiguity. Never expose credentials.
- Require clean worktree and HEAD matching the publication hash. Verify ancestry from the tested hash: only authorized instruction Markdown with passed static checks may follow it; otherwise require fresh applicable validation.
- Inspect the base-to-head changes. No relevant changes means no PR. Report missing tools/auth, denied access, failed checks, or mismatches as blockers.

## Prepare and publish

- Read [.github/pull_request_template.md](/.github/pull_request_template.md) and check `/.github/PULL_REQUEST_TEMPLATE/`. Resolve ambiguous templates; preserve headings, comments, checklists, and order.
- Use a concise title and factual body: real ticket, changes/services, risks, skips, Tester fixes, retrospective commits, and exact checks/results/hashes. Without a template, use these sections.
- Leave unsupported checklist items unchecked; explain not-run/unavailable/not-applicable items. Keep CI/review/deployment checks pending. Never perform unrelated work to tick boxes or attribute earlier tests to a later hash.
- Save the body at an absolute session path outside the repository; use `--body-file`, not interpolated ticket text.
1. Find existing PRs:
   `gh pr list --repo <owner/repo> --head <branch> --base <base> --state open --json number,url`
   Reuse the matching work-item PR; inspect it and preserve human edits. Ask about multiple matches or unclear ownership.
2. Push: `git push --set-upstream <remote> <branch>`.
3. If none exists:
   `gh pr create --repo <owner/repo> --base <base> --head <branch> --title "<title>" --body-file <absolute-path>`
   Use `--draft` only when requested, never to bypass blockers.

## Verify

- Run `gh pr view <number-or-url> --repo <owner/repo> --json url,state,baseRefName,headRefName,headRefOid,isDraft`.
- Verify repository, open state, branches, draft status, and publication hash. Recheck local HEAD/worktree; unexpected changes block success.
- Report URL, hashes, pending CI/review, and failures. Register the PR artifact when supported.
- On ambiguous write failure, inspect remote/PR state before retrying; stop on rejection.
- No unrelated commits, branch changes, upgrades, force-push, rebase/history rewriting, merge, approval, closure, deployment, or release. No retrospective edits/commits after publication.
