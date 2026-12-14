---
name: clean-code
description: Use whenever writing, modifying, reviewing, or simplifying code. Apply clear, maintainable design and repository conventions; preserve behavior when refining existing code.
argument-hint: Describe the code task or change to work on.
---

# Clean Code

Apply these principles while writing and changing code.

## Principles

- Follow established conventions; prefer the simplest clear solution that meets the requirement.
- Keep functions focused, small, and descriptively named. Avoid unnecessary arguments, flags, and side effects.
- Order related functions top-down: callers before the helpers they invoke, continuing down the call chain.
- Choose descriptive, searchable names; replace unexplained magic values with named constants.
- Keep related code close, declarations near their use, and layout readable. Use comments for intent or non-obvious consequences.
- Handle special cases in one clear place. Give each part one main responsibility, and make it clear which other parts it depends on.
- Avoid needless duplication and complexity; use abstractions when they improve clarity, not for their own sake.

## Python and Django

- Follow nearby app patterns and use idiomatic Python and Django. Keep responsibilities in the appropriate models, serializers, views, and services.
- Use type hints on function signatures and specific exception handling; avoid bare or unnecessarily broad catches.
- Follow PEP 8 naming and use Django utilities such as `get_object_or_404`, `F()`, and `Q()` where appropriate.

## Modifying existing code

- Inspect the relevant implementation and tests; keep changes within the requested scope.
- Preserve behavior, including outputs, side effects, database/API contracts, and query behavior. Do not trade clarity for fewer lines or alter behavior for stylistic reasons.
- Avoid introducing N+1 queries or changing query counts as part of simplification. If a potential refinement could affect behavior, leave it unchanged and explain why.
- Keep tests readable, fast, independent, and repeatable. Run relevant tests or checks and report what was validated.
