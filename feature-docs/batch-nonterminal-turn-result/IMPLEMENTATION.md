# Implementation Plan: batch-nonterminal-turn-result

## Overview

In a `--batch` run, the final assistant message of a non-terminal turn
becomes the eight-key structured result with state `phase_done`, replacing
the marker line. The non-terminal turns are stop condition 5's wait,
implement's launch, and the wake that re-enters I.2.a. A develop re-entry
mid-implement reconciles the tasks left `launched` before its turn ends. The
change is confined to four em-workflow reference documents and the tests
that pin them.

## Technology Stack

- **Documents**: Markdown protocol documents under `em-workflow/`: the
  structured-result SSOT, batch mode, the implement phase protocol, and the
  develop skill.
- **Tests**: Python 3 standard library `unittest`, laid out per
  `test/README.md` (`tests/test_*.py`, run by
  `python3 -m unittest discover -s tests`).
- **PyYAML**: used only by task0001's new conformance module. It falls under
  the same named exception that `tests/test_structured_result_conformance.py`
  already holds (NFR6). No other module imports a third-party package.
- **New dependencies**: none, so there is no license to record
  (`project.license` is `none`).

## Layer Structure

| Layer | Documents | Responsibility | Allowed dependency |
|-------|-----------|----------------|--------------------|
| SSOT | `em-workflow/references/batch-terminal-line.md` | Format and values of every structured result, the non-terminal one included | Cites no wiring document for format or values |
| Wiring | `em-workflow/references/batch-mode.md`, `em-workflow/references/implement-phase.md`, `em-workflow/skills/develop/SKILL.md` | When a result is emitted; implement's turn ends and resume reconcile | Cite the SSOT (SC2); never restate its format or values (NFR4) |
| Tests | `tests/` | Pin each document's rules from raw text | Read documents only; no import from another test module |

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| SC1: non-terminal result section | The SSOT section defining a non-terminal turn's final message | **Post:** `batch-terminal-line.md` has a level-2 section whose heading text is exactly `Result on a non-terminal turn`. It sits where `## No result on a wait turn` sits today (after `## Consumer constraints`, before `## Responsibility boundary`), and the old heading no longer exists. The section: (1) names the three points of SC4 and their selection rule; (2) states that such a turn's final assistant message is exactly the eight-key result of `## Result format` and nothing else; (3) fixes its values: state `phase_done`, reason `none`, step by the general step rule, a non-empty detail led by the point's fixed lead, and feature / branch / pr_url / resume_conditions by the existing derivations; (4) states that the detail rules and the confidentiality rules apply unchanged. **Pre:** no other sentence of the SSOT says a non-terminal turn emits no result or that another document owns what it emits. | task0001 implements; task0002, task0003, task0004 cite |
| SC2: citation form | How a wiring site points at SC1 | **Post:** every wiring site that states a non-terminal turn's final message names the SSOT path together with the heading citation `## Result on a non-terminal turn`, and states that the message is that result and nothing else. The path is bare `references/batch-terminal-line.md` in `batch-mode.md` and `implement-phase.md`, and `${CLAUDE_PLUGIN_ROOT}/references/batch-terminal-line.md` in `SKILL.md`. Tests of a wiring task check only their own document's citation, never the SSOT's heading. | task0002, task0003, task0004 |
| SC3: forbidden literals | What the wiring documents never contain | **Post:** `batch-mode.md`, `implement-phase.md` and `SKILL.md` contain none of the following: `phase_done`; any reason code of the SSOT, the reserved and catch-all codes included; `no-step`; the `state=`, `step=` and `reason=` shapes; all eight key tokens together; `EM_WORKFLOW_TERMINAL:`; `EM_WORKFLOW_PROGRESS:`. `batch-mode.md` keeps its existing key-shaped-citation ban. `EM_WORKFLOW_PROGRESS:` occurs in no file under `em-workflow/`. | task0002 (owns the `em-workflow/`-wide sweep), task0003, task0004 |
| SC4: non-terminal points | The closed point vocabulary and which point a turn end takes | **Post:** the points are `wait`, `launch` and `wake`, and each turn end takes exactly one. `wake`: a wake turn whose I.2.b step 5 re-enters I.2.a and ends the turn. `launch`: any other turn that ends at I.2.a's turn end, including an entry from Step I.1 such as the resume entry. `wait`: any other stop-condition-5 wait turn end, for example the drain after a `failed`. The wake whose step 5 proceeds to Step I.3 does not end the turn and takes no point. | task0001 defines in SC1; task0003, task0004 rely on it when naming the turns |
| SC5: preserved SSOT text | Text other modules read from the SSOT | **Post:** `## Purpose`, `## Result format`, `## Escaping` and `## Responsibility boundary` are byte-identical. The `state` bullet's first sentence stays exactly "`state` — the run's terminal outcome: `completed`, `stopped`, or `phase_done`." The `state` bullet keeps "re-launches the same feature", "`feature` value as the path argument", "does not pass the task description again", "`reason` `none`", "non-empty `detail`" and "eight-key structured result". The `step` and `reason` bullets, `## Stop reason codes` and the coverage table rows are unchanged. | task0001 keeps; every task's suite run relies on it |

## Conventions

- **Test authoring**:
  - Use the standard library `unittest`, re-declare constants locally, and
    import nothing from another test module.
  - Every new or retargeted matcher carries a negative proof over a forged
    document, and a non-vacuity guard. Build the forged document from the
    real pre-change wording where the SPEC asks for it.
  - Prose assertions compare whitespace-normalized text, and byte-identity
    assertions compare raw text. One assertion never mixes the two.
- **Updating existing pinned modules**:
  - Update in place, keep each module's negative-proof / non-vacuity pairs,
    and add a docstring addendum naming this feature and the task.
  - Recompute a pinned digest of an edited region from the new text. Never
    delete it.
- **Cross-task safety in tests**: a test never asserts content of a document
  another task edits, because that task may not be merged in the worktree. A
  wiring task asserts its own citation of SC1, not that SC1 exists.
- **Scope**: loop-develop and claude-batch are not written (NFR5).
  Interactive-mode output is unchanged (NFR3).
- **Regression floor**: an Acceptance Criterion that requires the whole suite
  is stated as no new failure compared with `base_commit`.

## Cross-task Design Decisions

### D1: Reuse `phase_done`

The non-terminal result uses the existing state `phase_done` and reason
`none`. No state value and no reason code is added (NFR2). The consumer's
existing `phase_done` behaviour, re-launching the same feature, is what a
truncated non-terminal turn needs. Affects all tasks.

### D2: `## Result format` stays byte-identical

Existing tests pin `## Result format` byte for byte, and it speaks of "a
terminal batch turn". SC1 cites `## Result format` to state that the
non-terminal turn uses that format; `## Result format` itself is not edited.
Affects task0001.

### D3: Heading text and position of SC1

SC1 fixes the heading text for two reasons. The three wiring tasks can cite
it in parallel. The heading lists pinned in several test modules change in
one place (task0001). Affects all tasks.

### D4: Point selection

Stop condition 5's form (a) and implement's launch and wake turns describe
the same turn end from two documents. SC4 settles which point that turn end
takes. Only the SSOT names points; the wiring documents name turns. Affects
task0001, task0003, task0004.

### D5: Region ownership in shared test modules

- `tests/test_batch_quiet_output_discipline.py`:
  - task0001 owns the heading-list constant and the class that reads
    `batch-terminal-line.md`.
  - task0002 owns everything that reads `batch-mode.md`.
  - The module-level constant holding the old marker prefix stays defined,
    because both regions use it.
- `tests/test_batch_stop_contract_skill_wiring.py`:
  - task0002 owns the classes that read `batch-mode.md`.
  - task0004 owns the classes that read `SKILL.md`.

Affects task0001, task0002, task0004.

### D6: Placement of the resume reconcile (FR5)

- The resume reconcile is one new labelled paragraph in I.2.a. It applies to
  the entry into I.2.a from Step I.1, before selection.
- It cites I.2.b step 1 as written and restates none of it. I.2.b step 1
  and I.2.c are not edited.
- The Resume paragraph under 'Supporting cast' cites the new paragraph.

Affects task0003.

### D7: The marker line is retired

The marker line is removed outright, with no compatibility period and no
dual emission. Affects task0002, task0003, task0004.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A test outside a task's files pins wording the task edits | Medium | Medium | Each task plan lists the pinned modules found; the implementer runs the whole suite and reports any other module as a deviation |
| The heading cited by the wiring documents drifts from the SSOT heading | Low | Medium | SC1 / SC2 fix the literal; verify runs IC-1 (VERIFICATION.md) |
| Region digests over edited text (the SKILL.md stop-condition block) | Known | Low | task0004 recomputes the pinned digest |
| The resume reconcile stops or fails a live implementer | Low | High | TM-2 (THREAT-MODEL.md) |
| Audit items carried by the new emission points relay a secret | Low | High | TM-1 (THREAT-MODEL.md) |

## Open Questions

- [ ] FR5 changes the I.2.a protocol in both modes. NFR3 is read as
      covering interactive output only, not the reconcile that now runs on a
      resume entry. Interactive mode emits neither a structured result nor a
      marker line.
- [ ] NFR5 has no test scenario. IC-2 (VERIFICATION.md) verifies it.
