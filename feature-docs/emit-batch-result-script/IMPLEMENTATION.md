# Implementation Plan: emit-batch-result-script

## Overview
The batch structured result (eight `key: "value"` lines) is produced by a new
script, `em-workflow/scripts/emit-batch-result.py`, instead of being assembled by
hand. The documents keep only the rules the model needs to choose the input
values, and every reference to the removed hand-assembly text moves to the new
owner.

## Technology Stack
- **Language**: Python 3, standard library only (NFR2) — the script and every
  test module.
- **Tests**: standard-library unittest under `tests/`, run with
  `python3 -m unittest discover -s tests` (NFR4).
- **New dependencies**: none (no license to record).

## Layer Structure

| Layer | Owner of | Files |
|---|---|---|
| Emitter | Output layout, key order, quoting, escaping, `detail` normalization and placeholder, the non-terminal lead, every rule (a)-(l) of FR5, the derivation of `state` and `reason` from `stop_point` | `em-workflow/scripts/emit-batch-result.py` |
| Input-rule documents | How the model chooses `stop_point`, `step`, `feature`, `branch`, `pr_url` and writes `detail` / `resume_conditions`; the Stop point coverage table; when the result is emitted; the exit-1 handling | `em-workflow/references/batch-terminal-line.md` (owner), `em-workflow/skills/develop/SKILL.md`, `em-workflow/references/batch-mode.md`, `em-workflow/references/implement-phase.md` (citers) |
| Sibling renderer | Unchanged behaviour; only its citations of the format owner move | `em-workflow/references/merge-result.md`, `em-workflow/scripts/merge-result.py` |
| Tests | Script behaviour (subprocess) and document wiring (text only) | `tests/` |

Dependency direction: documents cite the script and `batch-terminal-line.md`;
the script reads no document at run time (its stop-point mapping is its own
copy, bound to the coverage table by a test).

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|---|---|---|---|
| emit-batch-result command line | Turn one input document into one result | Invocation: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH`, exactly one argument. Exit 0: stdout is exactly the eight result lines, stderr empty. Exit 1: the input breaks a rule of FR5 (a)-(l); stdout empty; stderr exactly one line. Exit 2: argument count is not one; stdout empty; stderr exactly one line beginning `usage: ` that names `INPUT_JSON_PATH`. No other exit status is used for any input. | task0001 (implements); task0002, task0003, task0004 (cite) |
| Exit-1 stderr line | Tell the model which rule failed without leaking input | One line, LF-terminated: `emit-batch-result: rule (<letter>) <field>: <description>`. `<letter>` is one of `a`-`l` (FR5). `<field>` is one of `input`, `stop_point`, `step`, `detail`, `resume_conditions`, `feature`, `branch`, `pr_url`, `output`. `<description>` is fixed English text chosen by the script. The line never holds an input value, a key name taken from the input, or the input path. The 64 KiB rule is always reported as `rule (l) output`. | task0001 (implements); task0002 (documents the handling by rule letter); task0003 (cites) |
| Input document | Carry the seven values from the model to the script | One JSON object with exactly the keys `stop_point`, `step`, `detail`, `resume_conditions`, `feature`, `branch`, `pr_url`, every value a string (FR1). Written with the file-writing tool, never assembled in a shell, at a path under `/tmp` whose file name begins with `em-workflow-batch-result-` and ends with `.json` (outside the integration worktree; `/tmp` is not judged by cross-repo-write-guard, so an unattended run is not denied). Only that path appears on the command line. | task0001 (parses); task0002 (owns the rule text); task0003, task0004 (cite) |
| `stop_point` vocabulary | Select the outcome; `state` and `reason` follow from it | The 14 stop points of the `## Stop point coverage` table give `state` `stopped` and that row's reason code. `completed` (Step C normal completion) gives `completed` / `none`. `once-boundary` (a `--once` phase boundary) and `wait`, `launch`, `wake` (non-terminal turn ends, chosen by the first-match rule of `## Result on a non-terminal turn`) give `phase_done` / `none`. Fixed steps: `completed` needs `retrospect`; `wait` / `launch` / `wake` need `implement`; `verify-rework-cap` needs `verify`; `stop-condition-6`, `step-a-abort` and `step-c-abort` need `no-step`. | task0001 (implements); task0002 (documents); task0003 (`wait`); task0004 (`launch`, `wake`, stop_unreceivable's stop point) |
| Exit-1 handling (FR8) | What the model does when the script exits 1 | When the stderr line names `rule (l)`, the turn emits no result (fail-closed: nothing dropped, nothing truncated; the content stays in the persisted audit sources). For any other rule, the model corrects the input document as the line indicates and runs the script again. Stated in `batch-terminal-line.md`'s `## Result format`. | task0002 (states it); task0003 (cites it) |
| Format owner description | Give citing documents a place to point at | The module docstring of `emit-batch-result.py` states, in prose, the output layout, the quoting and the escaping rule (FR3), so that `scripts/emit-batch-result.py` can be cited as their owner. | task0001 (writes it); task0004 (cites it from merge-result.md and merge-result.py) |
| `batch-terminal-line.md` heading set after the change | Stable section names for every citation | Level-2 headings, in order: `## Purpose` (unchanged), `## Result format` (rewritten: the single emission rule, the invocation, the input document rule, the `stop_point` vocabulary, the exit-1 handling), `## Field values` (model-facing input rules only), `## Stop point coverage` (the 14-row table byte-identical; Precedence, named exceptions, `context_budget_reached`, Fallback, Scope and Catch-all kept), `## Result on a non-terminal turn` (the first-match rule and the turn-end notes; its values table and lead table removed), `## Responsibility boundary` (unchanged). `## Escaping`, `## Stop reason codes` and `## Consumer constraints` no longer exist. | task0002 (implements); task0001 (reads `## Stop point coverage` only); task0003, task0004 (cite `## Result format`, `## Stop point coverage`, `## Result on a non-terminal turn`) |

## Conventions

- **Document tests are text-only.** A test that checks a document never runs,
  imports or stats `emit-batch-result.py`. Tasks run in parallel, so the script
  exists only in task0001's worktree until it merges.
- **Script tests read one section only.** The script's tests may read
  `batch-terminal-line.md`, but only `## Stop point coverage`, whose table stays
  byte-identical. Golden expectations are literal copies of the base examples,
  never read from a section that is being removed.
- **Recorded test IDs keep resolving.** A test module, class or method named by
  any `test-docs/**/*.tests.yaml` record is never deleted or renamed; when its
  subject is removed, its body is retargeted to the post-change contract
  (`tests/test_tests_yaml_id_resolution.py` checks this).
- **TDD for document edits.** The pinning tests are changed first and run
  against the base document to confirm they fail; then the document is edited.
- **Shared test files.** Several test modules check more than one document.
  Each task edits only the assertions about the documents in its own `files`:
  `tests/test_batch_quiet_output_discipline.py` and
  `tests/test_batch_stop_contract.py` (task0002: `batch-terminal-line.md`;
  task0004: `batch-mode.md`), `tests/test_batch_stop_contract_skill_wiring.py`
  (task0003: SKILL.md; task0004: `batch-mode.md`, `implement-phase.md`),
  `tests/test_resume_steps_actor_labels.py` and
  `tests/test_verify_rework_cap_step_value.py` (task0002:
  `batch-terminal-line.md`; task0003: SKILL.md).
- **Literals kept out.** `batch-mode.md` and SKILL.md gain no reason-code
  literal and no `key:`-shaped result line. No new file under `em-workflow/`
  contains a retired result prefix literal (a whole-plugin sweep in
  `tests/test_batch_stop_contract.py` enforces this).
- **Citations.** A section is cited by document path plus its heading in
  backticks, as the existing documents do.
- **No personal data.** No file holds a home-directory absolute path or a
  Notion URL.
- **Version.** The repository bumps plugin versions automatically; no task
  changes a version.

## Cross-task Design Decisions

### D1: The script owns the format; the documents own the input rules
The mechanical rules (key order, quoting, escaping, normalization and
placeholder, value checks, size bound, state and reason derivation, the lead
text) move to the script. The rules the model needs to pick values and write
text stay in the documents (SPEC.md A1). Affects all tasks.

### D2: `## Stop reason codes` is removed
The reason-code set is the coverage table's Reason code column plus the
reserved `context_budget_reached`, which `## Stop point coverage` already
explains. The one model-facing nuance of the removed table — the
`step_needs_intervention` row's missing-value case of `failed_kind` (per
`references/workflow-schema.md`) — moves into the Precedence rule, replacing
its "(see the `step_needs_intervention` row above)" pointer. Tests that read
the removed table rebind to the coverage table. Affects task0002 (and
task0001, whose mapping test reads the coverage table).

### D3: Rebinding split for the existing tests
The behaviours the old modules pinned against the removed sections (escaping
with the 14 adversarial values, normalization and placeholder, consumer
constraints, the reason-code set, the leads) are pinned against the script by
task0001's new module. The old modules (task0002, task0003, task0004) drop or
retarget their checks of removed text, recompute digests of changed sections,
and keep every recorded test ID resolvable.

### D4: Byte compatibility is proven by literal goldens
The expected output of the Result format example and of the representative
samples is copied byte for byte from the base documents and tests into
task0001's module (NFR1). No consumer-side change is made.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| A citing document names a section that task0002 removes | Medium | Medium | The heading set above is fixed; review checks every citation against it |
| A recorded test ID disappears when an old module is trimmed | Medium | High | Recorded-ID convention; the whole suite must show no new failure compared with base_commit |
| Output differs from the hand-assembled bytes on some input | Low | High | Literal goldens (D4) and the adversarial-value table in task0001 |
| The model writes the input document inside the integration worktree or builds it in a shell | Low | Medium | The input document rule (TM-4) is stated in all three documents the model reads |

## Open Questions
- [ ] Rule (h) of FR5 rejects terminal-control code points in the normalized
  `detail`; U+2028 and U+2029 are not terminal-control, so they pass and are
  emitted as escapes. The removed em-workflow-side rule also rejected line
  terminators in `detail`. The plan follows SPEC.md; confirm that this
  relaxation is intended.
