"""Regression tests for feature "destructive-guard-rm-dashdash-operand"
(feature-docs/destructive-guard-rm-dashdash-operand/tasks/task0001.md):
check_rm() judges every operand that _number_rm_operands() counts, so the
dash-leading words after the first `--` of an rm invocation are deletion
targets like any other (`rm -rf -- -targets` is no longer allowed). Operand
numbering, the recursive-flag reading and the companion operand sets
(rm_protected_operand_numbers(), has_qualifying_rm_operand()) stay as they
are.

The enumerated forms are cases in
em-workflow/hooks/tests/destructive-guard-cases.json (labels beginning
`destructive-guard-rm-dashdash-operand TS-`) and run through
run-destructive-guard.py. This module checks what the table cannot:

- the case table: the cases of SCENARIOS are one unbroken run after every
  earlier case, the earlier cases are unchanged (pinned by count and digest),
  a deny or ask case pins only the reason id, and no case holds a machine
  path;
- each scenario judged the way the runner judges it, and the unattended
  demotion of the ask scenarios;
- the position designations of the reasons, which the runner cannot see;
- the contract of check_rm()'s target filter, and the companion-function pins
  (SPEC.md AC5), called with plain strings;
- the descriptions of check_rm(), rm_target_designation(),
  rm_protected_operand_numbers() and has_qualifying_rm_operand(), read from
  the hook's source text.

The hook runs as a subprocess with PreToolUse JSON on standard input, with
HOME and PATH supplied by the test and CLAUDE_BATCH absent unless a test sets
it. The function-level checks load the hook as a module with bytecode writing
off. Only the standard library is used.

Covers task0001 Acceptance Criteria:

- AC-1 (FR1, NFR2; TM-1): TestVerdicts, TestCaseTable.
- AC-2 (FR1, FR2; TM-1): TestVerdicts, TestDesignations.
- AC-3 (FR3; TM-1): TestVerdicts, TestDesignations.
- AC-4 (FR4; TM-2): TestVerdicts.
- AC-5 (FR5; TM-2): TestVerdicts, TestCompanionFunctions.
- AC-6 (FR5, FR6): TestDescriptions.
- AC-7 (NFR1, NFR2, NFR3, NFR4; TM-2): TestCaseTable.
"""

import ast
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = REPO_ROOT / "em-workflow" / "hooks"
GUARD_PATH = HOOKS_DIR / "destructive-guard.py"
CASES_PATH = HOOKS_DIR / "tests" / "destructive-guard-cases.json"

FEATURE = "destructive-guard-rm-dashdash-operand"
LABEL_PREFIX = FEATURE + " TS-"

# The cases of the table that existed before this feature: their number and
# the digest of their JSON form. Computed at the task base. Every one of them
# is still there, unchanged and in its place, and the feature's cases come
# after them.
PRE_EXISTING_CASE_COUNT = 1770
PRE_EXISTING_CASES_DIGEST = (
    "c69ef5687d288c157846e5d50579d51e4918bd9838eab95d8f0a91ca498e56e5"
)

# Test-controlled, never the real environment's. The empty PATH leaves no
# `gio` to find, so the reason of an rm is the same wherever the suite runs.
FIXED_HOME = "/home/dashdash-operand-test-home"
NO_GIO_PATH = ""

REASON_ID = re.compile(r"^\[destructive-guard/([\w-]+)\]")
DESIGNATION = re.compile(r"\d+番目のrmの\d+番目の対象(?:\[`[^`]*`\])?")

# (scenario, command, decision, reason id), in the order the table holds them.
# The decision of every row is the one the new hook gives; rows whose decision
# differs from the hook at the task base are noted in the comment.
EXTGLOB_FIRST_LINE = "x=(@(foo))"
SCENARIOS = [
    # plain route
    (1, "rm -rf -- -targets", "deny", "rm-recursive"),  # base: allow
    (1, "rm -rf -- -x", "deny", "rm-recursive"),  # base: allow
    (2, "rm -rf -- -cache /tmp/scratch /var/valuable", "deny", "rm-recursive"),
    (3, "rm -rf -- -- /var/x", "deny", "rm-recursive"),
    (5, "rm -rf -- -$X", "ask", "rm-unresolvable"),  # base: allow
    (5, "rm -rf -- -*", "ask", "rm-unresolvable"),  # base: allow
    (6, "rm -rf -- -", "deny", "rm-recursive"),  # base: allow
    (7, "rm -- -x", "allow", None),
    (7, "rm -rf - /tmp/scratch", "allow", None),
    (8, "rm -- -rf", "deny", "rm-recursive"),  # base: allow
    (8, "rm -f -- -r /var/x", "deny", "rm-recursive"),
    (9, "rm -rf -- -=~/.claude/hooks/x", "deny", "rm-recursive"),  # base: allow
    # substitution-headed route
    (4, "$(printf rm) -rf -- -cache /var/x", "deny", "rm-recursive"),
    (4, "$(printf rm) -rf -- -targets", "deny", "rm-recursive"),  # base: allow
    # wrapper-prefixed
    (10, "sudo rm -rf -- -targets", "deny", "rm-recursive"),  # base: allow
    (10, "env rm -rf -- -targets", "deny", "rm-recursive"),  # base: allow
    (10, "command rm -rf -- -targets", "deny", "rm-recursive"),  # base: allow
    (10, "FOO=1 rm -rf -- -targets", "deny", "rm-recursive"),  # base: allow
    # compound statements
    (10, "true; rm -rf -- -targets", "deny", "rm-recursive"),  # base: allow
    (10, "true && rm -rf -- -targets", "deny", "rm-recursive"),  # base: allow
    (10, "rm -rf -- -targets | cat", "deny", "rm-recursive"),  # base: allow
    (10, "(rm -rf -- -targets)", "deny", "rm-recursive"),  # base: allow
    (10, "{ rm -rf -- -targets; }", "deny", "rm-recursive"),  # base: allow
    (10, "if true; then rm -rf -- -targets; fi", "deny", "rm-recursive"),  # base: allow
    (10, "bash -c 'rm -rf -- -targets'", "deny", "rm-recursive"),  # base: allow
    (10, 'echo "$(rm -rf -- -targets)"', "deny", "rm-recursive"),  # base: allow
    # both lexer readings: an extended-glob parenthesis inside an array on the
    # first line, the rm on the second line
    (10, EXTGLOB_FIRST_LINE + "\nrm -rf -- -targets", "deny", "rm-recursive"),  # base: allow
]

# Commands whose designations the runner cannot see: the designations the
# reason lists, in the order it lists them.
DESIGNATIONS = [
    (
        "rm -rf -- -targets",
        ["1番目のrmの1番目の対象"],
    ),
    (
        "rm -rf -- -cache /tmp/scratch /var/valuable",
        ["1番目のrmの1番目の対象", "1番目のrmの3番目の対象"],
    ),
    (
        "rm -rf -- -- /var/x",
        ["1番目のrmの1番目の対象", "1番目のrmの2番目の対象"],
    ),
    (
        "rm -rf -- -",
        ["1番目のrmの1番目の対象"],
    ),
    (
        "$(printf rm) -rf -- -cache /var/x",
        ["1番目のrmの1番目の対象", "1番目のrmの2番目の対象"],
    ),
    (
        "(rm -rf -- -targets)",
        ["1番目のrmの1番目の対象"],
    ),
]


def run_guard(command, batch=False, home=FIXED_HOME, path=NO_GIO_PATH):
    """The hook as a subprocess, fed one PreToolUse payload. The environment
    is built from scratch, so CLAUDE_BATCH is absent unless BATCH asks."""
    env = {"HOME": home, "PATH": path, "PYTHONDONTWRITEBYTECODE": "1"}
    if batch:
        env["CLAUDE_BATCH"] = "1"
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    return subprocess.run(
        [sys.executable, str(GUARD_PATH)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )


def decision(command, batch=False):
    """(decision, reason id, reason text) of the hook for COMMAND."""
    proc = run_guard(command, batch=batch)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip(), "the hook gave no decision"
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    reason = out.get("permissionDecisionReason", "")
    match = REASON_ID.match(reason)
    return out["permissionDecision"], match.group(1) if match else None, reason


def load_hook():
    """A hook module of its own, loaded with bytecode writing off."""
    spec = importlib.util.spec_from_file_location(
        "destructive_guard_rm_dashdash_operand_under_test", GUARD_PATH
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def normalized(text):
    return re.sub(r"\s+", " ", text or "")


def feature_positions(cases):
    return [i for i, case in enumerate(cases) if case[1].startswith(LABEL_PREFIX)]


class Operator(str):
    """A word the lexer marks as operator syntax (a subshell's closing
    parenthesis, say): _number_rm_operands() never counts it."""

    is_operator = True


# --- AC-1, AC-7: the case table ------------------------------------------------


class TestCaseTable(unittest.TestCase):
    """AC-1, AC-7 (FR1, NFR1, NFR2, NFR3). The feature's cases are one
    unbroken run after every earlier case, and every earlier case is unchanged
    and in its place. What follows the run is not constrained: a later feature
    appends its own cases there."""

    @classmethod
    def setUpClass(cls):
        with open(CASES_PATH, encoding="utf-8") as f:
            cls.cases = json.load(f)
        cls.positions = feature_positions(cls.cases)
        cls.new = [cls.cases[i] for i in cls.positions]

    def test_the_feature_cases_form_one_run_right_after_the_existing_cases(self):
        positions = self.positions
        self.assertEqual(
            positions,
            list(range(PRE_EXISTING_CASE_COUNT, PRE_EXISTING_CASE_COUNT + len(SCENARIOS))),
        )

    def test_every_existing_case_is_present_unchanged_and_first(self):
        existing = self.cases[:PRE_EXISTING_CASE_COUNT]
        self.assertEqual(len(existing), PRE_EXISTING_CASE_COUNT)
        digest = hashlib.sha256(json.dumps(existing, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(digest.hexdigest(), PRE_EXISTING_CASES_DIGEST)

    def test_the_cases_are_the_scenarios_in_order(self):
        got = [(case[2], case[0], case[3]["rule"] if len(case) == 4 else None) for case in self.new]
        want = [(command, tier, rule) for _n, command, tier, rule in SCENARIOS]
        self.assertEqual(got, want)

    def test_each_label_begins_with_the_feature_name_and_the_scenario_id(self):
        self.assertEqual(len(self.new), len(SCENARIOS))
        for case, (scenario, _command, _tier, _rule) in zip(self.new, SCENARIOS):
            with self.subTest(label=case[1]):
                self.assertRegex(case[1], rf"^{FEATURE} TS-{scenario} \S")

    def test_a_deny_or_ask_case_pins_only_the_rule_and_an_allow_case_has_three_elements(self):
        self.assertEqual(len(self.new), len(SCENARIOS))
        for case in self.new:
            with self.subTest(label=case[1]):
                if case[0] == "allow":
                    self.assertEqual(len(case), 3)
                else:
                    self.assertEqual(len(case), 4)
                    self.assertEqual(list(case[3]), ["rule"])
                    self.assertIsInstance(case[3]["rule"], str)
                    self.assertTrue(case[3]["rule"])

    def test_no_case_holds_a_machine_path_or_a_home_directory_path(self):
        self.assertEqual(len(self.new), len(SCENARIOS))
        for case in self.new:
            with self.subTest(label=case[1]):
                text = json.dumps(case, ensure_ascii=False)
                self.assertNotRegex(text, r"/(?:home|Users|root)/")


# --- AC-1 to AC-5: verdicts and reason ids -----------------------------------


class TestVerdicts(unittest.TestCase):
    """AC-1 to AC-5 (FR1, FR2, FR3, FR4, FR5). The verdict and the reason id
    of every scenario, judged the way the runner judges them."""

    def test_every_scenario_gives_its_decision_and_reason_id(self):
        for scenario, command, tier, rule in SCENARIOS:
            with self.subTest(scenario=scenario, command=command):
                got_tier, got_rule, reason = decision(command)
                self.assertEqual((got_tier, got_rule), (tier, rule), reason)

    def test_unattended_run_downgrades_ask_to_deny_without_changing_the_rule(self):
        for scenario, command, tier, rule in SCENARIOS:
            with self.subTest(scenario=scenario, command=command):
                got_tier, got_rule, reason = decision(command, batch=True)
                self.assertEqual(
                    (got_tier, got_rule),
                    ("deny" if tier == "ask" else tier, rule),
                    reason,
                )

    def test_a_self_config_shaped_dash_leading_operand_is_not_a_self_modification_ask(self):
        tier, rule, reason = decision("rm -rf -- -=~/.claude/hooks/x")
        self.assertEqual((tier, rule), ("deny", "rm-recursive"), reason)


# --- AC-2, AC-3: position designations -----------------------------------------


class TestDesignations(unittest.TestCase):
    """AC-2, AC-3 (FR1, FR2, FR3). The operand numbers stay as
    _number_rm_operands() numbers them; only the set of judged targets grows."""

    def test_the_reason_lists_exactly_the_designated_targets(self):
        for command, expected in DESIGNATIONS:
            with self.subTest(command=command):
                tier, rule, reason = decision(command)
                self.assertEqual((tier, rule), ("deny", "rm-recursive"), reason)
                self.assertEqual(DESIGNATION.findall(reason), expected, reason)

    def test_a_single_dash_leading_target_has_the_single_target_text(self):
        _, _, reason = decision("rm -rf -- -targets")
        self.assertEqual(
            reason,
            "[destructive-guard/rm-recursive] "
            "`rm -r` の対象（1番目のrmの1番目の対象）はスクラッチ領域の外。"
            "`mv -- <対象> /tmp/` で退避する（gio が無いのでゴミ箱は使えない）。",
        )


# --- AC-4, AC-5: the filter contract and the companion functions ------------


class TestCompanionFunctions(unittest.TestCase):
    """AC-2, AC-4, AC-5 (FR1, FR2, FR4, FR5). Called with plain strings; none
    of these judges a command."""

    @classmethod
    def setUpClass(cls):
        cls.hook = load_hook()

    def setUp(self):
        # normalize_candidate() expands `~` and `$HOME` with the real HOME;
        # the test fixes it so the result never depends on this machine.
        patcher = mock.patch.dict(os.environ, {"HOME": FIXED_HOME})
        patcher.start()
        self.addCleanup(patcher.stop)

    def numbers(self, args):
        return {number for number, _ in self.hook._number_rm_operands(args)}

    def record_numbers(self, args):
        return {record.number for record in self.hook.check_rm(args, 0)}

    def test_every_counted_operand_is_judged(self):
        for args in (
            ["-rf", "--", "-x"],
            ["-rf", "--", "-a", "--", "-", "/var/x"],
            ["-rf", "--", "/var/x", "-y"],
            ["--recursive", "--", "-x", "-y"],
        ):
            with self.subTest(args=args):
                self.assertEqual(self.record_numbers(args), self.numbers(args))

    def test_the_numbers_on_the_records_are_a_subset_of_the_counted_numbers(self):
        for args in (
            ["-rf", "-x", "/var/y"],
            ["-rf", "-", "/var/y", "--", "-z"],
            ["-rf", "/tmp/scratch", "--", "-z", "/tmp/scratch"],
            ["-f", "--", "-x"],
            ["--", "-x"],
            [],
        ):
            with self.subTest(args=args):
                self.assertLessEqual(self.record_numbers(args), self.numbers(args))

    def test_a_dash_leading_word_before_the_double_dash_is_still_an_option(self):
        args = ["-rf", "-x", "-", "/var/y"]
        self.assertEqual(self.numbers(args), {1})
        self.assertEqual(self.record_numbers(args), {1})

    def test_the_numbers_after_the_double_dash_are_unchanged(self):
        args = ["-rf", "--", "-cache", "/tmp/scratch", "/var/valuable"]
        self.assertEqual(self.numbers(args), {1, 2, 3})
        self.assertEqual(self.record_numbers(args), {1, 3})
        args = ["-rf", "--", "--", "/var/x"]
        self.assertEqual(self.numbers(args), {1, 2})
        self.assertEqual(self.record_numbers(args), {1, 2})

    def test_an_operator_word_is_never_counted_and_never_judged(self):
        args = ["-rf", "--", "-x", Operator(")")]
        self.assertEqual(self.numbers(args), {1})
        self.assertEqual(self.record_numbers(args), {1})
        args = ["-rf", "--", Operator("-)"), "/var/x"]
        self.assertEqual(self.numbers(args), {1})
        self.assertEqual(self.record_numbers(args), {1})

    def test_the_recursive_flag_reading_still_covers_the_words_after_the_double_dash(self):
        self.assertEqual(self.record_numbers(["--", "-rf"]), {1})
        self.assertEqual(self.record_numbers(["-f", "--", "-r", "/var/x"]), {1, 2})
        self.assertEqual(self.record_numbers(["--", "-x"]), set())

    def test_a_non_recursive_rm_still_judges_only_the_root_shape(self):
        records = self.hook.check_rm(["--", "/", "-x"], 0)
        self.assertEqual({(r.number, r.rule) for r in records}, {(1, "rm-root")})

    def test_no_operand_is_protected_when_it_starts_with_a_dash(self):
        protected = self.hook.rm_protected_operand_numbers
        self.assertEqual(protected(["-rf", "--", "-=~/.claude/hooks/x"]), set())
        self.assertEqual(
            protected(["-rf", "--", "-=~/.claude/hooks/x", "~/.claude/hooks/x"]), {2}
        )

    def test_a_dash_leading_operand_never_qualifies(self):
        args = ["-rf", "--", "-=$HOME/.claude/skills/foo"]
        records = self.hook.check_rm(args, 0)
        # The operand is judged now: an unresolvable expansion is an ask.
        self.assertEqual({(r.number, r.rule) for r in records}, {(1, "rm-unresolvable")})
        protected = self.hook.rm_protected_operand_numbers(args)
        self.assertEqual(protected, set())
        self.assertFalse(self.hook.has_qualifying_rm_operand(args, records, protected))

    def test_a_non_dash_operand_with_the_same_shape_still_qualifies(self):
        args = ["-rf", "--", "$HOME/.claude/skills/../../$X"]
        records = self.hook.check_rm(args, 0)
        protected = self.hook.rm_protected_operand_numbers(args)
        self.assertTrue(self.hook.has_qualifying_rm_operand(args, records, protected))


# --- AC-6: descriptions ----------------------------------------------------------


class TestDescriptions(unittest.TestCase):
    """AC-6 (FR5, FR6). The hook's source text is read, never imported."""

    STATES_JUDGED = "a dash-leading operand after `--` is judged"

    @classmethod
    def setUpClass(cls):
        cls.source = GUARD_PATH.read_text(encoding="utf-8")
        cls.lines = cls.source.splitlines()
        tree = ast.parse(cls.source)
        cls.functions = {
            node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)
        }

    def docstring(self, name):
        self.assertIn(name, self.functions)
        return normalized(ast.get_docstring(self.functions[name]))

    def comment_above_target_filter(self):
        """The comment block just above the line of check_rm() that builds
        `targets`."""
        node = self.functions["check_rm"]
        lines = self.lines[node.lineno - 1 : node.end_lineno]
        index = next(i for i, ln in enumerate(lines) if ln.strip().startswith("targets = "))
        block = []
        i = index - 1
        while i >= 0 and lines[i].strip().startswith("#"):
            block.append(lines[i].strip()[1:].strip())
            i -= 1
        return normalized(" ".join(reversed(block)))

    def test_the_target_descriptions_no_longer_say_never_judged(self):
        texts = {
            "check_rm": self.docstring("check_rm"),
            "rm_target_designation": self.docstring("rm_target_designation"),
            "comment above the target filter": self.comment_above_target_filter(),
        }
        for name, text in texts.items():
            with self.subTest(description=name):
                self.assertTrue(text)
                self.assertNotIn("never judged", text)

    def test_the_target_descriptions_state_that_a_dash_leading_operand_is_judged(self):
        texts = {
            "check_rm": self.docstring("check_rm"),
            "rm_target_designation": self.docstring("rm_target_designation"),
            "comment above the target filter": self.comment_above_target_filter(),
        }
        for name, text in texts.items():
            with self.subTest(description=name):
                self.assertIn(self.STATES_JUDGED, text.lower())

    def test_the_companion_docstrings_state_a_subset_of_the_check_rm_set(self):
        for name in ("rm_protected_operand_numbers", "has_qualifying_rm_operand"):
            with self.subTest(description=name):
                text = self.docstring(name)
                self.assertIn("subset", text)
                self.assertIn("check_rm()", text)
                self.assertIn("dash", text)

    def test_the_companion_docstrings_no_longer_call_their_set_the_one_check_rm_judges(self):
        for name in ("rm_protected_operand_numbers", "has_qualifying_rm_operand"):
            with self.subTest(description=name):
                text = self.docstring(name)
                self.assertNotIn("the ones check_rm() judges", text)
                self.assertNotIn("the same set rm_protected_operand_numbers() judges", text)

    def test_the_phrases_the_other_suites_pin_are_kept(self):
        for name in ("check_rm", "rm_target_designation"):
            with self.subTest(description=name):
                self.assertIn("`--`", self.docstring(name))
        text = self.docstring("rm_protected_operand_numbers")
        for phrase in (
            "set",
            "operand number",
            "_number_rm_operands",
            "raw form matches AND its `..`-folded form",
            "`~` and `$HOME` not expanded",
            "consumes the leading `~` / `$HOME` anchor",
            "normalize_candidate()",
            "alone, with no filesystem access",
            "check_self_modification() itself is unchanged",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertNotIn("the way check_self_modification() matches a write target", text)
        self.assertNotIn("the raw operand, or its normalized form", text)


if __name__ == "__main__":
    unittest.main()
