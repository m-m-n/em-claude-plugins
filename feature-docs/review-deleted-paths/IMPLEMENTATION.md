# Implementation Plan: review-deleted-paths

## Overview
Phase R0 of the em-workflow review phase splits the paths of the diff into
`changed_files` (paths that exist in the reviewed tree) and `deleted_files`
(paths the diff reports as deleted). `deleted_files` reaches review-shards.py,
the reviewers, the evaluator and the round record as a separate list, so a
deleted file no longer aborts the review phase and the deletion itself is
reviewed.

## Technology Stack
- **Language**: Python 3, standard library only (review-shards.py and the tests)
- **Documents**: Markdown references under `em-workflow/references/`
- **Tests**: `unittest`, run by `python3 -m unittest discover -s tests`
- **New dependencies**: none. `project.license` is `none`, so no license check applies, and no new dependency license is recorded.

## Layer Structure
1. **Orchestrator prose** (`em-workflow/references/review-phase.md`): enumerates
   and validates both lists in Phase R0, builds the review-shards input, the
   reviewer and evaluator input blocks and the round record, and applies the
   Phase R3b gates. Owned by task0002.
2. **Measurement script** (`em-workflow/scripts/review-shards.py`): validates and
   measures both lists and returns the manifest. Owned by task0001.
3. **Reviewer and evaluator contracts** (`em-workflow/references/review-protocol.md`,
   `em-workflow/references/review-evaluation-contract.md`): define what an agent
   does with a `deleted_files` entry. Owned by task0003.

Layer 1 calls layer 2 through the input document of C2 and hands layer 3 the
fields of C5. Layer 2 and layer 3 never call each other.
`em-workflow/scripts/review-coverage.py` and
`em-workflow/scripts/scan-dependencies.py` are not changed: deleted paths reach
coverage only as ordinary manifest `files` entries, and axis 2 keeps receiving
`changed_files` only.

## Shared Components
| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| C1 `deleted_files` list | Names the paths the diff of the review reports as deleted | Pre: taken from the diff with renames off, so a rename is one deleted old path plus one changed new path; `feature-docs/{feature}/**` excluded. Post: disjoint from `changed_files`; no duplicates; empty in whole-codebase mode; untracked files are never in it. Form: project-relative in the review-shards input document and in the round record; project_root-based absolute in reviewer and evaluator input blocks. Always present; an empty list when nothing is deleted. | task0001, task0002, task0003 |
| C2 review-shards input document | The input the orchestrator writes and review-shards.py reads | A JSON object with exactly six members: `project_root`, `review_mode`, `diff_base`, `changed_files`, `deleted_files`, `perspective_count`. A missing or unknown member is exit 2. Each deleted path is measured as the character count of its diff text against `diff_base`, with the same diff options as changed paths, and takes part in `files`, `shards`, split and cap like any other path. Output unchanged: the same eight members, `files` entries carry `path` and `chars` only. Every failure is exit 2 with empty stdout. | task0001, task0002 |
| C3 Phase R0 enumeration commands | The exact commands that produce the two lists | Develop-driven: `deleted_files` is the output of `git -C {project_root} diff --name-only --no-renames --diff-filter=D {base_commit} HEAD`; `changed_files` is the output of `git -C {project_root} diff --name-only --no-renames {base_commit} HEAD` minus `deleted_files`. Standalone diff mode: the same two forms with `git diff HEAD` in place of the commit range, and `changed_files` also merges `git ls-files --others --exclude-standard`. The feature-docs exclusion applies to both lists. The standalone size gates count both lists together. | task0001 (TS-4 runs the develop-driven forms), task0002 |
| C4 Deleted-path validation | The checks a deleted path must pass | Phase R0 step 3: reject a leading `-`, newline, CR and NUL; checked without following symlinks, nothing exists at the path under `project_root`; the real path stays under `project_root`; abort on a violation, never sanitize. review-shards.py: the full lexical rules of `changed_files`, no duplicate within the list or with `changed_files`, the no-symlink-following check must report that the path does not exist (ENOENT), and the real path stays inside `project_root`; all before any read and any `git` run. | task0001, task0002, task0003 |
| C5 Input-block field `deleted_files` | The field name and position in agent inputs | Reviewer input block (Phase R2 field list) and the review protocol's Inputs list: `deleted_files` directly after `changed_files`. Evaluator input (Phase R3a list) and the evaluation contract's Input Block: `deleted_files` directly after `changed_files`. Per-shard dispatch: the shard's paths that belong to `deleted_files` go to `deleted_files`, the rest to `changed_files`; `diff_cmd_quoted` is built from all of the shard's paths. `spec` receives both full lists. | task0002, task0003 |
| C6 Never-Read rule | What an agent does with a deleted path | A path in `deleted_files` is reviewed only as a deletion, through the diff: reviewers through `diff_cmd_quoted`, the evaluator through read-only git inspection. It is never Read, and the Read fallbacks of the review protocol (a path missing from the diff headers; whole-codebase review) apply to `changed_files` only. The protocol and the contract own this rule; review-phase.md cites them. | task0002, task0003 |

## Conventions
- Document edits keep every phrase an existing test pins, unless the same task
  updates that pin. A refreshed pin carries a comment of the form
  "Refreshed by taskNNNN of review-deleted-paths (FRn): what changed".
- A digest pin is refreshed only for the part the task actually edits. Parts
  pinned as byte-identical are not edited.
- New document tests compare whitespace-normalized text, and each pinned phrase
  has a check that a copy of the document with that phrase broken fails.
- Tests are written first and observed failing before the change (NFR4).
- Error output of review-shards.py follows the existing form: one stderr line
  with the existing prefix, exit 2, empty stdout.

## Cross-task Design Decisions

### D1: A separate list, not a flag on `changed_files`
`deleted_files` is a second list with its own validation (C4); `changed_files`
keeps its meaning and its existing checks unchanged (NFR1). This lets every
existing consumer of `changed_files` (axis 2, the Phase R4 candidate gate, the
Read fallbacks) stay as it is. Affects all tasks.

### D2: The round's `deleted_files` is the orchestrator's own list
Every rule that treats a path as deleted (the Phase R3b step 1 exemption, the
step 7 cap, the input blocks) uses the list the orchestrator enumerated and
validated in Phase R0, never a value read from agent output. Affects task0002,
task0003.

### D3: Fail closed on anything that is not a clean deletion
A deleted path that exists, that `lstat` reports other than as not existing, or
whose diff is empty, makes review-shards.py exit 2, and the review phase aborts
by its existing non-zero-exit rule. This also covers a path a Phase R4 fix
recreated (SPEC A6). Affects task0001, task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| A pinned phrase or digest of an edited document is missed, so an unrelated test fails | Medium | Low | Each task lists the tests that pin its documents in its files and runs the whole suite against base_commit |
| A diff that replaces a deleted directory with a file of the same name makes `lstat` report "not a directory" rather than "does not exist", so review-shards.py exits 2 | Low | Medium | Follows SPEC FR3 literally (fail closed); listed under Open Questions |
| task0002 and task0003 describe C6 in different words | Medium | Low | review-phase.md cites the protocol and the contract instead of restating the rule |

## Open Questions
- [ ] A change that deletes `a/b` and adds a file `a` makes the existence check report "not a directory" for `a/b`. SPEC FR3 accepts only "does not exist", so the review aborts for such a change. Widening the check is a SPEC change and is not planned here.
