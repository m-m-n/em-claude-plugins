# Implementation Plan: decide-tier-nonfinite-rule-guard

## Overview
The feature has two independent changes. First, the tier evaluator
`em-workflow/scripts/decide-tier.py` treats a non-finite or negative
`probability_sum_tolerance`, and a non-finite floor on a reached threshold
row, as rule-table defects. It also accepts a four-bucket sum whose
difference from 1 equals the tolerance exactly. Its docstring and the
comments of `em-workflow/references/tier-rules.yaml` describe the new
defects. Second, the rule for transcribing a score with missing buckets into
`tier_decision.confidence` is written once, in the Tier-decision record
mapping table of `em-workflow/references/phases/create-spec-phase.md`.
`em-workflow/references/phase-state.md` and
`em-workflow/skills/develop/SKILL.md` Step A step 8 cite that table.

## Technology Stack
- **Language**: Python 3 for the evaluator and the tests. Markdown and YAML for the protocol documents and the rule table.
- **Key libraries**: the evaluator keeps its existing runtime dependency (PyYAML, for reading the rule table). Tests use the Python standard library only (`unittest`).
- **New dependencies**: none. `project.license` is `none`, so there is no license to check or record.

## Layer Structure
| Layer | Files | Responsibility |
|---|---|---|
| Rule data | `em-workflow/references/tier-rules.yaml` | Threshold rows and the probability-sum tolerance. Only comments change in this feature. Values do not change. |
| Evaluator | `em-workflow/scripts/decide-tier.py` | Reads the rule table and the final score, and returns one tier as one line of strict JSON. |
| Protocol documents | `em-workflow/references/phases/create-spec-phase.md` (owner of the mapping table), `em-workflow/references/phase-state.md` and `em-workflow/skills/develop/SKILL.md` (citers) | The orchestrator's rules for persisting the tier decision and transcribing it into `workflow.yaml`. |
| Tests | `tests/` | Standard-library unittest modules, found by `python3 -m unittest discover -s tests`. |

Dependency directions: the evaluator reads the rule table. The citing
documents refer to the owning document by path. Nothing in the evaluator
layer depends on the protocol-document layer, and nothing depends on it in
the other direction.

## Shared Components
None. The two tasks share no component, no contract and no file that either
one modifies. task0001 owns the evaluator, its rule-table comments and its
new test module. task0002 owns the three protocol documents and its new test
module. An existing test module may appear in both tasks' `files` because it
pins wording in both areas. Neither task modifies it (see Conventions).

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| (none) | - | - | - |

## Conventions
- **New test modules**: each task adds its own new module under `tests/`.
  The module name is fixed in the task plan. The module imports only the
  standard library and is found by `python3 -m unittest discover -s tests`.
- **Raw-text matchers**: every matcher that checks document or source text
  has a negative proof (a forged sample that must trip it) and a
  non-vacuity guard (the inspected text was found and is non-empty) (NFR3).
- **Protected test modules (NFR5)**: `tests/test_decide_tier_final_score.py`,
  `tests/test_tier_evaluator_contract.py`, `tests/test_tier_rules.py` and
  `tests/test_tier_record_schema_v2.py` show no difference from
  `base_commit` and pass. Other existing modules that pin wording in the
  edited areas are listed in the task plans. They are expected to pass
  unchanged as well.
- **Suite-wide criteria**: a criterion over the whole test suite is "no new
  failure compared with `base_commit`".
- **Plugin version (NFR4)**: this repository's version bump runs in CI on
  push. No task edits the `version` of any `plugin.json` or of
  `.claude-plugin/marketplace.json`.

## Cross-task Design Decisions

### D1: Two tasks split by requirement group
- **Decision**: task0001 covers FR1, FR2, FR3 and FR5 (the evaluator and
  its rule-table comments). task0002 covers FR4 (the three protocol
  documents).
- **Rationale**: the two groups touch disjoint files and exchange no data
  at implementation time, so they run fully in parallel with no contract
  to pin.
- **Affected tasks**: task0001, task0002.

### D2: No existing tier test module is edited
- **Decision**: each task proves its acceptance criteria in its own new
  module and leaves every existing tier test module as it is.
- **Rationale**: NFR5 forbids changing the four protected modules. Keeping
  the other wording-pinning modules unchanged too means the new wording is
  proven compatible with every existing pin, and the two parallel branches
  cannot conflict in a shared test file.
- **Affected tasks**: task0001, task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A wording edit breaks an existing pinned test that NFR5 forbids changing | medium | high | Each task plan lists the pinned phrases, regions and forbidden tokens of the documents it edits. The implementer runs the whole suite before finishing. |
| The FR3 boundary fix accepts sums beyond the tolerance | low | medium | The comparison uses exact decimal values (THREAT-MODEL.md TM-3). Inputs with sums 0.97 and 1.03 stay rejected (TS-3). |
| The boundary fix adds a numeric literal or numeric default to the evaluator (NFR1) | low | medium | A static check on the evaluator's numeric literals, plus the existing static checks in the protected modules (task0001). |
| The transcription rule is restated in a citing document and the two copies drift apart | low | medium | A single-ownership check: the rule's phrases appear only in the owning document (task0002). |

## Open Questions
- None.
