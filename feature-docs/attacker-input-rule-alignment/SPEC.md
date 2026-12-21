# Feature: attacker-input-rule-alignment

## Overview

This feature aligns the em-workflow documents that describe or cite the
attacker-input condition with its canonical text in
`em-workflow/references/review-protocol.md` `## Severity`. The plan-writing
trust-boundary guidance and the THREAT-MODEL.md template filling rules cite
that condition instead of excluding committers and local-user-writable files
unconditionally, the evaluation contract and review-security use the
protocol's scope wording, and the contract tests pin both the alignment and
the rule that the condition is applied also to a `reproduced` finding.

## Objectives

- Make the plan-writing trust-boundary guidance exclude a party that can
  commit to the repository (and the local-user-privileged process) from
  attackers only within the same range as the attacker-input condition of
  `em-workflow/references/review-protocol.md` `## Severity`, so
  THREAT-MODEL.md written at create-plan matches what the review side judges.
- Make the description of which findings the attacker-input condition
  applies to identical across `review-protocol.md`,
  `review-evaluation-contract.md` and `skills/review-security/SKILL.md`.
- Pin, in the contract test, the evaluation-contract rule that the
  attacker-input condition is applied also to a finding verified as
  `reproduced`.
- Resolve the three medium findings left open by
  security-attacker-input-reachability review round 2: `4e87d2d0df42929a`
  (security), `35af9c749b96e08d` (architecture), `a1377d70c9268305` (spec).

## Acceptance Criteria

- [ ] AC1: plan-writing's trust-boundary guidance excludes a party that can
  commit to the repository from attackers only within the range of the
  attacker-input condition of `review-protocol.md` `## Severity`, which it
  cites. A path that reaches beyond the party's own privileges is not
  excluded. The file-writability rule follows the same range (FR1, FR2).
- [ ] AC2: The `threat-model.md` template filling rules state the same as
  plan-writing (FR3).
- [ ] AC3: The description of which findings the condition applies to is the
  same in `review-protocol.md`, `review-evaluation-contract.md` item 7 and
  `skills/review-security/SKILL.md`, and the protocol text is unchanged
  (FR4, NFR1).
- [ ] AC4: `tests/test_attacker_input_evaluation.py` checks the rule that the
  condition is applied also to a finding verified as `reproduced`, with
  negative proofs (FR5).
- [ ] AC5: Tests check the scope alignment and the plan-writing/template
  citation, with negative proofs (FR6).
- [ ] AC6: All pins and phrase constants affected by the edits are updated,
  and existing refresh comments are kept (FR7).
- [ ] AC7: `python3 -m unittest discover -s tests` shows no new failure
  compared with the base commit (NFR4).

## Technical Requirements

### Functional Requirements

- **FR1:** plan-writing trust-boundary guidance follows the protocol's
  attacker-input condition. In `em-workflow/skills/plan-writing/SKILL.md`
  `### Finding trust boundaries`, the unconditional sentence "A party that
  can commit to the repository is not counted as an attacker." is replaced by
  a statement that who is not counted as an attacker follows the
  attacker-input condition of `references/review-protocol.md`'s
  `## Severity` section, cited by the condition name and the section. Under
  that citation, a party that can commit is excluded only where that
  condition excludes it, so a path by which its attack reaches beyond its own
  privileges is not excluded. The `Supplied by:` rule (every TB-n names who
  supplies the crossing input) is kept.
- **FR2:** File-writability rule follows the same range. The plan-writing
  sentence "A file that only such a party or the local user can write is not
  a trust boundary on that ground alone." is aligned to the same range.
  Whether a file written only by a party that can commit, or by the local
  user, is a trust boundary follows the attacker-input condition of the
  protocol's `## Severity` section. A file through which an attack gets
  beyond the writer's own privileges is not excluded. This also covers a
  process restricted by a permission system, sandbox or guard hook that gets
  past that restriction.
- **FR3:** THREAT-MODEL.md template filling rules aligned with plan-writing.
  The filling rules (leading HTML comment) of
  `em-workflow/references/templates/threat-model.md` carry the same two
  unconditional sentences as plan-writing. They are aligned in the same way
  as FR1 and FR2. The `Supplied by:` filling rule and the full/short-form
  skeletons are unchanged.
- **FR4:** Same scope wording for the condition in protocol, evaluation
  contract and review-security. The protocol's `## Severity` paragraph
  `**Attacker-supplied input.**` states the condition's scope as "a finding
  whose result depends on input that was deliberately crafted to attack, no
  matter who supplies it". `## Occurrence Condition` item 7
  (`**Input supplier.**`) of `review-evaluation-contract.md` and the
  attacker-input paragraph of `skills/review-security/SKILL.md`
  `## What NOT to flag` state that scope as "a finding whose result depends
  on input an attacker supplies". Both are rewritten to the protocol's scope
  description. The protocol text stays unchanged. The parenthetical at the
  end of item 7 ("not that the supplier of the input is an attacker") is
  worded consistently with that scope.
- **FR5:** Contract test pins the "applied also to a reproduced finding"
  rule. `tests/test_attacker_input_evaluation.py` checks the following
  statements in item 7 of the evaluation contract's `## Occurrence Condition`:
  the condition is applied also to a finding verified as `reproduced`; when
  the condition is not met, that finding is dismissed with
  `no realistic occurrence` and recorded in `dismissed_sites`; and
  `reproduced` shows only that the steps hold. Each check has forged-copy
  negative proofs (statement removed, reproduced finding exempted, routed to
  another reason, statement moved outside item 7).
- **FR6:** Contract tests check the scope-wording alignment and the
  plan-writing/template range. Tests check two things. First, item 7 of the
  evaluation contract and the review-security attacker-input paragraph carry
  the same scope description as the protocol's `**Attacker-supplied input.**`
  paragraph, and none of the three keeps the old "input an attacker supplies"
  scope. Second, plan-writing `### Finding trust boundaries` and the template
  filling rules cite the attacker-input condition of the protocol's
  `## Severity` section, and no longer hold the unconditional committer and
  file sentences. Each check has forged-copy negative proofs.
- **FR7:** Existing pins and phrase constants follow the new wording. Tests
  that pin the old wording or bytes of the edited documents are updated in
  the same change: `tests/test_attacker_input_threat_model.py`
  (`RULE_COMMITTER`, `RULE_FILE`, `RULES` and the weakened-rule forgery),
  `tests/test_attacker_input_evaluation.py` (`P_DEPENDS` and the scope
  forgery), and `tests/test_attacker_input_review_security.py`
  (`ESTABLISH_PHRASES[0]`). Also updated are the em-workflow entries of
  `tests/test_review_security_prose_reproduction.py` `BASE_COMMIT_SKILL`
  (length and sha256) and `tests/test_reproduction_reviewer_instructions.py`
  `SKILL_PRE_CHANGE_SHA256`, each with a refresh comment naming this
  feature's task plan. The em-review entries are unchanged.

### Non-Functional Requirements

- **NFR1 - The rule's canonical text stays in the protocol:** The
  attacker-input condition is defined only in
  `em-workflow/references/review-protocol.md` `## Severity`. The protocol's
  `**Attacker-supplied input.**` paragraph and the rest of that section are
  not changed, so `tests/test_attacker_input_protocol.py` passes unchanged.
  The other documents cite the condition by name and section and do not
  restate its definition: none of the five C2 phrases ("does not already
  hold the privileges the attack would gain", "through a path that really
  exists", "can commit to the repository", "same privileges as the user who
  runs the tool", "treated as reachable") and none of the C5 phrases appears
  in the evaluation contract or review-security.
- **NFR2 - The condition itself is not changed:** Who is excluded, the
  limits of the exclusion, the undecided-path rule and the routing of
  failing findings stay as the protocol defines them. Only how the other
  documents describe or cite the condition changes.
- **NFR3 - Test conventions:** Tests use Python standard-library `unittest`
  only, import no other test module, check phrases case-folded and
  whitespace-normalized within the region that must hold them, and give
  every matcher a forged-copy negative proof whose forgery fails loudly when
  its target is absent.
- **NFR4 - No new failure:** `python3 -m unittest discover -s tests` shows
  no new failure compared with the base commit.
- **NFR5 - Unedited parts stay byte-identical:** Outside the edited
  sentences, the following stay byte-identical: review-security's headings,
  its pre-existing paragraphs and its `## reproduction` section (still
  identical to the em-review copy); the evaluation contract's items 1 to 6,
  the `dismissed_sites` reason list and `## Reproduction Verification`; and
  the threat-model template's skeletons.

## Implementation Approach

### Architecture

The attacker-input condition has one canonical definition, in
`em-workflow/references/review-protocol.md` `## Severity`, which is not
edited (NFR1, NFR2). Every other document either cites it by condition name
and section, or describes its scope in the protocol's own wording.

**Component Diagram:**
```
review-protocol.md ## Severity (canonical, unchanged)
  ├── cited by ── skills/plan-writing/SKILL.md ### Finding trust boundaries (FR1, FR2)
  ├── cited by ── references/templates/threat-model.md filling rules (FR3)
  ├── scope wording ── review-evaluation-contract.md ## Occurrence Condition item 7 (FR4)
  └── scope wording ── skills/review-security/SKILL.md ## What NOT to flag (FR4)

tests/
  ├── test_attacker_input_evaluation.py         (FR5, FR6, FR7)
  ├── test_attacker_input_threat_model.py       (FR6, FR7)
  ├── test_attacker_input_review_security.py    (FR6, FR7)
  ├── test_review_security_prose_reproduction.py (FR7, em-workflow pin only)
  ├── test_reproduction_reviewer_instructions.py (FR7, em-workflow pin only)
  └── test_attacker_input_protocol.py           (unchanged, must still pass: NFR1)
```

### Data Flow

```
create-plan: implementation-planner → plan-writing / threat-model template → THREAT-MODEL.md
                                       └─ cites review-protocol.md ## Severity attacker-input condition
review:      reviewer → review-evaluation-contract.md item 7 / review-security
                         └─ same scope description as review-protocol.md ## Severity
```

### Dependencies

**Internal Dependencies:**
- `em-workflow/references/review-protocol.md` `## Severity`: canonical
  attacker-input condition that the edited documents cite or describe.
- `tests/test_attacker_input_protocol.py`: pins the protocol text and must
  pass unchanged (NFR1).

**External Dependencies:**
- Python standard-library `unittest` only (NFR3).

### File Structure

Documents edited:

```
em-workflow/
├── skills/
│   ├── plan-writing/SKILL.md          # FR1, FR2
│   └── review-security/SKILL.md       # FR4
└── references/
    ├── review-evaluation-contract.md  # FR4 (item 7)
    └── templates/threat-model.md      # FR3
```

Tests edited:

```
tests/
├── test_attacker_input_evaluation.py
├── test_attacker_input_threat_model.py
├── test_attacker_input_review_security.py
├── test_review_security_prose_reproduction.py
└── test_reproduction_reviewer_instructions.py
```

Not edited: `em-workflow/references/review-protocol.md`, the em-review
copies (`em-review/skills/review-security/SKILL.md` and any em-review
protocol), and the plugin version.

## Assumptions

- The protocol `## Severity` section is the canonical text and stays
  unchanged. Alignment rewrites the evaluation contract and review-security
  to the protocol's scope description ("input that was deliberately crafted
  to attack, no matter who supplies it"), not the other way round. This
  follows from the task constraint (canonical text stays in the protocol)
  and from changing the condition itself being out of scope.
- The `threat-model.md` template is aligned together with plan-writing
  (FR3). Its filling rules carry the same unconditional sentences, and the
  planner writes THREAT-MODEL.md from it, so aligning only plan-writing
  would leave the mismatch named in the background.
- The local-user/same-privileges part of the file-writability rule is
  aligned in the same way as the committer part (FR2). The acceptance
  criterion asks for "the same range as the Severity section", and that
  section limits both excluded parties the same way.
- plan-writing and the template cite the condition rather than restate it,
  following the constraint that other documents cite the protocol. The
  implementation-planner reaches `review-protocol.md` through a path
  citation, the same way plan-writing already cites other `references/`
  files.
- em-review copies (`em-review/skills/review-security/SKILL.md` and any
  em-review protocol) are out of scope. The task names only em-workflow
  documents, and the em-review review-security copy has no attacker-input
  paragraph.
- The version is not touched; this repository bumps plugin versions through
  GitHub Actions (`.claude/rules/core-plugin-version-bump.md`).

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/{feature}/**`
- `test-docs/{feature}/**`

`feature-docs/{feature}/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/{feature}/**` covers `test-docs/{feature}/{T}.tests.yaml`, the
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
- [ ] TS-1: Read the shipped plan-writing `### Finding trust boundaries` -
  It cites the attacker-input condition of `review-protocol.md`
  `## Severity` and holds neither the unconditional committer sentence nor
  the unconditional file sentence.
- [ ] TS-2: Forged plan-writing where the citation is removed, or the
  unconditional committer sentence is restored - The check rejects it.
- [ ] TS-3: Citation present only outside `### Finding trust boundaries`
  (for example under `### Picking applicable STRIDE categories`) - The check
  rejects it.
- [ ] TS-4: Read the `threat-model.md` template filling-rules comment - Same
  citation as plan-writing; `Supplied by:` rule kept; short-form skeleton
  unchanged.
- [ ] TS-5: Read the evaluation contract item 7, the review-security
  attacker-input paragraph and the protocol paragraph - All three carry the
  same scope description; none keeps "input an attacker supplies".
- [ ] TS-6: Forged evaluation contract or review-security with the old scope
  wording or a narrowed scope - The check rejects it.
- [ ] TS-7: Read item 7 for the reproduced-finding rule - It states that the
  condition is applied also to a `reproduced` finding, that a failing one is
  dismissed with `no realistic occurrence` and recorded in
  `dismissed_sites`, and that `reproduced` shows only that the steps hold.
- [ ] TS-8: Forged item 7: reproduced rule removed, a reproduced finding
  exempted, routed to another reason, or moved after the section - The check
  rejects it.
- [ ] TS-9: C2/C5 phrase checks over the evaluation contract and
  review-security after the edit - No C2 or C5 phrase is present.
- [ ] TS-10: Refreshed pins in `test_review_security_prose_reproduction.py`
  and `test_reproduction_reviewer_instructions.py` - em-workflow entries
  match the edited skill; em-review entries unchanged; the comment block
  directly above each constant still names the
  security-attacker-input-reachability task0002 plan and FR8 and also names
  this feature's task plan.

### Integration Tests
- [ ] TS-11: Full suite `python3 -m unittest discover -s tests` - No new
  failure compared with base commit.

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

## Security Considerations

This feature changes security-review guidance, not runtime behaviour. The
attacker-input condition itself is not changed (NFR2); only how
plan-writing, the threat-model template, the evaluation contract and
review-security cite or describe it changes (FR1-FR4, NFR1).

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Code review is completed

## Open Questions

None. No requirement has `status: tbd`.

## References

- Attacker-input condition: `em-workflow/references/review-protocol.md`
  `## Severity`
- Findings resolved: security-attacker-input-reachability review round 2,
  `4e87d2d0df42929a`, `35af9c749b96e08d`, `a1377d70c9268305`
