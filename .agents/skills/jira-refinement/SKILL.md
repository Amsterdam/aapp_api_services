---
name: jira-refinement
description: Refine Amsterdam Backend Jira tickets through approved drafts, estimates, safe updates, and verified transitions.
---

# Jira refinement

Use Atlassian Rovo MCP only. Follow the agent's approval boundaries.

## Defaults

- Site: `https://gemeente-amsterdam.atlassian.net`
- Cloud ID: `46ad1593-e4ef-4a8d-ba9d-f1e61a6c9016`
- Project/component: `AM` / `Backend`
- Points: `customfield_10004`; criteria: `customfield_13007`

User choices or newer verified data override defaults. Refinement is always backend-focused, so no changes for the frontend will be required.

## Tool discipline

- Start with search. No speculative connection or metadata probes.
- Inspect tool signatures; never guess inputs. Reuse verified metadata.
- Refresh only after relevant errors or changes. Allow one corrected search.
- Editability and transition IDs are ticket-specific.
- Read large saved responses selectively; do not dump or refetch them.

## 1. Select

Use this exact query:

```jql
project = "AM"
AND component = "Backend"
AND ("Story Points" IS EMPTY OR status = "refinement backlog")
AND status NOT IN ("Done", "Archief", "Testing")
AND (issuetype != Feature OR "Story Points" IS NOT EMPTY OR status = "refinement backlog")
ORDER BY key ASC
```

- Exclude tickets in `Done`, `Archief` or `Testing`.
- Include Features without points only when they are in `refinement backlog`;
  Features with points and unpointed non-Features remain eligible in other
  non-excluded statuses.
- Request key, summary, type, status and points only. Use compact output.
- Fetch all pages, up to 100 results per page when supported. No count calls.
- Show links and returned values. ID-only points mean `Onbekend`, not empty.
- Zero is not empty. Numeric points filters use `cf[10004]`.
- Ask for a selection; never auto-select. Report pagination failures.

## 2. Refine together

- Read description, criteria, points, status, type, attachments, comments and links.
- Check field formats/editability. Fetch only missing or necessary context.
- Discuss value, scope, rules, risks and verifiable outcomes.
- For spikes, agree research bounds; do not add implementation.
- Preserve evidence and distinguish proposals from decisions.
- Draft in Dutch using `### User story` and `### Beschrijving`.
- Include exactly one standalone `Complexity: low`, `Complexity: medium`, or
  `Complexity: high` line in every proposed ticket description under
  `### Beschrijving`; show it as part of the draft, not only in chat.
- Put concrete outcomes/deliverables in separate `Acceptatiecriteria`.
- Require one approved line: `Complexity: low`, `Complexity: medium`, or `Complexity: high`.
- Ask about missing, invalid or conflicting complexity. Never infer it.
- Get approval of drafts, complexity and title changes. Reapprove changed scope.
- Missing/uneditable criteria block saving; never substitute description.

## 3. Estimate

- After draft approval, ask developers for positive Fibonacci points.
- Points measure effort/uncertainty, not hours or delivery routing.
- Reuse comparisons or search AM/Backend once for similar deliverables.
- Require points `IS NOT EMPTY` and `cf[10004] > 0`; Done/Archived are allowed.
- Retrieve at most five candidates; compare or fetch details for at most two.
- Explain linked comparisons and uncertainty. Never invent benchmarks.
- Developers decide. Approved points permit saving only after drafts and complexity approval.

## 4. Save and verify

- Re-read description, criteria, points and status. Reconcile concurrent edits.
- Save approved fields together; preserve unrelated fields and original evidence.
- Save the approved standalone complexity line in the ticket description and
  verify it on readback; never add or change it without approval.
- When moving criteria, save/verify them before removing them from description.
- Transition only `refinement backlog` to actual To Do, after a successful update.
- Use that ticket's transition ID. Never force intermediate/other statuses.
- Read back content, complexity, criteria placement, points and status.
- Missing/changed/duplicate complexity blocks completion; never silently correct it.
- Verify ambiguous writes before retrying. Report unavailable access or transitions.
- Report verified success or partial failure with the ticket link.

## 5. Continue

Refresh the full eligibility query above after success. Ask for the next ticket.
On partial failure, ask whether to resolve or continue. Respect skips and pauses.
Never narrow eligibility to backlog or change Jira to hide tickets.
