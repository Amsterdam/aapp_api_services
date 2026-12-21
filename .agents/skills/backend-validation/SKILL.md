---
name: backend-validation
description: Validate approved backend behavior with focused tests, controlled test additions and small bug fixes, artifact integrity checks, and final-commit evidence. Use for independent Tester validation.
---

# Backend validation

Follow repository commands and conventions in [AGENTS.md](/AGENTS.md). Documentation references are anchored at the project root. Apply only the test-addition and small-bug-fix permissions explicitly granted to Tester; this skill does not authorize broader repairs.

## Pin the evidence

1. Require final approved criteria and constraints, the full implementation commit hash, and a matching checkout or executable artifact. The original request is context, not a replacement for approved criteria.
2. For a checkout, record `git rev-parse HEAD`, `git diff --exit-code <implementation_commit> --`, and `git diff --cached --exit-code <implementation_commit> --`. HEAD must equal the supplied commit and both comparisons must be clean. Inspect untracked files that might affect validation without modifying them.
3. Associate executable evidence with the pinned commit. Use read-only history rooted at `original_git_hash`, when supplied, for provenance, not to choose a different validation target.
4. Repeat integrity checks after execution commands and at the end. During a permitted correction, account only for your own recorded edits and additive commits; stop on external or unexplained changes. Never restore or rewrite history.
5. After your own commits, record the new full hash as the final validation target and require a clean tracked checkout matching it. Retain the starting hash and changed-commit list. Earlier results do not validate the new artifact.

## Choose meaningful checks

- Map approved criteria to existing tests and behavioral evidence. Start with service/path-scoped checks from AGENTS.md; broaden only for relevant shared-code effects, regression risk, or focused failures, explaining why.
- Distinguish no tests found from passing tests. Add a few focused tests where approved behavior lacks meaningful evidence, within Tester's permissions. Do not weaken existing assertions or change expectations to fit the implementation. Use nonpersisting probes where persistent tests are unnecessary.
- Inspect whether assertions verify meaningful outcomes, including response content rather than only a status code or absence of an exception.
- Consider happy path, edge cases, error handling, regression risk, concurrency/ordering, API contracts, and test quality. Report relevant checks and explicit non-applicability without enumerating irrelevant hypothetical caveats.
- Probe applicable boundaries: empty/null input, zero/negative values, duplicate requests, permission failures, partial failures, unexpected ordering, and concurrent access.
- Check correct errors/status codes and absence of silent failures or leaked internals. Check callers beyond the changed function.

## Controlled corrections

- Establish a reproducible failure against approved criteria before changing behavior. Fix only small, localized, clearly evidenced bugs; do not invent acceptance criteria.
- Larger, ambiguous, architectural, business-rule, or public-contract changes must be reported to the Orchestrator, not repaired by Tester.
- Commit only your focused test additions and permitted fixes with `Tester: ...` subjects and required trailers. Inspect the staged diff; never include unrelated content or amend earlier commits.
- Do not install dependencies, modify project configuration/documentation, or use repository-wide fixing commands. Report necessary documentation updates for Developer.
- Rerun affected checks, applicable regression/API checks, and final integrity checks against the new committed artifact. Mark old evidence superseded where behavior changed.
- Report original defects and their fixes even if the final result passes. Self-fixed behavior is not independent confirmation; identify it for subsequent GitHub PR review.

## API compatibility

- Verify API behavior and backward compatibility against the approved scope. A behavior/spec mismatch is a defect, not a documentation nit.
- Read the current Makefile and `.gitignore`; the generated schema is `<service>/openapi-schema.yaml`. An ignored or stale schema is not proof of the implementation contract.
- Isolate schema generation/comparison from tracked source paths using a copy of the final committed artifact or separate disposable output. Keep service settings and schema filename consistent with the Makefile; never edit or commit generated schemas.
- Record exact generation/comparison commands, the baseline, and results. The Makefile compares against the test API with `--fail-on-incompatible`.

## Report

Return pass, fail, or partial confidence tied to the final tested commit. Include the starting commit, your added tests/fixes and commits, reproduction evidence, and fresh final-commit checks. Mark approved criteria/constraints as verified, failed, or unverified; report exact commands/results, integrity, documentation follow-up, important gaps and residual risk. A supported pass is valid; never manufacture caveats or conceal failed checks, unresolved defects, or unexplained artifact changes.
