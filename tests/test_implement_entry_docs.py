"""Tests for task0002 (implement-entry-script): Step I.0 of
`em-workflow/references/implement-phase.md` calls the entry script
(`em-workflow/scripts/implement-entry.py`) and acts on its result, instead of
deciding the entry route in prose. This module is the doc contract of the
rewritten Step I.0 and the check that its call line is safe to run.

Covers task0002 Acceptance Criteria
(feature-docs/implement-entry-script/tasks/task0002.md):

- AC-1 (FR1, FR19; TS-18; TM-6), `TestAC1CallLineAndResolution`: Step I.0
  keeps its heading and exactly five numbered items; item 4 is byte-identical
  to its base text; item 1 holds the call line once, as the only line of the
  only fenced block of Step I.0; item 1 states that `{entry_script}` is
  resolved per Step I.0 step 4 and never from the current directory, and that
  nothing is invoked and the phase stops when resolution fails.
- AC-2 (FR19; TS-18; TM-8), `TestAC2GateProbeAndData`: item 2 keeps the
  "identifier validation gate" name and its embedding rule; item 3 names
  git >= 2.40 with the exact probe and flock; Step I.0 states that the
  returned document's values are data; the citations of Step I.0 step 2 and
  step 4 elsewhere in the document are unchanged.
- AC-3 (FR19, NFR1; TS-18), `TestAC3ResultHandling`: item 5 names the seven
  routes and states the handling of each result; the Step A.6 paragraph
  remains and states the `rework` route; Step I.0 does not spell
  `failed_kind` and restates no route condition.
- AC-4 (NFR6; TS-19; TM-5), `TestAC4EscapingAndGuards`: the call line,
  expanded with sample values and with shell-special values, each escaped as
  one whole argument, splits into exactly six words and passes
  `destructive-guard.py` and `interpreter-mismatch-guard.py` with
  `CLAUDE_BATCH` removed and set.
- AC-6 (NFR5, NFR7; TS-21), `TestAC6Hygiene`: this module imports the
  standard library only; the document and the modules of this task hold no
  Notion URL and no absolute path under the real home directory.
- AC-5 (FR20) is carried by the five rewritten modules, which keep every
  class name and every method name; the existing record check
  (`tests/test_tests_yaml_id_resolution.py`) resolves their recorded IDs.

Covers cross-feature-plan-edit task0004 Acceptance Criteria
(feature-docs/cross-feature-plan-edit/tasks/task0004.md), the `no_tasks`
route of the entry script, in `TestNoTasksRouteDocs`:

- AC-1 (FR6, NFR5): item 5 names `no_tasks` in a code span; its route
  sentence still holds the seven-route phrase byte for byte and adds
  `no_tasks` after it; the route vocabulary `ROUTES` below now holds the
  eight routes and `TestAC3ResultHandling` checks every one of them.
- AC-2 (FR6): one `no_tasks` bullet of item 5, before the Step A.6
  paragraph, states that Step I.1 runs as usual, that Step I.2 does not run
  and no implementer is started, and that the phase goes on in the same turn
  to Step I.3, which sets `completed_at_commit` though no task ran.
- AC-3 (FR6): the bullet cites `references/phases/create-plan-phase.md`
  section 2a, restates no condition of the entry script, and adds no gate
  and no question.
- AC-4 (FR6, NFR5): the handling text that was there before stays byte for
  byte; the pins of the other doc modules are run by the suite.

Every matcher asserting new wording is paired with a negative proof: the
matcher accepts the live Step I.0 and rejects a synthetic Step I.0 that lacks
the statement it pins. `PRE_CHANGE_STEP_I0` below is the verbatim Step I.0 of
the base revision (commit c5fe431607eb5ee7bc5ea8aea86b2e1cecb1725e), held as
a constant and never read through git at run time; every group that pins the
call or its handling rejects it.

This module reads `em-workflow/references/implement-phase.md` and runs the
repository copies of `em-workflow/hooks/destructive-guard.py` and
`em-workflow/hooks/interpreter-mismatch-guard.py` as child processes. The
entry script's path is used only as a string: the module does not need
`em-workflow/scripts/implement-entry.py`, does not run it, writes no files
and imports from no other test module.

Prose assertions compare whitespace-normalized text; the structure
assertions (item numbers, item 4, the fenced block) compare the raw text.

Value sets of the expansion (AC-4). Sample values follow
`em-workflow/references/doc-redaction.md`: the placeholder root
`/home/user`, never the real home directory.

- the sample set: the script under the sample plugin root, the sample feature
  and the sample root;
- the repository copy: the path of `em-workflow/scripts/implement-entry.py`
  in this repository;
- shell-special values: for the feature, for the project root, and for the
  script path in turn, a value holding `;`, a command-substitution form of
  `$`, a backtick, a space, a newline, a single quote, a double quote or a
  leading `-`, and every one of them together.

An expanded line is correct when nothing outside the escaped values is
anything but a letter, a digit, a space or one of `._/-`, and splitting it by
POSIX shell word rules, with shell operators split off as words of their own
(standard library), yields exactly six words: `python3`, the script path,
`--feature`, the feature, `--project-root`, the root, each value recovered
exactly as given.

Guard invocation: the current Python interpreter, the repository copy of the
guard, stdin = one JSON object with `tool_name` `Bash` and
`tool_input.command` set to the expanded call line. "Passes" means exit
status 0 and a verdict that is neither `ask` nor `deny` (`allow` and no output
both pass).
"""

import ast
import json
import os
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
DESTRUCTIVE_GUARD_PATH = PLUGIN_ROOT / "hooks" / "destructive-guard.py"
INTERPRETER_GUARD_PATH = PLUGIN_ROOT / "hooks" / "interpreter-mismatch-guard.py"
GUARD_PATHS = {
    "destructive-guard.py": DESTRUCTIVE_GUARD_PATH,
    "interpreter-mismatch-guard.py": INTERPRETER_GUARD_PATH,
}
THIS_TASK_MODULES = (
    "test_implement_entry_docs.py",
    "test_spec_change_implement_reentry.py",
    "test_failed_kind_resume_reentry.py",
    "test_resume_merged_routing.py",
    "test_write_rejection_parent_docs.py",
    "test_recycled_task_id_consistency.py",
)

STEP_I0_HEADING = "## Step I.0: Preconditions"
STEP_I1_HEADING = "## Step I.1: Confirm the integration worktree"

CALL_LINE = (
    "python3 {entry_script} --feature {feature} --project-root {project_root}"
)
ROUTES = (
    "fresh",
    "rework",
    "infra_resume",
    "mid_resume",
    "spec_change",
    "all_merged",
    "protocol_error",
    # cross-feature-plan-edit/task0004: the eighth route of the entry script.
    "no_tasks",
)
FALLBACK_LITERALS = (
    "$HOME/.claude/plugins",
    "$HOME/.claude/skills",
    "*/em-workflow/*/scripts/*",
)

# Item 4 of the base revision, byte for byte. The rewrite keeps it.
ITEM_4 = (
    "4. Resolve `MERGE_SCRIPT=${CLAUDE_PLUGIN_ROOT}/scripts/merge-task.sh`;\n"
    "   fail-closed with the same trusted-root fallback discipline as the review\n"
    "   protocol (search `$HOME/.claude/plugins` / `$HOME/.claude/skills` with\n"
    "   path filter `*/em-workflow/*/scripts/*`, never cwd).\n"
)

# The citations of Step I.0 elsewhere in the document, which keep reading
# true and are left unchanged: (text, occurrences outside Step I.0).
# set-aside-launch-prompt-scripts/task0004: the `**Launch prompt**` paragraph
# of Step I.2.a resolves its script per Step I.0 step 4, one citation more.
CITATIONS = (
    ("Step I.0 step 4", 8),
    ("Step I.0 step 2's identifier gate", 1),
    ("Step I.0's identifier validation gate", 1),
    ("Step I.0 step 2 validated", 1),
)

# Sample values (see the module docstring).
SAMPLE_ROOT = "/home/user"
SAMPLE_FEATURE = "some-feature"
SAMPLE_PLUGIN_ROOT = (
    f"{SAMPLE_ROOT}/.claude/plugins/cache/em-claude-plugins/em-workflow/1.2.3"
)
SAMPLE_SCRIPT = f"{SAMPLE_PLUGIN_ROOT}/scripts/implement-entry.py"
# The repository's own copy: only its path is used, as a string.
REPO_SCRIPT = str(PLUGIN_ROOT / "scripts" / "implement-entry.py")


# ---------------------------------------------------------------------
# Verbatim pre-change Step I.0 (base revision), generated from the file
# and never reconstructed.
# ---------------------------------------------------------------------

PRE_CHANGE_STEP_I0 = (
    '## Step I.0: Preconditions\n'
    '\n'
    '1. Read `feature-docs/{feature}/workflow.yaml`. Require: `create-plan` step\n'
    '   `completed`, non-empty `tasks`, every task has `plan` / `files` /\n'
    '   `skills` / `domains` / `complexity`.\n'
    '2. **Fail-closed identifier validation gate**: `feature` MUST match\n'
    '   `^[a-z0-9][a-z0-9-]*$` and every task id in `tasks` MUST match\n'
    '   `^task[0-9]+$`. Validate BEFORE any of these values are interpolated into\n'
    '   any shell command in Step I.1/I.2 (branch names, worktree paths, `git\n'
    '   worktree add`/`remove` and `git branch` targets) — these validated values\n'
    '   are the ONLY forms that may be\n'
    '   interpolated there. A non-matching value ABORTS the phase with a clear\n'
    '   error naming the offending value; never sanitize, never proceed (same\n'
    '   fail-closed discipline as the changed_files path gate in\n'
    "   review-phase.md). Rationale: `feature` arrives from a cloned repository's\n"
    '   directory name and task ids from repository-controlled workflow.yaml, so\n'
    '   both are attacker-influenceable inputs.\n'
    '3. Verify the environment merge-task.sh depends on:\n'
    '   - git ≥ 2.40, probed with the EXACT flag combination the script uses:\n'
    '     `git merge-tree --write-tree --name-only HEAD HEAD` exits 0\n'
    '     (`--name-only` landed in 2.40 — probing plain `--write-tree` would\n'
    '     false-pass on 2.38/2.39 and fail at merge time).\n'
    '   - `command -v flock` succeeds — flock is a util-linux tool, absent on\n'
    '     stock macOS; without it every merge exits 2.\n'
    '   On failure abort the phase with a clear message naming the missing piece.\n'
    '4. Resolve `MERGE_SCRIPT=${CLAUDE_PLUGIN_ROOT}/scripts/merge-task.sh`;\n'
    '   fail-closed with the same trusted-root fallback discipline as the review\n'
    '   protocol (search `$HOME/.claude/plugins` / `$HOME/.claude/skills` with\n'
    '   path filter `*/em-workflow/*/scripts/*`, never cwd).\n'
    '5. **Re-entry precondition**: Step I.0 recognises four entry routes into\n'
    '   `implement: pending` — a fresh first pass, a rework re-entry, the\n'
    "   SPEC-change re-entry, and the develop skill's batch infra auto-resume\n"
    '   (`skills/develop/SKILL.md`, the auto-resume block; its own precondition\n'
    '   and write set are stated there, not restated here). A fresh first pass\n'
    '   carries no further condition here.\n'
    '\n'
    '   Rework re-entry: when this phase is entered because\n'
    '   review or verify sent `implement` back to `pending` (rework, not a fresh\n'
    '   first pass), require at least one task in `tasks` whose\n'
    '   `status == pending` — this is Invariant 1 of\n'
    '   `references/rework-task-synthesis.md`: the synthesis step that flips\n'
    '   `implement` to `pending` never does so without registering a pending\n'
    '   rework task alongside it.\n'
    '\n'
    '   Batch infra auto-resume re-entry: when instead this phase is entered via\n'
    '   the auto-resume route above, require at least one task whose Step\n'
    "   I.2.b step 1's reconciled state is `failed` — that is what the resumed\n"
    '   phase has work to do about; no `pending` task is required on this\n'
    "   route, since the auto-resume's write set registers no task.\n"
    '\n'
    '   SPEC-change re-entry: the entry into `implement` after the SPEC-change\n'
    '   transition (`references/rework-task-synthesis.md` Section 10, the\n'
    '   `**When rework needs a SPEC.md change**` block, cited here, not\n'
    '   restated) and the create-spec → create-plan re-run that follows it.\n'
    '   This phase is entered by this route only when ALL of the following hold,\n'
    '   each read from committed facts only — `workflow.yaml`, the\n'
    '   `spec_change` record of `phase-state/rework.yaml`, and the integration\n'
    "   branch's commit history; no timestamp is compared:\n"
    '\n'
    '   - `create-spec` and `create-plan` are `completed`, and `implement` holds\n'
    '     a `base_commit` and a prior `completed_at_commit`.\n'
    '   - `phase-state/rework.yaml` holds a `spec_change` record with\n'
    "     `consumed: true` and `replan_authorized: false` (the record's fields\n"
    '     are defined by `references/phase-state.md`, cited here, not restated).\n'
    "   - The prior `completed_at_commit` is a proper ancestor of the record's\n"
    '     `recorded_at_commit`, and `recorded_at_commit` is an ancestor of the\n'
    '     current integration tip.\n'
    '   - The commit history shows that the SPEC-change transition that wrote\n'
    '     this record returned `implement` to `pending` — the tier-upgrade\n'
    '     procedure writes the same record without doing so, so the flags alone\n'
    '     do not suffice.\n'
    '   - `tasks` is non-empty and every task is `merged`.\n'
    '\n'
    '   The identification uses no session memory and no worker natural-language\n'
    '   output.\n'
    '\n'
    '   Commit values: before a commit value read from `workflow.yaml` or from\n'
    '   the `spec_change` record appears in any git command, it is checked\n'
    '   against the shape of a full hexadecimal commit object id\n'
    '   (`^[0-9a-f]{40}$`, or `^[0-9a-f]{64}$` in a SHA-256 repository). A value\n'
    '   that does not match means the entry is not a SPEC-change re-entry, and\n'
    '   the value is never sanitised (the same fail-closed discipline as item\n'
    "   2's identifier gate). The ancestry checks above run on the integration\n"
    "   branch's history and take only values that passed this check.\n"
    '\n'
    '   A resume of the same re-entry — `implement` reads `in_progress`, written\n'
    "   by that re-entry's own Step I.1 — is admitted on the same facts.\n"
    '\n'
    '   On this route an entry with no `pending` task and no task whose\n'
    '   reconciled state is `failed` is not a protocol error and does not ABORT.\n'
    '   With no `pending` task, Step I.1 runs as usual (the gitignore guard,\n'
    '   `base_commit` preserved, the `implement` → `in_progress` commit), Step\n'
    '   I.2 is skipped — no implementer is launched and the turn does not end\n'
    '   waiting on an empty queue — and the phase proceeds in the same turn to\n'
    '   Step I.3, whose capture → refresh → write → commit sets\n'
    '   `completed_at_commit` even though no task ran; that update keeps the same\n'
    '   `spec_change` record from grounding a later re-entry. When the re-plan\n'
    '   registered one or more new `pending` tasks, the entry meets the rework\n'
    "   re-entry's condition above and proceeds through Step I.2 as usual.\n"
    '\n'
    '   A mid-phase resume — `implement` reads `in_progress` and at least one\n'
    "   task's last journal event is `launched` — is admitted as well, and does\n"
    '   not ABORT here. At Step I.0 the in-flight classification of Step I.2.b\n'
    '   step 1 has not run yet, so such a task is not yet reconciled; the entry\n'
    "   is handed to Step I.1 → Step I.2.a's Resume reconcile, which resolves\n"
    '   those tasks. The ABORT below does not apply to this entry.\n'
    '\n'
    '   A mid-phase resume is admitted likewise when `implement` reads\n'
    "   `in_progress` and at least one registered task's last journal event is\n"
    '   `merged` while workflow.yaml has not yet recorded that merge (the\n'
    '   original process ended between the merge and the workflow.yaml update).\n'
    "   The entry is handed to Step I.1 → Step I.2.a's Resume reconcile, which\n"
    '   runs the existing ancestry check before updating the state. After the\n'
    '   reconcile, the routing order stated in the Resume paragraph at the end of\n'
    '   Step I.2 applies (cited, not restated). The ABORT below does not apply to\n'
    '   this entry. This condition, the Resume reconcile paragraph of Step I.2.a\n'
    '   and the Resume paragraph at the end of Step I.2 refer to the same fact.\n'
    '\n'
    '   A resume is admitted as well when `implement` reads `in_progress` and\n'
    '   every registered task is `merged` in workflow.yaml (the original process\n'
    '   ended after the wake commit that recorded the last merge and before Step\n'
    "   I.3's commit). Step I.1 runs as usual, Step I.2 is skipped — nothing is\n"
    '   launched and the turn does not end waiting — and the phase proceeds in\n'
    "   the same turn to Step I.3. Before this shortcut is taken, each task's\n"
    "   journal last event must be `merged`; when any task's last event is\n"
    '   missing or contradicts workflow.yaml, the shortcut is not taken and the\n'
    '   entry takes the existing gate-rejected terminal, naming the task whose\n'
    "   journal last event is missing or contradicts workflow.yaml (Step I.2's\n"
    '   Resume reconcile is not entered, since its trigger does not cover this\n'
    '   case). The ABORT below does not apply to this entry.\n'
    '\n'
    '   A non-fresh entry that is not a SPEC-change re-entry and satisfies\n'
    '   neither the rework nor the auto-resume condition — every task `merged`\n'
    '   (or otherwise none `pending`), and no task whose reconciled state is\n'
    '   `failed` — is therefore a protocol error, not a fresh idle state to\n'
    '   wait out: ABORT the phase immediately with a clear report naming the\n'
    '   offending workflow.yaml state, rather than looping through Step I.2\n'
    '   with nothing to launch. An entry for which any identification condition\n'
    '   above does not hold is not a SPEC-change re-entry and falls here.\n'
    '\n'
    '   The failed-entry restoration of `skills/develop/SKILL.md` Step A.6\n'
    "   (`## Step A.6: failed からの入口`) sets `implement` and the target task's\n"
    "   `status` back to `pending`. That restoration meets the rework re-entry's\n"
    '   condition above — at least one task whose `status == pending` — and is\n'
    '   treated as that route here, not as a fresh first pass.\n'
    '\n'
)


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------


def _read():
    return IMPLEMENT_PHASE_PATH.read_text(encoding="utf-8")


def _normalize_ws(text):
    return re.sub(r"\s+", " ", text).strip()


def _slice(text, start_anchor, end_anchor):
    start = text.index(start_anchor)
    end = text.index(end_anchor, start)
    return text[start:end]


def _step_i0(text):
    return _slice(text, STEP_I0_HEADING, STEP_I1_HEADING)


def _outside_step_i0(text):
    start = text.index(STEP_I0_HEADING)
    end = text.index(STEP_I1_HEADING, start)
    return text[:start] + text[end:]


_ITEM_RE = re.compile(r"^(\d+)\. ", re.MULTILINE)
_FENCE_RE = re.compile(r"```[a-zA-Z0-9]*\n(.*?)```", re.DOTALL)


def _items(step_i0):
    """[(number, raw text of the item)] for each numbered item written at the
    start of a line; an item runs up to the next item or to the end."""
    matches = list(_ITEM_RE.finditer(step_i0))
    items = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(step_i0)
        items.append((int(match.group(1)), step_i0[match.start():end]))
    return items


def _item(step_i0, number):
    for found, text in _items(step_i0):
        if found == number:
            return text
    return ""


def _fenced_blocks(region):
    """Each fenced block's non-blank lines, with the layout indentation
    removed and the rest of each line kept as written."""
    return [
        [line.lstrip() for line in m.group(1).split("\n") if line.strip()]
        for m in _FENCE_RE.finditer(region)
    ]


def _phrase_problems(label, text, phrases):
    norm = _normalize_ws(text)
    return [
        f"{label}: missing statement: {phrase!r}"
        for phrase in phrases
        if _normalize_ws(phrase) not in norm
    ]


def _remove_phrase(raw, phrase):
    """RAW with the one whitespace-insensitive occurrence of PHRASE cut out.
    Raises AssertionError unless PHRASE occurs exactly once in RAW, so a
    negative proof can never pass on an edit that changed nothing or that
    left a second copy of the statement behind."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    found = len(re.findall(pattern, raw))
    if found != 1:
        raise AssertionError(f"phrase occurs {found} times, expected once: {phrase!r}")
    return re.sub(pattern, "", raw, count=1)


def _remove_in_item(step_i0, number, phrase):
    """STEP_I0 with PHRASE cut out of item NUMBER only."""
    item = _item(step_i0, number)
    return step_i0.replace(item, _remove_phrase(item, phrase), 1)


def _remove_outside_step_i0(text, phrase):
    """TEXT with the first occurrence of PHRASE outside Step I.0 cut out (a
    citation may occur several times; one fewer is what the count check must
    notice). Raises AssertionError when there is none."""
    start = text.index(STEP_I0_HEADING)
    end = text.index(STEP_I1_HEADING, start)
    pattern = re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))
    for lo, hi in ((0, start), (end, len(text))):
        match = pattern.search(text, lo, hi)
        if match:
            return text[: match.start()] + text[match.end():]
    raise AssertionError(f"phrase not found outside Step I.0: {phrase!r}")


# ---------------------------------------------------------------------
# Matchers (each returns a list of problems; empty means it holds)
# ---------------------------------------------------------------------


def _structure_problems(step_i0):
    """AC-1: heading, items 1 to 5, item 4 byte-identical."""
    problems = []
    if not step_i0.startswith(STEP_I0_HEADING + "\n"):
        problems.append("Step I.0 does not open with its heading")
    items = _items(step_i0)
    numbers = [number for number, _ in items]
    if numbers != [1, 2, 3, 4, 5]:
        problems.append(f"numbered items are {numbers}, expected exactly 1 to 5")
    elif items[3][1] != ITEM_4:
        problems.append("item 4 is not byte-identical to its base text")
    return problems


def _call_line_problems(step_i0):
    """AC-1: the call line is the only line of the only fenced block of
    Step I.0, written once, inside item 1."""
    problems = []
    blocks = _fenced_blocks(step_i0)
    if len(blocks) != 1:
        problems.append(f"expected exactly one fenced block, found {len(blocks)}")
    elif blocks[0] != [CALL_LINE]:
        problems.append(f"the fenced block is not the call line alone: {blocks[0]!r}")
    if step_i0.count(CALL_LINE) != 1:
        problems.append(
            f"the call line is written {step_i0.count(CALL_LINE)} times, expected once"
        )
    if CALL_LINE not in _item(step_i0, 1):
        problems.append("the call line is not in item 1")
    if any("implement-entry.py" in line for block in blocks for line in block):
        problems.append("a fenced line names the script by its file name")
    return problems


ITEM1_PHRASES = (
    "`{entry_script}` is resolved per Step I.0 step 4",
    "the script's resolved absolute path (the whole path of "
    "`implement-entry.py`) in place of `{entry_script}`",
    "the script is never taken from the current directory",
    "When it cannot be resolved, nothing is invoked",
    "no other location, a path relative to the current directory included, "
    "is tried",
    "the phase stops with a report naming Step I.0",
    "Each substituted value is first escaped for the shell as one whole "
    "argument",
    "`{feature}` has not passed item 2's gate yet when this line runs",
    "nothing else is on the line",
    "On exit status 0 the orchestrator reads the JSON document the script "
    "prints, not only the exit status",
    "Exit status 1 or 2 prints no document",
    "The conditions that decide each route are owned by "
    "`scripts/implement-entry.py` and its tests, and are cited here, not "
    "restated",
)


def _item1_problems(step_i0):
    """AC-1 (TM-5, TM-6): resolution, escaping and the exit-status reading."""
    item1 = _item(step_i0, 1)
    problems = _phrase_problems("item 1", item1, ITEM1_PHRASES)
    for literal in FALLBACK_LITERALS:
        if literal in item1:
            problems.append(f"item 1 restates the fallback literal {literal!r}")
    return problems


def _fallback_problems(step_i0):
    """AC-1: the trusted-root fallback literals stay in item 4 alone."""
    item4 = _item(step_i0, 4)
    return [
        f"fallback literal {literal!r} written {step_i0.count(literal)} times in "
        f"Step I.0, {item4.count(literal)} in item 4"
        for literal in FALLBACK_LITERALS
        if item4.count(literal) < 1 or step_i0.count(literal) != item4.count(literal)
    ]


ITEM2_PHRASES = (
    "**Fail-closed identifier validation gate**",
    "`feature` MUST match `^[a-z0-9][a-z0-9-]*$` and every task id in `tasks` "
    "MUST match `^task[0-9]+$`",
    "The entry script performs the check",
    "a value off its shape comes back as `protocol_error`, which item 5 "
    "ABORTs on",
    "Only values for which the script returned a route other than "
    "`protocol_error` count as validated",
    "these validated values are the ONLY forms that may be interpolated into "
    "any shell command in Step I.1/I.2",
    "(branch names, worktree paths, `git worktree add`/`remove` and "
    "`git branch` targets)",
    "never sanitize, never proceed",
)

ITEM3_PHRASES = (
    "Environment probe**, performed by the entry script",
    "git ≥ 2.40, probed with the EXACT flag combination `merge-task.sh` uses",
    "`git merge-tree --write-tree --name-only HEAD HEAD` exits 0",
    "`--name-only` landed in 2.40",
    "`flock` is found on PATH",
    "A failure comes back as `protocol_error`, and its `reason` names the "
    "missing piece",
)

DATA_PHRASE = (
    "The document's values are data: no text of it is copied into a command"
)


def _item2_problems(step_i0):
    """AC-2 (TM-8): the gate's name, shapes and embedding rule."""
    return _phrase_problems("item 2", _item(step_i0, 2), ITEM2_PHRASES)


def _item3_problems(step_i0):
    """AC-2: the environment probe, now the script's."""
    return _phrase_problems("item 3", _item(step_i0, 3), ITEM3_PHRASES)


def _data_problems(step_i0):
    """AC-2 (TM-8): the document's values are data."""
    return _phrase_problems("Step I.0", step_i0, (DATA_PHRASE,))


def _citation_problems(text):
    """AC-2: the citations of Step I.0 elsewhere in the document are
    unchanged, and Step I.0 still holds what they cite."""
    problems = []
    outside = _normalize_ws(_outside_step_i0(text))
    for citation, count in CITATIONS:
        found = outside.count(citation)
        if found != count:
            problems.append(
                f"{citation!r} occurs {found} times outside Step I.0, expected {count}"
            )
    step_i0 = _step_i0(text)
    problems += _phrase_problems("Step I.0", step_i0, ("identifier validation gate",))
    if not _item(step_i0, 4).startswith("4. Resolve `MERGE_SCRIPT="):
        problems.append("Step I.0 step 4 is not the resolution step the citations name")
    return problems


STEP_A6_MARKER = "The failed-entry restoration of `skills/develop/SKILL.md` Step A.6"
HANDLING_END_MARKER = (
    "`all_merged` with `skip_to_i3` false: the existing gate-rejected terminal"
)

ITEM5_PHRASES = (
    "A non-zero exit status, and `protocol_error`: ABORT the phase "
    "immediately with a clear report",
    "For `protocol_error` the report quotes `reason` as data",
    "for a non-zero exit status it names Step I.0 and the exit status",
    "Step I.1 does not run",
    "`fresh`, `rework` and `infra_resume`: Step I.1, then Step I.2 as usual",
    "The develop skill's batch infra auto-resume (`skills/develop/SKILL.md`, "
    "the auto-resume block; its own precondition and write set are stated "
    "there, not restated here) arrives as `infra_resume`",
    "`mid_resume`: the entry is handed to Step I.1, then to Step I.2.a's "
    "Resume reconcile",
    "After the reconcile, the routing order stated in the Resume paragraph "
    "at the end of Step I.2 applies (cited, not restated)",
    "`skip_to_i3` true (`spec_change`, and `all_merged` with `skip_to_i3` "
    "true): Step I.1 runs as usual (the gitignore guard, `base_commit` "
    "preserved, the `implement` → `in_progress` commit)",
    "Step I.2 is skipped",
    "no implementer is launched",
    "the turn does not end waiting on an empty queue",
    "the phase proceeds in the same turn to Step I.3",
    "capture → refresh → write → commit sets `completed_at_commit` even "
    "though no task ran",
    "keeps the same `spec_change` record from grounding a later re-entry",
    HANDLING_END_MARKER + ", naming the tasks `reason` lists",
    "Step I.2's Resume reconcile is not entered",
    STEP_A6_MARKER,
    "(`## Step A.6: failed からの入口`) sets `implement` and the target task's "
    "`status` back to `pending`",
    "That restoration is returned as the `rework` route and is handled as "
    "that route, not as a fresh first pass",
)


def _item5_problems(step_i0):
    """AC-3: the seven routes and the handling of each result."""
    item5 = _item(step_i0, 5)
    problems = [
        f"item 5 does not name the route `{route}`"
        for route in ROUTES
        if f"`{route}`" not in item5
    ]
    problems += _phrase_problems("item 5", item5, ITEM5_PHRASES)
    norm = _normalize_ws(item5)
    if HANDLING_END_MARKER in norm and STEP_A6_MARKER in norm:
        if norm.index(HANDLING_END_MARKER) > norm.index(STEP_A6_MARKER):
            problems.append("the Step A.6 paragraph does not follow the handling of the results")
    return problems


# What the entry script owns and Step I.0 must not restate (D2).
RESTATED_CONDITION_MARKERS = (
    "consumed",
    "replan_authorized",
    "recorded_at_commit",
    "[0-9a-f]{40}",
    "ancestor",
    "merge-base",
    "Invariant 1",
    "status == pending",
    "at least one task",
)


def _scope_problems(step_i0):
    """AC-3: no `failed_kind`, and no route condition restated."""
    problems = []
    if "failed_kind" in step_i0:
        problems.append("Step I.0 spells failed_kind")
    for marker in RESTATED_CONDITION_MARKERS:
        if marker in step_i0:
            problems.append(f"Step I.0 restates a route condition: {marker!r}")
    return problems


# ---------------------------------------------------------------------
# The `no_tasks` route (cross-feature-plan-edit/task0004)
# ---------------------------------------------------------------------

# The seven-route phrase, byte for byte: the other doc modules pin it too.
# The `no_tasks` route joins the same sentence right after it.
SEVEN_ROUTE_PHRASE = (
    "`route` is one of `fresh`, `rework`, `infra_resume`, `mid_resume`, "
    "`spec_change`, `all_merged` and `protocol_error`"
)
NO_TASKS_ROUTE_SENTENCE = SEVEN_ROUTE_PHRASE + ", or `no_tasks`."

# The handling bullet: from its marker to the next bullet or the blank line.
NO_TASKS_BULLET_RE = re.compile(
    r"^   - `no_tasks`:.*?(?=^   - |\n\n|\Z)", re.MULTILINE | re.DOTALL
)

# AC-2: the statements of the handling. Each one occurs once in the bullet,
# and none of them repeats a statement the pinned `skip_to_i3` true bullet
# holds, so the pins of that bullet keep resting on that bullet alone.
NO_TASKS_HANDLING_PHRASES = (
    "`no_tasks`: `skip_to_i3` is true, and the entry is handled like the "
    "`skip_to_i3` true bullet above",
    "Step I.1 runs as usual",
    "Step I.2 does not run",
    "no implementer is started",
    "the turn does not wait on an empty queue",
    "the phase goes on in the same turn to Step I.3",
    "whose `complete` op sets `completed_at_commit` though no task ran",
)
# AC-3: where the plan of this route comes from.
NO_TASKS_CITATION_PHRASES = (
    "`references/phases/create-plan-phase.md` section 2a",
    "(cited, not restated)",
)
# AC-3: what the entry script owns and the bullet must not restate, on top of
# `RESTATED_CONDITION_MARKERS` and `failed_kind`.
NO_TASKS_CONDITION_MARKERS = RESTATED_CONDITION_MARKERS + (
    "failed_kind",
    "empty mapping",
    "tasks: {}",
    "`tasks`",
    "line reader",
)
# AC-3: no gate and no question in the bullet.
NO_TASKS_QUESTION_WORDS = (
    "gate_id",
    "gate ID",
    "AskUserQuestion",
    "question_packet",
    "?",
)
_GATE_WORD_RE = re.compile(r"\bgate\b", re.IGNORECASE)


def _no_tasks_bullets(step_i0):
    """Every raw `no_tasks` handling bullet of item 5."""
    return NO_TASKS_BULLET_RE.findall(_item(step_i0, 5))


def _no_tasks_route_sentence_problems(step_i0):
    """AC-1: the route sentence keeps the seven-route phrase byte for byte
    and adds `no_tasks` after it in the same sentence."""
    norm = _normalize_ws(_item(step_i0, 5))
    problems = []
    if _normalize_ws(SEVEN_ROUTE_PHRASE) not in norm:
        problems.append("item 5 does not hold the seven-route phrase")
    if _normalize_ws(NO_TASKS_ROUTE_SENTENCE) not in norm:
        problems.append(
            "item 5's route sentence does not add `no_tasks` after the seven routes"
        )
    return problems


def _no_tasks_handling_problems(step_i0):
    """AC-2: one `no_tasks` bullet, before the Step A.6 paragraph, stating
    each step of the handling."""
    bullets = _no_tasks_bullets(step_i0)
    if len(bullets) != 1:
        return [f"item 5 holds {len(bullets)} `no_tasks` bullets, expected exactly 1"]
    problems = _phrase_problems("`no_tasks` bullet", bullets[0], NO_TASKS_HANDLING_PHRASES)
    item5 = _item(step_i0, 5)
    step_a6 = item5.find(STEP_A6_MARKER)
    if step_a6 == -1 or item5.index(bullets[0]) > step_a6:
        problems.append("the `no_tasks` bullet does not sit before the Step A.6 paragraph")
    return problems


def _no_tasks_scope_problems(step_i0):
    """AC-3: the bullet cites section 2a, restates no condition of the entry
    script and adds no gate and no question."""
    bullets = _no_tasks_bullets(step_i0)
    if len(bullets) != 1:
        return [f"item 5 holds {len(bullets)} `no_tasks` bullets, expected exactly 1"]
    bullet = bullets[0]
    problems = _phrase_problems("`no_tasks` bullet", bullet, NO_TASKS_CITATION_PHRASES)
    for marker in NO_TASKS_CONDITION_MARKERS:
        if marker in bullet:
            problems.append(f"the `no_tasks` bullet restates a condition: {marker!r}")
    for word in NO_TASKS_QUESTION_WORDS:
        if word in bullet:
            problems.append(f"the `no_tasks` bullet adds a gate or a question: {word!r}")
    if _GATE_WORD_RE.search(bullet):
        problems.append("the `no_tasks` bullet names a gate")
    return problems


# AC-4: the handling text that stood in item 5 before this task, byte for byte.
SKIP_TO_I3_TRUE_BULLET_RAW = (
    '   - `skip_to_i3` true (`spec_change`, and `all_merged` with `skip_to_i3`\n'
    '     true): Step I.1 runs as usual (the gitignore guard, `base_commit`\n'
    '     preserved, the `implement` → `in_progress` commit), Step I.2 is skipped\n'
    '     — no implementer is launched and the turn does not end waiting on an\n'
    '     empty queue — and the phase proceeds in the same turn to Step I.3. On\n'
    "     `spec_change`, Step I.3's capture → refresh → write → commit sets\n"
    '     `completed_at_commit` even though no task ran; that update keeps the\n'
    '     same `spec_change` record from grounding a later re-entry.\n'
)
ALL_MERGED_FALSE_BULLET_RAW = (
    '   - `all_merged` with `skip_to_i3` false: the existing gate-rejected\n'
    "     terminal, naming the tasks `reason` lists. Step I.2's Resume reconcile\n"
    '     is not entered.\n'
)
PROTOCOL_ERROR_BULLET_RAW = (
    '   - A non-zero exit status, and `protocol_error`: ABORT the phase\n'
    '     immediately with a clear report. For `protocol_error` the report quotes\n'
    '     `reason` as data; for a non-zero exit status it names Step I.0 and the\n'
    '     exit status (no document was printed). Step I.1 does not run.\n'
    '\n'
)
UNCHANGED_HANDLING_TEXT = (
    ("the `skip_to_i3` true bullet", SKIP_TO_I3_TRUE_BULLET_RAW),
    ("the `all_merged` false bullet", ALL_MERGED_FALSE_BULLET_RAW),
    ("the protocol-error bullet", PROTOCOL_ERROR_BULLET_RAW),
)


def _unchanged_handling_problems(step_i0):
    """AC-4: the bullets stay byte for byte, each once, and the Step A.6
    paragraph still follows them."""
    problems = [
        f"{label} is not in Step I.0 byte for byte"
        for label, raw in UNCHANGED_HANDLING_TEXT
        if step_i0.count(raw) != 1
    ]
    if "\n   " + STEP_A6_MARKER not in step_i0:
        problems.append("the Step A.6 paragraph does not stand where it stood")
    return problems


# ---------------------------------------------------------------------
# Expansion, word check and guard invocation (AC-4)
# ---------------------------------------------------------------------

_PLACEHOLDER_RE = re.compile(r"\{(entry_script|feature|project_root)\}")


def _shell_escape(value):
    """The form item 1 states: the value single-quoted as one whole argument,
    an embedded single quote written as close-quote, escaped quote,
    open-quote."""
    return "'" + value.replace("'", "'\\''") + "'"


def _no_escape(value):
    return value


def _double_quote(value):
    return '"' + value + '"'


def _expand(
    call_line,
    script=SAMPLE_SCRIPT,
    feature=SAMPLE_FEATURE,
    root=SAMPLE_ROOT,
    escape=_shell_escape,
):
    """Replace the three placeholders with their values, each passed through
    ESCAPE, in one pass over the line: a value that holds placeholder-looking
    text is never expanded again."""
    values = {
        "entry_script": escape(script),
        "feature": escape(feature),
        "project_root": escape(root),
    }
    return _PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], call_line)


def _expected_words(script, feature, root):
    return ["python3", script, "--feature", feature, "--project-root", root]


_ALLOWED_OUTSIDE_VALUES = re.compile(r"[A-Za-z0-9 ._/-]*")


def _residue_problems(expanded, escaped_values):
    """Anything outside the escaped values that is not a letter, a digit, a
    space or one of `._/-`: a placeholder, a brace, a `$`, a backtick, a
    shell operator or a newline left on the line."""
    rest = expanded
    for value in sorted(escaped_values, key=len, reverse=True):
        rest = rest.replace(value, "")
    if _ALLOWED_OUTSIDE_VALUES.fullmatch(rest):
        return []
    return [f"text left outside the escaped values: {rest!r} in {expanded!r}"]


def _split_words(expanded):
    lexer = shlex.shlex(expanded, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    return list(lexer)


def _word_problems(expanded, expected_words):
    """Split EXPANDED by POSIX shell word rules, shell operators included;
    the words must be exactly EXPECTED_WORDS (six of them)."""
    try:
        words = _split_words(expanded)
    except ValueError as exc:
        return [f"not splittable into shell words ({exc}): {expanded!r}"]
    if len(words) != len(expected_words):
        return [f"{len(words)} words instead of {len(expected_words)}: {words!r}"]
    if words != expected_words:
        return [f"words differ from the values: {words!r} != {expected_words!r}"]
    return []


def _expansion_problems(call_line, script, feature, root, escape=_shell_escape):
    expanded = _expand(call_line, script, feature, root, escape=escape)
    escaped = [_shell_escape(v) for v in (script, feature, root)]
    return _residue_problems(expanded, escaped) + _word_problems(
        expanded, _expected_words(script, feature, root)
    )


SPECIAL_FRAGMENTS = (
    ("a semicolon", "a;b"),
    ("a semicolon and a command", "x; touch y"),
    ("a command-substitution form of $", "$(whoami)"),
    ("a variable form of $", "$HOME"),
    ("a backtick", "back`tick"),
    ("a space", "with space"),
    ("a newline", "line\nbreak"),
    ("a single quote", "it's"),
    ("a double quote", 'say "hi"'),
    ("a leading dash", "-rf"),
    ("every one of them together", "-it's \"a\"; `b` $c $(e)\nf"),
)


def _value_sets():
    """(label, script path, feature, project root)."""
    sets = [
        ("sample set", SAMPLE_SCRIPT, SAMPLE_FEATURE, SAMPLE_ROOT),
        ("repository copy", REPO_SCRIPT, SAMPLE_FEATURE, SAMPLE_ROOT),
    ]
    for label, fragment in SPECIAL_FRAGMENTS:
        sets.append((f"feature holding {label}", SAMPLE_SCRIPT, fragment, SAMPLE_ROOT))
        sets.append((f"root that is {label}", SAMPLE_SCRIPT, SAMPLE_FEATURE, fragment))
        sets.append(
            (
                f"root holding {label}",
                SAMPLE_SCRIPT,
                SAMPLE_FEATURE,
                f"{SAMPLE_ROOT}/{fragment}/project",
            )
        )
        sets.append(
            (
                f"script path holding {label}",
                f"{SAMPLE_ROOT}/{fragment}/em-workflow/scripts/implement-entry.py",
                SAMPLE_FEATURE,
                SAMPLE_ROOT,
            )
        )
    return sets


def _guard_verdict(guard_path, command, batch):
    """'allow' / 'deny' / 'ask', '(silent)' when the guard prints nothing,
    or '(exit N)' when the guard itself fails."""
    env = dict(os.environ)
    env.pop("CLAUDE_BATCH", None)
    if batch:
        env["CLAUDE_BATCH"] = "1"
    proc = subprocess.run(
        [sys.executable, "-B", str(guard_path)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        capture_output=True,
        text=True,
        env=env,
    )
    if proc.returncode != 0:
        return "(exit %d)" % proc.returncode
    if not proc.stdout.strip():
        return "(silent)"
    return json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"]


def _passes(verdict):
    return verdict not in ("ask", "deny") and not verdict.startswith("(exit")


def _extract_call_line(step_i0):
    """The one fenced-block line that is the call line. Raises
    AssertionError naming the reason when Step I.0 has none or several."""
    lines = [
        line
        for block in _fenced_blocks(step_i0)
        for line in block
        if line.split()[:1] == ["python3"] and "{entry_script}" in line
    ]
    if not lines:
        raise AssertionError("Step I.0 has no call line")
    if len(lines) > 1:
        raise AssertionError(f"Step I.0 has more than one call line: {lines!r}")
    return lines[0]


# ---------------------------------------------------------------------
# Live document
# ---------------------------------------------------------------------


class LiveStepI0(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read()
        cls.step_i0 = _step_i0(cls.text)


class TestAC1CallLineAndResolution(LiveStepI0):
    """AC-1 (FR1, FR19; TS-18; TM-6)."""

    def test_heading_five_items_and_item_4_are_kept(self):
        self.assertEqual(_structure_problems(self.step_i0), [])

    def test_item_4_text_is_the_base_text(self):
        # Non-vacuity: the constant is the item of the verbatim base copy.
        self.assertIn(ITEM_4, PRE_CHANGE_STEP_I0)
        self.assertEqual(_item(PRE_CHANGE_STEP_I0, 4), ITEM_4)

    def test_call_line_is_the_only_line_of_the_only_fenced_block_in_item_1(self):
        self.assertEqual(_call_line_problems(self.step_i0), [])

    def test_item_1_states_resolution_escaping_and_the_exit_status_reading(self):
        self.assertEqual(_item1_problems(self.step_i0), [])

    def test_fallback_literals_stay_in_item_4_alone(self):
        self.assertEqual(_fallback_problems(self.step_i0), [])

    def test_negative_proof_pre_change_step_i0_lacks_the_call(self):
        self.assertTrue(_call_line_problems(PRE_CHANGE_STEP_I0))
        self.assertTrue(_item1_problems(PRE_CHANGE_STEP_I0))

    def test_negative_proof_pre_change_step_i0_is_well_formed_for_the_structure_matcher(self):
        # The matcher can PASS, not just fail: the base text keeps the
        # heading, the five items and item 4.
        self.assertEqual(_structure_problems(PRE_CHANGE_STEP_I0), [])
        self.assertEqual(_fallback_problems(PRE_CHANGE_STEP_I0), [])

    def test_negative_proof_removing_each_item_1_statement_is_detected(self):
        for phrase in ITEM1_PHRASES:
            with self.subTest(phrase=phrase[:48]):
                edited = _remove_in_item(self.step_i0, 1, phrase)
                self.assertTrue(_item1_problems(edited))

    def test_negative_proof_a_missing_item_or_an_extra_item_is_detected(self):
        without_item_3 = self.step_i0.replace(_item(self.step_i0, 3), "")
        self.assertNotEqual(without_item_3, self.step_i0)
        self.assertTrue(_structure_problems(without_item_3))
        with_item_6 = self.step_i0 + "6. An extra item.\n"
        self.assertTrue(_structure_problems(with_item_6))

    def test_negative_proof_a_changed_heading_is_detected(self):
        edited = self.step_i0.replace(STEP_I0_HEADING, "## Step I.0: Preconditions (new)", 1)
        self.assertTrue(_structure_problems(edited))

    def test_negative_proof_a_changed_item_4_is_detected(self):
        for old, new in (
            ("never cwd", "never the cwd"),
            ("fail-closed with", "fail-closed, with"),
            ("merge-task.sh", "merge-task.py"),
        ):
            with self.subTest(old=old):
                edited = self.step_i0.replace(ITEM_4, ITEM_4.replace(old, new, 1))
                self.assertNotEqual(edited, self.step_i0)
                self.assertTrue(_structure_problems(edited))

    def test_negative_proof_a_reflowed_item_4_is_detected(self):
        edited = self.step_i0.replace(ITEM_4, _normalize_ws(ITEM_4) + "\n")
        self.assertNotEqual(edited, self.step_i0)
        self.assertTrue(_structure_problems(edited))

    def test_negative_proof_a_second_fenced_block_is_detected(self):
        edited = self.step_i0 + "   ```bash\n   git status\n   ```\n"
        self.assertTrue(_call_line_problems(edited))

    def test_negative_proof_an_extra_line_next_to_the_call_line_is_detected(self):
        edited = self.step_i0.replace(
            "   " + CALL_LINE + "\n", "   " + CALL_LINE + "\n   echo done\n", 1
        )
        self.assertNotEqual(edited, self.step_i0)
        self.assertTrue(_call_line_problems(edited))

    def test_negative_proof_an_extra_token_after_the_call_line_is_detected(self):
        edited = self.step_i0.replace(CALL_LINE, CALL_LINE + " --json", 1)
        self.assertNotEqual(edited, self.step_i0)
        self.assertTrue(_call_line_problems(edited))

    def test_negative_proof_the_call_line_written_twice_is_detected(self):
        edited = self.step_i0 + "   Again: `" + CALL_LINE + "`.\n"
        self.assertTrue(_call_line_problems(edited))

    def test_negative_proof_the_call_line_in_another_item_is_detected(self):
        without = self.step_i0.replace("   " + CALL_LINE + "\n", "", 1)
        self.assertNotEqual(without, self.step_i0)
        moved = without.replace(
            "\n5. ", "\n5. X\n   ```bash\n   " + CALL_LINE + "\n   ```\n   ", 1
        )
        self.assertNotEqual(moved, without)
        problems = _call_line_problems(moved)
        self.assertTrue(any("not in item 1" in problem for problem in problems), problems)

    def test_negative_proof_a_call_line_that_names_the_script_by_path_is_detected(self):
        for named in (
            "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/implement-entry.py --feature "
            "{feature} --project-root {project_root}",
            "python3 em-workflow/scripts/implement-entry.py --feature {feature} "
            "--project-root {project_root}",
            "python3 ./scripts/implement-entry.py --feature {feature} "
            "--project-root {project_root}",
        ):
            with self.subTest(line=named[:48]):
                edited = self.step_i0.replace(CALL_LINE, named, 1)
                self.assertNotEqual(edited, self.step_i0)
                self.assertTrue(_call_line_problems(edited))

    def test_negative_proof_a_fallback_literal_restated_in_item_1_is_detected(self):
        for literal in FALLBACK_LITERALS:
            with self.subTest(literal=literal):
                edited = self.step_i0.replace(
                    "   ```\n", f"   ```\n   (search `{literal}`)\n", 1
                )
                self.assertNotEqual(edited, self.step_i0)
                self.assertTrue(_item1_problems(edited))
                self.assertTrue(_fallback_problems(edited))

    def test_negative_proof_a_fallback_literal_removed_from_item_4_is_detected(self):
        edited = self.step_i0.replace("`$HOME/.claude/skills`", "`skills`", 1)
        self.assertNotEqual(edited, self.step_i0)
        self.assertTrue(_fallback_problems(edited))
        self.assertTrue(_structure_problems(edited))


class TestAC2GateProbeAndData(LiveStepI0):
    """AC-2 (FR19; TS-18; TM-8)."""

    def test_item_2_keeps_the_gate_name_and_the_embedding_rule(self):
        self.assertEqual(_item2_problems(self.step_i0), [])

    def test_item_2_holds_the_phrase_identifier_validation_gate(self):
        self.assertIn("identifier validation gate", _item(self.step_i0, 2))

    def test_item_3_names_the_exact_probe_and_flock(self):
        self.assertEqual(_item3_problems(self.step_i0), [])

    def test_step_i0_states_the_documents_values_are_data(self):
        self.assertEqual(_data_problems(self.step_i0), [])

    def test_citations_elsewhere_in_the_document_are_unchanged(self):
        self.assertEqual(_citation_problems(self.text), [])

    def test_negative_proof_pre_change_step_i0_lacks_the_new_statements(self):
        self.assertTrue(_item2_problems(PRE_CHANGE_STEP_I0))
        self.assertTrue(_item3_problems(PRE_CHANGE_STEP_I0))
        self.assertTrue(_data_problems(PRE_CHANGE_STEP_I0))

    def test_negative_proof_pre_change_item_2_still_holds_the_gate_name(self):
        # Non-vacuity: the base item 2 already named the gate, so what the
        # rejection above shows is the missing script statement.
        self.assertIn("identifier validation gate", _item(PRE_CHANGE_STEP_I0, 2))
        self.assertIn("never sanitize, never proceed", _item(PRE_CHANGE_STEP_I0, 2))

    def test_negative_proof_removing_each_item_2_statement_is_detected(self):
        for phrase in ITEM2_PHRASES:
            with self.subTest(phrase=phrase[:48]):
                edited = _remove_in_item(self.step_i0, 2, phrase)
                self.assertTrue(_item2_problems(edited))

    def test_negative_proof_removing_each_item_3_statement_is_detected(self):
        for phrase in ITEM3_PHRASES:
            with self.subTest(phrase=phrase[:48]):
                edited = _remove_in_item(self.step_i0, 3, phrase)
                self.assertTrue(_item3_problems(edited))

    def test_negative_proof_a_plain_write_tree_probe_is_detected(self):
        edited = self.step_i0.replace(" --name-only HEAD HEAD", " HEAD HEAD", 1)
        self.assertNotEqual(edited, self.step_i0)
        self.assertTrue(_item3_problems(edited))

    def test_negative_proof_removing_the_data_statement_is_detected(self):
        edited = _remove_phrase(self.step_i0, DATA_PHRASE)
        self.assertTrue(_data_problems(edited))

    def test_negative_proof_a_document_that_copies_reason_text_into_a_command_is_detected(self):
        edited = self.step_i0.replace(
            "no text of it is copied into a command",
            "its text is copied into the next command",
            1,
        )
        self.assertNotEqual(edited, self.step_i0)
        self.assertTrue(_data_problems(edited))

    def test_negative_proof_a_dropped_citation_is_detected(self):
        for citation, _count in CITATIONS:
            with self.subTest(citation=citation):
                self.assertIn(citation, _normalize_ws(_outside_step_i0(self.text)))
                edited = _remove_outside_step_i0(self.text, citation)
                self.assertTrue(_citation_problems(edited))

    def test_negative_proof_an_added_citation_is_detected(self):
        for citation, _count in CITATIONS:
            with self.subTest(citation=citation):
                self.assertTrue(_citation_problems(self.text + f"\nSee {citation}.\n"))

    def test_negative_proof_a_step_i0_without_the_gate_name_is_detected(self):
        edited = self.text.replace(
            "**Fail-closed identifier validation gate**", "**Fail-closed gate**", 1
        )
        self.assertNotEqual(edited, self.text)
        self.assertTrue(_citation_problems(edited))
        self.assertTrue(_item2_problems(_step_i0(edited)))


class TestAC3ResultHandling(LiveStepI0):
    """AC-3 (FR19, NFR1; TS-18)."""

    def test_item_5_names_the_seven_routes_and_states_each_handling(self):
        self.assertEqual(_item5_problems(self.step_i0), [])

    def test_item_5_names_every_route_in_a_code_span(self):
        item5 = _item(self.step_i0, 5)
        missing = [route for route in ROUTES if f"`{route}`" not in item5]
        self.assertEqual(missing, [])

    def test_step_i0_spells_no_failed_kind_and_restates_no_route_condition(self):
        self.assertEqual(_scope_problems(self.step_i0), [])

    def test_the_step_a6_paragraph_remains_in_item_5_and_states_the_rework_route(self):
        problems = _phrase_problems(
            "item 5",
            _item(self.step_i0, 5),
            (
                "`skills/develop/SKILL.md` Step A.6",
                "`## Step A.6: failed からの入口`",
                "That restoration is returned as the `rework` route",
            ),
        )
        self.assertEqual(problems, [])

    def test_negative_proof_pre_change_step_i0_is_rejected(self):
        self.assertTrue(_item5_problems(PRE_CHANGE_STEP_I0))
        self.assertTrue(_scope_problems(PRE_CHANGE_STEP_I0))

    def test_negative_proof_removing_each_item_5_statement_is_detected(self):
        for phrase in ITEM5_PHRASES:
            with self.subTest(phrase=phrase[:48]):
                edited = _remove_in_item(self.step_i0, 5, phrase)
                self.assertTrue(_item5_problems(edited))

    def test_negative_proof_a_route_missing_from_item_5_is_detected(self):
        item5 = _item(self.step_i0, 5)
        for route in ROUTES:
            with self.subTest(route=route):
                edited_item = item5.replace(f"`{route}`", f"'{route}'")
                edited = self.step_i0.replace(item5, edited_item)
                self.assertNotEqual(edited, self.step_i0)
                problems = _item5_problems(edited)
                self.assertTrue(any(f"`{route}`" in problem for problem in problems), problems)

    def test_negative_proof_the_step_a6_paragraph_before_the_handling_is_detected(self):
        item5 = _item(self.step_i0, 5)
        start = item5.index(STEP_A6_MARKER)
        head, paragraph = item5[:start], item5[start:]
        reordered = "5. " + paragraph.rstrip("\n") + "\n\n   " + head[len("5. "):]
        edited = self.step_i0.replace(item5, reordered)
        self.assertNotEqual(edited, self.step_i0)
        problems = _item5_problems(edited)
        self.assertTrue(any("does not follow" in problem for problem in problems), problems)

    def test_negative_proof_a_step_i0_that_spells_failed_kind_is_detected(self):
        edited = self.step_i0 + "   The `failed_kind` field is read here.\n"
        self.assertTrue(_scope_problems(edited))

    def test_negative_proof_a_step_i0_that_restates_a_route_condition_is_detected(self):
        for marker in RESTATED_CONDITION_MARKERS:
            with self.subTest(marker=marker):
                edited = self.step_i0 + f"   A route needs {marker}.\n"
                self.assertTrue(_scope_problems(edited))

    def test_negative_proof_a_skip_route_that_still_runs_step_i2_is_detected(self):
        edited = self.step_i0.replace(
            "Step I.2 is skipped", "Step I.2 runs", 1
        )
        self.assertNotEqual(edited, self.step_i0)
        self.assertTrue(_item5_problems(edited))


def _remove_in_no_tasks_bullet(step_i0, phrase):
    """STEP_I0 with PHRASE cut out of the `no_tasks` bullet only (a phrase
    such as `Step I.1 runs as usual` also stands in the older bullets)."""
    bullet = _no_tasks_bullets(step_i0)[0]
    return step_i0.replace(bullet, _remove_phrase(bullet, phrase), 1)


class TestNoTasksRouteDocs(LiveStepI0):
    """cross-feature-plan-edit task0004, AC-1 to AC-4 (FR6, NFR5): Step I.0
    item 5 lists the `no_tasks` route and states its handling."""

    # -- AC-1: the route sentence --------------------------------------

    def test_ac1_item_5_names_no_tasks_in_a_code_span(self):
        self.assertIn("`no_tasks`", _item(self.step_i0, 5))

    def test_ac1_the_route_sentence_keeps_the_seven_route_phrase_and_adds_no_tasks(self):
        self.assertEqual(_no_tasks_route_sentence_problems(self.step_i0), [])

    def test_ac1_the_route_vocabulary_holds_the_eight_routes_of_the_script(self):
        self.assertEqual(len(ROUTES), 8)
        self.assertEqual(ROUTES[-1], "no_tasks")
        self.assertEqual(_item5_problems(self.step_i0), [])

    def test_ac1_negative_proof_pre_change_step_i0_is_rejected(self):
        self.assertTrue(_no_tasks_route_sentence_problems(PRE_CHANGE_STEP_I0))

    def test_ac1_negative_proof_a_route_sentence_without_no_tasks_is_detected(self):
        edited = _remove_in_item(self.step_i0, 5, ", or `no_tasks`")
        self.assertNotEqual(edited, self.step_i0)
        problems = _no_tasks_route_sentence_problems(edited)
        self.assertTrue(any("add `no_tasks`" in problem for problem in problems), problems)

    def test_ac1_negative_proof_a_reworded_seven_route_phrase_is_detected(self):
        item5 = _item(self.step_i0, 5)
        for old, new in (
            ("`all_merged` and `protocol_error`", "`all_merged`, `protocol_error`"),
            ("`route` is one of", "`route` is any of"),
            ("`infra_resume`, `mid_resume`", "`mid_resume`, `infra_resume`"),
        ):
            with self.subTest(old=old):
                edited = self.step_i0.replace(item5, item5.replace(old, new, 1), 1)
                self.assertNotEqual(edited, self.step_i0)
                problems = _no_tasks_route_sentence_problems(edited)
                self.assertTrue(
                    any("seven-route phrase" in problem for problem in problems), problems
                )

    def test_ac1_negative_proof_no_tasks_named_only_outside_the_route_sentence_is_detected(self):
        # The bullet alone names the route in a code span; the sentence that
        # lists the routes does not.
        edited = _remove_in_item(self.step_i0, 5, ", or `no_tasks`")
        self.assertIn("`no_tasks`", _item(edited, 5))
        self.assertTrue(_no_tasks_route_sentence_problems(edited))

    # -- AC-2: the handling bullet -------------------------------------

    def test_ac2_one_no_tasks_bullet_states_each_step_of_the_handling(self):
        self.assertEqual(_no_tasks_handling_problems(self.step_i0), [])

    def test_ac2_the_bullet_sits_before_the_step_a6_paragraph(self):
        item5 = _item(self.step_i0, 5)
        bullet = _no_tasks_bullets(self.step_i0)[0]
        self.assertLess(item5.index(bullet), item5.index(STEP_A6_MARKER))

    def test_ac2_each_statement_occurs_once_in_the_bullet(self):
        bullet = _normalize_ws(_no_tasks_bullets(self.step_i0)[0])
        for phrase in NO_TASKS_HANDLING_PHRASES + NO_TASKS_CITATION_PHRASES:
            with self.subTest(phrase=phrase[:48]):
                self.assertEqual(bullet.count(_normalize_ws(phrase)), 1)

    def test_ac2_the_statements_repeat_no_pinned_statement_of_the_older_bullets(self):
        # Each phrase of ITEM5_PHRASES must still occur once in item 5, so
        # that the removal proofs above keep resting on their own bullet.
        norm = _normalize_ws(_item(self.step_i0, 5))
        for phrase in ITEM5_PHRASES:
            with self.subTest(phrase=phrase[:48]):
                self.assertEqual(norm.count(_normalize_ws(phrase)), 1)

    def test_ac2_negative_proof_pre_change_step_i0_is_rejected(self):
        self.assertTrue(_no_tasks_handling_problems(PRE_CHANGE_STEP_I0))

    def test_ac2_negative_proof_removing_each_statement_is_detected(self):
        for phrase in NO_TASKS_HANDLING_PHRASES:
            with self.subTest(phrase=phrase[:48]):
                edited = _remove_in_no_tasks_bullet(self.step_i0, phrase)
                self.assertNotEqual(edited, self.step_i0)
                self.assertTrue(_no_tasks_handling_problems(edited))

    def test_ac2_negative_proof_a_step_i2_that_still_runs_is_detected(self):
        bullet = _no_tasks_bullets(self.step_i0)[0]
        # The statement wraps across a source line, so the edit reads
        # whitespace as the matchers do.
        runs = re.sub(r"Step I\.2\s+does\s+not\s+run", "Step I.2 runs", bullet, count=1)
        self.assertNotEqual(runs, bullet)
        edited = self.step_i0.replace(bullet, runs, 1)
        self.assertTrue(_no_tasks_handling_problems(edited))

    def test_ac2_negative_proof_a_missing_bullet_is_detected(self):
        bullet = _no_tasks_bullets(self.step_i0)[0]
        edited = self.step_i0.replace(bullet, "", 1)
        self.assertNotEqual(edited, self.step_i0)
        self.assertEqual(_no_tasks_bullets(edited), [])
        self.assertTrue(_no_tasks_handling_problems(edited))
        self.assertTrue(_no_tasks_scope_problems(edited))

    def test_ac2_negative_proof_a_second_bullet_is_detected(self):
        bullet = _no_tasks_bullets(self.step_i0)[0]
        edited = self.step_i0.replace(bullet, bullet + bullet, 1)
        self.assertEqual(len(_no_tasks_bullets(edited)), 2)
        self.assertTrue(_no_tasks_handling_problems(edited))
        self.assertTrue(_no_tasks_scope_problems(edited))

    def test_ac2_negative_proof_a_bullet_after_the_step_a6_paragraph_is_detected(self):
        bullet = _no_tasks_bullets(self.step_i0)[0]
        without = self.step_i0.replace(bullet, "", 1)
        self.assertNotEqual(without, self.step_i0)
        moved = without + bullet
        self.assertEqual(len(_no_tasks_bullets(moved)), 1)
        problems = _no_tasks_handling_problems(moved)
        self.assertTrue(any("Step A.6" in problem for problem in problems), problems)

    # -- AC-3: the citation and the scope ------------------------------

    def test_ac3_the_bullet_cites_section_2a_and_holds_nothing_the_script_owns(self):
        self.assertEqual(_no_tasks_scope_problems(self.step_i0), [])

    def test_ac3_step_i0_as_a_whole_spells_no_failed_kind_and_restates_no_condition(self):
        self.assertEqual(_scope_problems(self.step_i0), [])

    def test_ac3_negative_proof_removing_each_citation_statement_is_detected(self):
        for phrase in NO_TASKS_CITATION_PHRASES:
            with self.subTest(phrase=phrase[:48]):
                edited = _remove_in_no_tasks_bullet(self.step_i0, phrase)
                self.assertNotEqual(edited, self.step_i0)
                self.assertTrue(_no_tasks_scope_problems(edited))

    def test_ac3_negative_proof_a_citation_of_another_section_is_detected(self):
        bullet = _no_tasks_bullets(self.step_i0)[0]
        other = bullet.replace("section 2a", "section 2b", 1)
        self.assertNotEqual(other, bullet)
        edited = self.step_i0.replace(bullet, other, 1)
        self.assertTrue(_no_tasks_scope_problems(edited))

    def test_ac3_negative_proof_a_bullet_that_restates_a_condition_is_detected(self):
        bullet = _no_tasks_bullets(self.step_i0)[0]
        for marker in NO_TASKS_CONDITION_MARKERS:
            with self.subTest(marker=marker):
                edited = self.step_i0.replace(
                    bullet, bullet.rstrip("\n") + f" It holds when {marker}.\n", 1
                )
                self.assertNotEqual(edited, self.step_i0)
                problems = _no_tasks_scope_problems(edited)
                self.assertTrue(any("restates a condition" in problem for problem in problems), problems)

    def test_ac3_negative_proof_a_bullet_that_adds_a_gate_or_a_question_is_detected(self):
        bullet = _no_tasks_bullets(self.step_i0)[0]
        for text in (
            "A gate asks first.",
            "The gate_id is read.",
            "Use AskUserQuestion here.",
            "Is the queue empty?",
            "It fills a question_packet.",
        ):
            with self.subTest(text=text):
                edited = self.step_i0.replace(bullet, bullet.rstrip("\n") + f" {text}\n", 1)
                self.assertNotEqual(edited, self.step_i0)
                self.assertTrue(_no_tasks_scope_problems(edited))

    # -- AC-4: the older handling text stays ----------------------------

    def test_ac4_the_older_handling_bullets_and_the_step_a6_paragraph_are_unchanged(self):
        self.assertEqual(_unchanged_handling_problems(self.step_i0), [])

    def test_ac4_negative_proof_a_changed_older_bullet_is_detected(self):
        for label, raw in UNCHANGED_HANDLING_TEXT:
            with self.subTest(bullet=label):
                edited = self.step_i0.replace(raw, raw.replace("the", "The", 1), 1)
                self.assertNotEqual(edited, self.step_i0)
                self.assertTrue(_unchanged_handling_problems(edited))

    def test_ac4_negative_proof_a_dropped_older_bullet_is_detected(self):
        for label, raw in UNCHANGED_HANDLING_TEXT:
            with self.subTest(bullet=label):
                edited = self.step_i0.replace(raw, "", 1)
                self.assertNotEqual(edited, self.step_i0)
                self.assertTrue(_unchanged_handling_problems(edited))


class TestAC4EscapingAndGuards(LiveStepI0):
    """AC-4 (NFR6; TS-19; TM-5)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.call_line = _extract_call_line(cls.step_i0)

    def test_the_extracted_call_line_is_the_call_line(self):
        self.assertEqual(self.call_line, CALL_LINE)

    def test_every_value_set_leaves_nothing_behind_and_splits_into_six_words(self):
        for label, script, feature, root in _value_sets():
            with self.subTest(values=label):
                self.assertEqual(
                    _expansion_problems(self.call_line, script, feature, root), []
                )

    def test_the_sample_expansion_has_the_expected_shape(self):
        self.assertEqual(
            _expand(self.call_line),
            f"python3 '{SAMPLE_SCRIPT}' --feature '{SAMPLE_FEATURE}' "
            f"--project-root '{SAMPLE_ROOT}'",
        )

    def test_value_sets_hold_every_special_form_for_the_feature_the_root_and_the_script(self):
        sets = _value_sets()
        features = [feature for _label, _script, feature, _root in sets]
        roots = [root for _label, _script, _feature, root in sets]
        scripts = [script for _label, script, _feature, _root in sets]
        for _name, fragment in SPECIAL_FRAGMENTS:
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, features)
                self.assertIn(fragment, roots)
                self.assertTrue(any(fragment in script for script in scripts))
        for form in ("a semicolon", "a command-substitution", "a backtick", "a space",
                     "a newline", "a single quote", "a double quote", "a leading dash"):
            with self.subTest(form=form):
                self.assertTrue(any(form in name for name, _fragment in SPECIAL_FRAGMENTS))

    def test_escaping_is_single_quotes_with_an_embedded_quote_written_out(self):
        self.assertEqual(_shell_escape("it's"), "'it'\\''s'")
        self.assertEqual(_split_words(_shell_escape("it's")), ["it's"])

    def test_a_value_holding_placeholder_text_is_never_expanded_again(self):
        feature = "{project_root}{entry_script}"
        expanded = _expand(self.call_line, feature=feature)
        self.assertEqual(_split_words(expanded), _expected_words(SAMPLE_SCRIPT, feature, SAMPLE_ROOT))

    def test_every_expanded_line_passes_each_guard_without_and_with_claude_batch(self):
        for label, script, feature, root in _value_sets():
            expanded = _expand(self.call_line, script, feature, root)
            for name, path in GUARD_PATHS.items():
                for batch in (False, True):
                    with self.subTest(values=label, guard=name, claude_batch=batch):
                        verdict = _guard_verdict(path, expanded, batch)
                        self.assertTrue(
                            _passes(verdict),
                            f"{name} (CLAUDE_BATCH {'set' if batch else 'removed'}) "
                            f"judged {expanded!r}: {verdict}",
                        )

    def test_a_value_with_a_newline_reaches_the_guard_inside_the_json_input(self):
        expanded = _expand(self.call_line, feature="line\nbreak")
        self.assertIn("\n", expanded)
        self.assertEqual(json.loads(json.dumps({"command": expanded}))["command"], expanded)
        self.assertTrue(_passes(_guard_verdict(DESTRUCTIVE_GUARD_PATH, expanded, False)))

    def test_negative_proof_an_unescaped_value_with_a_semicolon_fails_the_word_check(self):
        for feature in ("a;b", "x; touch y", "a && b"):
            with self.subTest(feature=feature):
                problems = _expansion_problems(
                    self.call_line, SAMPLE_SCRIPT, feature, SAMPLE_ROOT, escape=_no_escape
                )
                self.assertTrue(problems)
                expanded = _expand(self.call_line, feature=feature, escape=_no_escape)
                self.assertTrue(
                    _word_problems(expanded, _expected_words(SAMPLE_SCRIPT, feature, SAMPLE_ROOT))
                )

    def test_negative_proof_an_unescaped_value_with_a_space_or_newline_fails(self):
        for feature in ("with space", "line\nbreak"):
            with self.subTest(feature=feature):
                self.assertTrue(
                    _expansion_problems(
                        self.call_line, SAMPLE_SCRIPT, feature, SAMPLE_ROOT, escape=_no_escape
                    )
                )

    def test_negative_proof_an_unescaped_substitution_or_backtick_fails(self):
        for root in ("$(whoami)", "back`tick", "$HOME"):
            with self.subTest(root=root):
                self.assertTrue(
                    _expansion_problems(
                        self.call_line, SAMPLE_SCRIPT, SAMPLE_FEATURE, root, escape=_no_escape
                    )
                )

    def test_negative_proof_a_double_quoted_value_with_dollar_is_detected(self):
        self.assertTrue(
            _expansion_problems(
                self.call_line, SAMPLE_SCRIPT, "$(whoami)", SAMPLE_ROOT, escape=_double_quote
            )
        )

    def test_negative_proof_a_placeholder_left_on_the_line_is_detected(self):
        for residue_line in (
            CALL_LINE,
            _expand(self.call_line) + " {extra}",
            _expand(self.call_line) + " $HOME",
            _expand(self.call_line) + "; echo x",
        ):
            with self.subTest(line=residue_line[:48]):
                self.assertTrue(
                    _residue_problems(
                        residue_line, [_shell_escape(v) for v in (SAMPLE_SCRIPT, SAMPLE_FEATURE, SAMPLE_ROOT)]
                    )
                )

    def test_negative_proof_a_word_check_fails_for_a_changed_word_count_or_value(self):
        expanded = _expand(self.call_line)
        self.assertEqual(_word_problems(expanded, _expected_words(SAMPLE_SCRIPT, SAMPLE_FEATURE, SAMPLE_ROOT)), [])
        self.assertTrue(_word_problems(expanded + " extra", _expected_words(SAMPLE_SCRIPT, SAMPLE_FEATURE, SAMPLE_ROOT)))
        self.assertTrue(_word_problems(expanded, _expected_words(SAMPLE_SCRIPT, "other", SAMPLE_ROOT)))
        self.assertTrue(_word_problems("python3 'unterminated", ["python3"]))

    def test_negative_proof_extraction_fails_naming_the_reason(self):
        with self.assertRaises(AssertionError) as ctx:
            _extract_call_line(PRE_CHANGE_STEP_I0)
        self.assertIn("no call line", str(ctx.exception))
        forged = self.step_i0 + f"   ```bash\n   {CALL_LINE}\n   ```\n"
        with self.assertRaises(AssertionError) as ctx:
            _extract_call_line(forged)
        self.assertIn("more than one call line", str(ctx.exception))

    def test_negative_proof_the_guard_check_rejects_a_forced_deletion(self):
        for batch in (False, True):
            with self.subTest(claude_batch=batch):
                verdict = _guard_verdict(
                    DESTRUCTIVE_GUARD_PATH,
                    "git branch -D em-workflow/some-feature/task0001",
                    batch,
                )
                self.assertFalse(_passes(verdict), verdict)

    def test_negative_proof_the_guard_check_rejects_a_script_run_through_a_shell(self):
        command = f"bash {PLUGIN_ROOT / 'scripts' / 'merge-git.py'}"
        for batch in (False, True):
            with self.subTest(claude_batch=batch):
                verdict = _guard_verdict(INTERPRETER_GUARD_PATH, command, batch)
                self.assertFalse(_passes(verdict), verdict)

    def test_negative_proof_a_guard_failure_is_not_a_pass(self):
        missing = REPO_ROOT / "em-workflow" / "hooks" / "no-such-guard.py"
        verdict = _guard_verdict(missing, "python3 x", False)
        self.assertTrue(verdict.startswith("(exit"), verdict)
        self.assertFalse(_passes(verdict))
        self.assertFalse(_passes("(exit 1)"))
        for verdict in ("allow", "(silent)"):
            self.assertTrue(_passes(verdict))
        for verdict in ("ask", "deny"):
            self.assertFalse(_passes(verdict))


class TestAC6Hygiene(unittest.TestCase):
    """AC-6 (NFR5, NFR7; TS-21)."""

    def test_own_imports_are_all_stdlib(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"), filename=__file__)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(imported)
        self.assertEqual(imported - set(sys.stdlib_module_names), set())

    def test_document_and_task_modules_hold_no_notion_url_and_no_real_home_path(self):
        notion = re.compile(
            r"https?://(?:[A-Za-z0-9-]+\.)*notion\.(?:so|site|com)(?![A-Za-z0-9-])",
            re.IGNORECASE,
        )
        home = os.path.normpath(os.path.expanduser("~"))
        home_pattern = None
        if len([part for part in home.split("/") if part]) >= 2:
            home_pattern = re.compile(re.escape(home) + r"(?![A-Za-z0-9._-])")
        paths = [IMPLEMENT_PHASE_PATH] + [
            Path(__file__).resolve().parent / name for name in THIS_TASK_MODULES
        ]
        for path in paths:
            with self.subTest(file=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertIsNone(notion.search(text))
                if home_pattern is not None:
                    self.assertIsNone(home_pattern.search(text))

    def test_module_writes_no_files(self):
        source = Path(__file__).read_text(encoding="utf-8")
        before = source[: source.index("class TestAC6Hygiene")]
        for needle in ("write_text(", "write_bytes(", ".mkdir(", "open(", "tempfile"):
            self.assertNotIn(needle, before)


if __name__ == "__main__":
    unittest.main()
