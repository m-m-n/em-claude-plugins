# Feature: declared-change-set-guard-margins

## Overview

This feature tightens the matchers of the declared-change-set cross-document
guards (G1 and G3), adds a guard that checks the templates' feature-docs
enumeration against the owning documents, and relaxes the em-review
description pin to stable substrings. Requirements document:
`feature-docs/declared-change-set-guard-margins/REQUIREMENTS.md`.

## Objectives

- Unrelated edits to the scanned phase/protocol documents do not turn the
  declared-change-set cross-document guards red by mistake.
- A test finds the state where an owning document gained a feature-docs
  artifact while the template enumeration stayed out of date.
- Updating the em-review description does not break em-workflow's feature
  tests.

## Terms

- **G1**: the detection made by `_has_verify_side_exclusion_rule`.
- **G3**: the carrier judgement made by
  `_carries_default_membership_enumeration`.
- **The three kinds**: an exclusion word, an artifact root, and a
  change-set/verification word.

## Technical Requirements

### Functional Requirements

- **FR1:** G1 detects co-occurrence within one sentence.
  `_has_verify_side_exclusion_rule` in
  `tests/test_declared_change_set_invariants.py` splits a document into
  paragraphs (separated by blank lines) and list items, then into sentences,
  and detects only when one sentence holds all three kinds. The
  ±400-character window is not used.
  - A period inside a file name is not a sentence end.
  - A sentence end followed by an emphasis marker, and the Japanese full stop
    `。`, are sentence ends.
  - A wrapped line break inside a paragraph is not a sentence boundary.
  - The docstring states, as a known limit, that a rule written across two
    sentences is not detected.
- **FR2:** Regression samples for G1. The places in the scanned documents of
  the base revision that satisfy two of the three kinds of the former
  ±400-character condition are fixed in the tests as negative-proof samples.
  - The targets are the 18 measured hits: `review-phase.md` 8,
    `create-spec-phase.md` 4, `create-plan-phase.md` 5,
    `rework-task-synthesis.md` 1. Hits that overlap at the same place may be
    merged into one sample.
  - Each sample is undetected both as is and with a token of the missing kind
    added once as an adjacent independent sentence.
  - The three paragraphs that hold all three kinds within one paragraph (one
    each in `implement-phase.md`, `review-phase.md` and
    `create-plan-phase.md`) are fixed as samples that are undetected as is.
- **FR3:** Proximity condition for the G3 carrier judgement.
  `_carries_default_membership_enumeration` in
  `tests/test_declared_change_set_invariants.py` judges a text a carrier only
  when the two root literals appear in the same paragraph (separated by blank
  lines). One negative proof shows that a sample whose two literals merely
  appear apart in separate paragraphs is not a carrier.
- **FR4:** Align the duplicated matchers. The copies of the G1 and G3 matchers
  in `tests/test_deviation_auto_addition.py` are changed to the same
  conditions as FR1 and FR3. Whitespace normalization that erases paragraph
  and list-item boundaries is not performed before splitting.
- **FR5:** Consistency guard between the enumeration and the owning SSOT. One
  guard is added to `tests/test_declared_change_set_invariants.py`. It
  extracts the names of artifacts under `feature-docs/{feature}/` from the
  body of the owning documents (`create-spec-phase.md`,
  `create-plan-phase.md`, `implement-phase.md`, `review-phase.md`,
  `phase-state.md`) and checks that the set is contained in the enumeration of
  the declared-change-set section of both templates.
  - Extraction covers both paths starting with `feature-docs/{feature}/` and
    artifact names written as a bare file name, such as `IMPLEMENTATION.md`.
  - Files under `phase-state/`, `tasks/` and `reviews/` count as covered by the
    corresponding enumeration item. Design artifacts such as `DESIGN.md` count
    as covered by the enumeration's "design artifacts the design step
    produces" item.
  - Files outside `feature-docs/{feature}/` (`CLAUDE.md`, `SKILL.md`,
    `test/README.md`, `design-system/` and so on) are not extracted as
    artifact names.
  - The guard holds no exception list for overlooking artifacts missing from
    the enumeration.
- **FR6:** Check the em-review entry's description by substrings. The em-review
  entry check in `tests/test_llm_led_review_user_docs.py` verifies the
  description by two stable substrings instead of the full text:
  `Standalone version of the em-workflow review phase` and
  `/em-review:multi-review reviews the current git diff`.
  - The pins on name / author / category / source, and on the key set
    including version, remain.
  - An entry whose description is replaced with an unrelated one is still
    rejected.
  - Docstrings and comments that say the full description is pinned are
    changed to match the new check.
- **FR7:** Add TASK.md and THREAT-MODEL.md to the enumeration. `TASK.md` and
  `THREAT-MODEL.md` are added to the feature-docs member enumeration of
  `em-workflow/references/templates/spec-document.md` and
  `em-workflow/references/templates/requirements-document.md`. The same two are
  added to `FEATURE_DOCS_MEMBERS` in
  `tests/test_spec_template_declared_change_set.py` and
  `tests/test_requirements_template_declared_change_set.py`, and comments that
  state the number of members are updated to match.

### Non-Functional Requirements

- **NFR1 - Scanned documents stay unchanged:** The six phase/protocol documents
  G1 scans (`implement-phase.md`, `review-phase.md`, `review-protocol.md`,
  `create-spec-phase.md`, `create-plan-phase.md`, `rework-task-synthesis.md`),
  everything under `em-workflow/references/contracts/`, and
  `em-workflow/references/phase-state.md` are not changed.
- **NFR2 - Standard library only:** Tests import only the standard library and
  pass the import-restriction test in each module.
- **NFR3 - No manual version change:** The version in `plugin.json` and
  `marketplace.json` is not changed.
- **NFR4 - Existing test IDs are kept:** Existing test IDs referenced by
  test-docs records stay resolvable, and
  `tests/test_tests_yaml_id_resolution.py` passes.

## Acceptance Criteria

- [ ] AC-1 (FR1, NFR1): G1 detects nothing in the current scanned documents,
  and the existing synthetic violation samples with all three kinds in one
  sentence are detected.
- [ ] AC-2 (FR1): Sentence splitting works as follows. A one-sentence violation
  containing a file-name period is detected. Samples whose three kinds are
  split across a `。`, a period followed by an emphasis marker, a paragraph or
  a list item are not detected. The docstring states the limit that a rule
  split across two sentences is not detected.
- [ ] AC-3 (FR2): Every one of the 18 measured hits is included in some sample,
  and each sample is undetected both as is and with a token of the missing kind
  added in an adjacent sentence. The samples of the three paragraphs that hold
  all three kinds in one paragraph are not detected either.
- [ ] AC-4 (FR3): A sample whose two literals merely appear apart in separate
  paragraphs is not judged a carrier. The existing samples that list both in
  one sentence and both templates are judged carriers, and the plugin holds no
  carrier other than the two templates.
- [ ] AC-5 (FR4): The matchers in `tests/test_deviation_auto_addition.py` do not
  detect a sample whose three kinds are split across separate sentences or
  paragraphs, and do not judge a sample whose two literals are in separate
  paragraphs a carrier. The judgement of the module's existing violation
  samples and carrier samples does not change.
- [ ] AC-6 (FR5): The set extracted from the owning documents contains
  `IMPLEMENTATION.md`, `TASK.md` and `THREAT-MODEL.md`, and does not contain
  `CLAUDE.md` or `SKILL.md`. The guard passes on both templates and fails on a
  synthetic template whose enumeration lacks `IMPLEMENTATION.md`.
- [ ] AC-7 (FR6): The check passes for a rewrite of the em-review description
  that does not touch the two substrings. It fails for a replacement with an
  unrelated description, a change to name / author / category / source, or an
  added or removed key.
- [ ] AC-8 (FR7): `TASK.md` and `THREAT-MODEL.md` are in the declared-change-set
  section of both templates and in `FEATURE_DOCS_MEMBERS` of both template
  tests.
- [ ] AC-9 (NFR1, NFR3): The diff against the base revision contains no change
  to the NFR1 documents and no change to the version in `plugin.json` /
  `marketplace.json`.
- [ ] AC-10 (FR1, FR2, FR3, FR4, FR5, FR6, FR7, NFR2, NFR4):
  `python3 -m unittest discover -s tests` passes.

## Implementation Approach

### File Structure

```
em-workflow/references/templates/
├── spec-document.md                                # FR7
└── requirements-document.md                        # FR7
tests/
├── test_declared_change_set_invariants.py          # FR1, FR2, FR3, FR5
├── test_deviation_auto_addition.py                 # FR4
├── test_llm_led_review_user_docs.py                # FR6
├── test_spec_template_declared_change_set.py       # FR7
└── test_requirements_template_declared_change_set.py  # FR7
```

### Dependencies

**External Dependencies:** none; Python standard library only (NFR2).

### Design Step

Skipped. The change covers only test code and the enumerations of two template
documents, with no UI or visual decision.

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/declared-change-set-guard-margins/**`
- `test-docs/declared-change-set-guard-margins/**`

`feature-docs/declared-change-set-guard-margins/**` covers `REQUIREMENTS.md`,
`SPEC.md`, `IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/declared-change-set-guard-margins/**` covers
`test-docs/declared-change-set-guard-margins/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: G1 does not detect the current documents and detects synthetic
  violations (FR1, NFR1) - Zero detections in the six documents and under
  `references/contracts/`. A synthetic sample with all three kinds in one
  sentence is detected.
- [ ] TS-2: Boundaries of G1 sentence splitting (FR1) - A one-sentence violation
  containing a file name such as `SPEC.md` is detected. Samples whose three
  kinds are split across a `。`, a period followed by an emphasis marker, a
  blank line or a list item are not detected.
- [ ] TS-3: Regression samples of the G1 2-of-3 places (FR2) - Each fixed sample
  is undetected both as is and with a token of the missing kind added in an
  adjacent sentence.
- [ ] TS-4: Regression samples of the three paragraphs that hold all three kinds
  in one paragraph (FR2) - The paragraph samples from `implement-phase.md`,
  `review-phase.md` and `create-plan-phase.md` are not detected.
- [ ] TS-5: Distant co-listing is not a G3 carrier (FR3) - A sample whose two
  literals are in separate paragraphs is not judged a carrier.
- [ ] TS-6: Only the two templates are G3 carriers (FR3) - Both templates and the
  samples that list both in one sentence are judged carriers, and the plugin
  holds no other carrier.
- [ ] TS-7: Judgement of the duplicated matchers (FR4) - In
  `tests/test_deviation_auto_addition.py`, samples split across sentences or
  paragraphs match neither G1 nor G3, and the existing violation samples and
  carrier samples match.
- [ ] TS-8: The consistency guard passes on the current templates (FR5, FR7) -
  The set extracted from the owning documents is not empty, contains
  `IMPLEMENTATION.md`, `TASK.md` and `THREAT-MODEL.md`, and does not contain
  `CLAUDE.md` or `SKILL.md`. The enumeration of both templates covers the set.
- [ ] TS-9: The consistency guard detects a missing member (FR5) - On a synthetic
  template whose enumeration lacks `IMPLEMENTATION.md`, `IMPLEMENTATION.md` is
  reported as missing.
- [ ] TS-10: Unrelated rewrite of the em-review description (FR6) - A synthetic
  entry that keeps the two substrings and rewrites the rest is accepted.
- [ ] TS-11: Rejection of an altered em-review entry (FR6) - Synthetic entries
  with an unrelated description, a changed name / author / category / source,
  or an extra key are rejected.
- [ ] TS-12: Enumeration members of both templates (FR7) - Every member of the
  updated `FEATURE_DOCS_MEMBERS` appears in the section of both templates.

### Integration Tests

- [ ] TS-13: Unchanged files and version (NFR1, NFR3) - The diff against the base
  revision contains no NFR1 document, and the version in `plugin.json` and
  `marketplace.json` is unchanged.
- [ ] TS-14: Whole test suite (NFR2, NFR4) -
  `python3 -m unittest discover -s tests` passes, including the
  import-restriction tests and `tests/test_tests_yaml_id_resolution.py`.

### Edge Cases

- The file name `VERIFICATION.md`, compared case-insensitively, matches the
  change-set/verification word `verification`.
- `ignor` matches `.gitignore` and `gitignore-guard`.
- Some places write an artifact name as a bare file name, such as
  `IMPLEMENTATION.md` on line 44 of `create-plan-phase.md`.
- The owning documents also contain file names outside `feature-docs/{feature}/`
  (`CLAUDE.md`, `SKILL.md`, `test/README.md`, `design-system/`) and a path of
  another feature (`feature-docs/agent-separation/design-input.md`).
- Placing the FR5 guard in a module other than
  `tests/test_declared_change_set_invariants.py` can hit the G4 scan. That
  module is excluded from the G4 scan.

## Security Considerations

No security constraints were identified for this feature.

## Assumptions

- **A1:** G1 judges by co-occurrence within one sentence, and not detecting a
  rule split across two sentences is a known limit.
  - Reason: answer to `requirement.g1.judgement-unit` (`same_sentence`), decided
    by batch judgement, not by the user.
  - Impact: medium. Reversible: yes.
- **A2:** `TASK.md` and `THREAT-MODEL.md` are added to the enumeration of both
  templates and to `FEATURE_DOCS_MEMBERS` of both tests, and the guard holds no
  exception list.
  - Reason: answer to `requirement.ssot-guard.missing-artifacts`
    (`add_to_enumeration`), decided by batch judgement, not by the user. The two
    templates are not among the documents the task forbids changing.
  - Impact: medium. Reversible: yes.
- **A3:** The em-review description pin is relaxed in
  `tests/test_llm_led_review_user_docs.py`. This specification supersedes the
  statement in `feature-docs/plugin-version-test-consolidation/SPEC.md` that the
  description pin is kept. That SPEC itself is not edited.
  - Reason: answer to `requirement.em-review.description-pin`
    (`relax_surviving_pin`), decided by batch judgement, not by the user.
  - Impact: low. Reversible: yes.
- **A4:** `tests/test_spec_file_set_completeness_version_bump.py`, named in the
  task text, no longer exists and is not a target.
  - Reason: the same full-text pin remains in
    `tests/test_llm_led_review_user_docs.py`.
  - Impact: low. Reversible: yes. Related question:
    `requirement.em-review.description-pin`.
- **A5:** The em-review entry keeps its version key. The task text's "has no
  version key" is not checked.
  - Reason: the em-review entry in `marketplace.json` currently has version, and
    an existing test pins the key set including version.
  - Impact: low. Reversible: yes. Related question:
    `requirement.em-review.description-pin`.
- **A6:** The task text's instruction to include a version bump in the same change
  when changing files under a plugin is not followed; the version is not changed
  by hand.
  - Reason: `.claude/rules/core-plugin-version-bump.md` states that GitHub Actions
    bumps the version on push to main.
  - Impact: low. Reversible: yes.
- **A7:** The regression samples target the 18 hits re-measured on the current base
  revision, not the 9 places in the task text.
  - Reason: the orchestrator measured `review-phase.md` 8, `create-spec-phase.md`
    4, `create-plan-phase.md` 5, `rework-task-synthesis.md` 1, and 0 in the other
    scanned documents. Several hits can overlap at one place.
  - Impact: low. Reversible: yes. Related question:
    `requirement.g1.judgement-unit`.
- **A8:** `tests/test_deviation_auto_addition.py`, not mentioned in the task text,
  is also a change target.
  - Reason: it holds copies of the G1 and G3 matchers and scans the same
    `implement-phase.md`. Leaving the copies unchanged leaves the same false
    detection.
  - Impact: low. Reversible: yes.
- **A9:** The substrings that verify the em-review description are the two
  `Standalone version of the em-workflow review phase` and
  `/em-review:multi-review reviews the current git diff`.
  - Reason: the answer does not fix the concrete substrings. The former expresses
    the plugin's position and the latter what the command does. The latter is also
    used in `tests/test_retire_muse_spark_user_docs.py`.
  - Impact: low. Reversible: yes. Related question:
    `requirement.em-review.description-pin`.
- **A10:** Adding `IMPLEMENTATION.md` to the enumeration, which the task text put
  out of scope, is not done because it is already in place.
  - Reason: `IMPLEMENTATION.md` is in the enumeration of both templates and in
    `FEATURE_DOCS_MEMBERS` of both tests.
  - Impact: low. Reversible: yes.

## Success Criteria

- [ ] All acceptance criteria AC-1 to AC-10 are met
- [ ] All test scenarios TS-1 to TS-14 pass

## Open Questions

None. No requirement has `status: tbd`.

## References

- Requirements document:
  `feature-docs/declared-change-set-guard-margins/REQUIREMENTS.md`
- Version handling: `.claude/rules/core-plugin-version-bump.md`
