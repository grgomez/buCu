# Spec

Describe what the change must do and why. Do not name technologies, modules, libraries, or tables; those belong in the Plan part. Do not copy rules from the living documents; link to their sections.

## Summary

One paragraph: the user problem and the outcome.

## Product rules

- Applies: `docs/product.md` §<section>, §<section>
- Changes: §<section>: <new or changed rule>. The Plan part lists it under "Documentation updates".

## User stories

### US1: <short title> (priority P1)

As a BuCu user, I want <capability>, so that <benefit>.

Acceptance criteria (each ends with `Evidence: <kind>`, a kind from [`/pr` step 4](../pr/SKILL.md)):

- [ ] US1-AC1: Given <state>, when <command>, then <output, exit code, or stored result>. Evidence: <kind>
- [ ] US1-AC2: Given <state>, when <command>, then <result>. Evidence: <kind>

## Functional requirements

- FR-001: `bucu` MUST <behaviour>.

## Edge cases

- What happens when <boundary or error condition, for example non-interactive input, a non-UTF-8 path, an empty database>?

## Dependencies

- Blocked by: #<n>, <why this issue needs it first> | none
- Same versioned contract as: #<n> (the schema or an export format), so they never run at the same time | none

## Out of scope

- <What this change will not do.>

## Clarifications

- Q: <question asked in the Spec round, or later during the build> A: <the owner's answer>
