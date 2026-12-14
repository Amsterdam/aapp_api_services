---
name: backend-validation
description: Validate this Django backend against approved behavior using focused tests, artifact integrity checks, API compatibility checks, and evidence-based reporting. Use for independent Tester validation.
---

# Backend validation

Follow repository commands and conventions in AGENTS.md. This procedure does not grant permission to modify source, repair failures, or change Git history.

## Pin the evidence

1. Require final approved criteria and constraints, the full implementation commit hash, and a matching checkout or executable artifact. The original request is context, not a replacement for approved criteria.
2. For a checkout, record `git rev-parse HEAD`, `git diff --exit-code <implementation_commit> --`, and `git diff --cached --exit-code <implementation_commit> --`. HEAD must equal the supplied commit and both comparisons must be clean. Inspect untracked files that might affect validation without modifying them.
3. Associate executable evidence with the pinned commit. Use read-only history rooted at `original_git_hash`, when supplied, for provenance, not to choose a different validation target.
4. Repeat HEAD and tracked-content comparisons after execution commands and at the end. Stop and report any mismatch; do not restore, repair, or validate another revision.

## Choose meaningful checks

- Map approved criteria to existing tests and behavioral evidence. Start with service/path-scoped checks from AGENTS.md; broaden only for relevant shared-code effects, regression risk, or focused failures, explaining why.
- Distinguish no tests found from passing tests. Missing or shallow tests are evidence gaps, not permission to add or fix tests. Use nonpersisting probes when useful, not when existing evidence is sufficient.
- Inspect whether assertions verify meaningful outcomes, including response content rather than only a status code or absence of an exception.
- Consider happy path, edge cases, error handling, regression risk, concurrency/ordering, API contracts, and test quality. Report relevant checks and explicit non-applicability without enumerating irrelevant hypothetical caveats.
- Probe applicable boundaries: empty/null input, zero/negative values, duplicate requests, permission failures, partial failures, unexpected ordering, and concurrent access.
- Check correct errors/status codes and absence of silent failures or leaked internals. Check callers beyond the changed function.

## API compatibility

- Verify API behavior and backward compatibility against the approved scope. A behavior/spec mismatch is a defect, not a documentation nit.
- Read the current Makefile and `.gitignore`; the generated schema is `<service>/openapi-schema.yaml`. An ignored or stale schema is not proof of the implementation contract.
- Do not run `spectacular` or `openapi-diff` in a read-only source checkout. Generate/compare in an isolated copy of the pinned artifact or a separate disposable output outside source paths. Keep service settings and schema filename consistent with the Makefile.
- Record exact generation/comparison commands, the baseline, and results. The Makefile compares against the test API with `--fail-on-incompatible`.

## Report

Return pass, fail, or partial confidence tied to the tested commit. Mark approved criteria/constraints as verified, failed, or unverified with evidence; report exact commands/results, integrity checks, important gaps and residual risk. A supported pass is valid; never manufacture findings or caveats. Missing checks, artifact changes, or inadequate evidence must be explicit, not a success-shaped fallback.
