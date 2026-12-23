# Implementation Plan: classify-codex-output

## Overview
The classification of the Codex wrapper's output moves from the hand-applied
rules of codex-reviewer Step 6 into one script, `classify-codex-output.py`,
shipped byte-identical in em-workflow and em-review. The agents run the script
and return its stdout; the review protocols name the script as the decider
instead of restating its conditions; the unused temp-file branch leaves the
agents.

## Technology Stack
- **Language**: Python 3, standard library only (the script and every test).
- **Documents**: Markdown agent prompts and protocol references.
- **New dependencies**: none.

## Layer Structure
1. codex-reviewer Step 5 runs the wrapper in the background (unchanged
   wrapper, NFR4) and takes the exit code and the output file path from the
   task notification.
2. codex-reviewer Step 6 runs the classification script with those values and
   the supplied model, and returns the script's stdout object verbatim.
3. The orchestrator reads `skipped` / `skip_reason` as before. The review
   protocol's Skip Semantics names the script as the decider for codex.

Dependency direction: agent prompt → script. The protocol refers to the
script by name only; the script reads no document.

## Shared Components

| Component | Responsibility | Contract (pre/postcondition) | Used by tasks |
|-----------|----------------|------------------------------|---------------|
| Classification script, `scripts/classify-codex-output.py` in each plugin | Turns one wrapper run into exactly one result object, following the FR2 rule order | **Location**: `em-workflow/scripts/classify-codex-output.py` and `em-review/scripts/classify-codex-output.py`, byte-identical. **Invocation**: run with `python3`; positional arguments: (1) the wrapper exit code as a decimal integer, (2) the path of the output file the task notification names, (3) optional: the model the orchestrator supplied. A third argument that is empty counts as no model. **Postcondition, every classification outcome**: stdout holds exactly one JSON object followed by one newline, the exit status is 0. The object is either Codex's JSON object, written exactly as it appears at the start of the output, or one of the five skip objects below. **Postcondition, argument errors** (wrong argument count, exit code not an integer): non-zero exit status and nothing on stdout. **Inputs read**: the output file only; never stdin, never the network, never any other file; the same arguments and file give the same stdout. **Rule 1 needs no file**: exit code 124 yields the timeout skip without reading the output | task0001 (builds and wires it), task0002 (names it in the protocols) |
| Skip vocabulary | The five skip objects the script can return | Byte-identical to the five objects of base-commit Step 6 (SPEC Assumption A-5). Outcome name, then `summary` and `skip_reason`: timeout, `skipped: codex timed out`, `harness_unavailable`; cyber_policy refusal, `skipped: codex refused by cyber_policy`, `cyber_policy_refused`; rate limit, `skipped: codex rate limited`, `rate_limited`; unsupported model, `skipped: codex model unsupported`, `harness_unavailable`; non-JSON output, `skipped: codex returned non-JSON output`, `harness_unavailable`. Every object has `"findings": []`, `"skipped": true`, `"source": "codex"`, in the base-commit key order | task0001 (script, agent fallback), task0002 (protocol wording) |

## Conventions
- **Outcome names.** Documents name the script's results by the five outcome
  names of the Skip vocabulary row (timeout, cyber_policy refusal, rate
  limit, unsupported model, non-JSON output). No document restates a
  detection condition the script owns: the exit code 124 rule, the parse
  rule, the `ERROR: ` line prefix, the matched phrases, the case rule, the
  bare-`429` rule and the model-name match all live in the script and in its
  tests.
- **Test IDs named in test records stay resolvable.** A test module, class
  or method named in any `test-docs/**/*.tests.yaml` record is never deleted
  or renamed (`tests/test_tests_yaml_id_resolution.py` resolves each). When
  the text it checked is gone, its body is re-pointed to the property that
  replaced it: classification behavior is checked by running the script,
  document wording by reading the new text.
- **Refresh comments.** A re-pointed test or a recomputed pin gets a comment
  naming `feature-docs/classify-codex-output/tasks/taskNNNN.md` and the FR it
  serves, placed next to the changed code, not in the module docstring.
  Existing refresh comments stay verbatim: other tests read them.
- **Pins are recomputed, never copied.** A digest or byte-length pin is
  computed from the edited file in the task's own worktree.
- **Shared test modules.** `tests/test_codex_reviewer_skip_handling.py` and
  `tests/test_reviewer_roles_protocol.py` are listed by both tasks. In each,
  task0001 edits only the classes, helpers and constants that read
  `agents/codex-reviewer.md`, and task0002 only those that read
  `references/review-protocol.md`.

## Cross-task Design Decisions

### D1: FR8 is assumed; agy is not changed
The TBD of FR8 was resolved as `assume`. `agents/agy-reviewer.md` (both
plugins) and `scripts/run_agy_exec.py` (both plugins) are not changed, and no
task touches them. Reason: `run_agy_exec.py` already does the string
classification and returns exit codes 0 / 75 / 124 / 1; agy's Step 6 only maps
those exit codes to skip objects and truncates the `AGY_FAILED: ` message.
Affected tasks: none; the verify phase checks that the four files are
unchanged.

### D2: Classification lives only in the script
After this feature, codex-reviewer Step 6 holds no hand classification rule
and the review protocols hold no codex detection condition (see Conventions,
"Outcome names"). Both documents point at the script instead. Affected tasks:
task0001 (Step 6), task0002 (Skip Semantics).

### D3: Agent fallback when the script fails
When the script exits non-zero, prints nothing, or prints something other
than one JSON object, the agent returns the non-JSON skip object of the Skip
vocabulary (SPEC Assumption A-3). No new `summary` string is added. Affected
tasks: task0001 (Step 6 states it); task0002 relies on it: the protocol's
`harness_unavailable` entry covers this case without a new value.

### D4: `scratchpad_unavailable` stays in the protocols
The agents stop emitting `scratchpad_unavailable` once the temp-file branch is
removed, but both protocols keep its Skip Semantics item and its non-retryable
statement (SPEC Assumption A-4). The four retryable values and the Phase R2b
statement do not change (A-5). Affected tasks: task0001 (removes the branch),
task0002 (keeps the item).

### D5: Detection power moves, it is not dropped (FR9)
Each protective property that an existing test asserted on the old Step 6 or
the old Skip Semantics text is asserted again after the change: properties of
the classification against the script (task0001's new test module, and the
re-pointed classes that ran the reference evaluator), properties of the
documents against the new text with forged texts the matchers reject. A test
whose property no longer exists in any form is re-pointed to state its
absence (for example, that the temp-file branch is gone), not deleted.
Affected tasks: task0001, task0002.

## Risk Assessment
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Both tasks edit `tests/test_codex_reviewer_skip_handling.py` and conflict at merge | Medium | Low | Conventions, "Shared test modules": each task edits only the code that reads its own document, so the hunks are disjoint |
| A re-pointed test drops a class or method that a test record names | Medium | Medium | Conventions, "Test IDs named in test records stay resolvable"; `tests/test_tests_yaml_id_resolution.py` fails on any stale ID |
| A pin copied from another worktree no longer matches the merged file | Low | Medium | Conventions, "Pins are recomputed, never copied"; all pins of `agents/codex-reviewer.md` belong to task0001, all pins of `references/review-protocol.md` to task0002 |
| The script crashes on hostile output and the agent improvises a clean result | Low | High | THREAT-MODEL.md TM-5; D3 |

## Open Questions
- None.
