# Implementation Plan: review-accountability-findings-run-match

## Overview

The findings side of the evaluator accountability floor (Phase R3b) matches the
run that reported a critical/high site and the entry's severity, in addition to
`same_site`. The evaluation contract and the evaluator agent state the recording
rule that goes with it. The change is rule text in three Markdown documents and
tests.

## Technology Stack

- **Language / Framework**: Markdown rule text; Python standard library `unittest`
- **Key libraries**: none. No new dependency, so there is no license to record
  (`project.license` is `none`).

## Layer Structure

| Document | Role | Owner task |
|----------|------|------------|
| `em-workflow/references/review-phase.md` | Orchestrator side. Owns the accounting condition (C1) as the rule the floor applies | task0001 |
| `em-workflow/references/review-evaluation-contract.md` | Evaluator side. Owns the recording rule (C2) and refers to the floor's condition | task0002 |
| `em-workflow/agents/review-evaluator.md` | Summary of C2 for the evaluator; defers to the contract | task0002 |

Reference direction: agent → contract → review phase. The review phase cites the
contract and never depends on the agent's wording.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1: findings-side accounting condition | Decides whether an entry of the evaluation's `findings` accounts for a critical/high site a run reported | **Pre**: the entry passed the per-finding gates of steps 1 to 3; its `sources` are the run ids the evaluator wrote, read before step 6, counting only ids the orchestrator assigned this round; its severity is its own, read before the dedupe merge. **Post**: true only when the entry is `same_site` with the site, its `sources` name the run that reported the site, and its severity is critical or high. When that run reported more than one critical/high site (distinct `file` and `line` pairs) that is `same_site` with the entry, true only for the site whose `file` and `line` equal the entry's own. An entry that names no counted id accounts for no site | task0001 states it in full; task0002 states its Post part |
| C2: recording rule | Tells the evaluator which record a critical/high site needs | **Pre**: a run reported the site at critical or high. **Post**: either an entry of `findings` accounts for the site under C1, or `dismissed_sites` holds a record for it. A site kept below high has its `findings` entry and a record with reason demoted. A site merged into an entry that does not account for it has a record with reason duplicate of another finding. Each record carries the reporting run's `run_id`, `file` and `line` | task0002 states it; task0001 relies on it when it lifts a site that has neither |
| C3: dismissal-side match | Unchanged: `run_id`, exact `file`, exact `line`; two null lines are equal; a composite `file` is compared as is | As the current text states | task0001 keeps the text; C2's records satisfy it |

Each task implements against C1 and C2 as written here, and neither reads the
other task's result.

## Conventions

- **Shared terms.** Both tasks use the same words for the same thing: "accounts
  for" (entry to site), "critical or high" (the severity condition), "below high"
  (the demoted case, except where a pinned sentence already says `medium`), and
  the existing reason names demoted and duplicate of another finding.
- **Checks are functions of a text.** Each check takes the document text as its
  input and returns a list of problems, so the same check runs on the shipped
  document and on a forged copy. A forged copy is made by a replacement that
  fails when it changes nothing. Phrases are compared on whitespace-normalized
  text cut from the section under test.
- **Standard library only.** Every new module checks its own imports against the
  standard library module list (NFR4).
- **Digest pins are refreshed last.** A digest is recomputed from the final text
  of the document by the construction the test already uses. The comment above
  the digest gains one line that names this feature, the task and the
  requirement IDs, as the earlier refreshes do. The construction and the
  assertion do not change.
- **Existing tests.** An assertion is changed only when it pins the text or rule
  this feature replaces. No other assertion is removed or loosened (FR9).

## Cross-task Design Decisions

### D1: The split follows the documents and their pins

Each document and each test that pins it belongs to one task, so the two tasks
share no file, no digest and no test whose result depends on the other task.

| Pin | Document | Task |
|-----|----------|------|
| Whole-file digest in `tests/test_tier_record_schema_v2.py` | review phase | task0001 |
| Digest without one table line in `tests/test_cyber_policy_refused_routing_em_workflow.py` | review phase | task0001 |
| Digest of the text before Phase R5 in `tests/test_occurrence_condition_review_phase.py` | review phase | task0001 |
| Findings-side sentence in `tests/test_review_phase_llm_led.py` | review phase | task0001 |
| Findings-side phrases, `findings` model and row TS-7 in `tests/test_review_accountability_run_id_match.py` | review phase | task0001 |
| Digest of `## Reproduction Verification` in `tests/test_occurrence_condition_evaluation.py` | contract | task0002 |

`tests/test_review_accountability_run_id_match.py` also checks the contract and
the agent. Those checks keep their expected values: task0001 leaves them as they
are, and task0002 keeps its documents passing them without editing the file.

### D2: One new test module per task

task0001 adds the regression module of FR8 (the floor, the reader and the
decision table). task0002 adds a module for the recording rule in the contract
and the agent (TS-14). Neither module reads the other task's documents.

### D3: Text outside the named places does not change

The edits are the accountability floor paragraph of the review phase, the
`dismissed_sites` root definition and the recording rule in the contract's
Output Object section, the `unverifiable` outcome in the contract's
Reproduction Verification section, and Step 2 of the agent. SPEC.md A4 and A5
list the text that stays.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| The contract and the floor state different conditions | Low | Evaluator records too little and sites are lifted needlessly | Both implement C1 as written here; the review's spec perspective compares the two texts |
| A new phrase repeats a phrase that an existing forged-copy test replaces at its first occurrence, so that test stops proving anything or fails | Medium | Existing tests fail | Each task plan lists the phrases to avoid |
| A pin outside the listed files fails after the edit | Low | Suite failure | The full suite runs in each task; a pin outside the task's files is reported as a plan deviation |

## Open Questions

None.
