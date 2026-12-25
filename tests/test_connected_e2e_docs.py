"""Document tests for e2e-dedicated-emulator task0003.

A connected device test runs through the runner script, which is the one
exception to direct execution (feature-docs/e2e-dedicated-emulator/
IMPLEMENTATION.md, C1 to C3). This module checks that the develop verify
phase, the command execution protocol, the workflow schema and the plugin
README say so.

Covers task0003's Acceptance Criteria
(feature-docs/e2e-dedicated-emulator/tasks/task0003.md):

- AC-1: `skills/develop/SKILL.md`, verify phase, item 3: which command goes
  through the runner script, and which runs directly.
- AC-2: the same item: exit codes, timeout, change into the worktree and
  return.
- AC-3: `references/command-execution-protocol.md`: the exception, and the
  pointers to it.
- AC-4: `references/workflow-schema.md`, section "Command approval store",
  and `README.md`, the runtime enforcement item.

Slice by heading, normalize white space, match stable phrases, never a line
number. A missing heading fails the test. Every absence check is paired with
a forged text on which the matcher fires. Standard library only.
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
PROTOCOL_PATH = PLUGIN_ROOT / "references" / "command-execution-protocol.md"
SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"
README_PATH = PLUGIN_ROOT / "README.md"

RUNNER = "run-connected-e2e.py"
PROTOCOL_CITATION = "references/command-execution-protocol.md"
EXCEPTION_HEADING = "Exception: connected device tests"

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
NUMBERED_RE = re.compile(r"^\d+\.\s")


def _read(path):
    return path.read_text(encoding="utf-8")


def _collapse(text):
    return re.sub(r"\s+", " ", text).strip()


def _squash(text):
    """Japanese: a line wrap can fall inside a word."""
    return re.sub(r"\s+", "", text)


def _section(text, heading):
    """Body of the section whose heading text starts with `heading`."""
    lines = text.splitlines()
    start = level = None
    in_fence = False
    for index, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        match = None if in_fence else HEADING_RE.match(line)
        if not match:
            continue
        if start is None:
            if match.group(2).startswith(heading):
                start, level = index, len(match.group(1))
        elif len(match.group(1)) <= level:
            return "\n".join(lines[start + 1:index])
    if start is None:
        return None
    return "\n".join(lines[start + 1:])


def _numbered_item(text, opening):
    """The numbered item whose first line starts with `opening`."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(opening):
            collected = [line]
            for follower in lines[index + 1:]:
                if not follower.strip() or NUMBERED_RE.match(follower):
                    break
                collected.append(follower)
            return "\n".join(collected)
    return None


class _Base(unittest.TestCase):
    def require(self, value, what):
        self.assertIsNotNone(value, f"{what} not found")
        return value

    def assertHolds(self, text, *markers):
        for marker in markers:
            with self.subTest(marker=marker):
                self.assertIn(marker, text)


class TestDevelopVerifyItem(_Base):
    """AC-1 and AC-2: item 3 of the verify phase."""

    def setUp(self):
        section = self.require(
            _section(_read(SKILL_PATH), "verify フェーズ"), "verify section"
        )
        item = self.require(
            _numbered_item(section, "3. `minimal` tier"), "verify item 3"
        )
        self.text = _squash(item)

    def holds(self, *markers):
        self.assertHolds(self.text, *map(_squash, markers))

    def test_ac1_states_the_definition_of_a_connected_device_test(self):
        self.holds(
            "接続端末テスト",
            "`connected` で始まり `AndroidTest` で終わる Gradle タスク名",
            "`:app:connectedDebugAndroidTest`",
        )

    def test_ac1_runs_it_through_the_runner_with_the_component_name(self):
        self.holds(
            "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/" + RUNNER,
            '--project-root "{project_root}" --feature {feature} '
            '--component "{component}"',
            PROTOCOL_CITATION,
        )

    def test_component_name_outside_the_pattern_fails_without_bash(self):
        self.holds(
            "component 名の全体が `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}` "
            "に一致しないときは、Bash を呼ばずに E2E の失敗とする",
        )

    def test_component_name_check_comes_before_the_call(self):
        pattern = _squash("`[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`")
        call = _squash("python3 ${CLAUDE_PLUGIN_ROOT}/scripts/" + RUNNER)
        self.assertIn(pattern, self.text)
        self.assertLess(self.text.index(pattern), self.text.index(call))

    def test_ac1_forbids_a_self_chosen_device_and_another_form(self):
        self.holds(
            "自分で選んだ端末で実行しない",
            "`adb` と `am instrument`",
            "別の形でも実行しない",
        )

    def test_ac1_other_e2e_commands_run_directly_as_approved(self):
        self.holds(
            "E2E コマンドがあれば同規律で実行",
            "接続端末テストでない `e2e_test_command` は、承認された文字列を直接実行する",
        )

    def test_ac2_call_follows_the_cd_and_return_of_item_2(self):
        self.holds(
            "2. の規律",
            "単独の cd で integration worktree に移動してから呼び",
            "結果にかかわらず次の Bash 呼び出しでプロジェクトのルートに戻る",
        )

    def test_ac2_call_has_the_longest_timeout(self):
        self.holds("Bash の timeout は 600000")

    def test_ac2_exit_code_decides(self):
        self.holds("終了コードで判定する", "0 は成功")

    def test_ac2_code_3_returns_to_the_root_then_runs_step_a5(self):
        self.holds("3 は未承認", "戻りを済ませてから Step A.5 を再実行")
        self.assertLess(
            self.text.index(_squash("3 は未承認")),
            self.text.index(_squash("戻りを済ませてから Step A.5")),
        )

    def test_ac2_other_non_zero_codes_are_a_failed_run(self):
        self.holds("それ以外の 0 でないコードは E2E の失敗")


class TestProtocolException(_Base):
    """AC-3: the exception in the command execution protocol."""

    def setUp(self):
        self.document = _read(PROTOCOL_PATH)
        self.verbatim = self.require(
            _section(self.document, "Verbatim execution rule"),
            "section 'Verbatim execution rule'",
        )

    def exception(self):
        return _collapse(
            self.require(
                _section(self.verbatim, EXCEPTION_HEADING),
                "exception subsection",
            )
        )

    def test_ac3_exception_comes_after_the_existing_bullets(self):
        last_bullet = self.verbatim.index("A mutated string no longer matches")
        heading = self.verbatim.find("### " + EXCEPTION_HEADING)
        self.assertGreater(heading, last_bullet)

    def test_ac3_exception_is_limited_to_connected_device_tests(self):
        self.assertHolds(
            self.exception(),
            "connected device test and for nothing else",
            "starting with `connected` and ending with `AndroidTest`",
            "`:app:connectedDebugAndroidTest`",
        )

    def test_ac3_exception_names_both_callers_and_the_runner(self):
        self.assertHolds(
            self.exception(),
            "merge skill",
            "develop verify phase",
            "`" + RUNNER + "`",
        )

    def test_ac3_exception_states_the_three_points(self):
        self.assertHolds(
            self.exception(),
            "The runner script executes the string",
            "criteria of `bash_guard.py`",
            "asks `destructive-guard.py`",
            "only on `allow`",
            "No other hook inspects the string",
            "`ANDROID_SERIAL` is passed in the environment of the child process",
            "the string is not changed",
        )

    def test_ac3_exception_keeps_the_ban_on_environment_assignments(self):
        self.assertIn(
            "An environment assignment is still never put in front of the string",
            self.exception(),
        )

    def test_ac3_existing_rules_are_still_there(self):
        self.assertHolds(
            _collapse(self.verbatim),
            "**byte-for-byte as recorded**",
            "separate `cd` call first",
            "never prefix environment assignments",
        )

    def test_ac3_architecture_item_points_to_the_exception(self):
        section = self.require(
            _section(self.document, "Architecture"), "architecture section"
        )
        item = self.require(
            _numbered_item(section, "2. **Runtime enforcement**"),
            "runtime enforcement item",
        )
        self.assertRegex(
            _collapse(item),
            r"connected device tests[^.]*\"Verbatim execution rule\"",
        )

    def test_ac3_runtime_enforcement_section_points_to_the_exception(self):
        section = self.require(
            _section(self.document, "Runtime enforcement"),
            "section 'Runtime enforcement'",
        )
        self.assertRegex(
            _collapse(section),
            r"connected device tests[^.]*\"Verbatim execution rule\"",
        )


# A claim that the hook judges every execution, with no exception.
UNCONDITIONAL_PATTERNS = (
    re.compile(r"every execution", re.IGNORECASE),
    re.compile(r"without exception", re.IGNORECASE),
    re.compile(r"すべての実行|全ての実行|例外なく"),
)


def _claims_no_exception(text):
    return any(pattern.search(text) for pattern in UNCONDITIONAL_PATTERNS)


class TestSchemaAndReadme(_Base):
    """AC-4: the schema section and the README item name the exception."""

    def schema_section(self):
        return self.require(
            _section(_read(SCHEMA_PATH), "Command approval store"),
            "section 'Command approval store'",
        )

    def readme_item(self):
        lines = [
            line
            for line in _read(README_PATH).splitlines()
            if line.startswith("2. **実行時強制**")
        ]
        self.assertEqual(len(lines), 1)
        return lines[0]

    def test_ac4_schema_names_the_exception_and_cites_the_protocol(self):
        prose = self.schema_section().split("Schema consequences:")[0]
        sentences = re.split(r"(?<=\.) ", _collapse(prose))
        matching = [s for s in sentences if "connected device test" in s]
        self.assertEqual(len(matching), 1, sentences)
        self.assertHolds(
            matching[0],
            "run directly",
            "`" + RUNNER + "`",
            "same criteria",
            "`" + PROTOCOL_CITATION + "`",
        )
        self.assertFalse(matching[0].startswith("- "))

    def test_ac4_readme_item_names_the_exception_and_cites_the_protocol(self):
        item = self.readme_item()
        self.assertHolds(
            item,
            "直接実行する場合",
            "connected device test",
            "`" + RUNNER + "`",
            "同じ基準",
            "例外",
            PROTOCOL_CITATION,
        )

    def test_ac4_neither_claims_the_hook_judges_every_execution(self):
        self.assertFalse(_claims_no_exception(self.schema_section()))
        self.assertFalse(_claims_no_exception(self.readme_item()))

    def test_ac4_matcher_fires_on_forged_text(self):
        self.assertTrue(_claims_no_exception("The hook judges every execution."))
        self.assertTrue(_claims_no_exception("It applies without exception."))
        self.assertTrue(_claims_no_exception("hook が例外なく検査する"))


if __name__ == "__main__":
    unittest.main()
