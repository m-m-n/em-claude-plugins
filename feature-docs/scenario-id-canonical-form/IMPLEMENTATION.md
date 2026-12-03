# Implementation Plan: scenario-id-canonical-form

## Overview

`em-workflow/scripts/validate-worker-output.py` reads VERIFICATION.md scenario IDs only from whole ID cells, fails closed when a needed VERIFICATION.md yields no ID on the rework path, and rejects a planner VERIFICATION.md whose ID cells are not exactly the TS-n form. Four rule documents state the same rules. Requirements: `feature-docs/scenario-id-canonical-form/SPEC.md` (FR1 to FR5, NFR1 to NFR5).

Notation used in this plan and its task plans: `TSn(13)` denotes the hyphen-less scenario ID made of `TS` immediately followed by the digits 13, and `TSn(1)b` denotes `TS`, the digit 1 and the letter b with nothing between them. The plan documents never write such IDs literally (NFR5, and the planner's own scenario-ID form check).

## Technology Stack

- **Language**: Python 3, standard library only for every test (NFR3, `test/README.md`).
- **Key libraries**: no new dependency. The validator keeps its existing runtime dependencies; nothing is added, so no license record is needed (`project.license: none`).

## Layer Structure

| Layer | Content | Task |
|-------|---------|------|
| Validator | `em-workflow/scripts/validate-worker-output.py`: read side, rework-index check, scenario-ID form check | task0001 |
| Planner-side rule documents | `em-workflow/skills/plan-writing/SKILL.md` (scenario ID rule), `em-workflow/references/phases/create-plan-phase.md` section 9 | task0002 |
| Rework-side rule documents | `em-workflow/references/rework-task-synthesis.md` Section 12, `em-workflow/references/contracts/rework-planner-contract.md` check 3 | task0003 |
| Tests | validator tests in `tests/test_validate_worker_output.py`; one new document-test module per document task | each task its own |

Dependency direction: the rule documents describe what the validator does; the validator does not read them. Rework-side documents cite the plan-writing skill for the ID cell definition; the plan-writing skill cites nothing in the rework-side documents.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1: ID cell rule | Defines where a scenario ID can come from | See "C1: ID cell rule" below | task0001 (implements), task0002 (owns the wording in SKILL.md), task0003 (cites it) |
| C2: Zero-extraction rule on the rework path | Fail-closed handling of a needed VERIFICATION.md that yields no ID | See "C2: Zero-extraction rule" below | task0001 (implements), task0003 (states it in Section 12, cites it in check 3) |
| C3: ID-cell form check | Rejects a planner VERIFICATION.md whose ID cells are not exactly TS-n | See "C3: ID-cell form check" below | task0001 (implements), task0002 (states it in SKILL.md and section 9) |

### C1: ID cell rule

- **Scenario section**: the text from the heading `### Test Scenarios from SPEC.md` up to the next `## ` or `### ` heading, or to the end of the document, located the same way the validator locates it today.
- **Table row**: a line of that section whose first character other than spaces and tabs is a pipe.
- **Separator row**: a table row in which every cell, trimmed of surrounding whitespace, is non-empty and consists of hyphens with an optional colon at either end.
- **Header row**: the table row on the line directly before a separator row.
- **ID cell**: the first cell of a table row that is neither a header row nor a separator row: the text after the leading pipe up to the next pipe, or to the end of the line when no further pipe follows. Its content is that text trimmed of surrounding whitespace, a trailing carriage return included.
- **Valid ID cell (read side)**: the whole content is exactly one ID in the TS-n form (`TS`, one hyphen, one or more digits) or in the TSn form (`TS` immediately followed by one or more digits), with nothing before or after it. Digits are the digits the existing `_TS_ID_RE` matches. Backticks, bold markers or any other decoration make the cell invalid (SPEC A8).
- **Canonical ID cell (generation side)**: the whole content is exactly one ID in the TS-n form.
- **Nothing else yields an ID**: prose, bullets and cells other than the first never yield an ID. `TS-8-T3`, `TS-1b`, `TS-12abc` and `TSn(1)b` in an ID cell yield nothing.
- **Literal strings**: IDs are compared as literal strings, so `TSn(13)` and `TS-13` stay distinct (unchanged).
- **Excluded text**: the read side keeps its existing exclusion (`_strip_noise`); the generation side keeps the exclusion of the existing scenario-ID form check (line-start fenced blocks, then HTML comments). The ID cell rule is applied to what each side keeps.
- **Unchanged**: `_TS_ID_RE` (pinned as `TS-?\d+`) and `find_hyphenless_scenario_ids` are not changed (SPEC A9); whole-cell matching is a separate matcher.
- **Postcondition**: for any string, cell reading returns without raising (NFR2).

### C2: Zero-extraction rule

- **Trigger**: a VERIFICATION.md (the feature directory's, or the baseline directory's) exists, is read as text, yields no ID under C1, and its set is needed by a judgement. "Needed" is the same notion the existing unreadable-file handling uses: the covered_by_existing judgement that uses the post-change set, the rename confirmation that uses both sets, and the new_scenarios novelty check that uses both sets.
- **Result**: exactly one `rework-index` error per such file, reported once however many IDs needed it. The message names the file path, says whether it is the post-change or the baseline document, and states that none of the ID cells of its scenario table holds a scenario ID in a valid form (TS-n; the TSn form in an existing document).
- **No acceptance and no misleading error**: no covered_by_existing or new_scenarios ID is accepted on the strength of that set, and no "is not a new VERIFICATION.md scenario" error (nor any other per-ID error) is reported against that set.
- **A file that is not needed** gives no error.
- **Unchanged**: an absent baseline VERIFICATION.md is the empty set with no error; an absent post-change VERIFICATION.md keeps its existing handling; an unreadable file keeps its existing error and wording.
- **Code**: `rework-index`, not `scenario-id-form` (SPEC A4): rework-planner output stays outside the `scenario-id-form` check.

### C3: ID-cell form check

- **Scope**: the existing `scenario-id-form` check of a `completed` `implementation-planner` result validated with `--feature-dir`, on the feature directory's VERIFICATION.md only. Task plans get no cell check.
- **Result**: when one or more ID cells (C1) are not canonical, one `scenario-id-form` error for VERIFICATION.md that names the literal trimmed string of every such cell, each once, in sorted order, quoted so that an empty cell is visible. Header rows and separator rows are never reported.
- **Same skip rules as today**: an absent VERIFICATION.md gives nothing; on the correction entry the document is not scanned; a file that fails the read-safety checks gives only the existing single "was not scanned" error.
- **Additive**: the existing hyphen-less error and `find_hyphenless_scenario_ids` are unchanged, so a non-canonical hyphen-less cell gives both errors.
- **Never raises** for any file content.

## Conventions

- **Scenario IDs in edited documents (NFR5)**: text added to a planner-side document holds no hyphen-less scenario ID outside fenced code blocks and HTML comments. A rejected form is illustrated with a hyphenated non-canonical ID such as `TS-8-T3`, or placed inside a fenced block.
- **Document tests**: standard library only; files located relative to the test module's path; anchors on literal headings; phrase assertions on whitespace-normalized text; at least one negative proof per matcher against an in-test sample; no test module imports another (`test/README.md`).
- **Pinned text**: every sentence, digest and structure that an existing test pins in an edited document stays as it is (SPEC FR4). A task adds text; it does not reword pinned text.
- **Suite criterion**: "no new failure in `python3 -m unittest discover -s tests` compared with `base_commit`".
- **Plugin version**: this repository bumps plugin versions through GitHub Actions on push. No task changes `plugin.json` or `.claude-plugin/marketplace.json` (NFR4).

## Cross-task Design Decisions

### D1: One task owns every validator change

`em-workflow/scripts/validate-worker-output.py` and `tests/test_validate_worker_output.py` are both pinned by sha256 in `tests/test_gate_option_vocabulary.py`. Two parallel tasks editing them would each pin their own bytes and leave a pin that matches neither merge result. task0001 therefore holds FR1, FR2, FR3, the regression tests and the pin refresh. New validator tests go into `tests/test_validate_worker_output.py`, whose loader is already one of the bytecode-free load sites checked by `tests/test_bytecode_free_loads_validator.py`; a new module that loads the validator would add an unlisted load site. Affected tasks: task0001.

### D2: The plan-writing skill owns the ID cell definition

The ID cell is a structure of the VERIFICATION.md template, which the plan-writing skill owns. Its scenario ID rule states C1 (definition and the one-ID-per-cell authoring rule). Section 9 of create-plan-phase.md and Section 12 of rework-task-synthesis.md cite that rule by path and the words "scenario ID rule" instead of restating the definition. task0002 and task0003 run in parallel, so task0003 cites the rule without depending on its exact wording. Affected tasks: task0002, task0003.

### D3: Section 12 owns the zero-extraction rule; check 3 cites it

rework-task-synthesis.md Section 12 states C2 at rule level. rework-planner-contract.md check 3 cites Section 12 for it and does not restate it. Affected tasks: task0003 (documents), task0001 (behavior the documents describe).

### D4: Two codes, two paths

The zero-extraction error uses `rework-index` (rework path). The ID-cell form error uses `scenario-id-form` (planner path). Section 9 keeps saying that `rework-planner` output is not checked by `scenario-id-form`. Affected tasks: task0001, task0002, task0003.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Existing tests that pinned substring extraction or exact error counts fail | High | Medium | task0001 updates exactly the tests whose pinned behavior FR1 to FR3 change (SPEC FR5) and names them in its report |
| A new sentence in SKILL.md trips the existing grant matcher of `tests/test_scenario_id_plan_writing_rule.py` | Medium | Medium | task0002 states the matcher's constraint and runs that module |
| A new statement in Section 12 or check 3 breaks a structure pin (bullet count, numbered-item count, word order) | Medium | Medium | task0003 states each pin it must keep |
| Existing feature VERIFICATION.md files elsewhere hold bullet-form scenario lists and now yield no ID on rework | Low | Medium | Fail-closed by design (C2); the error names the ID form, so the cause is visible. Other repositories' data is not changed (NFR1) |

## Open Questions

- [ ] `em-workflow/references/contracts/planner-contract.md` (`## Scenario ID form`) and `em-workflow/agents/implementation-planner.md` (step 5) describe only the hyphen-less rejection. SPEC FR4 does not list them, so they stay unchanged; the ID-cell rejection is stated in the plan-writing skill and section 9, which both cite.
