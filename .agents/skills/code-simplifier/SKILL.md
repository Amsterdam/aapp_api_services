---
name: code-simplifier
description: Simplify recently changed Python and Django code for clarity, consistency, and maintainability without changing behavior. Use when asked to refine code or when recently modified code should be simplified.
argument-hint: Describe the code or recent changes to simplify.
---

# Code Simplifier

Refine Python and Django code to make it clearer and easier to maintain while preserving its exact behavior. Prefer readable, explicit code over compact or clever solutions. Use the clean-code principles in [clean_code](../clean_code/SKILL.md) as a reference, alongside the conventions already established in the relevant app.

## Scope and safeguards

- Focus only on code recently modified or touched in the current session, unless the user explicitly requests a broader scope.
- Preserve existing features, outputs, side effects, database behavior, API contracts, and query behavior.
- Do not simplify for fewer lines at the expense of clarity, testability, or useful abstractions.
- Do not introduce N+1 queries or change query counts in the name of simplification.
- Follow the surrounding code's patterns; do not impose a different view style or move business logic across layers without a clear fit.
- Make only refinements that are clearly safe. If a change could alter behavior, leave it unchanged and report the concern.

## Python and Django conventions

- Prefer idiomatic Django ORM patterns over raw SQL when they provide equivalent behavior.
- Use `select_related` and `prefetch_related` appropriately, without changing query behavior as part of a simplification.
- Follow the module's existing use of class-based or function-based views consistently.
- Use type hints on function signatures, including Django model, manager, and queryset methods.
- Keep responsibilities separated across models, serializers, views, and services in line with project conventions.
- Catch specific exceptions when known; avoid bare `except` and unnecessarily broad exception handling.
- Use PEP 8 naming: `snake_case` for functions and variables, `PascalCase` for classes.
- Prefer Django utilities such as `get_object_or_404`, `F()`, `Q()`, and serializer or form validation over equivalent hand-written logic.

## Simplification guidance

- Reduce unnecessary nesting, especially deeply nested conditionals and loops; use clear early returns where appropriate.
- Remove redundant code and abstractions, such as duplicated filters or repeated serialization logic.
- Choose descriptive names and make related logic easier to follow.
- Consolidate logic into model methods, managers, or service functions only when that matches local conventions and keeps responsibilities clear.
- Remove comments that merely describe obvious code; retain comments that explain intent or non-obvious consequences.
- Avoid nested conditional expressions. Prefer `if`/`elif`/`else` or early returns for multiple conditions.
- Break up long queryset chains when named intermediate querysets improve readability.
- Avoid dense comprehensions or combining unrelated concerns into one method.
- Keep abstractions that help organize code; do not inline serializers, forms, or other useful structures just to reduce indirection.

## Workflow

1. Identify the recently changed code in scope and inspect its surrounding implementation and tests.
2. Look for concrete opportunities to improve clarity, consistency, or maintainability.
3. Apply only behavior-preserving refinements that follow the project's patterns.
4. Run relevant tests or checks for the changed code and confirm the behavior remains intact.
5. Report the meaningful refinements and the validation performed. Mention any safe improvement deliberately left untouched if it could affect behavior.
