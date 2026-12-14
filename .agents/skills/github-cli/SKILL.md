---
name: github-cli
description: Use gh to inspect GitHub repositories, publish an approved branch, and create or reuse a verified pull request with the repository template and factual validation evidence.
---

# GitHub CLI

Use `gh` through execution tools for GitHub operations. Documentation references are project-root anchored; session artifacts use actual absolute filesystem paths.

## Publication gate

- Open a PR only after the Orchestrator's readiness gates pass. Opening a PR is not permission to merge, deploy, or approve release.
- Confirm the intended repository, remote, head branch, base branch, and final validated commit. Use the agreed base, normally `main` in this workflow; ask about ambiguity rather than guessing.
- Check `gh auth status`, `git status --short`, `git branch --show-current`, `git rev-parse HEAD`, and configured remotes. Never print tokens or request credentials in chat.
- Require the approved final commit on the selected branch and a clean worktree. Do not commit unrelated changes, change branches, or update dependencies to make publication possible.
- Inspect the commit range and diff against the base. No relevant changes means no PR.
- Missing CLI/authentication, denied access, artifact mismatch, or failed required validation is a blocker. Report it explicitly.

## Prepare the body

- Read [.github/pull_request_template.md](/.github/pull_request_template.md) and check `/.github/PULL_REQUEST_TEMPLATE/` before drafting. If alternatives are ambiguous, ask which template applies.
- Preserve template headings, comments, checklist items, and ordering. Replace placeholders with accurate details. Without a template, use a concise summary, affected areas, validation evidence, and risks.
- Include the approved ticket link, changes and affected services, exact validation commands with results, skipped stages, relevant risks, and any Tester fixes.
- Check items only with supporting evidence. State not run, unavailable, or not applicable with reasons; do not run upgrades, deploys, or unrelated checks merely to tick template boxes.
- Keep post-PR/deployment checks pending until verified. Do not claim GitHub review, CI success, manual testing, or release approval prematurely.
- Use a concise, descriptive title. Reference only real tickets/issues; never invent auto-closing issue references.
- Save the body at an absolute session-artifact path outside the repository. Use `--body-file`, not shell interpolation of ticket text.

## Publish or reuse

1. Check for an existing open PR:
   `gh pr list --repo <owner/repo> --head <branch> --base <base> --state open --json number,url,headRefName,baseRefName`
2. Reuse a matching work-item PR rather than creating a duplicate. Inspect its body/state before changing it; preserve unrelated human edits. Ask if multiple candidates or ownership/scope are unclear.
3. Publish the selected branch when authorized by the delivery workflow:
   `git push --set-upstream <remote> <branch>`
   Never force-push. Stop on rejection; do not merge, rebase, or rewrite history to recover.
4. If no matching PR exists, create one:
   `gh pr create --repo <owner/repo> --base <base> --head <branch> --title "<title>" --body-file <absolute-body-path>`
   Normal readiness creates a non-draft PR. Use `--draft` only when explicitly requested; never publish blocked work as a substitute for passing readiness gates.
5. If creation/push returns an ambiguous failure, inspect remote/PR state before retrying. Never blindly repeat a write.

## Verify and report

- Run `gh pr view <number-or-url> --repo <owner/repo> --json url,state,baseRefName,headRefName,headRefOid,isDraft`.
- Require the intended open PR, repository, branches, draft state, and head commit matching the final validated commit. Recheck local HEAD/worktree; unexpected changes invalidate the publication result.
- Report the verified URL, base/head, commit, draft status, pending review/CI, and any partial failure. A returned URL alone is not proof of correct publication.
- Record the PR as a task artifact when the runtime provides artifact registration.
- Never merge, approve, close, or deploy as a side effect of opening the PR.
