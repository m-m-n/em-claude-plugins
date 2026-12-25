# Feature: user-behavior-driven-design

## Overview

For features that have a screen, requirements-analyst infers functions from
the behavior and troubles of the people involved, and the user chooses the
scope to build. designer chooses the presentation by four principles rooted in
that behavior and records the intent in DESIGN.md. The effect of the change is
judged by the user through a blinded comparison of mockups, performed after the
PR is created and before the change is merged.

Requirements document:
`feature-docs/user-behavior-driven-design/REQUIREMENTS.md`

## Objectives

- For features with a screen, let create-spec infer functions from user
  behavior and troubles, and let the user choose the scope to build.
- Let design choose a presentation rooted in user behavior by a consistent
  standard.
- Carry the intent of the presentation to planning and implementation through
  DESIGN.md.
- Let the user judge the effect of the change by comparing mockups whose
  versions are hidden.

## User Stories

### US1: Choose the scope from inferred functions
As an em-workflow user, I want functions inferred from the behavior and
troubles of the people involved, so that I can choose the scope to build.

**Acceptance Criteria:**
- [ ] **AC-1** (FR1, FR2): requirements-analyst.md has a procedure that, for a
  feature with a screen, infers "behavior → trouble → function" for each person
  involved, in time order from before use to after use.
- [ ] **AC-2** (FR1): requirements-analyst.md states that this procedure is not
  performed for a feature without a screen.
- [ ] **AC-3** (FR3, NFR1): requirements-analyst.md states that an interactive
  run returns the candidates as a question_packet and the user can choose the
  scope to build. The way the candidate questions are built conforms to the
  option-count and `multi_select` rules of question-packet-schema.md.
- [ ] **AC-4** (FR4): requirements-analyst.md states that an unattended run
  adopts only the functions needed to satisfy the request and returns the rest
  as candidates.
- [ ] **AC-5** (FR5): `analysis_snapshot` and `resolved_requirements` in
  analyst-contract.md have fields for the behavior / trouble / function
  correspondence and for the candidates not adopted. spec-writer.md has a
  procedure that writes them into the specification documents.
- [ ] **AC-6** (FR6): Both the REQUIREMENTS.md and the SPEC.md templates have a
  place for the behavior and trouble each adopted function came from, and for
  the candidates not adopted.

### US2: Get a presentation rooted in user behavior
As an em-workflow user, I want designer to choose the presentation by
principles rooted in user behavior, so that the intent reaches planning and
implementation.

**Acceptance Criteria:**
- [ ] **AC-7** (FR7): requirements-analyst.md, spec-writer.md and the templates
  make clear that presentation is not written in the specification documents
  except where the request specifies it.
- [ ] **AC-8** (FR8, NFR4): designer.md has the four principles, applied before
  the presentation is decided and before tokens are drafted. The color scheme
  follows the existing design system when there is one.
- [ ] **AC-9** (FR9, NFR3): designer.md states that the intent decided by the
  principles is recorded in Decisions of DESIGN.md.
- [ ] **AC-10** (FR10, NFR2): D5 of designer.md checks that the rendered mockup
  follows the four principles. The existing rules of D5 remain.

### US3: Judge the effect before merging
As the user who decides on merging, I want to compare mockups from before and
after the change with the versions hidden, so that I merge the change only when
I judge the changed version to be better.

**Acceptance Criteria:**
- [ ] **AC-12** (FR11, NFR6): The manual-verification section of
  VERIFICATION.md has the two request texts and the procedure of FR11, and
  following the procedure allows the mockups from before and after the change to
  be compared with the versions hidden. This criterion checks only that the
  procedure and the request texts are complete.
- [ ] **AC-13** (FR11, FR12) — manual, by the user, not yet performed: The
  actual comparison is performed by the user after the PR is created and before
  the change is merged. It is unperformed when this feature completes, and
  VERIFICATION.md keeps it as an unperformed manual-verification item for the
  user.
- [ ] **AC-14** (FR12) — manual, by the user, not yet performed: The change is
  merged only when the user, as a result of the comparison, judges the changed
  version to be better. The user makes this judgment, and it has not been made
  when this feature completes.

AC-11 applies to the whole feature and is listed under Success Criteria.

## Technical Requirements

### Functional Requirements

- **FR1:** Scope of behavior inference. requirements-analyst performs behavior
  inference in `analysis_mode: full`, only for a feature with a screen. For a
  feature without a screen it performs neither the inference nor the
  presentation of candidates, and no behavior record is created in the
  specification documents. Even when it recommends the design step as
  `skipped`, it performs the inference if the feature has a screen.
- **FR2:** Inference of behavior, trouble and function. requirements-analyst
  identifies the people involved and, for each of them, infers "behavior →
  trouble → function" in time order from before use to after use. The people
  involved include those who do not operate the screen directly. Each inferred
  function is associated with the person, behavior and trouble it came from.
- **FR3:** Presenting and choosing candidates in an interactive run. In an
  interactive run, requirements-analyst returns the candidate functions in a
  question_packet so that the user can choose the scope to build.
  - The `gate_id` is the existing `create-spec.requirement-clarification`.
  - Each candidate carries the behavior and trouble it came from.
  - Functions needed to satisfy the request are shown in the question text as
    already adopted.
  - A multiple-choice question has an "add none of these" option.
  - Candidates that do not fit in one question are split into several
    questions.
  - No question is raised when there is no additional candidate.
- **FR4:** Adoption in an unattended run. In an unattended run (the envelope's
  `mode` is `batch`), requirements-analyst adopts only the functions needed to
  satisfy the request and returns the rest as candidates. The choice of
  candidates is not turned into a question.
- **FR5:** Handing over the inference result. `analysis_snapshot` in
  analyst-contract.md, and `resolved_requirements` of the `completed` payload,
  gain fields that carry the person / behavior / trouble / function
  correspondence and the candidates not adopted. spec-writer writes the
  specification documents from those fields only and adds no inference of its
  own.
- **FR6:** Recording in the specification documents. The REQUIREMENTS.md and
  SPEC.md templates gain a place for the person, behavior and trouble each
  adopted function came from, and for the candidates not adopted. That place is
  omitted for a feature without a screen. A candidate not adopted gets no
  FR / NFR ID and is not entered in `requirements` of workflow.yaml.
- **FR7:** No presentation in the specification documents. requirements-analyst
  and spec-writer write no presentation, such as tables or cards, in the
  requirements or in the specification documents. When the request specifies a
  presentation, only that specification is written. What the user can do on the
  screen, the information needed, and the states needed (empty, error, loading,
  boundary) are written. The screen-related fields of the templates are worded
  so that this distinction is clear.
- **FR8:** Four principles for deciding the presentation. designer decides the
  presentation by the following four principles.
  1. Build expression specific to the subject from the user's troubles, not
     from decoration.
  2. Place an unfamiliar operation as a continuation of a familiar one.
  3. Limit the accent color to one meaning.
  4. If the color scheme would also work for a different subject, choose again.

  When there is an existing design system, designer follows it. The principles
  are applied before the presentation is decided and before tokens are drafted.
  When the specification documents have no behavior record, designer does not
  stop: it judges from the user profile and the UI requirements and records the
  grounds in DESIGN.md.
- **FR9:** Recording the intent. designer records the intent of the
  presentation decided by the principles in Decisions of DESIGN.md. The record
  includes the correspondence to the originating trouble and the meaning of the
  accent color, and is specific enough for implementation-planner to write it
  into a task plan without looking at the mockup.
- **FR10:** Check in the post-render review. In the D5 review, in addition to
  the existing defect checks, designer checks that the rendered mockup follows
  the four principles. What can be fixed in the mockup is fixed. What requires a
  token change becomes an Open item of DESIGN.md, as the existing rule states.
- **FR11:** Procedure and request texts for the effect check. The request texts
  and the procedure that let the user compare the mockups from before and after
  the change with the versions hidden are prepared. They are placed in the
  manual-verification section of VERIFICATION.md, which implementation-planner
  writes; they are neither a deliverable of an implementation task nor part of
  the distributed plugin. The request texts are two short requests for new
  fictional services with different subjects, and contain no sentence that
  prompts behavior inference. The procedure includes:
  1. preparing the plugin in two versions, before and after the change;
  2. initializing a disposable git repository for each run;
  3. checking whether gitleaks and a browser are available;
  4. checking which version's files are actually read;
  5. giving the same request text to both versions and advancing create-spec and
     then design in unattended runs under the same conditions;
  6. checking that design is `pending` after create-spec;
  7. assigning the two versions' mockups to A / B at random for each subject,
     keeping the mapping in a separate file, and not showing it until the user
     has judged.

  The develop runs are performed between PR creation and the merge, by the user
  or by an AI the user instructs, and are not performed in this feature's
  verify.
- **FR12:** Condition for merging. The change is merged only when the user
  judges the changed version to be better. When the judgments on the two pairs
  differ, the user decides overall, and the change is not merged unless the user
  can say the changed version is better. Only the user makes the comparison
  judgment. An AI does not make it on the user's behalf and does not record this
  item as passed until the comparison is done. The manual-verification section
  of VERIFICATION.md states that the comparison is unperformed and that its
  judgment is the condition for merging.

### Non-Functional Requirements

- **NFR1 - Preserve the requirements-analyst contract:** requirements-analyst
  does not use AskUserQuestion and returns unresolved points in a
  question_packet. The `gate_id` values it handles are not increased beyond the
  existing two. The behavior and payload of the `design_system_detection` mode
  do not change.
- **NFR2 - Preserve designer autonomy:** designer neither asks questions nor
  waits for confirmation, and returns no question_packet and no workflow_patch.
  Its tools and the scope of its write_policy do not change either.
- **NFR3 - Preserve the path that carries the intent:** Implementers do not read
  the mockups or DESIGN.md; the intent of the presentation travels from
  DESIGN.md through implementation-planner. This path does not change.
- **NFR4 - Respect what is out of scope:** The create-spec → design order does
  not change. General design knowledge, such as information hierarchy, removal
  of superfluous labels, ease of pressing, and contrast, is not added.
- **NFR5 - Consistency with existing tests:** The existing test suite keeps
  passing. In the SPEC.md template, the new place is either put inside an
  existing heading or, if a heading is added, the test that pins the headings is
  fixed first in the same change. The top-level headings of the REQUIREMENTS.md
  template do not change.
- **NFR6 - Safety of the effect check:** The effect-check procedure runs develop
  only in disposable working locations and performs neither a push nor PR
  creation. The mockups for the comparison and the mapping file are not
  committed.

### Assumptions

These assumptions come from the requirements analysis. All are reversible.

| ID | Assumption | Reason | Impact |
|----|------------|--------|--------|
| A-1 | A "feature with a screen" is a feature that adds or changes a screen the user operates or views (Web, mobile, or desktop GUI). A feature with command-line output only is treated as a feature without a screen. | The request gives no definition, and designer also covers mobile and desktop screens besides Web. | medium |
| A-2 | Functions needed to satisfy the request are shown as already adopted in an interactive run too; the other inferred functions are the subject of the choice. | There is no need to make the user choose again what the request itself asks for. | medium |
| A-3 | An unattended run does not turn the choice of candidates into a question. | The acceptance criteria fix the result of an unattended run; as a question, the Codex consultation could give a different result. | medium |
| A-4 | Candidates not adopted, including those not chosen interactively, are recorded in the same place of the specification documents. | Candidates are not requirements, but they should be checkable later. | low |
| A-5 | The four principles are placed in designer's own decision procedure, not in the Design Artifact Rules shared with /em-workflow:design. | The request targets designer; applying them to the interactive command is not requested. | low |
| A-6 | In the minimal tier no specification document is created, so no record of behavior and candidates remains. The TASK.md template does not change. In the reduced tier the record remains in SPEC.md only. | The request targets the requirements and specification templates, neither of which is produced in the minimal tier. | low |
| A-7 | The develop runs for the effect check are performed between PR creation and the merge. | Answer from the consultation in the unattended run (effect-check.run-owner: prepare_then_run_later). Whether another develop can be started from an unattended run, and whether versions can be switched safely, is unconfirmed. | medium |
| A-8 | The comparison uses two requests for new fictional services with different subjects. | Answer from the consultation in the unattended run (effect-check.request-set: two_new_requests). With one subject only, whether the color scheme changes by subject cannot be seen. | medium |
| A-9 | Versions are switched with claude's `--plugin-dir`. Its precedence over an installed plugin of the same name is unconfirmed, so the procedure checks which version was actually read. | The orchestrator confirmed only that `--plugin-dir` exists, not its precedence. | medium |

## Implementation Approach

### Architecture

The change edits agent definitions, one contract and two document templates.
This feature itself has no screen and makes no new visual decision, so its
design step is `skipped`.

| Component | Change | Requirements |
|-----------|--------|--------------|
| requirements-analyst.md | Behavior inference for features with a screen; candidate questions (interactive); adoption of needed functions only (unattended); no presentation in requirements | FR1, FR2, FR3, FR4, FR7 |
| analyst-contract.md | Fields for the inference result and the candidates not adopted, in `analysis_snapshot` and `resolved_requirements` | FR5 |
| spec-writer.md | Writes the received inference result and candidates without adding inference; no presentation in the documents | FR5, FR7 |
| REQUIREMENTS.md and SPEC.md templates | Place for the behavior record and the candidates not adopted; wording of the screen-related fields | FR6, FR7 |
| designer.md | Four principles before D2; intent in Decisions of DESIGN.md; principle check in D5 | FR8, FR9, FR10 |
| VERIFICATION.md of this feature | Request texts, procedure, unperformed status and merge condition in the manual-verification section | FR11, FR12 |

### Data Flow

```
requirements-analyst (infer behavior → trouble → function)
  ├─ interactive: question_packet → user's choice → re-dispatch
  └─ unattended: adopt needed functions only
        ↓ resolved_requirements (correspondence + candidates not adopted)
spec-writer → REQUIREMENTS.md / SPEC.md
        ↓
designer (four principles → mockup → D5 check) → DESIGN.md Decisions
        ↓
implementation-planner → task plan → implementer
```

### API Design

Not applicable.

### Database Schema

Not applicable.

### Dependencies

**Internal Dependencies:**
- `em-workflow/references/question-packet-schema.md`: option-count and
  `multi_select` rules the candidate questions conform to (AC-3).
- `em-workflow/references/contracts/analyst-contract.md`: shape of
  `analysis_snapshot` and `resolved_requirements` (FR5).

**External Dependencies:**
- claude `--plugin-dir`: used by the manual effect check to switch versions
  (A-9).
- gitleaks and a browser: their availability is checked in the manual effect
  check (FR11).

### File Structure

```
em-workflow/
├── agents/
│   ├── requirements-analyst.md
│   ├── spec-writer.md
│   └── designer.md
└── references/
    ├── contracts/
    │   └── analyst-contract.md
    └── templates/
        ├── requirements-document.md
        └── spec-document.md
feature-docs/user-behavior-driven-design/
└── VERIFICATION.md        # written by implementation-planner
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/user-behavior-driven-design/**`
- `test-docs/user-behavior-driven-design/**`

`feature-docs/user-behavior-driven-design/**` covers `REQUIREMENTS.md`,
`SPEC.md`, `TASK.md`, `IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`,
`phase-state/`, `tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`,
`retrospect.yaml`, and the design artifacts the design step produces. These are
generated and owned by the phase documents and by `references/phase-state.md`;
this section cites them and restates none of their rules.

`test-docs/user-behavior-driven-design/**` covers
`test-docs/user-behavior-driven-design/{T}.tests.yaml`, the per-task test
record. It is generated and owned by `implement-phase.md`; this section cites it
and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/user-behavior-driven-design/` directory at all; the declared
`test-docs/user-behavior-driven-design/**` entry is still correct in that case —
a declared path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

Automated, run by AI.

- [ ] TS-1: Behavior inference procedure (FR1, FR2) - requirements-analyst.md has a procedure that, for features with a screen, infers behavior, trouble and function in time order for each person involved, and states that it is not performed for features without a screen.
- [ ] TS-2: Candidate questions in an interactive run (FR3) - requirements-analyst.md states how the candidate questions are built: originating behavior and trouble, the "add none of these" option, splitting into several questions, and the case with no candidate.
- [ ] TS-3: Adoption in an unattended run (FR4) - requirements-analyst.md states that an unattended run adopts only the needed functions and returns the rest as candidates without turning them into a question.
- [ ] TS-4: Contract fields (FR5, NFR1) - Both the `analysis_snapshot` section and the `completed` payload section of analyst-contract.md have the fields for the inference result and the candidates not adopted, and the `design_system_detection` section does not.
- [ ] TS-5: spec-writer rendering (FR5) - spec-writer.md states that it writes the received inference result and candidates into the specification documents and adds no inference of its own.
- [ ] TS-6: Templates (FR6) - Both templates have a place for behavior, trouble and candidates not adopted, and make clear that it is omitted for features without a screen.
- [ ] TS-7: No presentation (FR7) - requirements-analyst.md, spec-writer.md and the templates have the rule that presentation is not written except where the request specifies it.
- [ ] TS-8: Four principles (FR8) - designer.md has all four principles, positioned so that they apply before D2, and states the handling of an existing design system and of specification documents without a behavior record.
- [ ] TS-9: Intent record (FR9, NFR3) - The DESIGN.md procedure in designer.md states that the intent decided by the principles is recorded in Decisions.
- [ ] TS-10: D5 check (FR10) - D5 of designer.md has the check against the four principles, and the rule that turns a problem requiring a token change into an Open item remains.
- [ ] TS-11: Preserved contracts (NFR1, NFR2) - The tools of requirements-analyst and designer, the set of `gate_id` values, and the statement that designer returns no question are unchanged.

### Integration Tests

Automated, run by AI.

- [ ] TS-12: Whole test suite (NFR5) - `python3 test/run-tests.py` passes with all existing tests and the added tests.

### E2E Tests
**Existing E2E tests**: None
**Run command**: Not detected

Not applicable.

### Document Review

Reviewed by AI.

- [ ] TS-13: Out-of-scope check (NFR4) - The diff of the changed files contains no change to the order of create-spec and design and no added general design knowledge.
- [ ] TS-14: Effect-check material (FR11, FR12, NFR6) - The manual-verification section of VERIFICATION.md has two request texts with different subjects and steps 1 to 7 of FR11, and the request texts contain no sentence that prompts behavior inference. The procedure is self-contained in disposable working locations, and the section states that the comparison is unperformed and gives the condition for merging. The develop runs and the mockup comparison are not part of this scenario.

### Manual Verification

Performed by the user. Both scenarios are unperformed when this feature
completes, and no AI records them as passed on the user's behalf.

- [ ] TS-15: Blinded comparison (FR11) - Following the procedure, the two requests are given to develop before and after the change and advanced through design, and the two pairs of mockups are compared with the versions hidden. If either version does not get through design, that pair is treated as unperformed.
  - Actor: the user (the develop runs may be performed by an AI the user instructs)
  - Timing: after PR creation, before the merge
- [ ] TS-16: Merge judgment (FR12) - The user judges the two pairs overall and checks the mapping file afterwards. If the user cannot say the changed version is better, including when no difference is felt, the change is not merged.
  - Actor: the user
  - Timing: after TS-15, before the merge

### Edge Cases

| Case | Handling | Requirements |
|------|----------|--------------|
| Feature without a screen | No inference, no candidates, no behavior record | FR1, FR6 |
| Feature with a screen whose design step is recommended as `skipped` | Inference is performed | FR1 |
| A person who does not operate the screen directly | Included in the people involved | FR2 |
| No additional candidate | No question is raised | FR3 |
| Candidates do not fit in one question | Split into several questions | FR3 |
| The request specifies a presentation | Only that specification is written | FR7 |
| An existing design system | designer follows it | FR8 |
| No behavior record in the specification documents | designer continues, judges from the user profile and UI requirements, and records the grounds | FR8 |
| A D5 problem that requires a token change | Becomes an Open item of DESIGN.md | FR10 |
| The judgments on the two pairs differ | The user decides overall; not merged unless the changed version can be said to be better | FR12 |

### Performance Tests

Not applicable.

## Security Considerations

- **Effect check:** The procedure runs develop only in disposable working
  locations and performs neither a push nor PR creation. The mockups for the
  comparison and the mapping file are not committed (NFR6).
- **Authentication, authorization, input validation, data protection, XSS, SQL
  injection, CSRF:** Not applicable.

## Error Handling

### Error Codes

Not applicable.

### Error Flow

Not applicable.

## Performance Optimization

### Performance Goals

Not applicable.

### Optimization Strategies

Not applicable.

### Caching Strategy

Not applicable.

## Success Criteria

At feature completion:

- [ ] AC-1 to AC-10 and AC-12 are satisfied.
- [ ] **AC-11** (NFR5): `python3 test/run-tests.py` passes.
- [ ] TS-1 to TS-14 pass.
- [ ] VERIFICATION.md keeps TS-15 and TS-16 as unperformed manual-verification
  items for the user.

Before the merge, by the user (unperformed when this feature completes):

- [ ] AC-13 and TS-15: the user has compared the mockups.
- [ ] AC-14 and TS-16: the user has judged the changed version to be better.

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

None. Every requirement has `status: ok`.

## Implementation Phases (if applicable)

Not applicable.

## References

- Requirements document: `feature-docs/user-behavior-driven-design/REQUIREMENTS.md`
- Question packet structure: `em-workflow/references/question-packet-schema.md`
- requirements-analyst contract: `em-workflow/references/contracts/analyst-contract.md`
