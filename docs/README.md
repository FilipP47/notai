# Design docs

NotAI is a CLI that turns sloppy freeform LeetCode notes into consistently
formatted markdown. The notes themselves live in a second git repo at `notes/`,
ignored by this one, which the tool creates and commits to as you add notes - see
[Where the notes live](02-functional-requirements.md#where-the-notes-live) and
[Version control](02-functional-requirements.md#version-control).

These six documents specify the tool before any code is written.

Read them in order. Each one answers a different question.

| Doc | Question it answers |
|---|---|
| [01-purpose.md](01-purpose.md) | What is this for, who uses it, when is it done |
| [02-functional-requirements.md](02-functional-requirements.md) | What must it do (FR-1 to FR-70) |
| [03-nonfunctional-requirements.md](03-nonfunctional-requirements.md) | How well must it do it (NFR-1 to NFR-28) |
| [04-build-plan.md](04-build-plan.md) | In what order do we build it, TDD cycle per step |
| [05-verification.md](05-verification.md) | How do we know it works, including the manual LLM tests |
| [06-study-method.md](06-study-method.md) | How do I actually study with this. Written after Phase 8 |

## How these fit together

```mermaid
flowchart LR
    P[01 Purpose] --> F[02 Functional]
    P --> N[03 Non-functional]
    F --> B[04 Build plan]
    N --> B
    B --> V[05 Verification]
    V --> S[06 Study method]
    V -->|findings| O[Optimisation]
    O -.->|new requirements| F
```

`06` points the other way from the rest: the first five say what the tool must
do, and it says what you do with the tool. That is why it is written last.

Requirements carry stable IDs. Most are verified by a test naming the ID, so
`grep FR-12 tests/` tells you whether something is actually covered. The ones no
offline test can reach are assigned a route in
[what verifies what](05-verification.md#what-verifies-what).

## Project status

Phases 0 to 7 of the [build plan](04-build-plan.md) are built and green, so the MVP is complete. What remains is [Phase 8](04-build-plan.md#phase-8-manual-verification), the manual verification in [05-verification.md](05-verification.md), which needs a real model and twenty real problems.
