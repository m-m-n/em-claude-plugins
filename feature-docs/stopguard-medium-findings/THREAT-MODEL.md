# Threat Model: stopguard-medium-findings

## Verdict
threats-identified

## Rationale

Inspected: SPEC.md (FR1 to FR5, NFR1 to NFR4, assumptions a1 to a5),
REQUIREMENTS.md, and the inputs of `em-workflow/hooks/queue_stop_guard.py`
that this feature changes. Those inputs are the Stop payload on stdin, the
`HOME` environment value, and the directories the upward root walk examines.
The tier is full, and there is no DESIGN.md (the design step was skipped).
task0001 declares `input-handling` and `external-io`, so the boundary below is
analysed at deep depth. Its files include `em-workflow/hooks/queue_stop_guard.py`,
which is the boundary file. `tests/test_queue_stop_guard.py` is test code and
lies on no boundary.

The one boundary with a realistic threat lies between the session's project and
the directories above it. A layout found there supplies the enumeration root.
That root's feature state drives the hook's block decision and the feature
names and task ids the hook reports, and the sidecars are written under that
tree. This is review finding 7b7f078c1177e6db.

Examined and not recorded as threats:

- **The Stop payload (FR3).** The session's own Claude Code process writes it.
  A party that can alter it already controls the session. A malformed cwd is a
  reliability case that the fail-open rule covers (NFR2), not a crossing of
  trust.
- **`HOME`.** It comes from the session's own environment. When it is not a
  non-empty absolute path, no boundary is applied and the walk behaves as
  before (assumption a1).
- **The content of `workflow.yaml` and the journal under an adopted root.**
  This feature does not change how they are read or judged. Ownership and
  ambiguity rejection keep their meaning (NFR4, assumption a5). FR4 documents
  the existing fail-open result of the journal read and adds no new handling.

Residual, accepted within FR1's scope:

- A start outside `$HOME` still walks to the filesystem root.
- A start that reaches `$HOME` only through a symlink counts as outside
  `$HOME` (assumption a2).

In either case, a layout left in a shared ancestor can still be adopted for a
project that has no layout of its own. No mitigation is recorded for this,
because the SPEC keeps that walk unchanged.

## Trust Boundaries

### TB-1: Directories above the session's project
Crossing: a `.claude/worktrees/em-workflow` directory found by the upward root walk in an ancestor of the start directory, outside the session's project and possibly created by another party, becomes the enumeration root. Its feature state then drives the hook's block decision, the feature names and task ids reported on stderr, and the sidecars written under that tree.
Boundary files: `em-workflow/hooks/queue_stop_guard.py`
Depth: deep (external-io, input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | A layout left or planted at `$HOME` or one of its ancestors is adopted as the enumeration root for every project below `$HOME` that has no layout of its own. The Stop of an unrelated session is then blocked with that tree's feature names and task ids, and sidecars are written into that tree (finding 7b7f078c1177e6db; FR1, FR3). | TM-1 | When the walk's start directory is `$HOME` or below it, the walk never examines `$HOME` or any of its ancestors. Absolute path strings are compared segment by segment, without resolving symlinks. When no root is found below `$HOME`, the hook ends with exit 0 and no output. | task0001 AC-1, AC-2 | VERIFICATION.md, Performance / Security Verification: TM-1 |
