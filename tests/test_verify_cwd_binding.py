"""Tests for verify-worktree-cwd-check task0001.

The orchestrator runs an approved string bound to the integration worktree in
one Bash call, and the verify phase of develop follows the command execution
protocol (feature-docs/verify-worktree-cwd-check/IMPLEMENTATION.md, "Shared
Components").

- AC-1: the bound form taken from the protocol, run from another directory.
- AC-2: the orchestrator item of the Verbatim execution rule.
- AC-3, AC-4: steps 2 and 3 of the verify phase.
- AC-5: the guidance text, the schema section and the README item.

A document check is a function from a text to the list of its missing parts.
The live text gives none, and the text of the base commit gives some. Text is
found by heading and opening words; white space is normalized. Standard
library only.
"""

import ast
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

PROTOCOL_PATH = PLUGIN_ROOT / "references" / "command-execution-protocol.md"
SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
README_PATH = PLUGIN_ROOT / "README.md"
GUARD_PATH = PLUGIN_ROOT / "hooks" / "bash_guard.py"

ORCHESTRATOR_FORM = 'cd "{integration worktree}" && <approved string>'
IMPLEMENTER_FORM = 'cd "{worktree_path}" && '

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
ITEM_START_RE = re.compile(r"^(?:- |\d+\. |#{1,6}\s)")

# The places as they stood at the base commit.
BASE_ORCHESTRATOR_ITEM = """\
- **Orchestrator (main session)**: never prefix `cd {dir} && …` — change
  directory with a separate `cd` call first (shell cwd persists between Bash
  calls in the main session). The orchestrator returns to the project root
  with a separate `cd` call after the command finishes. That return is the
  Bash call that directly follows the approved command, whether the command
  succeeded, failed or was denied. This return to the project root takes
  precedence over Claude Code's instruction not to `cd` to the original
  repository root, and the precedence covers this return only. Do not move on
  to the next step or to another worktree while the cwd is still inside a
  worktree.
"""

BASE_VERIFY_STEP_2 = """\
2. workflow.yaml `project.components` の build / test / format コマンドを
   integration worktree で実行。コマンドは Step A.5 で承認済み —
   **承認された文字列を一字一句そのまま**実行する（cd 前置禁止。作業
   ディレクトリは事前に単独の cd で移動し、実行後は単独の cd で
   プロジェクトのルートに戻る）。この戻りは承認済みコマンドの次の Bash
   呼び出しとし、コマンドが成功しても失敗しても deny されても行う。
   プロジェクトのルートに戻る cd は、Claude Code の「元のリポジトリの
   ルートへ cd しない」指示より優先する。優先するのはこの戻りだけ。
   PreToolUse hook が機械的に allow/deny を強制する。deny されたら、
   戻りを済ませてから Step A.5 を再実行
   （`${CLAUDE_PLUGIN_ROOT}/references/command-execution-protocol.md` 参照）
"""

BASE_VERIFY_STEP_3_TAIL = """\
3. `minimal` tier では TASK.md の Expected Result を評価する。この呼び出しにも
   2. の規律を適用し、単独の cd で integration worktree に移動してから呼び、
   結果にかかわらず次の Bash 呼び出しでプロジェクトのルートに戻る。
   Bash の timeout は 600000 にする。
"""


def _read(path):
    return Path(path).read_text(encoding="utf-8")


def _collapse(text):
    return re.sub(r"\s+", " ", text).strip()


def _squash(text):
    """Japanese: a line wrap can fall inside a word."""
    return re.sub(r"\s+", "", text)


def _section(text, heading):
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


def _item(text, opening):
    """The list item whose first line starts with `opening`."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(opening):
            collected = [line]
            for follower in lines[index + 1:]:
                if not follower.strip() or ITEM_START_RE.match(follower):
                    break
                collected.append(follower)
            return "\n".join(collected)
    return None


def verbatim_section():
    return _section(_read(PROTOCOL_PATH), "Verbatim execution rule")


def orchestrator_item():
    return _item(verbatim_section(), "- **Orchestrator (main session)**")


def verify_step(opening):
    return _item(_section(_read(SKILL_PATH), "verify フェーズ"), opening)


def _missing(sentences, parts):
    """Names of the parts for which no one sentence holds every marker."""
    return [
        name
        for name, markers in parts.items()
        if not any(all(m in s for m in markers) for s in sentences)
    ]


ORCHESTRATOR_PARTS = {
    "bound-form": ("one Bash call", "`" + ORCHESTRATOR_FORM + "`"),
    "byte-for-byte": ("after `&&`", "approved string, byte for byte"),
    "path-source": (
        "absolute path",
        "project root and the feature name",
        "never from the current directory",
    ),
    "approval-check": ("confirms", "`bash_guard.py --list`"),
    "separated-order": (
        "separate `cd` call",
        "then `pwd`",
        "approved string alone",
        "only Bash call of its reply",
    ),
    "pwd-equals": ("runs only when", "`pwd` equals the integration worktree path"),
    "no-result": (
        "the `cd` fails",
        "output of `pwd` differs",
        "neither a pass nor a failed item",
    ),
    "repeat-once": ("Repeat the procedure once", "stop and report the cause"),
    "other-form": ("any other form", "not used for a pass"),
    "later-reply": ("command and the return", "never sent in the same reply"),
    "return": ("returns to the project root with a separate `cd` call",),
    "precedence": ("takes precedence", "return to the project root"),
}


def check_orchestrator_item(text):
    return _missing(
        re.split(r"(?<=\.)\s+", _collapse(text)), ORCHESTRATOR_PARTS
    )


def _ja(parts):
    return {
        name: tuple(_squash(m) for m in markers)
        for name, markers in parts.items()
    }


VERIFY_STEP_2_PARTS = _ja(
    {
        "approval-check": (
            "最初のコマンドを実行する前に",
            "すべての文字列",
            "`bash_guard.py --list` の出力にある",
            "実行する前に Step A.5 を再実行",
        ),
        "bound-form": (
            "1 回の Bash 呼び出し",
            '`cd "{integration worktree}" && <承認された文字列>`',
        ),
        "separated-order": (
            "単独の cd",
            "`pwd`",
            "承認された文字列を単独で実行",
        ),
        "one-call-per-reply": ("その返信でただ 1 つの Bash 呼び出し", "`pwd`"),
        "later-reply": ("コマンドと戻りを同じ返信で送らない",),
        "no-result": ("cd が失敗", "`pwd`", "結果が無い"),
        "not-recorded": ("pass にも failed の項目にも記録しない",),
        "repeat-once": ("1 回だけやり直し", "停止して原因を報告"),
        "other-form": ("この形以外で得た結果", "pass の根拠にしない"),
        "before-judging": ("この規則を適用してから", "判定"),
    }
)

VERIFY_STEP_3_PARTS = _ja(
    {
        "runner-from-root": (
            "プロジェクトのルートから",
            "`cd` を前置せず",
        ),
        "timeout": ("Bash の timeout は 600000",),
    }
)

# Words that applied the cd and the return of step 2 to the runner call.
OLD_RUNNER_WORDS = ("2. の規律", "integration worktree に移動してから呼び")


def check_verify_step_2(text):
    return _missing(_squash(text).split("。"), VERIFY_STEP_2_PARTS)


def check_verify_step_3(text):
    squashed = _squash(text)
    missing = _missing(squashed.split("。"), VERIFY_STEP_3_PARTS)
    if any(_squash(word) in squashed for word in OLD_RUNNER_WORDS):
        missing.append("old-runner-cd")
    return missing


class TestBoundFormBehaviour(unittest.TestCase):
    """AC-1: the form of the protocol binds the command to the directory."""

    APPROVED = "pwd -P && : > ran-marker"

    def setUp(self):
        match = re.search(
            "`(" + re.escape(ORCHESTRATOR_FORM) + ")`",
            _collapse(orchestrator_item()),
        )
        self.assertIsNotNone(match, "bound form not found in the protocol")
        self.form = match.group(1)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.target = root / "integration worktree"
        self.elsewhere = root / "elsewhere"
        self.target.mkdir()
        self.elsewhere.mkdir()

    def run_form(self, target):
        command = self.form.replace(
            "{integration worktree}", str(target)
        ).replace("<approved string>", self.APPROVED)
        return subprocess.run(
            ["sh", "-c", command],
            cwd=self.elsewhere,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_ac1_command_runs_in_the_target_directory(self):
        proc = self.run_form(self.target)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), str(self.target))
        self.assertTrue((self.target / "ran-marker").exists())
        self.assertFalse((self.elsewhere / "ran-marker").exists())

    def test_ac1_missing_target_does_not_run_the_command(self):
        proc = self.run_form(self.target / "missing")
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")
        self.assertFalse((self.target / "ran-marker").exists())
        self.assertFalse((self.elsewhere / "ran-marker").exists())


class TestOrchestratorItem(unittest.TestCase):
    """AC-2: the orchestrator item and the rest of its section."""

    def test_ac2_live_item_states_every_part(self):
        self.assertEqual(check_orchestrator_item(orchestrator_item()), [])

    def test_ac2_base_item_fails(self):
        missing = check_orchestrator_item(BASE_ORCHESTRATOR_ITEM)
        for name in (
            "bound-form",
            "approval-check",
            "separated-order",
            "no-result",
            "later-reply",
        ):
            self.assertIn(name, missing)

    def test_ac2_section_does_not_forbid_or_limit_the_prefix(self):
        text = _collapse(verbatim_section())
        for phrase in self.OLD_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)

    OLD_PHRASES = (
        "never prefix `cd",
        "only for the implementer",
        "Implementer (exception)",
    )

    def test_ac2_old_phrase_matcher_fires_on_the_base_item(self):
        self.assertIn(self.OLD_PHRASES[0], _collapse(BASE_ORCHESTRATOR_ITEM))

    def test_ac2_hook_conditions_are_worded_for_both_roles(self):
        self.assertIn(
            "for the orchestrator and for the implementer",
            _collapse(verbatim_section()),
        )

    def test_ac2_every_role_item_and_table_row_name_both_roles(self):
        every_role = _collapse(_item(verbatim_section(), "- **Every role**"))
        rows = [
            line
            for line in _section(
                _read(PROTOCOL_PATH), "Runtime enforcement"
            ).splitlines()
            if line.startswith("|") and IMPLEMENTER_FORM in line
        ]
        self.assertEqual(len(rows), 1)
        for text in (every_role, rows[0]):
            self.assertIn("orchestrator", text.lower())
            self.assertIn("implementer", text.lower())


class TestVerifySteps(unittest.TestCase):
    """AC-3 and AC-4: steps 2 and 3 of the verify phase."""

    def test_ac3_live_step_2_states_every_part(self):
        self.assertEqual(
            check_verify_step_2(verify_step("2. workflow.yaml")), []
        )

    def test_ac3_base_step_2_fails(self):
        missing = check_verify_step_2(BASE_VERIFY_STEP_2)
        for name in ("bound-form", "no-result", "separated-order"):
            self.assertIn(name, missing)

    def test_ac3_live_step_3_calls_the_runner_without_a_cd(self):
        self.assertEqual(check_verify_step_3(verify_step("3. `minimal`")), [])

    def test_ac3_base_step_3_fails(self):
        missing = check_verify_step_3(BASE_VERIFY_STEP_3_TAIL)
        self.assertIn("runner-from-root", missing)
        self.assertIn("old-runner-cd", missing)

    def test_ac4_approval_check_comes_before_the_form(self):
        step = _squash(verify_step("2. workflow.yaml"))
        check = step.find(_squash("最初のコマンドを実行する前に"))
        form = step.find(_squash('cd "{integration worktree}" &&'))
        self.assertGreaterEqual(check, 0)
        self.assertGreater(form, check)

    def test_ac4_base_step_2_has_no_approval_check(self):
        self.assertIn(
            "approval-check", check_verify_step_2(BASE_VERIFY_STEP_2)
        )


class TestRepeatedTexts(unittest.TestCase):
    """AC-5: the texts that repeat the rule name the form for both roles."""

    def assert_both_forms(self, text):
        self.assertIn('cd "{integration worktree}" && ', text)
        self.assertIn(IMPLEMENTER_FORM, text)

    def test_ac5_guidance_text(self):
        module = types.ModuleType("bash_guard_under_test")
        exec(compile(_read(GUARD_PATH), str(GUARD_PATH), "exec"), module.__dict__)
        sentences = module.UNAPPROVED_GUIDANCE.split("。")
        for role, form in (
            ("オーケストレーター", 'cd "{integration worktree}" && '),
            ("implementer", IMPLEMENTER_FORM),
        ):
            with self.subTest(role=role):
                self.assertTrue(
                    any(role in s and form in s for s in sentences), sentences
                )

    def test_ac5_schema_section(self):
        self.assert_both_forms(
            _collapse(_section(_read(SCHEMA_PATH), "Command approval store"))
        )

    def test_ac5_readme_item(self):
        lines = [
            line
            for line in _read(README_PATH).splitlines()
            if line.startswith("2. **実行時強制**")
        ]
        self.assertEqual(len(lines), 1)
        self.assert_both_forms(lines[0])


class TestStandardLibraryOnly(unittest.TestCase):
    """AC-7: this module imports the standard library only."""

    def test_ac7_imports_are_standard_library(self):
        imported = set()
        for node in ast.walk(ast.parse(_read(__file__))):
            if isinstance(node, ast.Import):
                imported.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module.split(".")[0])
        self.assertEqual(imported - set(sys.stdlib_module_names), set())


if __name__ == "__main__":
    unittest.main()
