"""Tests for em-workflow/hooks/hooks.json registration (task0005; extended by
taskstop-journal-failed-event task0003).

Covers task0005 Acceptance Criteria AC-3 and AC-4:

- AC-3: hooks.json registers Stop / PreToolUse(Task) / SubagentStop entries
  referencing the three queue-loop hook scripts, while keeping the existing
  PreToolUse(Bash) bash_guard.py entry intact.
- AC-4: the registration test passes and fails meaningfully -- invalid JSON,
  a missing entry, or a missing referenced script file each produce a
  detectable failure.

Note on `queue_stop_guard.py` / `queue_launch_guard.py` / `queue_failure_net.py`:
those scripts are delivered by sibling tasks (task0002-task0004; see
feature-docs/implement-phase-queue/tasks/task0005.md, Design section). Until
those branches merge alongside this one, TestReferencedScriptFilesExist is
expected to fail for those three filenames -- that is not a defect in this
task's own deliverable (the wiring in hooks.json), which is covered
independently by TestHooksJsonRegistersRequiredEntries and
TestValidationDetectsBrokenConfigs.

Covers taskstop-journal-failed-event task0003 Acceptance Criteria AC-7 and
AC-8: hooks.json gains two further registrations from sibling tasks
(`queue_agent_index.py` from task0001, `queue_taskstop_net.py` from
task0002) added under whatever tool-call event they wire up to. Rather than
hardcoding those filenames here (which task0003's own Test Notes call out as
brittle -- it would need editing every time a further hook is added), the
`TestEveryRegisteredHookIsWellFormed` class below is driven entirely from
hooks.json's actual parsed contents: it walks every hook entry under every
event, whatever they are, and asserts each one individually is well-formed
(referenced script exists, plugin-root-relative `python3` command form,
standard `timeout: 15`). This is meaningful at any merge order -- run before
task0001/task0002 merge, it validates the four pre-existing entries; run
after, it validates all six -- without ever needing to know in advance how
many hooks or which filenames are registered.

Covers taskstop-journal-failed-event task0006 Acceptance Criteria AC-5/AC-6
(review round 1 F-4): `queue_launch_guard.py`, `queue_failure_net.py`, and
`queue_agent_index.py` each declare their own copy of the task-assignment
header regex (a shared identity primitive with no single source of truth --
the permanent fix, extracting it into a shared module, is deliberately out
of scope for this task). `TestTaskAssignmentHeaderPatternIsIdentical` below
extracts the actual constant from each hook's source (by importing the
module, not by hardcoding an expected pattern string) and asserts all three
compiled regexes are identical in both pattern text and flags, so a future
edit to any one copy that silently diverges from the others fails the suite
instead of only surfacing as a runtime accept/reject mismatch between hooks.

Extended again by the guardrail-hook migration (four PreToolUse guards moved
in from `~/.claude/hooks/`): the manifest-driven checks below stay driven by
whatever hooks.json declares, but the "standard shape" they enforce is now
two-dimensional -- the interpreter follows the script's extension (`python3`
for `.py`, `bash` for `.sh`) and the timeout follows a per-script table
(NONSTANDARD_HOOK_TIMEOUTS) rather than a single constant, because the
migrated guards carry the timeouts their original global registration used.
The ordering requirement among the PreToolUse(Bash) guards is a separate
concern, pinned in tests/test_guardrail_hooks_migration.py.

Extended again by heredoc-stdin-guard task0001 (AC-8): this file did not
yet pin the PreToolUse(Bash) matcher's array as a whole (only
`bash_guard.py`'s presence, plus the manifest-driven per-entry shape
checks above, which say nothing about count or order).
`TestPreToolUseBashArrayHasTheNineEntryOrderedShape` below fills that gap:
it asserts the array holds exactly nine entries, pins every entry before
`heredoc-stdin-guard.py` verbatim (command, timeout, status message) so a
later reordering or edit to any of them fails here, and pins the last
entry's invocation form for the `heredoc-stdin-guard.py` hook. The relative ordering invariant
("`destructive-guard.py` is the last of the Bash guards that return a
decision in the declared order") stays the sole concern of
tests/test_guardrail_hooks_migration.py -- not duplicated here.

Extended again by loop-command-guard task0001 (FR9, FR10, NFR3, AC-6): the
pinned array grew from eight entries to nine -- `loop-command-guard.py` is
inserted directly after `interpreter-mismatch-guard.py` and directly before
`destructive-guard.py`, matching that guard's own registration. The class
above was renamed accordingly
(`TestPreToolUseBashArrayHasTheEightEntryOrderedShape` ->
`TestPreToolUseBashArrayHasTheNineEntryOrderedShape`); its assertions keep
the same shape, just against the grown array.

Extended again by cross-repo-write-guard task0001 (FR1, FR14, AC-1): the
pinned array grew from nine entries to ten -- `cross-repo-write-guard.py` is
inserted directly after `loop-command-guard.py` and directly before
`destructive-guard.py`, and the same script is registered a second time under
the PreToolUse `Write|Edit|MultiEdit` matcher, after
`gitleaks-write-guard.sh`. Two things follow:

- The duplicate-registration check is keyed by `(event, matcher, script)`
  instead of `(event, script)` (`find_duplicate_registrations`): one script
  under two matchers of one event is a deliberate registration, while a
  script listed twice under one matcher is still reported.
- The class pinning the PreToolUse(Bash) array keeps its historical
  `...NineEntry...` / `test_exactly_nine_entries` names although it now pins
  ten entries. Renaming would orphan the `test-docs/**/*.tests.yaml` IDs that
  reference those names (FR14), so the names stay and the docstring carries
  the current count (`EXPECTED_BASH_ENTRY_COUNT`).

Extended again by retire-muse-spark task0007 (FR8, FR11, NFR1, NFR4, AC-1 to
AC-4): the `muse_guard.py` entry left the PreToolUse(Bash) array, so the pinned
array shrank from ten entries back to nine and `EXPECTED_BASH_ENTRY_COUNT` is
nine again (the class and method names keep the historical wording, as above).
`muse_guard.py` itself, both plugins' `skills/contributor-consent/`,
em-review's `hooks/hooks.json` and the three test modules that exercised them
are gone, and no file under either plugin names the consent store.
`TestMuseGuardAndContributorConsentAreRetired` pins those absences; each
absence check is paired with a forged tree or config in which the retired item
is put back, so the check is shown to fail on the input it guards against.
"""

import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
HOOKS_JSON_PATH = PLUGIN_ROOT / "hooks" / "hooks.json"

# (event, matcher or None for "no matcher filter", script filename)
REQUIRED_ENTRIES = [
    ("PreToolUse", "Bash", "bash_guard.py"),
    # The subagent-launch tool is `Agent` in current Claude Code versions
    # and `Task` in older ones — the matcher must cover both, or the guard
    # silently never fires (fail-open) on one of them.
    ("PreToolUse", "Task|Agent", "queue_launch_guard.py"),
    ("Stop", None, "queue_stop_guard.py"),
    ("SubagentStop", None, "queue_failure_net.py"),
]

_SCRIPT_COMMAND_RE = re.compile(r"hooks/([A-Za-z0-9_.-]+\.(?:py|sh))")


def find_matching_hook_entries(config, event, matcher, script_filename):
    """Return the command-hook dicts registered under `event` whose matcher
    matches (or all of them, when matcher is None) and whose command string
    references script_filename."""
    results = []
    for group in config.get("hooks", {}).get(event, []):
        if matcher is not None and group.get("matcher") != matcher:
            continue
        for hook in group.get("hooks", []):
            if script_filename in hook.get("command", ""):
                results.append(hook)
    return results


def extract_script_path(command, plugin_root):
    """Resolve the script file a hook `command` string references (the
    `${CLAUDE_PLUGIN_ROOT}/hooks/<name>.py` or `.../hooks/<name>.sh`
    pattern) to a filesystem path under plugin_root. Returns None if the
    command does not match the pattern."""
    match = _SCRIPT_COMMAND_RE.search(command)
    if not match:
        return None
    return plugin_root / "hooks" / match.group(1)


def validate_hooks_config(config, plugin_root):
    """Validate a parsed hooks.json `config` against REQUIRED_ENTRIES.

    Returns a list of human-readable error strings; empty means valid. Pure
    function over an already-parsed dict, so it is reusable both against the
    real repository hooks.json and against fabricated fixtures (AC-4).
    """
    errors = []
    for event, matcher, script_filename in REQUIRED_ENTRIES:
        matches = find_matching_hook_entries(config, event, matcher, script_filename)
        if not matches:
            errors.append(
                f"missing entry: event={event!r} matcher={matcher!r} "
                f"script={script_filename!r}"
            )
            continue
        for hook in matches:
            script_path = extract_script_path(hook.get("command", ""), plugin_root)
            if script_path is None:
                errors.append(
                    f"command does not reference a resolvable script path: "
                    f"{hook.get('command')!r}"
                )
            elif not script_path.is_file():
                errors.append(f"referenced script file does not exist: {script_path}")
    return errors


# Standard shape every hook registration in this plugin must follow
# (worktree-task-workflow / IMPLEMENTATION.md Conventions: "Registration").
#
# The interpreter is picked by the script's extension -- `python3` for `.py`,
# `bash` for `.sh` -- and the path is plugin-root-relative in both cases. The
# `.sh` half exists because of the guardrail hooks migrated in from
# `~/.claude/hooks/` (gitleaks-precommit / gitleaks-write-guard): they are
# launched through an explicit `bash` rather than relying on their shebang,
# so the registration does not depend on the executable bit surviving a
# plugin cache extraction.
STANDARD_HOOK_TIMEOUT = 15

# Hooks whose timeout deliberately differs from STANDARD_HOOK_TIMEOUT, keyed
# by script filename. These values are carried over verbatim from the global
# `~/.claude/settings.json` registrations the guardrail hooks were migrated
# from: a gitleaks scan shells out over a whole diff (30s), while the two
# permission guards are in-process string/PID work (10s).
NONSTANDARD_HOOK_TIMEOUTS = {
    "gitleaks-precommit.sh": 30,
    "gitleaks-write-guard.sh": 30,
    "kill-guard.py": 10,
    "destructive-guard.py": 10,
    "heredoc-stdin-guard.py": 10,
}

_PLUGIN_ROOT_COMMAND_RE = re.compile(
    r'^(python3|bash) "\$\{CLAUDE_PLUGIN_ROOT\}"/hooks/[A-Za-z0-9_.-]+\.(py|sh)$'
)
_INTERPRETER_FOR_EXTENSION = {"py": "python3", "sh": "bash"}


def expected_timeout(script_filename):
    """The timeout a hook registration for `script_filename` must declare:
    its entry in NONSTANDARD_HOOK_TIMEOUTS when it has one, otherwise
    STANDARD_HOOK_TIMEOUT."""
    return NONSTANDARD_HOOK_TIMEOUTS.get(script_filename, STANDARD_HOOK_TIMEOUT)


def iter_all_hook_commands(config):
    """Yield (event, matcher, hook_dict) for every command-hook entry
    registered anywhere in a parsed hooks.json config, regardless of event
    name or matcher value.

    This deliberately does NOT enumerate a fixed list of expected events or
    scripts -- it walks whatever the manifest currently declares, so it
    stays meaningful as further hooks (and possibly further event types,
    e.g. a PostToolUse entry from a sibling task) are registered without
    needing this test to be edited.
    """
    for event, groups in config.get("hooks", {}).items():
        for group in groups:
            matcher = group.get("matcher")
            for hook in group.get("hooks", []):
                yield event, matcher, hook


def find_duplicate_registrations(config, plugin_root):
    """Return the `(event, matcher, script path)` keys registered more than
    once in a parsed hooks.json config (one entry per repeat).

    The key includes the matcher: one script registered under two different
    matchers of the same event is a deliberate registration, while a script
    listed twice under one matcher -- in one group or in two groups carrying
    the same matcher -- is still a duplicate."""
    seen = set()
    duplicates = []
    for event, matcher, hook in iter_all_hook_commands(config):
        script_path = extract_script_path(hook.get("command", ""), plugin_root)
        key = (event, matcher, str(script_path))
        if key in seen:
            duplicates.append(key)
        seen.add(key)
    return duplicates


def validate_hook_entry_shape(hook, plugin_root):
    """Validate a single hook-command dict's registration shape:

    - its `command` uses the plugin-root-relative interpreter form
      (`python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/<name>.py` or
      `bash "${CLAUDE_PLUGIN_ROOT}"/hooks/<name>.sh`, verbatim shape), with
      the interpreter matching the script's extension;
    - its `timeout` equals the value expected for that script
      (`expected_timeout`);
    - the script file its command references exists on disk under
      plugin_root.

    Returns a list of human-readable error strings; empty means valid.
    """
    errors = []
    command = hook.get("command", "")
    match = _PLUGIN_ROOT_COMMAND_RE.match(command)
    if not match:
        errors.append(
            f"command does not use the plugin-root-relative interpreter form: "
            f"{command!r}"
        )
    elif _INTERPRETER_FOR_EXTENSION[match.group(2)] != match.group(1):
        errors.append(
            f"interpreter {match.group(1)!r} does not match the script extension "
            f"{match.group(2)!r}: {command!r}"
        )
    script_path = extract_script_path(command, plugin_root)
    expected = expected_timeout(script_path.name if script_path is not None else None)
    if hook.get("timeout") != expected:
        errors.append(
            f"timeout is not the expected {expected}: "
            f"{hook.get('timeout')!r} (command={command!r})"
        )
    if script_path is None:
        errors.append(
            f"command does not reference a resolvable script path: {command!r}"
        )
    elif not script_path.is_file():
        errors.append(f"referenced script file does not exist: {script_path}")
    return errors


class TestHooksJsonIsValidJson(unittest.TestCase):
    def test_hooks_json_is_valid_json(self):
        raw = HOOKS_JSON_PATH.read_text()
        try:
            json.loads(raw)
        except json.JSONDecodeError as exc:
            self.fail(f"hooks.json is not valid JSON: {exc}")


class TestHooksJsonRegistersRequiredEntries(unittest.TestCase):
    """Structural registration checks -- independent of whether the
    sibling-delivered script files exist on disk yet."""

    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(HOOKS_JSON_PATH.read_text())

    def test_existing_bash_guard_entry_is_preserved(self):
        matches = find_matching_hook_entries(
            self.config, "PreToolUse", "Bash", "bash_guard.py"
        )
        self.assertTrue(
            matches, "existing PreToolUse(Bash) bash_guard.py entry must remain"
        )

    def test_task_launch_guard_is_registered(self):
        matches = find_matching_hook_entries(
            self.config, "PreToolUse", "Task|Agent", "queue_launch_guard.py"
        )
        self.assertTrue(
            matches,
            "PreToolUse(Task|Agent) entry referencing queue_launch_guard.py must be registered",
        )

    def test_stop_guard_is_registered(self):
        matches = find_matching_hook_entries(
            self.config, "Stop", None, "queue_stop_guard.py"
        )
        self.assertTrue(
            matches, "Stop entry referencing queue_stop_guard.py must be registered"
        )

    def test_subagent_stop_failure_net_is_registered(self):
        matches = find_matching_hook_entries(
            self.config, "SubagentStop", None, "queue_failure_net.py"
        )
        self.assertTrue(
            matches,
            "SubagentStop entry referencing queue_failure_net.py must be registered",
        )


class TestReferencedScriptFilesExist(unittest.TestCase):
    """Existence of every script hooks.json references, relative to the
    plugin root. The three queue_*.py scripts are owned by sibling tasks
    (task0002-task0004); this check holds once those branches are merged
    alongside this one (task0005.md Design section)."""

    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(HOOKS_JSON_PATH.read_text())

    def test_all_referenced_scripts_exist(self):
        errors = validate_hooks_config(self.config, PLUGIN_ROOT)
        missing = [e for e in errors if e.startswith("referenced script file")]
        self.assertEqual(missing, [], "\n".join(missing))


# heredoc-stdin-guard task0001 AC-8: the PreToolUse(Bash) matcher's full
# ordered shape. Every entry before heredoc-stdin-guard.py is pinned verbatim (command,
# timeout, status message) as they stood before this task's edit -- a
# later reordering or an edit to any of them fails here even though
# nothing else in this module asserts array count or order.
EXPECTED_PRETOOLUSE_BASH_BEFORE_HEREDOC = [
    {
        "type": "command",
        "command": 'bash "${CLAUDE_PLUGIN_ROOT}"/hooks/gitleaks-precommit.sh',
        "timeout": 30,
        "statusMessage": "gitleaksでシークレットをスキャン中...",
    },
    {
        "type": "command",
        "command": 'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/kill-guard.py',
        "timeout": 10,
        "statusMessage": "kill対象のプロセス木を検証中...",
    },
    {
        "type": "command",
        "command": 'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/bash_guard.py',
        "timeout": 15,
    },
    {
        "type": "command",
        "command": 'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/failed-run-cleanup-guard.py',
        "timeout": 15,
        "statusMessage": "失敗した実行のクリーンアップでないか検証中...",
    },
    {
        "type": "command",
        "command": 'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/interpreter-mismatch-guard.py',
        "timeout": 15,
        "statusMessage": "シェルに渡すスクリプトの種類を検証中...",
    },
    {
        "type": "command",
        "command": 'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/loop-command-guard.py',
        "timeout": 15,
        "statusMessage": "while / until ループを含むコマンドでないか検証中...",
    },
    {
        "type": "command",
        "command": 'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/cross-repo-write-guard.py',
        "timeout": 15,
        "statusMessage": "リポジトリの外への書き込みでないか検証中...",
    },
    {
        "type": "command",
        "command": 'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/destructive-guard.py',
        "timeout": 10,
        "statusMessage": "破壊的コマンドを検証中...",
    },
]

# The invocation form pinned in IMPLEMENTATION.md Shared Components
# ("Guard invocation form"): plugin-root-relative python3, 10-second
# timeout, matching the neighbouring Python guards' style.
EXPECTED_HEREDOC_GUARD_COMMAND = (
    'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/heredoc-stdin-guard.py'
)
EXPECTED_HEREDOC_GUARD_TIMEOUT = 10

# cross-repo-write-guard task0001 AC-1 (IMPLEMENTATION.md C1), as shrunk by
# retire-muse-spark task0007 AC-2 (IMPLEMENTATION.md C11): the
# PreToolUse(Bash) matcher holds nine entries -- the eight pinned above plus
# the heredoc-stdin-guard.py entry that stays last.
EXPECTED_BASH_ENTRY_COUNT = 9
CROSS_REPO_WRITE_GUARD = "cross-repo-write-guard.py"


class TestPreToolUseBashArrayHasTheNineEntryOrderedShape(unittest.TestCase):
    """AC-8 (FR7, NFR3, NFR4) extended by loop-command-guard task0001 (FR9,
    FR10, AC-6), cross-repo-write-guard task0001 (FR1, FR14, AC-1) and
    retire-muse-spark task0007 (FR8, AC-2): the PreToolUse(Bash) matcher holds
    exactly nine entries (`EXPECTED_BASH_ENTRY_COUNT`); the last invokes
    heredoc-stdin-guard.py in the pinned invocation form with a 10-second
    timeout; the first eight (including loop-command-guard.py, then
    cross-repo-write-guard.py, then destructive-guard.py) are unchanged in
    order, command, timeout and status message.

    The class and method names keep the historical "nine" wording on purpose
    (see the module docstring): the `test-docs` records reference them."""

    @classmethod
    def setUpClass(cls):
        config = json.loads(HOOKS_JSON_PATH.read_text())
        groups = [
            g
            for g in config.get("hooks", {}).get("PreToolUse", [])
            if g.get("matcher") == "Bash"
        ]
        assert len(groups) == 1, (
            f"expected exactly one PreToolUse(Bash) matcher group, found {len(groups)}"
        )
        cls.entries = groups[0].get("hooks", [])

    def test_exactly_nine_entries(self):
        # Name kept for test-docs ID stability; the pinned count is nine.
        self.assertEqual(len(self.entries), EXPECTED_BASH_ENTRY_COUNT, self.entries)

    def test_entries_before_heredoc_guard_are_unchanged_verbatim(self):
        self.assertEqual(
            self.entries[:-1], EXPECTED_PRETOOLUSE_BASH_BEFORE_HEREDOC
        )

    def test_last_entry_invokes_the_heredoc_guard_in_the_pinned_form(self):
        last = self.entries[-1] if self.entries else {}
        self.assertEqual(last.get("type"), "command")
        self.assertEqual(last.get("command"), EXPECTED_HEREDOC_GUARD_COMMAND)
        self.assertEqual(last.get("timeout"), EXPECTED_HEREDOC_GUARD_TIMEOUT)

    def test_reordering_the_pinned_entries_would_be_caught(self):
        # Non-vacuity guard: a config with the pinned entries reordered
        # (destructive-guard.py moved ahead of cross-repo-write-guard.py)
        # must NOT equal the pinned expectation.
        pinned = EXPECTED_PRETOOLUSE_BASH_BEFORE_HEREDOC
        reordered = pinned[:-2] + [pinned[-1], pinned[-2]]
        self.assertNotEqual(reordered, pinned)

    def test_cross_repo_write_guard_sits_between_the_loop_and_destructive_guards(self):
        names = [e.get("command", "").rsplit("/", 1)[-1] for e in self.entries]
        index = names.index(CROSS_REPO_WRITE_GUARD)
        self.assertEqual(names[index - 1], "loop-command-guard.py")
        self.assertEqual(names[index + 1], "destructive-guard.py")


class TestCrossRepoWriteGuardIsRegisteredForBothWriteToolPaths(unittest.TestCase):
    """cross-repo-write-guard task0001 AC-1 (FR1; TM-1): the one script is
    registered under PreToolUse `Bash` (pinned in full above) and under
    `Write|Edit|MultiEdit` right after `gitleaks-write-guard.sh`, with the
    same command form, timeout 15 and status message, and under no other
    event or matcher -- so neither tool path bypasses the hook."""

    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(HOOKS_JSON_PATH.read_text())

    def _group(self, matcher):
        groups = [
            g
            for g in self.config.get("hooks", {}).get("PreToolUse", [])
            if g.get("matcher") == matcher
        ]
        self.assertEqual(len(groups), 1, f"matcher {matcher!r}: {len(groups)} groups")
        return groups[0].get("hooks", [])

    def test_write_edit_multiedit_group_lists_the_guard_after_the_gitleaks_guard(self):
        entries = self._group("Write|Edit|MultiEdit")
        names = [e.get("command", "").rsplit("/", 1)[-1] for e in entries]
        self.assertEqual(
            names,
            ["gitleaks-write-guard.sh", CROSS_REPO_WRITE_GUARD, "doc-redaction-guard.py"],
            names,
        )

    def test_both_registrations_are_the_same_standard_entry(self):
        bash_entry = self._group("Bash")[-3]
        write_entry = self._group("Write|Edit|MultiEdit")[1]
        self.assertEqual(write_entry, bash_entry)
        self.assertEqual(
            write_entry["command"],
            'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/cross-repo-write-guard.py',
        )
        self.assertEqual(write_entry["timeout"], STANDARD_HOOK_TIMEOUT)
        self.assertTrue(write_entry.get("statusMessage"))
        self.assertNotIn(CROSS_REPO_WRITE_GUARD, NONSTANDARD_HOOK_TIMEOUTS)

    def test_the_guard_is_registered_nowhere_else(self):
        places = sorted(
            (event, matcher)
            for event, matcher, hook in iter_all_hook_commands(self.config)
            if CROSS_REPO_WRITE_GUARD in hook.get("command", "")
        )
        self.assertEqual(
            places,
            [("PreToolUse", "Bash"), ("PreToolUse", "Write|Edit|MultiEdit")],
        )


class TestEveryRegisteredHookIsWellFormed(unittest.TestCase):
    """taskstop-journal-failed-event task0003 AC-7/AC-8: manifest-driven
    assertions covering EVERY hook entry hooks.json currently declares --
    including any registrations added by sibling tasks in this feature --
    rather than a hardcoded list of hook filenames or event names.

    Meaningful at any merge order: whatever hooks.json currently contains is
    exactly what gets validated, so this suite is green before task0001 and
    task0002 merge their own entries (validating today's four) and remains
    green afterwards (validating all of them, whatever count that ends up
    being)."""

    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(HOOKS_JSON_PATH.read_text())
        cls.entries = list(iter_all_hook_commands(cls.config))

    def test_at_least_the_four_baseline_hooks_are_registered(self):
        self.assertGreaterEqual(
            len(self.entries),
            4,
            "hooks.json must register at least the four baseline hooks "
            "(bash_guard, queue_launch_guard, queue_stop_guard, queue_failure_net)",
        )

    def test_every_registered_hook_command_is_well_formed(self):
        errors = []
        for event, matcher, hook in self.entries:
            for err in validate_hook_entry_shape(hook, PLUGIN_ROOT):
                errors.append(f"[event={event!r} matcher={matcher!r}] {err}")
        self.assertEqual(errors, [], "\n".join(errors))

    def test_no_duplicate_script_registered_twice_under_the_same_event(self):
        # A copy/merge-conflict artifact (e.g. a hook entry pasted in twice
        # by a parent-side-adoption re-implementation) would otherwise pass
        # every other check here silently. The key is (event, matcher,
        # script): cross-repo-write-guard.py is deliberately registered under
        # two matchers of PreToolUse, so the method name keeps its historical
        # "same event" wording (test-docs IDs) while the check is per matcher.
        duplicates = find_duplicate_registrations(self.config, PLUGIN_ROOT)
        self.assertEqual(
            duplicates,
            [],
            f"script(s) registered more than once under the same event and matcher: {duplicates}",
        )


class TestDuplicateRegistrationCheckKey(unittest.TestCase):
    """cross-repo-write-guard task0001 AC-1 (FR14): the duplicate check is
    keyed by `(event, matcher, script)` -- proven on fabricated configs,
    independent of the real hooks.json."""

    @staticmethod
    def _hook(name="a_hook.py"):
        return {
            "type": "command",
            "command": f'python3 "${{CLAUDE_PLUGIN_ROOT}}"/hooks/{name}',
            "timeout": 15,
        }

    def _config(self, *groups):
        return {"hooks": {"PreToolUse": [
            {"matcher": matcher, "hooks": hooks} for matcher, hooks in groups
        ]}}

    def test_one_script_under_two_matchers_of_one_event_is_accepted(self):
        config = self._config(
            ("Bash", [self._hook()]),
            ("Write|Edit|MultiEdit", [self._hook()]),
        )
        self.assertEqual(find_duplicate_registrations(config, PLUGIN_ROOT), [])

    def test_a_script_listed_twice_under_one_matcher_is_reported(self):
        config = self._config(("Bash", [self._hook(), self._hook()]))
        duplicates = find_duplicate_registrations(config, PLUGIN_ROOT)
        self.assertEqual(len(duplicates), 1, duplicates)
        self.assertEqual(duplicates[0][:2], ("PreToolUse", "Bash"))

    def test_a_script_listed_in_two_groups_with_the_same_matcher_is_reported(self):
        config = self._config(
            ("Bash", [self._hook()]),
            ("Bash", [self._hook()]),
        )
        self.assertEqual(len(find_duplicate_registrations(config, PLUGIN_ROOT)), 1)

    def test_one_script_under_the_same_matcher_of_two_events_is_accepted(self):
        config = {
            "hooks": {
                "PreToolUse": [{"matcher": "Bash", "hooks": [self._hook()]}],
                "PostToolUse": [{"matcher": "Bash", "hooks": [self._hook()]}],
            }
        }
        self.assertEqual(find_duplicate_registrations(config, PLUGIN_ROOT), [])

    def test_two_different_scripts_under_one_matcher_are_accepted(self):
        config = self._config(
            ("Bash", [self._hook("a_hook.py"), self._hook("b_hook.py")])
        )
        self.assertEqual(find_duplicate_registrations(config, PLUGIN_ROOT), [])


class TestValidationDetectsBrokenConfigs(unittest.TestCase):
    """AC-4: proof that validate_hooks_config fails meaningfully on invalid
    JSON, a missing entry, and a missing script file -- using fabricated
    fixtures, independent of the real repository's current merge state."""

    def test_invalid_json_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "hooks.json"
            bad_path.write_text("{ this is not valid json")
            with self.assertRaises(json.JSONDecodeError):
                json.loads(bad_path.read_text())

    def test_missing_required_entry_is_detected(self):
        config = {"hooks": {"PreToolUse": [], "Stop": [], "SubagentStop": []}}
        errors = validate_hooks_config(config, PLUGIN_ROOT)
        self.assertTrue(
            any(e.startswith("missing entry") for e in errors),
            "an empty hooks config must report missing entries",
        )

    def test_missing_script_file_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_root = Path(tmp)
            (fake_root / "hooks").mkdir()
            # Only 3 of the 4 required scripts exist on disk; queue_stop_guard.py
            # is intentionally absent.
            for name in (
                "bash_guard.py",
                "queue_launch_guard.py",
                "queue_failure_net.py",
            ):
                (fake_root / "hooks" / name).write_text("")

            def cmd(name):
                return f'python3 "${{CLAUDE_PLUGIN_ROOT}}"/hooks/{name}'

            config = {
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": "Bash",
                            "hooks": [{"type": "command", "command": cmd("bash_guard.py")}],
                        },
                        {
                            "matcher": "Task|Agent",
                            "hooks": [
                                {"type": "command", "command": cmd("queue_launch_guard.py")}
                            ],
                        },
                    ],
                    "Stop": [
                        {"hooks": [{"type": "command", "command": cmd("queue_stop_guard.py")}]}
                    ],
                    "SubagentStop": [
                        {
                            "hooks": [
                                {"type": "command", "command": cmd("queue_failure_net.py")}
                            ]
                        }
                    ],
                }
            }
            errors = validate_hooks_config(config, fake_root)
            missing_script_errors = [
                e for e in errors if e.startswith("referenced script file does not exist")
            ]
            self.assertEqual(len(missing_script_errors), 1)
            self.assertIn("queue_stop_guard.py", missing_script_errors[0])


class TestValidateHookEntryShapeDetectsMalformedEntries(unittest.TestCase):
    """AC-7's three checks (script existence, command form, standard
    timeout), proven independently with fabricated fixtures so a future
    regression in any single check is caught even if the real hooks.json
    happens to be well-formed in the other two respects."""

    def _well_formed_hook(self, name="queue_launch_guard.py"):
        interpreter = "bash" if name.endswith(".sh") else "python3"
        return {
            "type": "command",
            "command": f'{interpreter} "${{CLAUDE_PLUGIN_ROOT}}"/hooks/{name}',
            "timeout": expected_timeout(name),
        }

    def test_well_formed_entry_produces_no_errors(self):
        errors = validate_hook_entry_shape(self._well_formed_hook(), PLUGIN_ROOT)
        self.assertEqual(errors, [])

    def test_well_formed_bash_entry_produces_no_errors(self):
        """A migrated guardrail hook (`.sh`, launched via an explicit `bash`,
        with its own non-standard timeout) is just as valid a registration as
        the `python3` queue hooks."""
        errors = validate_hook_entry_shape(
            self._well_formed_hook(name="gitleaks-write-guard.sh"), PLUGIN_ROOT
        )
        self.assertEqual(errors, [])

    def test_wrong_timeout_is_detected(self):
        hook = self._well_formed_hook()
        hook["timeout"] = 30
        errors = validate_hook_entry_shape(hook, PLUGIN_ROOT)
        self.assertTrue(
            any("timeout is not the expected" in e for e in errors),
            errors,
        )

    def test_standard_timeout_on_a_nonstandard_timeout_hook_is_detected(self):
        """The per-script timeout table is enforced in both directions: a
        guardrail hook registered with the queue hooks' standard 15 is as
        wrong as a queue hook registered with 30."""
        hook = self._well_formed_hook(name="gitleaks-precommit.sh")
        hook["timeout"] = STANDARD_HOOK_TIMEOUT
        errors = validate_hook_entry_shape(hook, PLUGIN_ROOT)
        self.assertTrue(
            any("timeout is not the expected 30" in e for e in errors),
            errors,
        )

    def test_missing_timeout_is_detected(self):
        hook = self._well_formed_hook()
        del hook["timeout"]
        errors = validate_hook_entry_shape(hook, PLUGIN_ROOT)
        self.assertTrue(
            any("timeout is not the expected" in e for e in errors),
            errors,
        )

    def test_non_plugin_root_relative_command_is_detected(self):
        hook = self._well_formed_hook()
        hook["command"] = "python3 hooks/queue_launch_guard.py"
        errors = validate_hook_entry_shape(hook, PLUGIN_ROOT)
        self.assertTrue(
            any("plugin-root-relative interpreter form" in e for e in errors),
            errors,
        )

    def test_unknown_interpreter_command_is_detected(self):
        hook = self._well_formed_hook()
        hook["command"] = 'python "${CLAUDE_PLUGIN_ROOT}"/hooks/queue_launch_guard.py'
        errors = validate_hook_entry_shape(hook, PLUGIN_ROOT)
        self.assertTrue(
            any("plugin-root-relative interpreter form" in e for e in errors),
            errors,
        )

    def test_interpreter_not_matching_the_extension_is_detected(self):
        """`bash foo.py` / `python3 foo.sh` parse as the plugin-root-relative
        form but would still fail at runtime, so the pairing is checked."""
        hook = self._well_formed_hook(name="gitleaks-write-guard.sh")
        hook["command"] = (
            'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/gitleaks-write-guard.sh'
        )
        errors = validate_hook_entry_shape(hook, PLUGIN_ROOT)
        self.assertTrue(
            any("does not match the script extension" in e for e in errors),
            errors,
        )

    def test_missing_script_file_is_detected(self):
        hook = self._well_formed_hook(name="does_not_exist_anywhere.py")
        errors = validate_hook_entry_shape(hook, PLUGIN_ROOT)
        self.assertTrue(
            any("referenced script file does not exist" in e for e in errors),
            errors,
        )


HOOKS_DIR = PLUGIN_ROOT / "hooks"

# Each hook's own attribute NAME for its task-assignment header regex
# differs (`ASSIGNMENT_HEADER_RE` vs `TASK_ASSIGNMENT_HEADER_RE`) even
# though task0006 AC-5 requires the compiled regex VALUE to be identical
# across all three. This maps filename -> attribute name only -- it never
# hardcodes the pattern text itself, which is instead read from the
# real source below.
HEADER_REGEX_ATTR_BY_FILE = {
    "queue_launch_guard.py": "ASSIGNMENT_HEADER_RE",
    "queue_agent_index.py": "ASSIGNMENT_HEADER_RE",
    "queue_failure_net.py": "TASK_ASSIGNMENT_HEADER_RE",
}


def load_hook_module(filename):
    """Import a hook script purely to read its module-level constants.

    `spec.loader.exec_module` runs the module body (so top-level constants
    like the header regex are bound) but never `main()` -- that only runs
    under `if __name__ == "__main__":`, and the module name used here is
    never `"__main__"`.

    The module body runs with bytecode writing off, so the load leaves no
    `__pycache__` next to the hook; the caller's `sys.dont_write_bytecode` is
    put back on every exit, a raising body included.
    """
    path = HOOKS_DIR / filename
    spec = importlib.util.spec_from_file_location(f"_hook_under_test_{filename}", path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


class TestTaskAssignmentHeaderPatternIsIdentical(unittest.TestCase):
    """task0006 AC-5/AC-6 (review round 1 F-4): the task-assignment header
    regex is an identity primitive copy-pasted independently into three
    hook files, with no shared module as the single source of truth
    (extracting one is deliberately out of scope for this task -- see
    task0006.md Design notes). This test extracts each file's ACTUAL
    constant (never a hardcoded expected pattern string) and asserts all
    three are byte-identical in both pattern text and flags, so a future
    edit that silently diverges one copy from the others fails the suite
    instead of only surfacing as a runtime accept/reject mismatch between
    the launch guard and the other two hooks."""

    @classmethod
    def setUpClass(cls):
        cls.patterns = {
            filename: getattr(load_hook_module(filename), attr)
            for filename, attr in HEADER_REGEX_ATTR_BY_FILE.items()
        }

    def test_all_three_hooks_declare_the_header_regex(self):
        for filename in HEADER_REGEX_ATTR_BY_FILE:
            self.assertIsNotNone(self.patterns.get(filename))

    def test_header_regex_pattern_text_is_identical_across_hooks(self):
        pattern_texts = {name: regex.pattern for name, regex in self.patterns.items()}
        self.assertEqual(
            len(set(pattern_texts.values())), 1,
            f"task-assignment header regex pattern text diverges: {pattern_texts}",
        )

    def test_header_regex_flags_are_identical_across_hooks(self):
        flag_values = {name: regex.flags for name, regex in self.patterns.items()}
        self.assertEqual(
            len(set(flag_values.values())), 1,
            f"task-assignment header regex flags diverge: {flag_values}",
        )

    def test_header_regex_uses_the_launch_guards_single_space_spelling(self):
        """The launch guard is the reference spelling (task0006 Design
        notes: "他の 2 ファイルをそちらの綴りに揃える"): a literal single
        space after `#`, not a `\\s*`-tolerant one. A header with zero or
        two spaces must be rejected by every one of the three regexes, and
        the canonical single-space header must be accepted by all three."""
        for filename, regex in self.patterns.items():
            with self.subTest(filename=filename):
                self.assertIsNone(
                    regex.search("#Task assignment\n"),
                    f"{filename} wrongly accepts a header with no space after '#'",
                )
                self.assertIsNone(
                    regex.search("#  Task assignment\n"),
                    f"{filename} wrongly accepts a header with 2 spaces after '#'",
                )
                self.assertIsNotNone(
                    regex.search("# Task assignment\n"),
                    f"{filename} wrongly rejects the launch guard's single-space spelling",
                )


class TestHookLoadWritesNoBytecode(unittest.TestCase):
    """AC-1, AC-2, AC-3 (hook-test-bytecode-suppression-others task0001; FR1,
    FR2): load_hook_module() turns bytecode writing off only while the hook
    module body runs, and puts the caller's value back on every exit.

    The tests aim the loader at a probe module in a test-owned temporary
    directory (the module's HOOKS_DIR constant is replaced for the duration of
    one call), so a broken loader can never write under `em-workflow/`. Every
    test sets the starting value of `sys.dont_write_bytecode` itself: in a
    whole run the inherited value is already True, and a test that inherited
    it would pass against a loader that never restored the flag."""

    PROBE_NAME = "probe_hook.py"
    PROBE_RECORDS_FLAG = "import sys\nFLAG_SEEN_BY_BODY = sys.dont_write_bytecode\n"
    PROBE_RAISES = (
        "import sys\n"
        "raise RuntimeError('probe body raised; flag=%r' % sys.dont_write_bytecode)\n"
    )

    def setUp(self):
        # Registered first, so the value the test found comes back whether the
        # test passes, fails or errors.
        self.addCleanup(setattr, sys, "dont_write_bytecode", sys.dont_write_bytecode)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmpdir = tmp.name

    def load_probe(self, source, starting):
        """load_hook_module() aimed at a probe with `sys.dont_write_bytecode`
        set to `starting` just before the call."""
        (Path(self.tmpdir) / self.PROBE_NAME).write_text(source, encoding="utf-8")
        sys.dont_write_bytecode = starting
        with mock.patch.object(sys.modules[__name__], "HOOKS_DIR", Path(self.tmpdir)):
            return load_hook_module(self.PROBE_NAME)

    def cache_entries(self):
        return sorted(
            os.path.join(directory, name)
            for directory, dirs, files in os.walk(self.tmpdir)
            for name in dirs + files
            if name == "__pycache__" or name.endswith(".pyc")
        )

    def test_ac1_flag_is_true_while_the_module_body_runs(self):
        for starting in (False, True):
            with self.subTest(starting=starting):
                module = self.load_probe(self.PROBE_RECORDS_FLAG, starting)
                self.assertIs(module.FLAG_SEEN_BY_BODY, True)

    def test_ac1_no_bytecode_is_written_for_the_loaded_file(self):
        self.load_probe(self.PROBE_RECORDS_FLAG, False)
        self.assertEqual(self.cache_entries(), [])

    def test_ac1_flag_is_true_while_a_raising_body_runs(self):
        for starting in (False, True):
            with self.subTest(starting=starting):
                with self.assertRaises(RuntimeError) as caught:
                    self.load_probe(self.PROBE_RAISES, starting)
                self.assertEqual(
                    str(caught.exception), "probe body raised; flag=True"
                )

    def test_ac2_flag_holds_the_starting_value_after_a_normal_return(self):
        for starting in (False, True):
            with self.subTest(starting=starting):
                self.load_probe(self.PROBE_RECORDS_FLAG, starting)
                self.assertIs(sys.dont_write_bytecode, starting)

    def test_ac3_exception_propagates_and_flag_holds_the_starting_value(self):
        for starting in (False, True):
            with self.subTest(starting=starting):
                with self.assertRaises(RuntimeError):
                    self.load_probe(self.PROBE_RAISES, starting)
                self.assertIs(sys.dont_write_bytecode, starting)

    def test_the_module_returned_is_the_one_executed_from_the_given_path(self):
        module = self.load_probe(self.PROBE_RECORDS_FLAG, False)
        self.assertEqual(
            os.path.realpath(module.__file__),
            os.path.realpath(os.path.join(self.tmpdir, self.PROBE_NAME)),
        )
        self.assertEqual(module.__name__, "_hook_under_test_" + self.PROBE_NAME)


# retire-muse-spark task0007 (FR8, FR11, NFR1, NFR4): what the retirement of
# `muse_guard.py` and the contributor-consent skill leaves behind. The paths
# are repository-relative; every check below resolves them under a root that
# the caller passes, so a forged tree can be handed to the same helper.
REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_NAMES = ("em-workflow", "em-review")

# AC-1: files and directories that no longer exist.
RETIRED_PLUGIN_PATHS = (
    "em-workflow/hooks/muse_guard.py",
    "em-review/hooks/muse_guard.py",
    "em-workflow/skills/contributor-consent",
    "em-review/skills/contributor-consent",
    "em-review/hooks/hooks.json",
)

# AC-4 (FR11, IMPLEMENTATION.md D1): the three test modules this task removes.
RETIRED_TEST_MODULES = (
    "test_muse_guard.py",
    "test_muse_guard_registration.py",
    "test_contributor_consent_skill.py",
)

# AC-2 (IMPLEMENTATION.md C11): the PreToolUse(Bash) declaration order.
EXPECTED_BASH_SCRIPT_ORDER = [
    "gitleaks-precommit.sh",
    "kill-guard.py",
    "bash_guard.py",
    "failed-run-cleanup-guard.py",
    "interpreter-mismatch-guard.py",
    "loop-command-guard.py",
    "cross-repo-write-guard.py",
    "destructive-guard.py",
    "heredoc-stdin-guard.py",
]

# AC-2: every group of em-workflow's hooks.json other than PreToolUse(Bash),
# as (event, matcher, [(script, timeout), ...]) in declaration order. The
# retirement leaves these exactly as they were.
EXPECTED_OTHER_HOOK_GROUPS = [
    (
        "PreToolUse",
        "Write|Edit|MultiEdit",
        [
            ("gitleaks-write-guard.sh", 30),
            ("cross-repo-write-guard.py", 15),
            ("doc-redaction-guard.py", 15),
        ],
    ),
    ("PreToolUse", "Task|Agent", [("queue_launch_guard.py", 15)]),
    ("PostToolUse", "Task|Agent", [("queue_agent_index.py", 15)]),
    ("PostToolUse", "TaskStop", [("queue_taskstop_net.py", 15)]),
    ("Stop", None, [("queue_stop_guard.py", 15)]),
    ("SubagentStop", None, [("queue_failure_net.py", 15)]),
]

# AC-3 (TM-6): the consent store is never read, written or deleted by anything
# the plugins or the tests ship. The name is held in one constant so this
# module is the single place in `tests/` that spells it.
CONSENT_STORE_NAME = "muse-consent.json"


def retired_paths_present(root):
    """The members of RETIRED_PLUGIN_PATHS that exist under `root`."""
    return [rel for rel in RETIRED_PLUGIN_PATHS if (Path(root) / rel).exists()]


def bash_script_names(config):
    """The script file names of the one PreToolUse(Bash) group of `config`,
    in declaration order."""
    groups = [
        g
        for g in config.get("hooks", {}).get("PreToolUse", [])
        if g.get("matcher") == "Bash"
    ]
    assert len(groups) == 1, f"expected one PreToolUse(Bash) group, found {len(groups)}"
    return [h.get("command", "").rsplit("/", 1)[-1] for h in groups[0].get("hooks", [])]


def other_hook_groups(config):
    """Every group of `config` except PreToolUse(Bash), as the tuples of
    EXPECTED_OTHER_HOOK_GROUPS."""
    result = []
    for event, groups in config.get("hooks", {}).items():
        for group in groups:
            if event == "PreToolUse" and group.get("matcher") == "Bash":
                continue
            scripts = [
                (h.get("command", "").rsplit("/", 1)[-1], h.get("timeout"))
                for h in group.get("hooks", [])
            ]
            result.append((event, group.get("matcher"), scripts))
    return result


def files_naming(root, word, skip_file=None):
    """Repository-relative paths of the files under `root` whose bytes contain
    `word`. `__pycache__` directories are skipped (they hold generated
    bytecode, not shipped text), and `skip_file` (an absolute path) is left
    out."""
    needle = word.encode("utf-8")
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            path = Path(dirpath) / name
            if skip_file is not None and path.resolve() == Path(skip_file).resolve():
                continue
            if needle in path.read_bytes():
                found.append(str(path.relative_to(root)))
    return sorted(found)


# AC-4: the names tests/test_consultation_harness_chain.py defined to load and
# exercise the guard, in the order they are reported.
_GUARD_LOADER_NAMES = (
    "GUARD_CASES",
    "GUARD_PATHS",
    "TestConsentGuardCoversTheWrapperFlag",
    "TestGuardLoadWritesNoBytecode",
    "_load_guard",
)
_MUSE_GUARD_PATH_RE = re.compile(r"[\"']muse_guard\.py[\"']")


def muse_guard_loader_leftovers(text):
    """What of the guard loader `text` (the source of a test module) still
    carries: the retired names, a quoted `muse_guard.py` path, and the
    importlib call that loaded it. The bare word `muse_guard` inside a list of
    retired terms is none of these."""
    found = [name for name in _GUARD_LOADER_NAMES if name in text]
    if _MUSE_GUARD_PATH_RE.search(text):
        found.append("muse_guard.py path")
    if "spec_from_file_location" in text:
        found.append("spec_from_file_location")
    return found


class TestMuseGuardAndContributorConsentAreRetired(unittest.TestCase):
    """retire-muse-spark task0007 AC-1 to AC-4: the guard, the consent skill,
    em-review's hooks.json and their tests are gone; em-workflow's
    PreToolUse(Bash) array is the nine scripts of C11 and nothing else in
    hooks.json moved; no file names the consent store."""

    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(HOOKS_JSON_PATH.read_text())

    # AC-1
    def test_ac1_the_retired_files_and_directories_do_not_exist(self):
        self.assertEqual(retired_paths_present(REPO_ROOT), [])

    def test_ac1_the_existence_check_reports_every_retired_path_put_back(self):
        with tempfile.TemporaryDirectory() as root:
            for rel in RETIRED_PLUGIN_PATHS:
                target = Path(root) / rel
                if rel.endswith("contributor-consent"):
                    (target / "SKILL.md").parent.mkdir(parents=True)
                    (target / "SKILL.md").write_text("x")
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("x")
            self.assertEqual(
                retired_paths_present(root), list(RETIRED_PLUGIN_PATHS)
            )

    def test_ac1_the_existence_check_accepts_a_tree_without_them(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "em-review" / "skills" / "multi-review").mkdir(parents=True)
            self.assertEqual(retired_paths_present(root), [])

    # AC-2
    def test_ac2_hooks_json_has_no_muse_guard_word_or_entry(self):
        text = HOOKS_JSON_PATH.read_text()
        self.assertNotIn("muse", text.lower())
        self.assertEqual(
            find_matching_hook_entries(self.config, "PreToolUse", "Bash", "muse_guard.py"),
            [],
        )

    def test_ac2_the_bash_group_declares_the_c11_nine_scripts_in_order(self):
        self.assertEqual(bash_script_names(self.config), EXPECTED_BASH_SCRIPT_ORDER)
        self.assertEqual(len(EXPECTED_BASH_SCRIPT_ORDER), EXPECTED_BASH_ENTRY_COUNT)

    def test_ac2_every_other_group_keeps_its_matcher_scripts_and_timeouts(self):
        self.assertEqual(other_hook_groups(self.config), EXPECTED_OTHER_HOOK_GROUPS)

    def test_ac2_the_order_check_fails_when_the_muse_guard_entry_is_put_back(self):
        forged = json.loads(HOOKS_JSON_PATH.read_text())
        group = [
            g for g in forged["hooks"]["PreToolUse"] if g.get("matcher") == "Bash"
        ][0]
        group["hooks"].insert(
            4,
            {
                "type": "command",
                "command": 'python3 "${CLAUDE_PLUGIN_ROOT}"/hooks/muse_guard.py',
                "timeout": 15,
            },
        )
        self.assertNotEqual(bash_script_names(forged), EXPECTED_BASH_SCRIPT_ORDER)
        self.assertTrue(
            find_matching_hook_entries(forged, "PreToolUse", "Bash", "muse_guard.py")
        )

    def test_ac2_the_other_groups_check_fails_when_a_timeout_changes(self):
        forged = json.loads(HOOKS_JSON_PATH.read_text())
        forged["hooks"]["Stop"][0]["hooks"][0]["timeout"] = 99
        self.assertNotEqual(other_hook_groups(forged), EXPECTED_OTHER_HOOK_GROUPS)

    # AC-3
    def test_ac3_no_plugin_file_names_the_consent_store(self):
        for name in PLUGIN_NAMES:
            with self.subTest(plugin=name):
                self.assertEqual(
                    files_naming(REPO_ROOT / name, CONSENT_STORE_NAME), []
                )

    def test_ac3_no_test_module_other_than_this_one_names_the_consent_store(self):
        self.assertEqual(
            files_naming(
                REPO_ROOT / "tests", CONSENT_STORE_NAME, skip_file=__file__
            ),
            [],
        )

    def test_ac3_the_scan_reports_a_nested_file_that_names_the_store(self):
        with tempfile.TemporaryDirectory() as root:
            nested = Path(root) / "hooks" / "deep"
            nested.mkdir(parents=True)
            (nested / "guard.py").write_text(f'PATH = "~/x/{CONSENT_STORE_NAME}"\n')
            (Path(root) / "clean.md").write_text("nothing here\n")
            self.assertEqual(
                files_naming(root, CONSENT_STORE_NAME), ["hooks/deep/guard.py"]
            )

    def test_ac3_the_scan_skips_bytecode_caches_and_the_named_file(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "__pycache__").mkdir()
            (Path(root) / "__pycache__" / "x.pyc").write_bytes(
                CONSENT_STORE_NAME.encode("utf-8")
            )
            skipped = Path(root) / "skipped.py"
            skipped.write_text(CONSENT_STORE_NAME)
            self.assertEqual(
                files_naming(root, CONSENT_STORE_NAME, skip_file=skipped), []
            )
            self.assertEqual(files_naming(root, CONSENT_STORE_NAME), ["skipped.py"])

    # AC-4
    def test_ac4_the_retired_test_modules_do_not_exist(self):
        present = [
            name
            for name in RETIRED_TEST_MODULES
            if (REPO_ROOT / "tests" / name).exists()
        ]
        self.assertEqual(present, [])

    def test_ac4_the_harness_chain_test_does_not_load_a_muse_guard(self):
        text = (REPO_ROOT / "tests" / "test_consultation_harness_chain.py").read_text()
        self.assertEqual(muse_guard_loader_leftovers(text), [])

    def test_ac4_the_leftover_check_reports_a_loader_put_back(self):
        forged = (
            'GUARD_PATHS = {"em-workflow": ROOT / "hooks" / "muse_guard.py"}\n'
            "def _load_guard(path):\n"
            "    spec = importlib.util.spec_from_file_location('g', path)\n"
        )
        self.assertEqual(
            muse_guard_loader_leftovers(forged),
            ["GUARD_PATHS", "_load_guard", "muse_guard.py path", "spec_from_file_location"],
        )

    def test_ac4_the_leftover_check_reports_the_retired_classes_put_back(self):
        forged = (
            "class TestConsentGuardCoversTheWrapperFlag(unittest.TestCase):\n"
            "    pass\n"
            "class TestGuardLoadWritesNoBytecode(unittest.TestCase):\n"
            "    pass\n"
            "GUARD_CASES = []\n"
        )
        self.assertEqual(
            muse_guard_loader_leftovers(forged),
            [
                "GUARD_CASES",
                "TestConsentGuardCoversTheWrapperFlag",
                "TestGuardLoadWritesNoBytecode",
            ],
        )

    def test_ac4_the_leftover_check_accepts_the_retired_term_list_entry(self):
        # tests/test_consultation_harness_chain.py keeps the bare word in its
        # list of retired terms; that is an absence check, not a loader.
        self.assertEqual(muse_guard_loader_leftovers('RETIRED = ("muse_guard",)\n'), [])


if __name__ == "__main__":
    unittest.main()
