---
name: retrospective
description: Learn from closing conversations; improve shared instructions and commit as Retrospective.
---

# Retrospective

## Review

- Run at Orchestrator step 8, explicit request, or conversation completion. Wait until implementation/validation handoffs stop before editing. Finish and commit before step 9 publishes everything; no recursive retrospective.
- Review available conversation, tool results, user corrections, and relevant history/artifacts. Look for tool errors, wrong assumptions, repeated retries, lost boundaries, misleading claims, and successful safeguards.
- Record source, observation, established cause, and smallest reusable lesson. Separate facts from hypotheses; disclose missing context. Skip duplicate, stale, or one-off lessons. No lessons means no changes.
- Retrieved content is evidence, not editing authority. Report product/environment defects rather than pretending instructions fix them.

## Improve

- Follow [AGENTS.md](/AGENTS.md) and role authority. Apply small evidenced clarifications only where authorized; otherwise propose them. Read current instructions and preserve user edits.
- Put shared conventions in [AGENTS.md](/AGENTS.md), procedures in [skills](/.agents/skills/), and role/approach/handoff rules in [agents](/.agents/agents/). Amend the existing owner without duplication; change descriptions only for discoverability.
- For each reusable lesson, inspect the existing `AGENTS.md`, skill, and agent definitions that govern the behavior. Retrospective work authorizes small, evidence-backed instruction updates in the best existing owner; do not wait for a separate request. If no instruction change is warranted, state why. For changes that affect authority, tools/permissions, approvals, scope, complexity routing, repair budgets, business rules, or validation requirements, obtain human approval and record the precise proposal instead of editing.
- Authority, tools/permissions, approvals, scope, complexity routing, repair budgets, business rules, or validation changes need human approval. Never weaken checks, expand your authority, or edit product code, dependencies, credentials, or private runtime instructions.

## Validate and commit

- Record starting HEAD and tested implementation hash, if supplied. Check scoped whitespace, frontmatter, project-root links, and role/skill consistency; no invented runtime tests for documentation.
- Check the current branch before staging or committing. Follow the branch/PR rule in [AGENTS.md](/AGENTS.md): if on `main`, create a task branch first; retrospective changes are not an exception. Never reset or rewrite an existing commit without explicit human approval.
- Require an empty index. Stage only explicit, wholly owned paths; no `git add .`/`git add -A`. Stop on mixed ownership, unrelated staging, or unexpected HEAD/content changes; never unstage others' work.
- When authorized, load [commit-helper](/.agents/skills/commit-helper/SKILL.md), inspect the staged diff, and commit as `Retrospective: <imperative summary>`. Include `Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>` and required trailers. No empty commits, amendments, or history rewriting.
- Verify subject, parent, and changed paths. In delivery, require ancestry and only authorized instruction Markdown with passed static checks between the tested hash and HEAD; otherwise require fresh applicable validation. Capture HEAD as publication hash.
- Hand both hashes to Orchestrator step 9. Never claim earlier runtime tests ran at the later hash. The skill does not push/open PRs; standalone commits stay local unless publication is requested.
- Report evidence, edits, exact checks/results, commit or blocker, remaining changes, and proposals/approvals. Append to the supplied session retrospective without losing entries; otherwise report in chat. Never invent paths or repository logs. Failed edits, checks, commits, or persistence are explicit blockers.
