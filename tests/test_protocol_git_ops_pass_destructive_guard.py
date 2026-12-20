"""Tests for task0001 (implement-guard-compatible-git-ops): a document-
extraction test proving every in-scope git operation written in the
implement-phase protocol documents, as actually written (placeholders
expanded to concrete sample values), passes the repository's
`destructive-guard.py` unchanged (FR6), while two explicitly named,
known-unaddressed sites stay excluded (FR7).

Covers task0001 Acceptance Criteria
(feature-docs/implement-guard-compatible-git-ops/tasks/task0001.md):

- AC-5 (FR6, TS-6): the extraction test extracts at least one command from
  every in-scope site in the task plan's Part C table, leaves no
  placeholder unexpanded, and every extracted command is neither `deny`
  nor `ask` under the repository's `destructive-guard.py`.
  Later change (wake-task-cleanup-script): Step I.2.b step 4's git commands
  moved into the cleanup script, so the two step-4 sites ("I.2.b step 4
  worktree removal" and "I.2.b step 4 branch deletion") left the table;
  `tests/test_implement_phase_step4_cleanup_script.py` runs the step 4 call
  line through the guards instead.
- AC-6 (FR6, TS-7): a site with a missing anchor or zero extracted
  commands makes the extraction test fail, naming the site -- demonstrated
  by a negative proof running the per-site check over a sample lacking the
  command.
- AC-7 (FR6, FR7, TS-8): superseded by merged-task-branch-cleanup/task0001
  below -- the exclusion list is gone, and the two sites it named are sites
  of the table like the others.
- AC-8: this module uses only the standard library `unittest`, invokes the
  guard with `CLAUDE_BATCH` removed from its environment (and, since
  merged-task-branch-cleanup/task0001, also with it set), and writes no
  files.

Later change (merged-task-branch-cleanup/task0001; feature-docs/
merged-task-branch-cleanup/tasks/task0001.md, AC-6, FR10, TS-1): Step I.2.a's
clean re-attempt and Step I.2.c's route-back cleanup set a task's worktree
and branch aside (`git worktree move`, `git branch -m`) instead of deleting
them by force, so

- the exclusion list and its machinery are removed; "I.2.a resume guard clean
  re-attempt" (from the Clean re-attempt bullet to the approval-gate opening
  "Before launching, verify every `project_commands`"; the end anchor was
  "**Canonical worktree path**" until set-aside-launch-prompt-scripts/task0004
  removed that paragraph, IMPLEMENTATION.md Decision D2) and "I.2.c
  route-back cleanup" (from "Only once that commit" to
  "every {T} just reset)") are sites of the table, and each must yield at
  least one worktree move and at least one branch rename;
- the kind classification knows `worktree move` and `branch -m`, and the
  placeholder `{n}` expands to a sample integer;
- every extracted command of every site runs through the guard twice, with
  `CLAUDE_BATCH` removed from the child environment and with it set to a true
  value; neither run may answer `deny` or `ask`;
- no extracted command carries a forced flag; a sample holding one of the
  four old forced forms fails the per-site check, naming the site.

Later change (workflow-transition-script/task0003): the capture / refresh /
write / commit procedures of Step I.1, Step I.2.a's launch state, Step I.2.b's
wake, Step I.2.c's route-back, rejected path and abort, and Step I.3 are run by
`python3 {transition_script} --op ...` invocations, so their `git reset` spans
left the document. Those sites are now sites of the table whose kind is the
invocation (`transition_op:<op>`): each must yield at least one invocation of
the op it names, and every extracted invocation runs through the guard like a
git command does (`CLAUDE_BATCH` removed and set). The former reset sites stay
checked as negative proofs: the per-site check run over their regions for kind
`reset` fails, naming the site.

Later change (workflow-transition-script/task0008): the Branch & Worktree
Model's wake-phase refresh is one invocation of the locked refresh script
(`python3 {refresh_script} --feature {feature} --project-root {project_root}`),
so the site "Branch & Worktree Model refresh" now yields an invocation of kind
`refresh_script` and no `reset`; the launch site also holds the call line that
carries `--retried` and `--retry-round`, whose placeholders expand to sample
values. Both kinds of invocation run through the guard like a git command does.

Later change (workflow-transition-script/task0009): the capture and the refresh
of the exit-4 recoveries (phase-state.md's two, develop SKILL.md's exit-4
paragraph) and of develop Step A's resume entry are the same
`python3 {refresh_script} --feature ... --project-root ...` invocation, so
their `git rev-parse` and `git reset` spans left the documents. Those four
sites are sites of the table whose kind is the invocation (`refresh_script`):
each must yield at least one invocation, every extracted invocation runs
through the guard like a git command does (`CLAUDE_BATCH` removed and set),
and the per-site check for kind `reset` or `rev-parse` over their regions
fails, naming the site.

Later change (set-aside-launch-prompt-scripts/task0003): the set-aside of a
task's worktree and branch is the set-aside script's, so Step I.2.a's
Resume guard, Clean re-attempt bullet and set-aside paragraph and Step I.2.c's
route-back cleanup hold the script's call lines (`python3 {set_aside_script}
...`) and no `git worktree move` or `git branch -m` span any more. The two
former set-aside sites are now sites of the table whose kind is the set-aside
script's call-line invocation (`set_aside_script:<mode>`, the mode being
`set-aside`, `observe` or `record-failure`): "I.2.a resume guard clean
re-attempt" (from the Clean re-attempt bullet to the end of the set-aside
paragraph, IMPLEMENTATION.md D2) yields the set-aside and the record call
lines, "I.2.c route-back cleanup" (from "result's `committed` is true, clean
up" to the leftover-state sentence) yields the set-aside call line, and the
new site "I.2.a resume guard observe" (the Resume guard up to its Retry
bullet) yields the observe call line. Every extracted invocation runs through
the guard like a git command does (`CLAUDE_BATCH` removed and set), expands to
words with no placeholder left, and carries no forced flag; the per-site check
for the kinds `worktree_move` and `branch_rename` over the two former sites
fails, naming the site. The git-command machinery for those two kinds stays
for the synthetic samples of the forced-form negative proofs.

Later change (worker-scope-verify-script/task0012): the removal step of
create-spec's "Post-dispatch comparison" (from "3. **Remove any violation**" to
"4. **Evaluate whether HEAD moved**") defines the removal kinds `staged` and
`retain`; the `staged` kind names the one git command that removes the path's
index entry (`git -C {integration worktree} update-index --force-remove --
{path}`). That span is a site of the table ("create-spec removal step"): it must
yield at least one `update-index` command, which runs through the guard like
every other command (`CLAUDE_BATCH` removed and set) and carries no forced flag.

Later change (worker-scope-verify-script/task0020): the Stale handling step of
create-spec's "Post-dispatch comparison" syncs through the locked refresh
script's invocation (`python3 {refresh_script} --feature {feature}
--project-root {project_root}`), so its site ("create-spec stale handling") now
yields an invocation of kind `refresh_script` instead of a `reset`; the
invocation runs through the guard like every other command. The removal step
site stays: its new `unstage` kind reuses the `staged` command and names no
git command of its own.

Guard invocation contract (IMPLEMENTATION.md Shared Components): the
current Python interpreter, the repository copy of `destructive-guard.py`
(never an installed copy), stdin = one JSON object with `tool_name` =
`Bash` and `tool_input.command` = the command string (no `cwd` key),
`CLAUDE_BATCH` removed from the child environment, and in the second variant
set to `1` in the child environment only (this module never changes its own
environment). "Passes the guard" means exit 0 AND the verdict is neither
`deny` nor `ask` (`allow` and silent both pass).

Concrete sample values (IMPLEMENTATION.md Shared Components): feature slug
`some-feature`, task id `task0001`, set-aside number `{n}` = `2`, `{root}` =
`/home/user` (SPEC FR5; this unittest reuses the same root), integration
worktree `/home/user/.claude/worktrees/em-workflow/some-feature/integration`.

This module reads `em-workflow/references/implement-phase.md`,
`em-workflow/references/phase-state.md`, `em-workflow/skills/develop/SKILL.md`,
`em-workflow/references/phases/create-spec-phase.md` and invokes
`em-workflow/hooks/destructive-guard.py` as a child process. It does not
import from, and is not imported by, any other test module.
"""

import json
import os
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"
DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
CREATE_SPEC_PHASE_PATH = PLUGIN_ROOT / "references" / "phases" / "create-spec-phase.md"
GUARD_PATH = PLUGIN_ROOT / "hooks" / "destructive-guard.py"

# --- Concrete sample values (IMPLEMENTATION.md Shared Components) ----------

SAMPLE_ROOT = "/home/user"
SAMPLE_FEATURE = "some-feature"
SAMPLE_TASK = "task0001"
SAMPLE_N = "2"
SAMPLE_TASK_SECOND = "task0002"
SAMPLE_WT_ROOT = f"{SAMPLE_ROOT}/.claude/worktrees/em-workflow/{SAMPLE_FEATURE}"
SAMPLE_INTEGRATION_WT = f"{SAMPLE_WT_ROOT}/integration"
# worker-scope-verify-script/task0012: the path of a `staged` violation in the
# removal step's index-entry command.
SAMPLE_PATH = "feature-docs/some-feature/NEW.md"


def _read(path):
    return path.read_text(encoding="utf-8")


# --- Guard invocation (contract above) --------------------------------------


def _guard_env(batch):
    """The guard child's environment: `CLAUDE_BATCH` removed, or, when BATCH
    is true, set to a true value. Only the child's copy is touched."""
    env = dict(os.environ)
    env.pop("CLAUDE_BATCH", None)
    if batch:
        env["CLAUDE_BATCH"] = "1"
    return env


def _guard_verdict(command, batch=False):
    """Return the guard's verdict string for COMMAND: 'allow', 'deny',
    'ask', '(silent)' (no stdout -- withheld verdict) or '(exit N)' (the
    guard itself errored, N != 0). BATCH selects the `CLAUDE_BATCH` variant
    of the child environment."""
    env = _guard_env(batch)
    proc = subprocess.run(
        [sys.executable, str(GUARD_PATH)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        capture_output=True,
        text=True,
        env=env,
    )
    if proc.returncode != 0:
        return "(exit %d)" % proc.returncode
    if not proc.stdout.strip():
        return "(silent)"
    payload = json.loads(proc.stdout)
    return payload["hookSpecificOutput"]["permissionDecision"]


def passes_guard(command, batch=False):
    verdict = _guard_verdict(command, batch)
    return verdict not in ("deny", "ask") and not verdict.startswith("(exit")


# --- Extraction (task plan Part C, "Extraction rules") ---------------------

_CODE_SPAN_RE = re.compile(r"`([^`]+)`", re.DOTALL)
_FENCE_RE = re.compile(r"```[a-zA-Z0-9]*\n(.*?)```", re.DOTALL)

_GLOBAL_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}


def _normalize_candidate(raw):
    """Rule 1: an inline code span that wraps across lines is joined with a
    single space."""
    return re.sub(r"\s+", " ", raw).strip()


def _extract_candidates(text):
    """Rule 1/2: every inline code span and non-comment fenced-block line
    within TEXT that, after trimming, begins with `git`. Returns a list of
    (raw_command, start_offset) sorted by position, offsets relative to
    TEXT's own start (rule 6: a trailing shell comment on the same
    fenced-block line is kept -- fenced lines are never comment-stripped
    except whole-line comments).

    Fenced blocks are masked out (replaced with spaces, same length, so
    offsets stay valid) before the single-backtick inline-code-span regex
    runs over the remainder -- otherwise a ```-fenced block's own triple
    backticks get misread as single-backtick inline-code-span delimiters
    spanning the whole fenced body."""
    candidates = []

    masked = text
    for m in _FENCE_RE.finditer(text):
        masked = masked[: m.start()] + (" " * len(m.group(0))) + masked[m.end() :]

    for m in _CODE_SPAN_RE.finditer(masked):
        raw = _normalize_candidate(m.group(1))
        if _is_candidate(raw):
            candidates.append((raw, m.start()))

    for m in _FENCE_RE.finditer(text):
        body = m.group(1)
        body_start = m.start(1)
        offset = body_start
        pending = None
        pending_start = None
        for line in body.split("\n"):
            line_start = offset
            offset += len(line) + 1
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                pending = None
                continue
            if pending is not None:
                stripped = pending + " " + stripped
                line_start = pending_start
            if stripped.endswith("\\"):
                pending = stripped[:-1].rstrip()
                pending_start = line_start
                continue
            pending = None
            if _is_candidate(stripped):
                candidates.append((stripped, line_start))

    candidates.sort(key=lambda c: c[1])
    return candidates


def _classify_kind(raw_command):
    """Rule 2: the kind is the git subcommand, found after skipping git's
    global options and their values."""
    tokens = raw_command.split()
    if tokens[0] == "python3":
        # workflow-transition-script/task0003: the kind of an op invocation
        # is `transition_op:<op>`, the op being the word after `--op`.
        # workflow-transition-script/task0008: an invocation of the locked
        # refresh script has the kind `refresh_script`.
        try:
            words = shlex.split(raw_command)
            if words[1].endswith("/integration-refresh.py"):
                return "refresh_script"
            # set-aside-launch-prompt-scripts/task0003: the kind of an
            # invocation of the set-aside script is its mode.
            if words[1].endswith("/set-aside-task.py"):
                if "--observe" in words:
                    return "set_aside_script:observe"
                if "--record-failure" in words:
                    return "set_aside_script:record-failure"
                return "set_aside_script:set-aside"
            return "transition_op:" + words[words.index("--op") + 1]
        except (ValueError, IndexError):
            return "transition_op:"
    assert tokens[0] == "git"
    i = 1
    while i < len(tokens):
        tok = tokens[i]
        if tok in _GLOBAL_OPTS_WITH_VALUE:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        break
    if i >= len(tokens):
        return None
    sub = tokens[i]
    if sub == "reset":
        return "reset"
    if sub == "worktree" and i + 1 < len(tokens) and tokens[i + 1] == "remove":
        return "worktree_removal"
    if sub == "worktree" and i + 1 < len(tokens) and tokens[i + 1] == "move":
        return "worktree_move"
    if sub == "branch":
        if any(tok in ("-m", "--move") for tok in tokens[i + 1 :]):
            return "branch_rename"
        return "branch"
    return sub


SAMPLE_TRANSITION_SCRIPT = (
    f"{SAMPLE_ROOT}/.claude/plugins/cache/em-claude-plugins/em-workflow/1.2.3"
    "/scripts/workflow-transition.py"
)
SAMPLE_REFRESH_SCRIPT = (
    f"{SAMPLE_ROOT}/.claude/plugins/cache/em-claude-plugins/em-workflow/1.2.3"
    "/scripts/integration-refresh.py"
)
SAMPLE_SET_ASIDE_SCRIPT = (
    f"{SAMPLE_ROOT}/.claude/plugins/cache/em-claude-plugins/em-workflow/1.2.3"
    "/scripts/set-aside-task.py"
)
_OP_PLACEHOLDER_VALUES = {
    "{set_aside_script}": f"'{SAMPLE_SET_ASIDE_SCRIPT}'",
    "{transition_script}": f"'{SAMPLE_TRANSITION_SCRIPT}'",
    "{refresh_script}": f"'{SAMPLE_REFRESH_SCRIPT}'",
    "{project_root}": f"'{SAMPLE_ROOT}/project'",
    "{tasks}": "'task0001' 'task0002'",
    "{selection_extent}": "7",
    "{set_aside_failed}": "'task0002'",
    "{retried}": "'task0002'",
    "{retry_round}": "1",
    "{input_file}": "'/tmp/wake-input.json'",
    "{op}": "start",
}
OP_INVOCATION_PREFIX = "python3 {transition_script} "
REFRESH_INVOCATION_PREFIX = "python3 {refresh_script} "
SET_ASIDE_INVOCATION_PREFIX = "python3 {set_aside_script} "


def _is_candidate(command):
    """A git command, one `python3 {transition_script}` invocation, one
    `python3 {refresh_script}` invocation, or one `python3 {set_aside_script}`
    invocation."""
    return (
        command == "git"
        or command.startswith("git ")
        or command.startswith(OP_INVOCATION_PREFIX)
        or command.startswith(REFRESH_INVOCATION_PREFIX)
        or command.startswith(SET_ASIDE_INVOCATION_PREFIX)
    )


def _expand_placeholders(raw_command):
    """Rule 5: every integration-worktree spelling present at in-scope
    sites, plus `{feature}`, `{T}` and the set-aside number `{n}`, using the
    concrete sample values."""
    text = raw_command
    text = text.replace("{integration worktree の絶対パス}", SAMPLE_INTEGRATION_WT)
    text = text.replace("{integration_worktree}", SAMPLE_INTEGRATION_WT)
    text = text.replace("{integration worktree}", SAMPLE_INTEGRATION_WT)
    text = text.replace("$WT_ROOT", SAMPLE_WT_ROOT)
    text = text.replace("{feature}", SAMPLE_FEATURE)
    text = text.replace("{T}", SAMPLE_TASK)
    text = text.replace("{n}", SAMPLE_N)
    text = text.replace("{path}", SAMPLE_PATH)
    # workflow-transition-script/task0003: the placeholders of the op
    # invocation, each a single-quoted whole argument as the document states.
    for placeholder, value in _OP_PLACEHOLDER_VALUES.items():
        text = text.replace(placeholder, value)
    return text


def _assert_no_residue(expanded, site_name, raw_command):
    if "{" in expanded and "}" in expanded:
        raise AssertionError(
            f"{site_name}: unexpanded brace placeholder remains in {expanded!r} "
            f"(from {raw_command!r})"
        )
    if "$WT_ROOT" in expanded:
        raise AssertionError(
            f"{site_name}: unexpanded $WT_ROOT remains in {expanded!r} "
            f"(from {raw_command!r})"
        )


def _slice(text, start_anchor, end_anchor, search_start=0):
    start = text.index(start_anchor, search_start)
    end = text.index(end_anchor, start)
    return start, end


# --- Forced flags (merged-task-branch-cleanup/task0001, FR10) ---------------

_FORCED_FLAGS = ("-f", "-ff", "--force", "-D", "-M")


def _forced_flag(expanded_command):
    """The first forced flag the expanded command carries as a shell word of
    its own, or None. The four old forms -- `git branch -D`,
    `git branch -d --force`, `git worktree remove --force` and
    `git worktree remove -f` -- each carry one."""
    try:
        words = shlex.split(expanded_command)
    except ValueError:
        words = expanded_command.split()
    for word in words[1:]:
        if word in _FORCED_FLAGS:
            return word
    return None


# --- Per-site verification --------------------------------------------------


class SiteSpec:
    def __init__(self, name, path, start_anchor, end_anchor, kind, search_start=0):
        """KIND is one command kind or a tuple of kinds; the site must yield
        at least one extracted command of every kind named."""
        self.name = name
        self.path = path
        self.start_anchor = start_anchor
        self.end_anchor = end_anchor
        self.kinds = (kind,) if isinstance(kind, str) else tuple(kind)
        self.search_start = search_start


def _verify_site(spec, text=None):
    """Runs the full Part C check for one site: boundary resolution,
    extraction, at-least-one-of-every-kind, placeholder expansion + residue
    check, no forced flag, and guard pass with `CLAUDE_BATCH` removed and set.
    Raises AssertionError naming SPEC.name on any failure. Returns the list of
    (raw, expanded, kind) triples for every extracted candidate."""
    if text is None:
        text = _read(spec.path)

    try:
        start = text.index(spec.start_anchor, spec.search_start)
    except ValueError:
        raise AssertionError(f"{spec.name}: start anchor not found") from None
    try:
        end = text.index(spec.end_anchor, start)
    except ValueError:
        raise AssertionError(f"{spec.name}: end anchor not found") from None

    section = text[start:end]
    raw_candidates = _extract_candidates(section)

    kind_hits = {kind: 0 for kind in spec.kinds}
    results = []
    for raw, _local_offset in raw_candidates:
        expanded = _expand_placeholders(raw)
        _assert_no_residue(expanded, spec.name, raw)
        # Classified on the EXPANDED command: a raw placeholder such as
        # `{integration worktree}` (rule 5's space-containing spelling)
        # would otherwise split into two whitespace tokens and desync the
        # global-option skip below.
        kind = _classify_kind(expanded)
        if kind in kind_hits:
            kind_hits[kind] += 1
        forced = _forced_flag(expanded)
        if forced is not None:
            raise AssertionError(
                f"{spec.name}: command carries the forced flag {forced!r}: "
                f"{expanded!r}"
            )
        for batch in (False, True):
            if not passes_guard(expanded, batch):
                verdict = _guard_verdict(expanded, batch)
                variant = "CLAUDE_BATCH set" if batch else "CLAUDE_BATCH removed"
                raise AssertionError(
                    f"{spec.name}: command failed the guard with {variant} "
                    f"(verdict={verdict!r}): {expanded!r}"
                )
        results.append((raw, expanded, kind))

    for kind, hits in kind_hits.items():
        if hits == 0:
            raise AssertionError(
                f"{spec.name}: zero extracted commands of kind {kind!r}"
            )

    return results


# --- The in-scope site table (task plan Part C) -----------------------------

# merged-task-branch-cleanup/task0001: the two sites that were excluded while
# they spelled forced deletions. Each must yield a worktree move and a branch
# rename.
CLEAN_REATTEMPT_SITE = "I.2.a resume guard clean re-attempt"
ROUTEBACK_CLEANUP_SITE = "I.2.c route-back cleanup"
OBSERVE_SITE = "I.2.a resume guard observe"
# The git-command kinds the two former sites yielded (the machinery for them
# stays for the synthetic forced-form samples below).
SET_ASIDE_KINDS = ("worktree_move", "branch_rename")
# set-aside-launch-prompt-scripts/task0003: the kinds the sites yield now, the
# call lines of the set-aside script.
SET_ASIDE_CALL_KIND = "set_aside_script:set-aside"
RECORD_CALL_KIND = "set_aside_script:record-failure"
OBSERVE_CALL_KIND = "set_aside_script:observe"
CLEAN_REATTEMPT_KINDS = (SET_ASIDE_CALL_KIND, RECORD_CALL_KIND)
ROUTEBACK_CLEANUP_KINDS = (SET_ASIDE_CALL_KIND,)
OBSERVE_KINDS = (OBSERVE_CALL_KIND,)
# The anchors (IMPLEMENTATION.md D2): the Clean site ends where the set-aside
# paragraph ends (a label task0003 owns, never the Launch prompt paragraph that
# task0004 owns), the cleanup site where its leftover-state sentence begins.
CLEAN_REATTEMPT_START = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep):"
)
CLEAN_REATTEMPT_END = "worktree automatically."
ROUTEBACK_CLEANUP_START = "result's `committed` is true, clean up"
ROUTEBACK_CLEANUP_END = "this order's one residual leftover state"
OBSERVE_START = "**Resume guard**"
OBSERVE_END = "- Retry on the same worktree (user chose"


def _implement_phase_sites(text):
    i2a_start, i2a_end = _slice(
        text, "### I.2.a: Launch phase", "### I.2.b: Wake phase"
    )
    i2c_start, i2c_end = _slice(
        text,
        "### I.2.c: Failed handling",
        "### Supporting cast: journal, hooks, resume",
    )

    return [
        SiteSpec(
            "Branch & Worktree Model refresh",
            IMPLEMENT_PHASE_PATH,
            "## Branch & Worktree Model",
            "## Step I.0",
            # workflow-transition-script/task0008: the refresh is the locked
            # refresh script's invocation, not a hand-written `git reset`.
            "refresh_script",
        ),
    ] + _op_sites(text) + [
        # merged-task-branch-cleanup/task0001: the two former exclusions;
        # set-aside-launch-prompt-scripts/task0003: their set-aside is the
        # set-aside script's call line. (Decision D2: the Clean site ends at the
        # end of the set-aside paragraph, so it holds neither the Canonical
        # worktree path nor the Launch prompt paragraph.)
        SiteSpec(
            OBSERVE_SITE,
            IMPLEMENT_PHASE_PATH,
            OBSERVE_START,
            OBSERVE_END,
            OBSERVE_KINDS,
            search_start=i2a_start,
        ),
        SiteSpec(
            CLEAN_REATTEMPT_SITE,
            IMPLEMENT_PHASE_PATH,
            CLEAN_REATTEMPT_START,
            CLEAN_REATTEMPT_END,
            CLEAN_REATTEMPT_KINDS,
            search_start=i2a_start,
        ),
        SiteSpec(
            ROUTEBACK_CLEANUP_SITE,
            IMPLEMENT_PHASE_PATH,
            ROUTEBACK_CLEANUP_START,
            ROUTEBACK_CLEANUP_END,
            ROUTEBACK_CLEANUP_KINDS,
            search_start=i2c_start,
        ),
    ]


# workflow-transition-script/task0003: the sites whose procedures are the
# transition script's. Each yields at least one invocation of its op(s).
OP_SITE_NAMES = (
    "Step I.1 start op",
    "I.2.a launch op",
    "I.2.a launch-prompt terminal abort op",
    "I.2.b wake op",
    "I.2.c route-back, rejected path and abort ops",
    "Step I.3 complete op",
)
# The former reset sites, each one the region of an op site above (the
# regions are the ones the op invocations now stand in).
FORMER_RESET_SITE_NAMES = (
    "Step I.1 refresh",
    "I.2.a step 2 refresh",
    "I.2.b step 2 refresh",
    "I.2.c refresh",
    "Step I.3 refresh",
)


def _op_sites(text):
    i2a_start = text.index("### I.2.a: Launch phase")
    i2b_start = text.index("### I.2.b: Wake phase")
    i2c_start = text.index("### I.2.c: Failed handling")
    return [
        SiteSpec(
            "Step I.1 start op",
            IMPLEMENT_PHASE_PATH,
            "## Step I.1",
            "## Step I.2",
            "transition_op:start",
        ),
        SiteSpec(
            "I.2.a launch op",
            IMPLEMENT_PHASE_PATH,
            "**Journal re-read and write set**",
            "**End the turn**",
            "transition_op:launch",
            search_start=i2a_start,
        ),
        # set-aside-launch-prompt-scripts/task0004: the two terminal abort
        # sites (the Control-character check and the Plan-path check) became
        # the one terminal of the Launch prompt paragraph, which runs
        # build-launch-prompt.py and aborts through the same `abort` op.
        SiteSpec(
            "I.2.a launch-prompt terminal abort op",
            IMPLEMENT_PHASE_PATH,
            "**Launch prompt**",
            "Before launching, verify every `project_commands`",
            "transition_op:abort",
            search_start=i2a_start,
        ),
        SiteSpec(
            "I.2.b wake op",
            IMPLEMENT_PHASE_PATH,
            "2. **Run the wake op**",
            "3. **Update workflow.yaml, then commit**",
            "transition_op:wake",
            search_start=i2b_start,
        ),
        SiteSpec(
            "I.2.c route-back, rejected path and abort ops",
            IMPLEMENT_PHASE_PATH,
            "### I.2.c: Failed handling",
            "### Supporting cast: journal, hooks, resume",
            (
                "transition_op:routeback",
                "transition_op:gate-rejected",
                "transition_op:abort",
            ),
            search_start=i2c_start,
        ),
        SiteSpec(
            "Step I.3 complete op",
            IMPLEMENT_PHASE_PATH,
            "## Step I.3: Phase completion",
            "## Failure containment",
            "transition_op:complete",
        ),
    ]


def _phase_state_sites():
    return [
        SiteSpec(
            "Phase-state exit-4 recovery",
            PHASE_STATE_PATH,
            "### Phase-state exit-4 recovery",
            "### Artifact-commit exit-4 recovery",
            # workflow-transition-script/task0009: the capture and the refresh
            # are one invocation of the refresh script.
            "refresh_script",
        ),
        SiteSpec(
            "Artifact-commit exit-4 recovery",
            PHASE_STATE_PATH,
            "### Artifact-commit exit-4 recovery",
            "### Consecutive retry limit",
            "refresh_script",
        ),
    ]


def _develop_skill_sites():
    return [
        SiteSpec(
            "develop Step A refresh",
            DEVELOP_SKILL_PATH,
            "## Step A:",
            "\n### tier 決定\n",
            "refresh_script",
        ),
        SiteSpec(
            "develop exit-4 recovery",
            DEVELOP_SKILL_PATH,
            "**exit-4 リカバリ**",
            "**batch: verify の cap 到達",
            # workflow-transition-script/task0009: the capture and the refresh
            # are one invocation of the refresh script.
            "refresh_script",
        ),
    ]


def _create_spec_phase_sites():
    return [
        # worker-scope-verify-script/task0020 (D6): the Stale handling step
        # syncs through the locked refresh script's invocation, not a
        # hand-written `git reset`.
        SiteSpec(
            "create-spec stale handling",
            CREATE_SPEC_PHASE_PATH,
            "5. **Stale handling**:",
            "Running step 1 before evaluating",
            "refresh_script",
        ),
        # worker-scope-verify-script/task0012: the removal step of the
        # post-dispatch comparison names the git command that removes the
        # index entry of a `staged` violation; it must pass the guard like
        # every other in-scope command.
        SiteSpec(
            "create-spec removal step",
            CREATE_SPEC_PHASE_PATH,
            "3. **Remove any violation**",
            "4. **Evaluate whether HEAD moved**",
            "update-index",
        ),
    ]


def _all_sites(implement_phase_text):
    return (
        _implement_phase_sites(implement_phase_text)
        + _phase_state_sites()
        + _develop_skill_sites()
        + _create_spec_phase_sites()
    )


# --- AC-5: every in-scope site extracts, expands and passes ----------------


class TestEveryInScopeSiteExtractsAndPasses(unittest.TestCase):
    """AC-5 (FR6, TS-6)."""

    @classmethod
    def setUpClass(cls):
        cls.implement_phase_text = _read(IMPLEMENT_PHASE_PATH)
        cls.sites = _all_sites(cls.implement_phase_text)

    def test_every_site_yields_and_passes(self):
        # `_verify_site` runs every extracted command through the guard with
        # `CLAUDE_BATCH` removed and with it set (merged-task-branch-cleanup/
        # task0001).
        for spec in self.sites:
            with self.subTest(site=spec.name):
                text = (
                    self.implement_phase_text
                    if spec.path == IMPLEMENT_PHASE_PATH
                    else _read(spec.path)
                )
                results = _verify_site(spec, text=text)
                self.assertGreaterEqual(len(results), 1)


# --- AC-6: missing anchor / zero extraction fails, naming the site ---------


class TestMissingAnchorOrZeroExtractionFailsNamingSite(unittest.TestCase):
    """AC-6 (FR6, TS-7): negative proof -- the per-site check run over a
    sample lacking the anchor, or lacking the command, fails and names the
    site."""

    def test_missing_start_anchor_names_the_site(self):
        spec = SiteSpec(
            "synthetic-missing-anchor-site",
            IMPLEMENT_PHASE_PATH,
            "### This Heading Does Not Exist In The Document",
            "## Step I.0",
            "reset",
        )
        sample = "no anchors here at all"
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))

    def test_zero_commands_of_kind_names_the_site(self):
        spec = SiteSpec(
            "synthetic-empty-site",
            IMPLEMENT_PHASE_PATH,
            "START-ANCHOR",
            "END-ANCHOR",
            "reset",
        )
        sample = (
            "START-ANCHOR\nThis section mentions no git command at all, "
            "only prose.\nEND-ANCHOR"
        )
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("zero extracted commands", str(ctx.exception))

    def test_wrong_kind_only_still_names_the_site(self):
        # A site expecting `reset` but whose only candidate is a `branch`
        # command must still fail as zero-of-kind, not pass vacuously.
        spec = SiteSpec(
            "synthetic-wrong-kind-site",
            IMPLEMENT_PHASE_PATH,
            "START-ANCHOR",
            "END-ANCHOR",
            "reset",
        )
        sample = (
            "START-ANCHOR\n"
            "`git -C {integration_worktree} branch -d \"em-workflow/{feature}/{T}\"`\n"
            "END-ANCHOR"
        )
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))


# --- AC-6 (merged-task-branch-cleanup/task0001): no exclusion list; the two
# former exclusions are sites; no forced flag; old forced forms fail ----------

# Pre-change wording of the two former exclusions, captured verbatim from
# `em-workflow/references/implement-phase.md` at this task's base revision.
OLD_CLEAN_REATTEMPT_BULLET = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep): "
    "first\n"
    '  `git worktree remove --force "$WT_ROOT/{T}"` and\n'
    '  `git branch -D "em-workflow/{feature}/{T}"`, then recreate the '
    "worktree and\n"
    "  branch from the current integration branch as above.\n"
)
OLD_ROUTEBACK_CONSEQUENCE = (
    "Only once that commit\n"
    "  succeeds, clean up worktrees and branches for exactly the tasks the\n"
    "  write set just reset — the gate stays the single owner\n"
    "  of that decision, this sentence adding no filter of its own, only the\n"
    "  consequence (`git worktree remove --force\n"
    '  "$WT_ROOT/{T}"`; `git branch -D "em-workflow/{feature}/{T}"`, for\n'
    "  every {T} just reset) — this order's one residual leftover state"
)
# The four old forced forms, one per sample.
OLD_FORCED_FORMS = (
    'git branch -D "em-workflow/{feature}/{T}"',
    'git branch -d --force "em-workflow/{feature}/{T}"',
    'git worktree remove --force "$WT_ROOT/{T}"',
    'git worktree remove -f "$WT_ROOT/{T}"',
)
# A well-formed site body: one worktree move and one branch rename.
SET_ASIDE_SAMPLE_BODY = (
    '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`\n'
    '`git branch -m "em-workflow/{feature}/{T}" '
    '"em-workflow/{feature}/retired/{T}-{n}"`\n'
)


def _synthetic_site(name="synthetic-set-aside-site", kinds=SET_ASIDE_KINDS):
    return SiteSpec(
        name, IMPLEMENT_PHASE_PATH, "START-ANCHOR", "END-ANCHOR", kinds
    )


class TestNoExclusionListAndSetAsideSites(unittest.TestCase):
    """AC-6 (FR10, TS-1): the exclusion list is gone; both former exclusions
    are sites that each yield a worktree move and a branch rename; no
    extracted command carries a forced flag; a sample holding an old forced
    form fails the per-site check naming the site."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(IMPLEMENT_PHASE_PATH)
        cls.sites = {spec.name: spec for spec in _all_sites(cls.text)}

    def test_module_defines_no_exclusion_machinery(self):
        import inspect

        module = sys.modules[__name__]
        self.assertFalse(hasattr(module, "_exclusion_spans"))
        self.assertFalse(hasattr(module, "_inside_any"))
        self.assertNotIn("exclusions", inspect.signature(_verify_site).parameters)

    def test_both_former_exclusions_are_sites_of_the_table(self):
        self.assertIn(CLEAN_REATTEMPT_SITE, self.sites)
        self.assertIn(ROUTEBACK_CLEANUP_SITE, self.sites)
        self.assertIn(OBSERVE_SITE, self.sites)
        for name, kinds in (
            (CLEAN_REATTEMPT_SITE, CLEAN_REATTEMPT_KINDS),
            (ROUTEBACK_CLEANUP_SITE, ROUTEBACK_CLEANUP_KINDS),
            (OBSERVE_SITE, OBSERVE_KINDS),
        ):
            with self.subTest(site=name):
                self.assertEqual(self.sites[name].kinds, kinds)
                self.assertEqual(self.sites[name].path, IMPLEMENT_PHASE_PATH)

    def test_each_former_exclusion_yields_a_worktree_move_and_a_branch_rename(
        self,
    ):
        """Name kept for the records that cite it (set-aside-launch-prompt-
        scripts/task0003): each former exclusion now yields the set-aside
        script's call lines and neither of the two git kinds it held before."""
        for name, kinds in (
            (CLEAN_REATTEMPT_SITE, CLEAN_REATTEMPT_KINDS),
            (ROUTEBACK_CLEANUP_SITE, ROUTEBACK_CLEANUP_KINDS),
            (OBSERVE_SITE, OBSERVE_KINDS),
        ):
            with self.subTest(site=name):
                results = _verify_site(self.sites[name], text=self.text)
                found = [kind for _raw, _expanded, kind in results]
                for kind in kinds:
                    self.assertGreaterEqual(found.count(kind), 1, found)
                # IMPLEMENTATION.md D4: no inline git span of the set-aside
                # (worktree move, branch rename) is left at these sites.
                self.assertNotIn("worktree_move", found)
                self.assertNotIn("branch_rename", found)

    def test_negative_proof_the_former_git_kinds_are_no_longer_yielded(self):
        # The per-site check for the two git kinds the sites held before the
        # set-aside script took them over fails over the same regions,
        # naming the site: the sites are not silently kept as vacuous passes.
        for name in (CLEAN_REATTEMPT_SITE, ROUTEBACK_CLEANUP_SITE):
            for kind in SET_ASIDE_KINDS:
                with self.subTest(site=name, kind=kind):
                    old = self.sites[name]
                    spec = SiteSpec(
                        name,
                        old.path,
                        old.start_anchor,
                        old.end_anchor,
                        kind,
                        search_start=old.search_start,
                    )
                    with self.assertRaises(AssertionError) as ctx:
                        _verify_site(spec, text=self.text)
                    self.assertIn(name, str(ctx.exception))
                    self.assertIn(
                        "zero extracted commands of kind %r" % kind, str(ctx.exception)
                    )

    def test_no_extracted_command_of_any_site_carries_a_forced_flag(self):
        for spec in self.sites.values():
            with self.subTest(site=spec.name):
                text = (
                    self.text
                    if spec.path == IMPLEMENT_PHASE_PATH
                    else _read(spec.path)
                )
                for raw, expanded, _kind in _verify_site(spec, text=text):
                    self.assertIsNone(_forced_flag(expanded), raw)

    def test_the_set_aside_commands_expand_to_the_contract_words(self):
        """Name kept for the records that cite it: the set-aside commands are
        the script's call lines now, and each expands to the contract's words."""
        project = f"{SAMPLE_ROOT}/project"
        common = [
            "--project-root", project,
            "--feature", SAMPLE_FEATURE,
            "--task", SAMPLE_TASK,
        ]
        expected = {
            SET_ASIDE_CALL_KIND: ["python3", SAMPLE_SET_ASIDE_SCRIPT] + common,
            RECORD_CALL_KIND: [
                "python3", SAMPLE_SET_ASIDE_SCRIPT, "--record-failure"
            ] + common,
            OBSERVE_CALL_KIND: [
                "python3", SAMPLE_SET_ASIDE_SCRIPT, "--observe"
            ] + common,
        }
        for name in (CLEAN_REATTEMPT_SITE, ROUTEBACK_CLEANUP_SITE, OBSERVE_SITE):
            results = _verify_site(self.sites[name], text=self.text)
            for _raw, expanded, kind in results:
                if kind in expected:
                    with self.subTest(site=name, kind=kind):
                        self.assertEqual(shlex.split(expanded), expected[kind])


# set-aside-launch-prompt-scripts/task0003: verbatim excerpts of the base
# revision (commit d93b70a1f26094e85ede4b9f850d614fb744da0d) of the two sites,
# before the set-aside script's call lines replaced their git spans. The
# negative proof of the re-pinned kinds: the per-site check for the call-line
# kinds fails on them, naming the site.
BASE_CLEAN_REATTEMPT_BULLET_AND_MOVES = (
    "- Clean re-attempt (fresh implementer, no prior branch state to keep): first\n"
    "  set T aside by the set-aside paragraph below, then, only when that set-aside\n"
    "  had no failure, recreate the worktree and branch from the current\n"
    "  integration branch with the `git worktree add -b` above.\n"
    "\n"
    "Third, only when the worktree source is\n"
    "present, move the worktree with\n"
    '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`. Fourth, only\n'
    "when the branch source is present, rename the branch, with the same `{n}`, with\n"
    '`git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"`.\n'
)
BASE_ROUTEBACK_CLEANUP_CONSEQUENCE = (
    "result's `committed` is true, clean up worktrees and branches for exactly the tasks the\n"
    "  write set just reset — the gate stays the single owner\n"
    "  of that decision, this sentence adding no filter of its own, only the\n"
    "  consequence (Step I.2.a's set-aside paragraph, its worktree move\n"
    '  `git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"` and its\n'
    "  branch rename\n"
    '  `git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"`,\n'
    "  for every {T} just reset) — this order's one residual leftover state is the\n"
)


class TestCallLineKindsFailOnTheBaseSites(unittest.TestCase):
    """The re-pinned kinds are not vacuous: the base revision's git spans
    (a worktree move and a branch rename) yield none of them, so the per-site
    check for the call-line kinds fails on the base text, naming the site."""

    def test_the_base_clean_reattempt_site_yields_no_call_line(self):
        spec = SiteSpec(
            CLEAN_REATTEMPT_SITE,
            IMPLEMENT_PHASE_PATH,
            CLEAN_REATTEMPT_START,
            CLEAN_REATTEMPT_END,
            CLEAN_REATTEMPT_KINDS,
        )
        sample = BASE_CLEAN_REATTEMPT_BULLET_AND_MOVES + CLEAN_REATTEMPT_END
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(CLEAN_REATTEMPT_SITE, str(ctx.exception))
        self.assertIn("zero extracted commands of kind", str(ctx.exception))

    def test_the_base_routeback_cleanup_site_yields_no_call_line(self):
        spec = SiteSpec(
            ROUTEBACK_CLEANUP_SITE,
            IMPLEMENT_PHASE_PATH,
            ROUTEBACK_CLEANUP_START,
            ROUTEBACK_CLEANUP_END,
            ROUTEBACK_CLEANUP_KINDS,
        )
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=BASE_ROUTEBACK_CLEANUP_CONSEQUENCE)
        self.assertIn(ROUTEBACK_CLEANUP_SITE, str(ctx.exception))
        self.assertIn(
            "zero extracted commands of kind 'set_aside_script:set-aside'",
            str(ctx.exception),
        )

    def test_the_base_spans_are_the_git_commands_the_sites_held(self):
        for sample in (
            BASE_CLEAN_REATTEMPT_BULLET_AND_MOVES,
            BASE_ROUTEBACK_CLEANUP_CONSEQUENCE,
        ):
            kinds = {
                _classify_kind(_expand_placeholders(raw))
                for raw, _offset in _extract_candidates(sample)
            }
            self.assertTrue({"worktree_move", "branch_rename"} <= kinds, kinds)

    def test_the_kind_of_each_call_line_is_its_mode(self):
        for mode_flag, kind in (
            ("", SET_ASIDE_CALL_KIND),
            ("--record-failure ", RECORD_CALL_KIND),
            ("--observe ", OBSERVE_CALL_KIND),
        ):
            command = _expand_placeholders(
                "python3 {set_aside_script} " + mode_flag
                + "--project-root {project_root} --feature {feature} --task {T}"
            )
            self.assertEqual(_classify_kind(command), kind)


class TestForcedFormsFailTheSiteCheck(unittest.TestCase):
    """AC-6 negative proof: a sample holding one of the four old forced forms
    fails the per-site check and names the site; the same sample without it
    passes, so the failure is the forced form's."""

    def test_the_well_formed_sample_passes_with_both_batch_variants(self):
        sample = "START-ANCHOR\n" + SET_ASIDE_SAMPLE_BODY + "END-ANCHOR"
        results = _verify_site(_synthetic_site(), text=sample)
        self.assertEqual(
            [kind for _raw, _expanded, kind in results],
            ["worktree_move", "branch_rename"],
        )

    def test_each_old_forced_form_fails_naming_the_site(self):
        for form in OLD_FORCED_FORMS:
            with self.subTest(form=form):
                spec = _synthetic_site(name="synthetic-forced-form-site")
                sample = (
                    "START-ANCHOR\n"
                    + SET_ASIDE_SAMPLE_BODY
                    + f"`{form}`\n"
                    + "END-ANCHOR"
                )
                with self.assertRaises(AssertionError) as ctx:
                    _verify_site(spec, text=sample)
                self.assertIn(spec.name, str(ctx.exception))
                self.assertIn("forced flag", str(ctx.exception))

    def test_the_old_clean_reattempt_bullet_fails_naming_its_site(self):
        spec = SiteSpec(
            CLEAN_REATTEMPT_SITE,
            IMPLEMENT_PHASE_PATH,
            CLEAN_REATTEMPT_START,
            CLEAN_REATTEMPT_END,
            CLEAN_REATTEMPT_KINDS,
        )
        sample = OLD_CLEAN_REATTEMPT_BULLET + "\n" + CLEAN_REATTEMPT_END
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(CLEAN_REATTEMPT_SITE, str(ctx.exception))

    def test_the_old_routeback_consequence_fails_naming_its_site(self):
        spec = SiteSpec(
            ROUTEBACK_CLEANUP_SITE,
            IMPLEMENT_PHASE_PATH,
            "Only once that commit",
            "every {T} just reset)",
            ROUTEBACK_CLEANUP_KINDS,
        )
        sample = OLD_ROUTEBACK_CONSEQUENCE
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(ROUTEBACK_CLEANUP_SITE, str(ctx.exception))

    def test_a_site_without_a_rename_fails_naming_the_site(self):
        spec = _synthetic_site(name="synthetic-move-only-site")
        sample = (
            "START-ANCHOR\n"
            '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`\n'
            "END-ANCHOR"
        )
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("branch_rename", str(ctx.exception))

    def test_a_site_without_a_move_fails_naming_the_site(self):
        spec = _synthetic_site(name="synthetic-rename-only-site")
        sample = (
            "START-ANCHOR\n"
            '`git branch -m "em-workflow/{feature}/{T}" '
            '"em-workflow/{feature}/retired/{T}-{n}"`\n'
            "END-ANCHOR"
        )
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("worktree_move", str(ctx.exception))

    def test_the_forced_flag_check_names_each_of_the_four_old_forms(self):
        for form in OLD_FORCED_FORMS:
            with self.subTest(form=form):
                self.assertIsNotNone(_forced_flag(_expand_placeholders(form)))

    def test_the_forced_flag_check_ignores_the_non_forced_commands(self):
        for command in (
            'git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"',
            'git branch -m "em-workflow/{feature}/{T}" "em-workflow/{feature}/retired/{T}-{n}"',
            'git branch -d "em-workflow/{feature}/{T}"',
            'git worktree add -b "em-workflow/{feature}/{T}" "$WT_ROOT/{T}" "em-workflow/{feature}/integration"',
            "git -C {integration_worktree} reset --hard em-workflow/{feature}/integration",
        ):
            with self.subTest(command=command):
                self.assertIsNone(_forced_flag(_expand_placeholders(command)))


# --- workflow-transition-script/task0003: the op-driven sites ---------------

EXPECTED_OP_KINDS = {
    "Step I.1 start op": ("transition_op:start",),
    "I.2.a launch op": ("transition_op:launch",),
    "I.2.a launch-prompt terminal abort op": ("transition_op:abort",),
    "I.2.b wake op": ("transition_op:wake",),
    "I.2.c route-back, rejected path and abort ops": (
        "transition_op:routeback",
        "transition_op:gate-rejected",
        "transition_op:abort",
    ),
    "Step I.3 complete op": ("transition_op:complete",),
}
# Where each former reset site's region now sits: the op site whose region
# holds the same procedure (the op invocation replaced the hand-written
# refresh).
FORMER_RESET_REGION_OF = {
    "Step I.1 refresh": "Step I.1 start op",
    "I.2.a step 2 refresh": "I.2.a launch op",
    "I.2.b step 2 refresh": "I.2.b wake op",
    "I.2.c refresh": "I.2.c route-back, rejected path and abort ops",
    "Step I.3 refresh": "Step I.3 complete op",
}


class TestOpDrivenSites(unittest.TestCase):
    """workflow-transition-script/task0003 (AC-5): the sites whose procedure
    is an op invocation are sites of the table, each yields the invocation of
    the op it names, each invocation expands to words with no placeholder left
    and passes the guard with `CLAUDE_BATCH` removed and set."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(IMPLEMENT_PHASE_PATH)
        cls.sites = {spec.name: spec for spec in _all_sites(cls.text)}

    def test_the_op_sites_are_sites_of_the_table_with_their_ops(self):
        self.assertEqual(set(OP_SITE_NAMES), set(EXPECTED_OP_KINDS))
        for name, kinds in EXPECTED_OP_KINDS.items():
            with self.subTest(site=name):
                self.assertIn(name, self.sites)
                self.assertEqual(self.sites[name].kinds, kinds)
                self.assertEqual(self.sites[name].path, IMPLEMENT_PHASE_PATH)

    def test_each_op_site_yields_an_invocation_of_every_op_it_names(self):
        for name, kinds in EXPECTED_OP_KINDS.items():
            with self.subTest(site=name):
                results = _verify_site(self.sites[name], text=self.text)
                got = {kind for _raw, _expanded, kind in results}
                for kind in kinds:
                    self.assertIn(kind, got)

    def test_each_expanded_invocation_is_the_script_run_by_python3(self):
        for name in OP_SITE_NAMES:
            with self.subTest(site=name):
                for raw, expanded, kind in _verify_site(
                    self.sites[name], text=self.text
                ):
                    if not kind.startswith("transition_op:"):
                        continue
                    words = shlex.split(expanded)
                    self.assertEqual(words[:2], ["python3", SAMPLE_TRANSITION_SCRIPT])
                    self.assertEqual(words[2], "--op")
                    self.assertEqual(kind, "transition_op:" + words[3])
                    self.assertEqual(
                        words[words.index("--project-root") + 1],
                        f"{SAMPLE_ROOT}/project",
                    )

    def test_the_model_refresh_site_yields_the_refresh_script_invocation(self):
        # workflow-transition-script/task0008 (AC-5): the wake-phase refresh is
        # one `python3 {refresh_script}` invocation; it expands to the script
        # run by python3 with the feature and the project root, and passes the
        # guard with `CLAUDE_BATCH` removed and set.
        spec = self.sites["Branch & Worktree Model refresh"]
        self.assertEqual(spec.kinds, ("refresh_script",))
        refreshes = [
            expanded
            for _raw, expanded, kind in _verify_site(spec, text=self.text)
            if kind == "refresh_script"
        ]
        self.assertEqual(len(refreshes), 1)
        self.assertEqual(
            shlex.split(refreshes[0]),
            [
                "python3",
                SAMPLE_REFRESH_SCRIPT,
                "--feature",
                SAMPLE_FEATURE,
                "--project-root",
                f"{SAMPLE_ROOT}/project",
            ],
        )

    def test_the_model_refresh_site_no_longer_yields_a_reset(self):
        spec = self.sites["Branch & Worktree Model refresh"]
        reset_spec = SiteSpec(
            spec.name,
            spec.path,
            spec.start_anchor,
            spec.end_anchor,
            "reset",
        )
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(reset_spec, text=self.text)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("zero extracted commands of kind 'reset'", str(ctx.exception))

    def test_the_launch_site_holds_the_call_line_with_retried_and_retry_round(self):
        spec = self.sites["I.2.a launch op"]
        launches = [
            shlex.split(expanded)
            for _raw, expanded, kind in _verify_site(spec, text=self.text)
            if kind == "transition_op:launch"
        ]
        with_retry = [words for words in launches if "--retried" in words]
        self.assertEqual(len(with_retry), 1)
        words = with_retry[0]
        self.assertEqual(words[words.index("--retried") + 1], SAMPLE_TASK_SECOND)
        self.assertEqual(words[words.index("--retry-round") + 1], "1")
        for words in launches:
            self.assertEqual("--retried" in words, "--retry-round" in words)

    def test_the_launch_prompt_site_holds_one_abort_invocation_with_decision(self):
        # set-aside-launch-prompt-scripts/task0004: the one terminal of the
        # Launch prompt paragraph runs the abort op with --failed-kind decision.
        spec = self.sites["I.2.a launch-prompt terminal abort op"]
        aborts = [
            shlex.split(expanded)
            for _raw, expanded, kind in _verify_site(spec, text=self.text)
            if kind == "transition_op:abort"
        ]
        self.assertEqual(len(aborts), 1)
        words = aborts[0]
        self.assertEqual(words[words.index("--failed-kind") + 1], "decision")

    def test_the_launch_prompt_site_without_its_abort_invocation_fails(self):
        spec = self.sites["I.2.a launch-prompt terminal abort op"]
        start = self.text.index("**Launch prompt**")
        end = self.text.index("Before launching, verify every `project_commands`")
        region = self.text[start:end]
        span_start = region.index("`python3 {transition_script} --op abort")
        span_end = region.index("`", span_start + 1) + 1
        forged = (
            self.text[:start]
            + region[:span_start]
            + "the abort op"
            + region[span_end:]
            + self.text[end:]
        )
        self.assertNotEqual(forged, self.text)
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=forged)
        self.assertIn(spec.name, str(ctx.exception))

    def test_the_kind_of_an_invocation_is_the_op_after_the_op_flag(self):
        for op in ("start", "launch", "wake", "routeback", "gate-rejected", "abort", "complete"):
            with self.subTest(op=op):
                command = _expand_placeholders(
                    f"python3 {{transition_script}} --op {op} --feature {{feature}} "
                    "--project-root {project_root}"
                )
                self.assertEqual(_classify_kind(command), f"transition_op:{op}")

    def test_the_former_reset_sites_no_longer_yield_a_reset(self):
        # The per-site check for kind `reset` over each region the hand-written
        # refresh left fails, naming the site: the sites are not silently kept
        # as vacuous passes.
        for former, op_site in FORMER_RESET_REGION_OF.items():
            with self.subTest(site=former):
                op_spec = self.sites[op_site]
                spec = SiteSpec(
                    former,
                    op_spec.path,
                    op_spec.start_anchor,
                    op_spec.end_anchor,
                    "reset",
                    search_start=op_spec.search_start,
                )
                with self.assertRaises(AssertionError) as ctx:
                    _verify_site(spec, text=self.text)
                self.assertIn(former, str(ctx.exception))
                self.assertIn("zero extracted commands of kind 'reset'", str(ctx.exception))
        self.assertEqual(set(FORMER_RESET_SITE_NAMES), set(FORMER_RESET_REGION_OF))
        for former in FORMER_RESET_SITE_NAMES:
            self.assertNotIn(former, self.sites)


class TestOpSiteChecksAreNotVacuous(unittest.TestCase):
    """Negative proofs of the op-site check: a missing op invocation, a wrong
    op, a leftover placeholder and a guarded command each fail naming the
    site."""

    def _spec(self, name, kinds=("transition_op:start",)):
        return SiteSpec(name, IMPLEMENT_PHASE_PATH, "START-ANCHOR", "END-ANCHOR", kinds)

    START_CALL = (
        "python3 {transition_script} --op start --feature {feature} "
        "--project-root {project_root}"
    )

    def test_the_well_formed_sample_passes(self):
        sample = f"START-ANCHOR\n```bash\n{self.START_CALL}\n```\nEND-ANCHOR"
        results = _verify_site(self._spec("synthetic-op-site"), text=sample)
        self.assertEqual([k for _r, _e, k in results], ["transition_op:start"])

    def test_a_site_without_its_op_invocation_fails_naming_the_site(self):
        sample = "START-ANCHOR\nonly prose, no invocation\nEND-ANCHOR"
        spec = self._spec("synthetic-no-op-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("transition_op:start", str(ctx.exception))

    def test_a_site_with_another_op_fails_naming_the_site(self):
        sample = (
            "START-ANCHOR\n`python3 {transition_script} --op complete "
            "--feature {feature} --project-root {project_root}`\nEND-ANCHOR"
        )
        spec = self._spec("synthetic-wrong-op-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))

    def test_an_unexpanded_placeholder_fails_naming_the_site(self):
        sample = (
            "START-ANCHOR\n`python3 {transition_script} --op start "
            "--feature {feature} --project-root {unknown_root}`\nEND-ANCHOR"
        )
        spec = self._spec("synthetic-residue-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("unexpanded", str(ctx.exception))

    def test_an_invocation_the_guard_asks_about_fails_naming_the_site(self):
        sample = (
            "START-ANCHOR\n```bash\n"
            f"{self.START_CALL}; git commit --amend -m x\n"
            "```\nEND-ANCHOR"
        )
        spec = self._spec("synthetic-guarded-op-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("failed the guard", str(ctx.exception))

    def test_a_non_script_python3_span_is_not_extracted(self):
        sample = "START-ANCHOR\n`python3 other.py --op start`\nEND-ANCHOR"
        spec = self._spec("synthetic-other-python-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn("zero extracted commands", str(ctx.exception))


# --- workflow-transition-script/task0009: the refresh-script sites -----------

REFRESH_SITE_NAMES = (
    "Phase-state exit-4 recovery",
    "Artifact-commit exit-4 recovery",
    "develop Step A refresh",
    "develop exit-4 recovery",
)
# The git commands each of those sites held before the invocation replaced
# them: the kinds the per-site check must no longer find there.
FORMER_GIT_KINDS_OF = {
    "Phase-state exit-4 recovery": ("rev-parse", "reset"),
    "Artifact-commit exit-4 recovery": ("reset",),
    "develop Step A refresh": ("reset",),
    "develop exit-4 recovery": ("rev-parse", "reset"),
}


class TestRefreshScriptSites(unittest.TestCase):
    """AC-6 of workflow-transition-script/task0009 (TS-39, NFR4): the four
    sites whose refresh is the integration-refresh script's invocation are
    sites of the table, each yields the invocation, each invocation expands to
    words with no placeholder left and passes the guard with `CLAUDE_BATCH`
    removed and set, and none still yields the git command it replaced."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(IMPLEMENT_PHASE_PATH)
        cls.sites = {spec.name: spec for spec in _all_sites(cls.text)}

    def test_the_refresh_sites_are_sites_of_the_table_with_the_invocation_kind(self):
        for name in REFRESH_SITE_NAMES:
            with self.subTest(site=name):
                self.assertIn(name, self.sites)
                self.assertEqual(self.sites[name].kinds, ("refresh_script",))

    def test_each_refresh_site_yields_an_invocation_that_passes_the_guard(self):
        for name in REFRESH_SITE_NAMES:
            with self.subTest(site=name):
                spec = self.sites[name]
                results = _verify_site(spec, text=_read(spec.path))
                kinds = [kind for _raw, _expanded, kind in results]
                self.assertIn("refresh_script", kinds)

    def test_each_expanded_invocation_is_the_script_run_by_python3(self):
        for name in REFRESH_SITE_NAMES:
            with self.subTest(site=name):
                spec = self.sites[name]
                for _raw, expanded, kind in _verify_site(spec, text=_read(spec.path)):
                    if kind != "refresh_script":
                        continue
                    words = shlex.split(expanded)
                    self.assertEqual(words[:2], ["python3", SAMPLE_REFRESH_SCRIPT])
                    self.assertEqual(words[2:4], ["--feature", SAMPLE_FEATURE])
                    self.assertEqual(words[4], "--project-root")
                    # The Step A line passes the shell variable of Step A.
                    self.assertIn(words[5], (f"{SAMPLE_ROOT}/project", "$PROJECT_ROOT"))
                    self.assertEqual(len(words), 6)

    def test_the_kind_of_an_invocation_is_refresh_script(self):
        command = _expand_placeholders(
            "python3 {refresh_script} --feature {feature} --project-root {project_root}"
        )
        self.assertEqual(_classify_kind(command), "refresh_script")

    def test_the_former_git_commands_are_no_longer_yielded(self):
        # The per-site check for the kind each site held before fails over its
        # region, naming the site: the sites are not silently kept as vacuous
        # passes of a git command that left the document.
        for name, kinds in FORMER_GIT_KINDS_OF.items():
            for kind in kinds:
                with self.subTest(site=name, kind=kind):
                    old = self.sites[name]
                    spec = SiteSpec(
                        name,
                        old.path,
                        old.start_anchor,
                        old.end_anchor,
                        kind,
                        search_start=old.search_start,
                    )
                    with self.assertRaises(AssertionError) as ctx:
                        _verify_site(spec, text=_read(spec.path))
                    self.assertIn(name, str(ctx.exception))
                    self.assertIn(
                        "zero extracted commands of kind %r" % kind, str(ctx.exception)
                    )


class TestRefreshSiteChecksAreNotVacuous(unittest.TestCase):
    """Negative proofs of the refresh-site check: a missing invocation, a
    leftover placeholder, a guarded command and a git reset in place of the
    invocation each fail naming the site."""

    CALL = (
        "python3 {refresh_script} --feature {feature} --project-root {project_root}"
    )

    def _spec(self, name):
        return SiteSpec(
            name, IMPLEMENT_PHASE_PATH, "START-ANCHOR", "END-ANCHOR",
            "refresh_script",
        )

    def test_the_well_formed_sample_passes(self):
        sample = f"START-ANCHOR\n`{self.CALL}`\nEND-ANCHOR"
        results = _verify_site(self._spec("synthetic-refresh-site"), text=sample)
        self.assertEqual([k for _r, _e, k in results], ["refresh_script"])

    def test_a_site_with_a_git_reset_instead_fails_naming_the_site(self):
        sample = (
            "START-ANCHOR\n`git -C {integration worktree} reset --hard "
            "em-workflow/{feature}/integration`\nEND-ANCHOR"
        )
        spec = self._spec("synthetic-reset-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("refresh_script", str(ctx.exception))

    def test_an_unexpanded_placeholder_fails_naming_the_site(self):
        sample = (
            "START-ANCHOR\n`python3 {refresh_script} --feature {feature} "
            "--project-root {unknown_root}`\nEND-ANCHOR"
        )
        spec = self._spec("synthetic-refresh-residue-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("unexpanded", str(ctx.exception))

    def test_an_invocation_the_guard_asks_about_fails_naming_the_site(self):
        sample = (
            "START-ANCHOR\n```bash\n"
            f"{self.CALL}; git commit --amend -m x\n"
            "```\nEND-ANCHOR"
        )
        spec = self._spec("synthetic-guarded-refresh-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("failed the guard", str(ctx.exception))

    def test_another_script_run_by_python3_is_not_extracted(self):
        sample = "START-ANCHOR\n`python3 other.py --feature x`\nEND-ANCHOR"
        spec = self._spec("synthetic-other-python-refresh-site")
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn("zero extracted commands", str(ctx.exception))


class TestBothClaudeBatchVariantsAreExercised(unittest.TestCase):
    """AC-6: every extracted command runs with `CLAUDE_BATCH` removed and set.
    A command the guard asks about without it and denies with it proves the
    second variant is really in effect in the child."""

    def test_the_guard_answers_differently_for_the_two_variants(self):
        command = "git commit --amend -m x"
        self.assertEqual(_guard_verdict(command, batch=False), "ask")
        self.assertEqual(_guard_verdict(command, batch=True), "deny")

    def test_a_command_the_guard_asks_about_fails_the_site_check(self):
        spec = _synthetic_site(name="synthetic-guarded-site", kinds=("commit",))
        sample = "START-ANCHOR\n`git commit --amend -m x`\nEND-ANCHOR"
        with self.assertRaises(AssertionError) as ctx:
            _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("CLAUDE_BATCH removed", str(ctx.exception))

    def test_a_failure_of_the_batch_variant_alone_fails_the_site_check(self):
        # The per-site check asks about the second variant on its own: a guard
        # that passes the command with `CLAUDE_BATCH` removed and refuses it
        # with `CLAUDE_BATCH` set fails the site, naming it.
        spec = _synthetic_site(name="synthetic-batch-only-site")
        sample = "START-ANCHOR\n" + SET_ASIDE_SAMPLE_BODY + "END-ANCHOR"
        module = sys.modules[__name__]
        with mock.patch.object(
            module, "passes_guard", side_effect=lambda command, batch=False: not batch
        ):
            with self.assertRaises(AssertionError) as ctx:
                _verify_site(spec, text=sample)
        self.assertIn(spec.name, str(ctx.exception))
        self.assertIn("CLAUDE_BATCH set", str(ctx.exception))


# --- AC-8: hygiene ----------------------------------------------------------


class TestModuleHygiene(unittest.TestCase):
    """AC-8: standard library only, CLAUDE_BATCH removed, no files written."""

    def test_guard_invocation_removes_claude_batch(self):
        # Even when the ambient environment carries CLAUDE_BATCH, the
        # invocation helper strips it from the child's copy for the first
        # variant, sets it there for the second, and leaves the module's own
        # environment as it found it.
        with mock.patch.dict(os.environ, {"CLAUDE_BATCH": "0"}):
            self.assertNotIn("CLAUDE_BATCH", _guard_env(False))
            self.assertEqual(_guard_env(True)["CLAUDE_BATCH"], "1")
            self.assertEqual(os.environ["CLAUDE_BATCH"], "0")
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("CLAUDE_BATCH", None)
            self.assertEqual(_guard_env(True)["CLAUDE_BATCH"], "1")
            self.assertNotIn("CLAUDE_BATCH", os.environ)

    def test_this_module_writes_no_files(self):
        # This module only ever opens paths for reading (`_read`) and
        # invokes the guard as a read-only child process; there is no
        # `open(..., "w")` / `Path.write_text` anywhere in it.
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertNotIn("write_text(", source[: source.index("def test_this_module_writes_no_files")])


if __name__ == "__main__":
    unittest.main()
