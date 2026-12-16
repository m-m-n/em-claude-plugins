# Implementation Plan: tier-verify-retrospect-scripts

## Overview
The fixed-procedure parts of develop's tier decision and upgrade, verify
recording and retrospect collection move into three scripts
(`em-workflow/scripts/tier.py`, `em-workflow/scripts/verify-record.py`,
`em-workflow/scripts/collect-retrospect.py`). The four sections of
`em-workflow/skills/develop/SKILL.md` call them and keep only the jev / agy /
codex invocation and the model's judgements.

## Technology Stack
- **Language**: Python 3 - all three scripts and their tests.
- **Libraries**: Python standard library; PyYAML, safe load only (already a
  runtime dependency of em-workflow).
- **New dependencies**: none, so no new license to record.
- **Tests**: unittest, standard library only, run by
  `python3 -m unittest discover -s tests`.

## Layer Structure
| Layer | Responsibility | May depend on |
|-------|----------------|---------------|
| Orchestrator procedure (`skills/develop/SKILL.md`, `references/*.md`) | Runs jev / agy / codex, makes every judgement, writes scratch input files, runs the scripts, applies a returned write_set, commits with `commit-docs.sh` | The script contracts below |
| Scripts (`scripts/tier.py`, `scripts/verify-record.py`, `scripts/collect-retrospect.py`) | Deterministic checking, deciding and writing; no model inference (NFR6) | `references/tier-rules.yaml`, the cap constants of `scripts/next-action.py`, the detection of `hooks/doc-redaction-guard.py` |
| Feature documents (`feature-docs/{feature}/...`) | Data only | - |

Scripts never call back into the model and never run git. The documents cite
the scripts and never restate a rule a script enforces.

## Shared Components

| Component | Responsibility | Contract | Used by tasks |
|-----------|----------------|----------|---------------|
| `tier.py decide` | Raw tool output to a tier decision; writes nothing | SC-1 | task0001 (builds), task0004 |
| `tier.py record` | Reuse check and `phase-state/tier.yaml` write | SC-2 | task0001 (builds), task0004, task0008 (hardens the reuse read) |
| `tier.py upgrade` | Ordered write_set for a tier upgrade; writes nothing | SC-3 | task0001 (builds), task0005 |
| `tier.py upgrade-complete` | `phase-state/tier-upgrade.yaml` write | SC-4 | task0001 (builds), task0005, task0008 (hardens the workflow.yaml read) |
| `verify-record.py` | One write of the verify result and the batch counters; read-only cap check | SC-5 | task0002 (builds), task0006, task0009 (adds the read-only form and its SKILL.md use) |
| Feature-file reads of `tier.py` | Existing files of the feature directory read without following links | SC-11 | task0008 |
| `collect-retrospect.py` | `retrospect.yaml` skeleton | SC-6 | task0003 (builds), task0007 |
| Error output and exit status | Same failure surface for all scripts | SC-7 | task0001, task0002, task0003, task0004, task0005, task0006, task0007 |
| Doc-redaction check | Refuses forbidden content in script writes (THREAT-MODEL.md TM-1) | SC-8 | task0001, task0002, task0003, task0004, task0006, task0007 |
| Common formats | ID token, timestamps, scratch files | SC-9 | all tasks |
| Cap constants | One definition of the verify caps (NFR5) | SC-10 | task0002, task0006 |

### SC-1: `tier.py decide`

Arguments (long options only):

| Option | Required | Meaning |
|--------|----------|---------|
| `--description-status N` | yes | Exit status of the `description_only` judgement call |
| `--description-output FILE` | no | That call's output file |
| `--pre-survey-status N` | yes | Exit status of the pre-survey harness entry that answered, or of the last entry tried when none answered |
| `--pre-survey-output FILE` | no | That entry's output file |
| `--final-status N`, `--final-output FILE` | both or neither | The final (`description_plus_code`) judgement call; given only on the second decide call |
| `--rules PATH` | no | Rule table; default is this plugin's `references/tier-rules.yaml` |

Preconditions: each N is a non-negative decimal integer. The final call is
given only when the first decide call returned `need_final_call`; given in
any other case it is an argument error.

Reading an output file: when the last non-empty line has the harness form
`[exited with code N]`, that line is dropped. A missing or unreadable file
makes that call unusable.

Usability:
- Judgement call: status 0, the output parses as a JSON object, and its
  `answers` member is an object with exactly one member whose value is an
  object. That value is the call's score object.
- Pre-survey: status 0, the output parses as a JSON object, and every name in
  the rule table's `codex_output_schema.fields` and every key of
  `codex_output_schema.fact_fields` is present. When the rule table cannot be
  loaded, the pre-survey is unusable.

Outcome, first match wins:
1. `no_work`: the pre-survey is usable and its `work_still_required` is the
   boolean false, whatever the judgement call returned.
2. `need_final_call`: the description call and the pre-survey are both usable
   and no final call is given.
3. `decided`: the existing evaluator decides from `jev_available` (the
   description call is usable, and the final call is usable when given),
   `codex_available` (the pre-survey is usable) and `final_score` (the final
   call's score object when usable). The `decided_by` vocabulary, the
   fail-safe to `full`, the non-finite guard and the probability validation
   are unchanged.

Output: exit 0 and one JSON object on stdout, for any content of the output
files.

| Member | `no_work` | `need_final_call` | `decided` |
|--------|-----------|-------------------|-----------|
| `outcome` | `no_work` | `need_final_call` | `decided` |
| `tier`, `decided_by`, `reason` | null | null | The evaluator's values |
| `jev_available`, `codex_available` | Booleans as judged above | same | same |
| `bases` | One `{basis, score, observed_at}` per usable judgement call, `description_only` first, then `description_plus_code` | same | same |
| `pre_survey_estimate` | The pre-survey object when usable, else null | same | same |
| `decided_at` | null | null | Decision time |

`observed_at` is the output file's modification time. No non-finite number
token appears in stdout. A reason for an unloadable rule table names the rule
table, not its path. decide writes no file.

### SC-2: `tier.py record`

Arguments: `--feature-dir DIR` (required; the absolute
`feature-docs/{feature}` directory inside the integration worktree) and
`--decision FILE` (optional; a file holding SC-1's stdout unchanged). The
target is `DIR/phase-state/tier.yaml`.

| State | Behavior | stdout |
|-------|----------|--------|
| `tier.yaml` exists with `schema_version` 1 or 2 | No write, no rewrite, decision not read | `{written: false, tier, record}` with the existing content |
| `tier.yaml` exists but is unparseable or has another `schema_version` | Error, no write | empty |
| No `tier.yaml`, no `--decision` (reuse check) | No write | `{written: false, tier: null, record: null}` |
| No `tier.yaml`, decision outcome `no_work` | No write | `{written: false, tier: null, record: null}` |
| No `tier.yaml`, decision outcome `need_final_call`, or a decision not in SC-1's shape | Error, no write | empty |
| No `tier.yaml`, decision outcome `decided` | Writes the record below, creating missing directories | `{written: true, tier, record}` |

The written record follows `references/phase-state.md` "tier decision
persistence": `schema_version` 2; `feature` (last segment of DIR); `tier`;
`bases` (verbatim from the decision, key kept when empty);
`pre_survey_estimate` (only when non-null); `decided_at` (from the decision);
`fallback_reason` = the `decided_by` value, a colon and a space, then the
reason text, present only when `decided_by` does not start with
`threshold_rows:`. The SC-8 check runs before the write.

Reading an existing `tier.yaml` (the first two rows above): the file is opened
through SC-11. A `phase-state` or `tier.yaml` that is a symbolic link or not
of the expected type is `record-invalid`. Before the record is rendered, it is
walked once with every reference to a shared YAML value counted separately,
stopping at the first limit exceeded: at most 10000 nodes, 1000000 string
characters (keys included) and 32 levels of nesting; a recursive alias is
invalid. The record's `feature` must equal the current feature name. Any of
these is `record-invalid`.

### SC-3: `tier.py upgrade`

Arguments: `--workflow FILE`, `--trigger review|verify`, `--origin-id ID`
(SC-9 token), `--recorded-at-commit SHA` (40 or 64 lowercase hexadecimal
characters). Reads `workflow.yaml`; writes nothing; runs no git.

stdout: `{from_tier, to_tier, write_set}`. `write_set` is an ordered list of
stages; each stage is `{file, entries}`, where `file` is relative to the
feature directory and `entries` is an ordered list of `{key, value}`. A key is
a top-level key name, or `workflow.<step id>.<member>` for a member of the
`workflow` entry with that id (the convention of `next-action.py`'s
`auto_resume` write_set).

| Current `tier` | `to_tier` | Stage 1: `phase-state/rework.yaml` | Stage 2: `workflow.yaml`, in this order |
|----------------|-----------|------------------------------------|------------------------------------------|
| `minimal` | `reduced` | `spec_change` | `tier` = `reduced`; `workflow.create-spec.status` = `needs_update`; `workflow.create-plan.status` = `needs_update` |
| `reduced` | `full` | `spec_change` | `tier` = `full`; `workflow.create-spec.status` = `needs_update`; `workflow.design.status` = `pending` (only when design is `skipped`); `workflow.create-plan.status` = `needs_update` |
| `full`, or no `tier` | null | - | - (`write_set` is empty) |

The `spec_change` value is the whole record: `reason` (fixed text per
trigger), `origin_kind` (the trigger), `origin_id`, `recorded_at_commit`,
`consumed: false`, `replan_authorized: true`. It replaces any earlier record.
No entry lowers the tier.

The orchestrator applies the stages in order and commits each stage with
`commit-docs.sh` before applying the next.

### SC-4: `tier.py upgrade-complete`

Argument: `--feature-dir DIR`. Reads `DIR/workflow.yaml` (opened through
SC-11; a symbolic link or a non-regular file is the workflow read failure and
nothing is written) and its `tier`: `reduced`
gives `from_tier` `minimal`; `full` gives `from_tier` `reduced`; anything else
is an error. Writes `DIR/phase-state/tier-upgrade.yaml` afresh, replacing any
existing file: `schema_version` 1, `feature`, `from_tier`, `to_tier` (the
current tier), `regenerated_at` (now), `consumed: false`. stdout:
`{written: true, record}`.

### SC-5: `verify-record.py`

Arguments: `--workflow FILE`, `--result pass|fail`, `--items FILE`,
`--mode interactive|batch`. The items file is a JSON object with exactly
`passed_ids` (list of IDs) and `failed_items` (list of objects with `id`,
`category` and optionally `note`).

Rejected before any write: an ID outside the SC-9 token format; a `category`
outside the closed seven values of `references/workflow-schema.md`
"`failed_items[].category`"; a `note` that is not a string or holds a line
break; an unknown member; a duplicate ID within a list; an ID in both lists;
`pass` with a non-empty `failed_items`; `fail` with an empty `failed_items`; a
`workflow.yaml` that does not parse, has no single `verify` entry, or holds an
ill-typed `round`, `batch`, `batch.verify_rework`, `rounds` or
`failed_id_counts`.

One write of `workflow.yaml` sets: the verify entry's `result`; `round` = the
previous value + 1 (absent reads as 0); `passed_ids` replaced; `failed_items`
replaced. With `--mode batch` and `fail` only, the same write adds 1 to
`batch.verify_rework.failed_id_counts` for every failed ID (absent reads as 0)
and then adds 1 to `batch.verify_rework.rounds` (absent reads as 0), creating
the mapping when absent. The verify entry's `status` and every other key are
untouched.

stdout: `{"cap_reached": bool}`. With `batch` and `fail`: true when, after the
update, any count is at least the lineage cap or `rounds` is at least the hard
cap (SC-10). Otherwise false, the counters unchanged.

Read-only form: `--cap-status` (no value) with `--workflow FILE` and no other
option; any other combination is a usage error. It reads `workflow.yaml` with
the same refusal and counter type checks, judges the caps with
`next-action.py`'s `verify_cap_reached` on the persisted counters, prints
`{"cap_reached": bool}` and writes nothing. After a batch `fail` record it
returns the same value the record call printed. SKILL.md's verify resume uses
this form for a recorded batch `fail` instead of running the record again (D8).

### SC-6: `collect-retrospect.py`

Arguments: `--feature-dir DIR`, `--implementer-reports FILE`, and
`--session-id ID` zero or more times (SC-9 token). The reports file is a JSON
object `{tasks: [...]}`; each element has `task` (task ID), `conflict_retries`
(non-negative integer) and `deviations` (list of strings).

Writes `DIR/retrospect.yaml`, replacing any existing file, in the shape of
SKILL.md's retrospect template:

| Member | Source |
|--------|--------|
| `feature` | Last segment of DIR |
| `collected_at` | Now |
| `session_ids` | The `--session-id` values, in order |
| `signals.review_critical_high` | Findings of every `reviews/roundN.yaml`, N ascending, with severity `critical` or `high`: `{stable_id, category, file, title, resolution}` |
| `signals.conflict_reworks` | `{task, retries}` for each report with `conflict_retries` above 0 |
| `signals.file_prediction_misses` | `{task, files}` for each report with non-empty `deviations` (`files` = the deviations) |
| `signals.verification_failures` | The verify entry's `failed_items`, verbatim |
| `signals.discretionary_perspectives` | `review.plan.discretionary`, `{perspective, reason}` |
| `signals.declined_findings` | Findings with resolution `declined`: `{stable_id, category, resolution_reason}` |
| `signals.tier_decision` | From `phase-state/tier.yaml` (v1 or v2): `tier`, `rationale: null`, `bases` verbatim, `pre_survey_estimate` verbatim or null; null when `tier.yaml` is absent |
| `follow_up_drafts` | When the verify entry's `status` is `failed`: one `{origin_kind: verify, origin_id, title: null, body: null}` per `failed_items` element, in order. Otherwise empty |
| `lessons_candidates` | Empty list |

stdout: `{written: true, follow_up_drafts: N}`. The model fills
`signals.tier_decision.rationale`, each draft's `title` / `body` and
`lessons_candidates` afterwards with Edit.

### SC-7: Error output and exit status

- Exit 0 on success, 2 on an argument error, 1 on any other failure.
- On failure, stdout is empty and stderr holds one line: a fixed error code,
  optionally followed by a colon, a space and one argument or field name. No
  input value, no input path and no file text is printed (NFR4).
- Nothing is written on any failure (NFR3).
- `forbidden-content` (SC-8) is the one code shared across scripts and named
  in SKILL.md; each script's other codes are its own.

### SC-8: Doc-redaction check

- `tier.py record`, `verify-record.py` and `collect-retrospect.py` load
  `em-workflow/hooks/doc-redaction-guard.py`, located from the script's own
  file, and pass the text they are about to write to the guard's
  content-findings function. The guard file is not modified.
- A non-empty result: stderr `forbidden-content` plus the field name, exit 1,
  nothing written. The field is: for `record`, the `tier.yaml` top-level key;
  for `verify-record.py`, `passed_ids` or `failed_items`, or `workflow` when
  the whole edited `workflow.yaml` holds forbidden content; for
  `collect-retrospect.py`, the top-level key, or the `signals` member.
- SKILL.md's reaction: apply the replacements of `references/doc-redaction.md`
  to the input file that supplied that field, then run the script again with
  the same arguments. For `verify-record.py`'s `workflow` field no input file
  supplied it: the orchestrator stops and reports the cause instead.

### SC-9: Common formats

- ID token: 1 to 64 characters; the first an ASCII letter or digit; the rest
  ASCII letters, digits, `.`, `_` or `-` (the format of
  `references/workflow-schema.md` "`round` and `passed_ids`").
- Timestamps: RFC 3339 with the offset of the system timezone.
- Scratch input files (the decide result, the verify items, the implementer
  reports) are written by the orchestrator outside the integration worktree,
  under `/tmp/`, and are never committed.

### SC-10: Cap constants

`verify-record.py` takes the lineage cap and the hard cap from the
`LINEAGE_CAP` and `HARD_CAP` constants of `em-workflow/scripts/next-action.py`
and defines no cap value of its own. SKILL.md's cap bullets keep their wording,
which existing tests compare with those constants.

### SC-11: Feature-file reads of `tier.py`

`tier.py record` and `tier.py upgrade-complete` open the validated feature
directory once as a directory descriptor without following a link, and open
each further component (`phase-state`, then `tier.yaml`; or `workflow.yaml`)
relative to its parent's descriptor, again without following a link. The file
is read from the descriptor actually opened, after that descriptor's status
shows a regular file; a named pipe never blocks the run. An absent component
means "no such file"; a link or an unexpected file type is a failure (SC-2,
SC-4). Failures follow SC-7.

## Conventions
- YAML is read with safe load only; a document safe load refuses is invalid
  input.
- Every input is read and checked before the first write. A write goes to a
  temporary file in the target's directory and is renamed over the target; on
  failure the temporary file is removed.
- Scripts run no git command, open no network connection and start no
  process.
- A script that loads another file as a module (next-action.py, the
  doc-redaction guard) turns bytecode writing off first, so no `__pycache__`
  appears under `em-workflow/`.
- Tests import only the standard library. An in-process load follows the
  method `tests/test_bytecode_free_loads_other_scripts.py` requires (bytecode
  writing off while the module body runs, the previous value put back on every
  exit). A script run as a child process is run with the interpreter's
  no-bytecode flag. A test of the doc-redaction check gives the child process
  a placeholder home directory (`references/doc-redaction.md`); no real home
  path appears in a test file.
- A script test builds its fixtures under the real path of its temporary
  directory, because the scripts refuse a path whose real path differs.
- SKILL.md and reference edits keep every heading, numbered step label, bold
  label and marker sentence that existing tests slice on, replace only the
  procedural prose with the script call, keep the judgement and untrusted-input
  statements, and do not restate a script's rules.
- A pinned test whose assertion targets replaced prose is changed to the new
  text, and the changed test is first run against the unchanged document to
  confirm it fails (FR6). No assertion is dropped without a replacement that
  keeps the same check.

## Cross-task Design Decisions

### D1: tier.py replaces decide-tier.py
`em-workflow/scripts/decide-tier.py` is removed with no compatibility shim
(SPEC.md A2). tier.py carries the evaluator with its functions, constants and
behavior unchanged, so the migrated tests change only their path. The
numeric-literal ban applies to the evaluator part only. Affected: task0001
(owner), task0004 (SKILL.md names tier.py).

### D2: Score object of a judgement call
The judgement skill answers with an `answers` object keyed by a question ID the
orchestrator chose. tier.py takes the sole answer as the score object and
treats an output without exactly one answer object as unusable. This adds one
unusable case on the fail-safe side (the tier becomes `full`). Affected:
task0001; task0004 does not restate it.

### D3: Script writes keep the doc-redaction rule
Moving writes from Write / Edit into scripts removes the PreToolUse guard from
those writes, so the scripts refuse forbidden content themselves (SC-8,
THREAT-MODEL.md TM-1). Affected: task0001, task0002, task0003 (scripts),
task0004, task0006, task0007 (reaction).

### D4: Two-stage upgrade with a commit boundary
The authorization record and the status changes come back as two stages and
are committed separately, so an interruption between them leaves the record
that allows re-entry, never a bare status change. Affected: task0001,
task0005.

### D5: The completion record derives its tiers
`tier.py upgrade-complete` reads the current tier and takes its one-step
predecessor as `from_tier` (upgrades are single-step, SPEC.md A3), so the
orchestrator need not carry the earlier upgrade output across a resume.
Affected: task0001, task0005.

### D6: The reuse check is a record call
Step 1 of the tier decision calls `tier.py record` without `--decision`; the
same call with `--decision` at step 8 again refuses to rewrite an existing
record (SPEC.md A1). Affected: task0001, task0004.

### D7: Model text is filled after the skeleton
collect-retrospect.py writes nulls where the model's text goes; the model fills
them with Edit, which the doc-redaction guard inspects. Affected: task0003,
task0007.

### D8: cap_reached is re-derived, not persisted
`verify-record.py` keeps returning `cap_reached` on stdout only. A resume after
the record commit derives it again from the persisted counters with the
read-only form (SC-5), which shares `next-action.py`'s `verify_cap_reached`, so
the record is never run twice and the counters are never added twice.
Affected: task0002, task0006, task0009.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| The SKILL.md rewrites break tests that pin wording or slice on markers | High | Medium | Pinned tests are in each task's files; markers and labels are kept (Conventions); failure-first update |
| Four tasks edit different sections of SKILL.md, and two pairs share test modules | High | Low | Sections are disjoint; conflicts are resolved by the parent-side adoption protocol |
| The evaluator migration loses detection power | Medium | High | Function names kept; every existing assertion is re-pointed, none removed; the literal scan keeps its forged-copy negative proof |
| The line-level edit of workflow.yaml corrupts other content | Medium | High | Re-parse equality check before the write (THREAT-MODEL.md TM-2) |
| The verify cap values drift between scripts | Low | Medium | Single definition in next-action.py (SC-10) |
| The doc-redaction check depends on the home directory | Medium | Low | Tests set a placeholder home for the child process |

## Open Questions
- None.
