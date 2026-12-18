# Threat Model: resumable-test-run

## Verdict
no-trust-boundary

## Rationale
Inspected at the full tier: the new runner `test/run-tests.py`, its tests
`tests/test_run_tests.py`, and the `test/README.md` change with its
documentation test. task0001 declares `input-handling`, `external-io` and
`data-persistence`, so every input the runner reads was examined in depth:

- The `tests/test*.py` files it runs (FR1, FR2) come from parties that can
  commit to the repository, and the runner executes them the same way
  `python3 -m unittest discover -s tests` already does; no new party gains
  execution.
- The record `run-tests-state.json` (FR3, FR4, FR5) lies under the worktree's
  own git dir and is written only by the runner, running as the invoking user.
  Any party able to write it already holds that user's privileges, and what a
  forged record can change (which units of the same worktree's own tests are
  skipped or re-run) stays within them, so it fails the attacker-input
  condition in `## Severity` of `em-workflow/references/review-protocol.md`.
- The output of `git rev-parse` and `git status` comes from the same user's
  local repository.
- The runner's tests build throwaway repositories in a temporary directory and
  run the runner only there.

There is no network access, external service, LLM prompt or privilege change.
task0001's files therefore appear in no `Boundary files` line: none of the
inputs behind its declared domains crosses from a party outside the invoking
user's privileges. The documentation change reads nothing at run time.
