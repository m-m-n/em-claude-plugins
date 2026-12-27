---
name: plan-writing
description: 実装計画・タスク分割の執筆規則（em-workflow implementation-planner 静的プリロード用）。コード禁止規則、薄い IMPLEMENTATION.md と VERIFICATION.md のテンプレート、タスク分割規則（worktree 独立性 / files 予測 / インターフェース契約）、complexity・domains の判定基準、保存前セルフチェックリストを定義します。
user-invocable: false
---

# Plan Writing Guide (em-workflow planner preload)

## Absolute Rule: No Concrete Code

**Plans describe WHAT to build and contracts, NEVER HOW to code it.**

Allowed: function signatures with pre/postconditions, diagram-convertible
numbered flows, behavioral condition descriptions ("if X then Y behavior"),
component responsibility tables.

Not allowed: language-specific code blocks, specific library/API calls
(`filepath.Base`, `tea.Cmd`, `Channel<Vec<u8>>`, ...), copy-paste-ready
snippets, struct/enum definitions, exhaustive step-by-step implementation
order.

## IMPLEMENTATION.md (thin, cross-task ONLY)

Contains ONLY decisions that two or more tasks share. Per-task content
belongs in tasks/taskNNNN.md — if a section applies to a single task, move it
there.

```markdown
# Implementation Plan: {Feature Name}

## Overview
{1-2 sentences}

## Technology Stack
- **Language / Framework / Key libraries**: {name - purpose}

## Layer Structure
{layers, their responsibilities, allowed dependency directions}

## Shared Components
| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|

## Conventions
{naming, error-handling policy, logging policy — cross-task rules only}

## Cross-task Design Decisions
{decision, rationale, affected tasks — one subsection per decision}

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|

## Open Questions
- [ ] {item}
```

## Task decomposition rules

1. **Worktree independence**: each task must be implementable from its own
   task plan + IMPLEMENTATION.md alone, inside an isolated worktree. A task
   plan never references a sibling task plan.
2. **Size**: a task is one implementer session's worth of coherent work
   (roughly: one component, one endpoint group, one UI area). Split anything
   whose Acceptance Criteria exceed ~7 items.
3. **`files` prediction is a contract**: list every file the task should
   create or modify. Review scoping and deviation tracking depend on it —
   when unsure whether a task touches a file, INCLUDE it.
   Search the tests for ones that pin the wording or a hash (such as a
   sha256) of a document the task edits, and list those tests in `files`.
4. **Interface contracts instead of sequencing**: ALL tasks are implemented
   fully in parallel — there is no ordering mechanism between tasks. When one
   task's code uses a component another task builds, pin that component's
   contract (signature, pre/postconditions) in IMPLEMENTATION.md Shared
   Components so both sides implement against the contract independently.
   File overlap between tasks is allowed — merge conflicts are resolved by
   the implementer's parent-side-adoption protocol. Integration mismatches
   surface in the review/verify phases and are resolved as new tasks.
5. **Acceptance Criteria**: mandatory, objectively verifiable, test-
   translatable. They are the implementer's TDD contract ("テスト通過 =
   タスク完了").
   When an AC requires a whole test suite to pass, state it as "no new
   failure compared with base_commit", not as "every test passes".
6. Use `${CLAUDE_PLUGIN_ROOT}/references/templates/task-plan.md` verbatim as
   the structure.
7. **Integration wiring must have an owner**: when a consumer task is
   permitted to compile against a clearly-marked placeholder for a component
   another task builds, exactly one task's plan (or a dedicated integration
   task) must own replacing that placeholder with the real wiring, stated in
   its Acceptance Criteria.

## Plugin Version Handling

Rules for the `version` of the plugins a plan touches. They apply to
implementation-planner (create-plan) and rework-planner alike. This section is
the single owner of the rule text; other documents cite it by path plus this
heading and never restate it.

### Definitions

- **Exempt repository**: `.github/workflows/plugin-version-bump.yml` exists at
  the repository root. **Non-exempt repository**: it does not.
- **Under a plugin**: under a directory that contains
  `.claude-plugin/plugin.json`.
- **Greater**: strictly greater, by per-component numeric comparison of the
  dotted version.

### Input

The planner takes the exemption state and the plugin locations from the
dispatch's `plugin_versioning` value (contract:
`em-workflow/references/contracts/planner-contract.md`, heading
`plugin_versioning (dispatch-resolved value)`). The planner never discovers
them itself: it does not look for the workflow file and does not scan for
plugin directories.

### Non-exempt repositories

plugin-version-guard checks each commit, so every plugin-changing commit
carries its own bump.

- Every commit that changes a file under a plugin bumps the patch component of
  that plugin's `plugin.json` version in the same commit.
- When the root `.claude-plugin/marketplace.json` has an entry of the same name
  that carries a version, that entry is set to the same value in that same
  commit.
- When one task makes several such commits, the version advances on each such
  commit.
- The bumped value is strictly greater (per-component numeric comparison, see
  Definitions) than the value at the immediately preceding HEAD.
- Outside this rule: a plugin newly added by the change (no `plugin.json` at
  base) and a marketplace entry without a version are neither bumped nor
  aligned.
- Files rule: a task whose files fall under a plugin lists that plugin's
  `plugin.json` among its files, and also `.claude-plugin/marketplace.json`
  when that plugin's marketplace entry carries a version
  (`marketplace_versioned` is true in the `plugin_versioning` value).
- Carriage: every task plan whose files fall under a plugin states the
  per-commit instruction for that plugin itself, so a task plan read on its
  own, a rework task plan included, is consistent with the guard.
  IMPLEMENTATION.md alone is not enough.
- Plans must not state or imply that the version stays unchanged on a
  plugin-changing commit. Prohibited instructions include "only the first task
  bumps the version" and "subsequent tasks / rework tasks do not bump the
  version".
- Commits made while resolving a merge conflict follow the parent-side
  adoption protocol in `em-workflow/skills/worktree-task-workflow/SKILL.md`;
  this section does not restate it.

### Exempt repositories

Plans instruct no version change for any task: not in IMPLEMENTATION.md, not in
a task plan, not in an Acceptance Criterion. Only when a minor or major bump is
intended does the plan name where to bump (the plugin's `plugin.json` and the
same-named marketplace entry), and it never names a concrete value.

## complexity criteria (low / medium / high)

- **low**: localized change in one or few files following an existing
  pattern; no new component; no contract changes; obvious test approach.
- **medium**: new component, or changes spanning multiple components; changes
  an internal contract with all callers updated inside the task; requires
  design choices within an established architecture.
- **high**: ANY of — touches concurrency, transactions, or a security
  boundary; changes a public/external contract or data schema (migration
  needed); introduces a new architectural element or crosses layers in a new
  way; failure modes are subtle (partial failure, retries, ordering).

When in doubt between two levels, pick the higher one (complexity drives the
review floor and codex cross-validation — under-rating weakens review).

## domains criteria (assign every value that materially applies)

**Vocabulary SSOT**: `references/review-rules.yaml`, not this list. The
descriptions below are judgment CRITERIA for assigning domains to a task;
the set of valid domain values itself lives only in `review-rules.yaml`.
When the two disagree on the value set, `review-rules.yaml` wins.

- `auth` — authentication/authorization logic, sessions, tokens, permissions.
- `input-handling` — parsing/validating external input (user, API, file).
- `data-persistence` — DB schema/queries, storage formats, migrations.
- `external-io` — network calls, third-party APIs, file-system side effects.
- `concurrency` — goroutines/threads/async orchestration, locks, shared state.
- `api-contract` — public API shapes, status codes, exported interfaces.
- `ui` — rendered UI, styling, user-facing interaction flows.
- `config-infra` — build/CI/deploy config, environment wiring, tooling.

## Threat Modeling (STRIDE)

Every create-plan run performs a STRIDE threat-modeling pass and writes
`feature-docs/{feature}/THREAT-MODEL.md` from
`references/templates/threat-model.md`. The pass runs for every feature and
every tier — nothing about the tier, complexity or domains can skip it.

### Finding trust boundaries

A trust boundary exists wherever data or control crosses between parties of
different trust: user or external input, an external service, a file from
outside the project, another process, untrusted text interpolated into an
LLM prompt, or a privilege change. Each boundary found becomes one `TB-n`
subsection in THREAT-MODEL.md.

Every `TB-n` names, on its `Supplied by:` line, who supplies the input that
crosses it. Who is not counted as an attacker follows the attacker-input
condition in the `## Severity` section of `references/review-protocol.md`. A
party that can commit to the repository is excluded only where that condition
excludes it; a path by which its attack reaches beyond its own privileges is
not excluded. Whether a file that only such a party or the local user can write
is a trust boundary follows the same condition; a file through which an attack
gets beyond the writer's own privileges is not excluded. This covers a process
restricted by a permission system, a sandbox or a guard hook whose attack gets
past that restriction.

### Picking applicable STRIDE categories

For each trust boundary, ask which of the six STRIDE categories (Spoofing,
Tampering, Repudiation, Information disclosure, Denial of service,
Elevation of privilege) realistically applies given what crosses that
boundary and how. A category that does not realistically apply gets no
row — never a filler row for completeness.

### Depth: the four domains deepen, never skip

The domains `auth`, `input-handling`, `external-io` and `data-persistence`
deepen the analysis of the boundaries they touch (more careful boundary
identification, more categories considered); they never skip or condition
whether the pass runs at all — the pass itself is unconditional for every
feature and every tier.

After task decomposition assigns domains to tasks, re-check consistency: a
task declaring one of these four domains whose files appear in no
`Boundary files` line either gets a boundary added to THREAT-MODEL.md, or
the omission is explained in THREAT-MODEL.md's `## Rationale`.

### No invention, proportionality (NFR1)

A mitigation exists only for a threat actually recorded in a `TB-n` table;
generic hardening is never invented without a recorded threat behind it.
Document length follows the real threats found: a feature with no trust
boundary or no applicable threat gets the short form (a few lines), never
padded to look thorough.

### Role split with SPEC.md (FR10)

SPEC.md's `## Security Considerations` states what is protected;
THREAT-MODEL.md states how it can be broken and how the design prevents
it. A threat cites the SPEC.md / REQUIREMENTS.md requirement IDs it
relates to instead of copying their text.

### Per-tier mitigation reflection

Each `TM-n` is the literal link between THREAT-MODEL.md, the task
Acceptance Criteria, VERIFICATION.md and review findings.

| Verdict / tier | Acceptance side | Verification side |
|----------------|-----------------|--------------------|
| `threats-identified`, full or reduced | At least one AC in the implementing task plan names the `TM-n` and states the observable protective behavior | One item in VERIFICATION.md's Performance / Security Verification section keyed by the `TM-n` |
| `threats-identified`, minimal | One line appended to TASK.md's Expected Result keyed by the `TM-n` (TASK.md is both the AC and the verify criterion) | Same line |
| `no-trust-boundary` / `no-applicable-threat` | Nothing | Nothing (no TASK.md write) |

## VERIFICATION.md Template (feature-wide)

```markdown
# Verification Document: {Feature Name}

## Overview
**Feature**: {name} / **SPEC.md**: `{path}` / **IMPLEMENTATION.md**: `{path}`

## Build Verification
- Command: {from workflow.yaml project.components}
- Expected: exit code 0, no errors

## Test Verification
- Command: {from workflow.yaml}
- Coverage target: minimum {X}%, target {Y}%

### Test Scenarios from SPEC.md
| ID | Scenario | Expected Result | Test Type |
|----|----------|-----------------|-----------|
| TS-N | {scenario} | {outcome} | Unit/Integration/Visual comparison |

## Code Quality Verification
- Format: {command} / Static analysis: {command}

## SPEC.md Compliance
### Success Criteria
| ID | Criterion | How to Verify |
|----|-----------|---------------|

### Functional Requirements Coverage
Requirement IDs are hyphen-less (`FR1`, `NFR2`) and must string-match the
workflow.yaml `requirements` keys and the SPEC.md numbering exactly —
traceability checks compare these as literal strings.
| Requirement | Tasks | Verification |
|-------------|-------|--------------|
| FR1 | task000N, ... | {method} |

## Mockup Comparison
{omit this section when there is no comparison item}

### TS-N
- Mockup: {mockup file}
- Screen images:
  - {screen image path}: {state it shows}
- Written by: {component} / {command field}
- Allowed differences (or the word none):
  - {difference}: {requirement of SPEC.md or decision in DESIGN.md}

## E2E Testing
{project E2E framework if any; otherwise omit}
- [ ] {automatable scenario}

## Manual Testing (E2E Not Possible)
- [ ] {human-judgment scenario}
- [ ] {mockup file}: compare by eye, because {reason the screen cannot be captured}

## Performance / Security Verification (if applicable)
- {requirement}: {threshold / check}
- {TM-n}: {mitigation} — {how it is checked}

## Verification Summary
| Category | Items | Automated | E2E | Manual |
|----------|-------|-----------|-----|--------|
```

Scenario IDs follow one rule, which stays outside the template block:

- New VERIFICATION.md files and new task plans (`tasks/*.md`) use the TS-n
  form only: `TS`, a hyphen, one or more digits.
- The TSn form — `TS` immediately followed by one or more digits, no hyphen —
  is a valid scenario ID only when an existing document is read.
  `em-workflow/scripts/validate-worker-output.py` recognizes both forms when
  it extracts scenario IDs.
- A new VERIFICATION.md or task plan contains no hyphen-less ID anywhere
  outside fenced code blocks and HTML comments, not only in the scenario
  table. An implementation-planner result that breaks this is rejected by the
  scenario-ID form check of `em-workflow/scripts/validate-worker-output.py`.
- When SPEC.md uses the hyphen-less form (a feature created before this
  rule), the new VERIFICATION.md uses the same numbers in the TS-n form, and
  SPEC.md is not rewritten.
- These two are the only scenario ID forms.
- Scenario IDs are compared as literal strings, so `TS13` and `TS-13` are
  distinct IDs.
- The ID cell is the first cell of a row of a table under the
  `### Test Scenarios from SPEC.md` heading. The header row (the row directly
  before the separator row) and the separator row are not ID cells. A cell is
  judged on its whole content, trimmed of surrounding whitespace.
- The ID cell of each scenario row holds exactly one scenario ID and nothing
  else: no failed-item suffix (as in `TS-8-T3`), no letter suffix (as in
  `TS-1b`), no second ID and no decoration such as backticks or bold.
- `em-workflow/scripts/validate-worker-output.py` takes scenario IDs only from
  whole ID cells; prose, bullets and other cells never yield a scenario ID.
- An implementation-planner result whose VERIFICATION.md has an ID cell whose
  whole content is not exactly one ID in the TS-n form is rejected by the
  scenario-ID form check (`scenario-id-form`), and the error names the cell.

## Mockup Comparison Rules

These rules apply when the design step is `completed`. Each screen that has a
mockup is either captured and compared by a comparison item, or left to a
person as a human check line. This section owns the format of both and of the
screen image path; other documents cite it and do not restate it.

- **Capturable screen.** A screen can be captured when a command of
  `project.components` runs a test that writes a PNG image of the screen to a
  screen image path. For Web, the test runs in a browser. For Android, it is a
  connected device test, which `em-workflow/scripts/run-connected-e2e.py` runs
  on the emulator it starts. A test that this plan adds to such a command
  counts.
- **Missing image output.** When no test writes the image yet, the plan gives
  the image output to a task, in its `files` and acceptance criteria.
- **Excluded screens.** The tests that write the images use a local build and
  test data only. A screen that needs a physical device, a real login or a real
  external service cannot be captured.
- **Screen image path.** The path is relative to the root of the integration
  worktree, is inside it, and is ignored by git. The approved command writes
  the image on every run.
- **Comparison item.** One row of the scenario table with a TS-n ID and the
  test type `Visual comparison`, mapped to the requirements of the screen, and
  one entry with the same ID in the section `## Mockup Comparison`. The entry
  holds four things: the mockup file; each screen image path with the state it
  shows; the component and command field that write the images; and the allowed
  differences, each with its source, or the word none.
- **Source of an allowed difference.** The source is a requirement of SPEC.md
  or a decision in DESIGN.md. A difference without such a source is not listed.
- **Human check line.** A screen that cannot be captured is one checklist line
  in the section `## Manual Testing (E2E Not Possible)` with the mockup file
  and the reason, and it has no comparison item. A line that the verify phase
  adds to that section also starts with the TS-n ID of the item.

## Report Artifact Names

A report artifact is a file whose name matches the rule below. The rule is
checked mechanically by `em-workflow/scripts/validate-worker-output.py`, which
holds the same regex as `REPORT_ARTIFACT_NAME_RE` and rejects a new file with
such a name in a workflow patch (error code `report-name-new-file`).

- The name is judged on the final path segment only. The regex
  `/^(REPORT|SUMMARY|FINDINGS|ANALYSIS).*\.md$/i` decides. Case is ignored.
  Directory names are not judged.
- A file with a matching name that does not exist at the base commit is not an
  artifact of any task's `files`, a task body, an acceptance criterion or
  VERIFICATION.md.
- A report artifact takes a name that does not match.
- A plan holds no step that writes under another name and then renames.
- A task that updates a matching-name file that exists at the base commit
  states in its body that the update is made with Edit.

## Feature-docs Files

No task's `files` holds a feature-docs path. This section is the single owner
of that rule; other documents cite it by path plus this heading and never
restate it.

- **Predicate.** A feature-docs path is a path whose first segment is exactly
  `feature-docs` once the validator's `path_segments` normalization is
  applied: `\` is read as `/`, and empty and `.` segments are dropped. So
  `feature-docs\notes\a.md`, `./feature-docs/notes/a.md` and
  `feature-docs//notes/a.md` are feature-docs paths, and
  `feature-docs-old/a.md` is not.
- **Same normalization as the rework rule.** The Feature-docs files rule of
  `references/rework-task-synthesis.md` uses the same normalization. It is
  cited here and not restated as a second rule.
- **Covered.** The own feature's `feature-docs/{feature}/`, other features'
  directories and `feature-docs/LESSONS.md` are all covered. A task's `plan`
  value is outside the rule: only `files` is checked.
- **Other features' documents.** When the plan needs another feature's
  document changed, the planner makes that change itself through the route in
  `references/contracts/planner-contract.md`, `## Other-feature documents`,
  never through a task.
- **Mechanical check.** `scripts/validate-worker-output.py` rejects a
  violating entry of a `replace_planning` patch with the code
  `plan-task-feature-docs`.

## Pre-Save Self-Verification Checklist (MANDATORY)

- [ ] Each screen with a mockup has either a comparison item or a human check
      line with a reason (`## Mockup Comparison Rules`).
- [ ] No language-specific code blocks, library API calls, or snippets
      anywhere (IMPLEMENTATION.md AND every task plan).
- [ ] IMPLEMENTATION.md contains only cross-task content.
- [ ] Every task: files / skills / domains / complexity /
      requirements all present in workflow.yaml.
- [ ] Every cross-task component use has its contract pinned in
      IMPLEMENTATION.md Shared Components.
- [ ] Every task plan has non-empty, verifiable Acceptance Criteria.
- [ ] Every test that pins the wording or a hash of an edited document is
      in that task's files.
- [ ] Every FR/NFR maps to ≥ 1 task and ≥ 1 test (or is flagged as a gap).
- [ ] skills values exist in impl-skills.yaml; domains values in the 8-value
      vocabulary; complexity in {low, medium, high}.
- [ ] THREAT-MODEL.md is written with exactly one verdict.
- [ ] Every `TM-n` appears in at least one task AC and in VERIFICATION.md
      (full / reduced) or in TASK.md's Expected Result (minimal).
- [ ] No mitigation exists without a recorded threat.
- [ ] Non-exempt repository: every task whose files fall under a plugin lists
      that plugin's `plugin.json` (and `.claude-plugin/marketplace.json` when
      `marketplace_versioned` is true) among its files and carries the
      per-commit version instruction itself (Plugin Version Handling).
- [ ] No plan text contains an instruction that keeps the version unchanged on
      a plugin-changing commit, rework task plans included.
- [ ] Exempt repository: no plan text instructs a version change and none
      contains a concrete version value; a minor or major bump names only
      where to bump.
- [ ] New VERIFICATION.md and every task plan use only TS-n scenario
      IDs, with no hyphen-less ID outside fenced code blocks and HTML
      comments.
- [ ] No new file with a name matching `## Report Artifact Names` is an
      artifact of any task's files, task body, acceptance criterion or
      VERIFICATION.md, and a task updating an existing one states that the
      update is made with Edit.
- [ ] No task's `files` holds a feature-docs path (`## Feature-docs Files`).
