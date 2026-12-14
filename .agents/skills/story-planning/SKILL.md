---
name: story-planning
description: Research an approved work item and write an actionable implementation plan to a supplied session-artifact path. Use when Story Plan prepares or revises a delivery plan.
---

# Story planning

This is a planning procedure, not implementation or approval authority.

## Research and alignment

- Check the brief's goal, final approved criteria, constraints, approval status, included/excluded scope, artifact path, and unresolved dependencies.
- Research simple lookups and continuous traces directly. Delegate only substantial independent research with bounded objectives; independent areas may run in parallel.
- If scope is ambiguous, research enough to return targeted questions rather than inventing requirements. Surface relevant alternatives and technical risks.
- Preserve approved requirements separately from assumptions. Return exact blocking questions to the Orchestrator, which obtains Product Owner decisions.
- If clarification changes scope, revisit affected research. Never silently redefine the story or replace unresolved approval with unattended assumptions.

## Plan content

Write a concise, actionable plan at the exact supplied absolute session-artifact path:

- **Plan title and summary:** intended outcome and recommended approach.
- **Approved goal and criteria:** final criteria, constraints, and approval status conveyed by the Orchestrator.
- **Steps:** concrete implementation steps and dependencies; mark independent work and group larger plans into verifiable phases.
- **Relevant files:** real project-root-relative paths and symbols/patterns to reuse, or explicitly identified new files.
- **Verification:** specific tests, commands, and useful manual checks mapped to approved criteria.
- **Decisions:** trade-offs, scope boundaries, and decisions already made.
- **Assumptions, open questions, and risks:** distinguish blockers from nonblocking assumptions; do not bury blockers in optional considerations.

Do not include fenced code blocks in the saved plan; describe changes and reference files/symbols. It must be implementable without guessing. Keep detail proportional to the work, not to a fixed template.

## Save and return

- Create or update only the assigned artifact, verify it was saved, and return that exact path. If saving fails, report the error and no saved path.
- On revisions, update the same path and preserve approved decisions; revisit affected research when needed.
- Return readiness, a short summary, approval context, assumptions, risks, and exact questions. `ready` means actionable and saved with no blocking gaps; it does not authorize implementation.
