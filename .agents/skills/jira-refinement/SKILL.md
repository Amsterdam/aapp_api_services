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
- Reuse loaded tools; discover only missing capabilities. Combine ticket content and editability metadata in the first ticket read.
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
ORDER BY key ASC
```

- Exclude tickets in `Done`, `Archief` or `Testing`.
- Request key, summary, type, status and points only. Use compact output.
- Fetch all pages, up to 100 results per page when supported. No count calls.
- Show links and returned values. ID-only points mean `Onbekend`, not empty.
- Zero is not empty. Numeric points filters use `cf[10004]`.
- Apply requested display filters and sorting to cached results without another Jira call; keep the eligibility query unchanged.
- Exclude Testing tickets from cached lists too. If a ticket read reveals it is now in Testing, remove it from the candidate list without modifying Jira.
- Ask for a selection; never auto-select. Report pagination failures.

## 2. Refine together

- Read description, criteria, points, status, type, attachments, comments and links.
- Include labels and field formats/editability for summary, description, criteria, points and labels in that read. Fetch only missing or necessary context.
- For a ticket with a linked Feature (including its parent/Epic Link), always read that Feature's description, criteria and recorded decisions before asking scope questions or drafting. Reuse an already-read, still-current Feature snapshot for related tickets.
- The Feature is authoritative for the ticket's scope and business rules. Tell the user about contradictions within the Feature or between the Feature, ticket and proposed decisions; do not silently choose an interpretation or accept a divergent final ticket.
- If the user needs a departure from the Feature, propose precise changes to the Feature and obtain explicit approval before editing it. Save and verify approved Feature changes using that Feature's own field metadata and concurrency checks, then align and reapprove the ticket. Ticket approval alone does not authorize changing its Feature.
- Discuss value, scope, rules, risks and verifiable outcomes.
- Group unresolved questions; do not ask users to reconfirm decisions they have already made.
- For spikes, agree research bounds; do not add implementation.
- Preserve evidence and distinguish proposals from decisions.
- Draft in Dutch using `### User story` and `### Beschrijving`.
- Put concrete outcomes/deliverables in separate `Acceptatiecriteria`.
- Require an explicitly approved low, medium or high complexity. Store exactly one corresponding label: `complexity-low`, `complexity-medium`, or `complexity-high`; do not add a complexity line to the description.
- Ask about missing, invalid or conflicting complexity. Never infer it.
- Get approval of drafts, complexity and title changes. Reapprove changed scope.
- Missing/uneditable criteria block saving; never substitute description.

## 3. Estimate

- After draft approval, ask developers for positive Fibonacci points.
- If developers already supplied valid points for the current scope, reuse them; do not ask again or search for benchmarks unless requested.
- Points measure effort/uncertainty, not hours or delivery routing.
- When estimation needs comparisons, reuse known comparisons or search AM/Backend once for concrete similar deliverables, not broad incidental text matches.
- Require points `IS NOT EMPTY` and `cf[10004] > 0`; Done/Archived are allowed.
- Retrieve at most five candidates; compare or fetch details for at most two.
- Explain linked comparisons and uncertainty. Never invent benchmarks.
- Developers decide. Approved points permit saving only after drafts and complexity approval.

## 4. Save and verify

- Reuse the initial ticket snapshot during the same uninterrupted, short approval round. Re-read description, criteria, points, labels and status after a pause, resumed session, extended discussion or evidence of concurrent edits; reconcile differences before writing.
- Save approved fields together; preserve unrelated fields and original evidence.
- Block saving a final refinement, transitioning it to To Do or reporting completion while Feature/ticket contradictions remain unresolved. If the Feature is inaccessible or its required update cannot be verified, report the blocker rather than treating a user clarification as a persisted Feature change.
- When moving criteria, save/verify them before removing them from description.
- Transition only `refinement backlog` to actual To Do, after a successful update.
- Use that ticket's transition ID. Never force intermediate/other statuses.
- Perform one final readback after the update and any transition to verify content, the single approved complexity label, criteria placement, points and status.
- Check the verified ticket against the authoritative Feature, using its current snapshot under the same freshness rules. No unresolved deviations may remain in the final description or criteria.
- Missing/changed/duplicate complexity blocks completion; never silently correct it.
- Verify ambiguous writes before retrying. Report unavailable access or transitions.
- Report verified success or partial failure with the ticket link.

## 5. Continue

After verified success, remove the ticket from the cached list only if it no longer meets eligibility. Preserve requested display filters and sorting, and ask for the next ticket.
Do not automatically refresh the full query after every ticket. Refresh on request, after a pause/resumed session, or when there is evidence the cached list is stale; use the full eligibility query.
On partial failure, ask whether to resolve or continue. Respect skips and pauses.
Never narrow eligibility to backlog or change Jira to hide tickets.
