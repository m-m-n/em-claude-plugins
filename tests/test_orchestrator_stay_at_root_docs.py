"""Document tests for orchestrator-stay-at-root task0002.

The orchestrator keeps its working directory at the project root. Three
documents it follows state the rule and the way back after a `cd` into a
worktree for an approved command (feature-docs/orchestrator-stay-at-root/
IMPLEMENTATION.md, "Return rule"). This module fails when one of these
statements disappears.

Covers task0002's Acceptance Criteria
(feature-docs/orchestrator-stay-at-root/tasks/task0002.md):

- AC-1: `skills/develop/SKILL.md`, the list under `### してはならないこと`:
  one item that forbids a `cd` into a worktree, names `git -C` and absolute
  paths, and names running an approved command as the only exception.
- AC-2: `references/implement-phase.md`, Step I.2.a, the launch paragraph:
  the launch from the project root, the separate-call return, the
  precedence.
- AC-3: `references/command-execution-protocol.md`, the orchestrator item of
  the Verbatim execution rule: separate call, next call, any outcome,
  precedence.
- AC-4: `skills/develop/SKILL.md`, verify phase, step 2: the same four
  elements.
- AC-5: the Verbatim execution rule and the verify step still require the
  approved string unchanged, bind it to the integration worktree with the
  bound form (verify-worktree-cwd-check) and describe the return as a Bash
  call separate from the approved command.
- AC-6: in each of the three places the precedence statement names both the
  return to the project root and Claude Code's instruction against a `cd` to
  the original repository root.
- AC-7: this module imports the standard library only.

Method (the task plan's Test Notes): every check is a function from a text to
the list of its missing parts. The live text gives none. A forged copy, built
by removing a statement from the live text, gives at least one; building a
forged copy fails when nothing was removed. A section is found by its
heading and an item, step or paragraph by its opening words; a missing one
fails. Japanese text is compared with all whitespace removed, English text
with whitespace collapsed to one space. Never a line number.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
IMPLEMENT_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
PROTOCOL_PATH = PLUGIN_ROOT / "references" / "command-execution-protocol.md"

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
ITEM_START_RE = re.compile(r"^(?:- |\d+\. |#{1,6}\s)")

# Opening words of the places, as they stand in the documents.
CD_ITEM_OPENING = "- ❌ worktree へ `cd` で入って"
LAUNCH_PARAGRAPH_OPENING = "Launch from the project root."
ORCHESTRATOR_ITEM_OPENING = "- **Orchestrator (main session)**"
VERIFY_STEP_OPENING = "2. workflow.yaml `project.components`"

CD_ITEM_PARTS = ("ban", "how", "exception")
LAUNCH_PARTS = (
    "launch-from-root",
    "separate-cd-return",
    "precedence",
    "precedence-scope",
)
PROTOCOL_PARTS = (
    "separate-call",
    "next-call",
    "any-outcome",
    "precedence",
    "precedence-scope",
)
VERIFY_PARTS = (
    "separate-call",
    "next-call",
    "any-outcome",
    "precedence",
    "precedence-scope",
    "denied-order",
)


# --- reading and slicing ---------------------------------------------------


def _read(path):
    return Path(path).read_text(encoding="utf-8")


def _collapse(text):
    """English: collapse every whitespace run (line wraps included)."""
    return re.sub(r"\s+", " ", text).strip()


def _squash(text):
    """Japanese: remove all whitespace, since a line wrap can fall inside a
    word."""
    return re.sub(r"\s+", "", text)


def _section(text, heading):
    """Body of the section whose heading text starts with `heading`.

    The section runs to the next heading of the same or a higher level
    (fenced code is not scanned for headings). None when there is no such
    heading.
    """
    lines = text.splitlines()
    start = None
    level = None
    in_fence = False
    for index, line in enumerate(lines):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if not match:
            continue
        if start is None:
            if match.group(2).startswith(heading):
                start = index
                level = len(match.group(1))
            continue
        if len(match.group(1)) <= level:
            return "\n".join(lines[start + 1:index])
    if start is None:
        return None
    return "\n".join(lines[start + 1:])


def _item(text, opening):
    """The list item, numbered step or paragraph whose first line starts with
    `opening`. It runs to the next blank line, list item, numbered step or
    heading. None when no line starts with `opening`."""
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


def _sentences_en(text):
    return [s for s in re.split(r"(?<=\.)\s+", _collapse(text)) if s]


def _sentences_ja(text):
    return [s for s in _squash(text).split("。") if s]


def _has_sentence(sentences, *markers):
    """True when one sentence holds every marker."""
    return any(all(marker in s for marker in markers) for s in sentences)


# --- the places as they stand in the live documents -------------------------


def live_cd_item():
    section = _section(_read(SKILL_PATH), "してはならないこと")
    if section is None:
        return None
    return _item(section, CD_ITEM_OPENING)


def live_launch_paragraph():
    section = _section(_read(IMPLEMENT_PATH), "I.2.a: Launch phase")
    if section is None:
        return None
    return _item(section, LAUNCH_PARAGRAPH_OPENING)


def live_orchestrator_item():
    section = _section(_read(PROTOCOL_PATH), "Verbatim execution rule")
    if section is None:
        return None
    return _item(section, ORCHESTRATOR_ITEM_OPENING)


def live_verify_step():
    section = _section(_read(SKILL_PATH), "verify フェーズ")
    if section is None:
        return None
    return _item(section, VERIFY_STEP_OPENING)


# --- the checks: text -> missing parts ---------------------------------------

# The precedence statement of an English place: one sentence that holds the
# claim, Claude Code's instruction and the return to the project root.
PRECEDENCE_EN = (
    "takes precedence",
    "Claude Code",
    "original repository root",
    "return to the project root",
)
SCOPE_EN = ("precedence", "this return only")

# The same for a Japanese place.
PRECEDENCE_JA = tuple(
    _squash(marker)
    for marker in (
        "優先",
        "Claude Code",
        "元のリポジトリのルート",
        "プロジェクトのルートに戻る cd",
    )
)
SCOPE_JA = tuple(_squash(marker) for marker in ("優先", "この戻りだけ"))


def _precedence_missing_en(sentences):
    missing = []
    if not _has_sentence(sentences, *PRECEDENCE_EN):
        missing.append("precedence")
    if not _has_sentence(sentences, *SCOPE_EN):
        missing.append("precedence-scope")
    return missing


def _precedence_missing_ja(sentences):
    missing = []
    if not _has_sentence(sentences, *PRECEDENCE_JA):
        missing.append("precedence")
    if not _has_sentence(sentences, *SCOPE_JA):
        missing.append("precedence-scope")
    return missing


def check_cd_item(item_text):
    """Missing parts of the item that forbids a `cd` into a worktree."""
    if not item_text:
        return list(CD_ITEM_PARTS)
    sentences = _sentences_ja(item_text)
    missing = []
    if not _has_sentence(
        sentences,
        *(
            _squash(marker)
            for marker in (
                "worktree へ `cd`",
                "状態の確認",
                "文書の読み取り",
                "git の実行",
            )
        ),
    ):
        missing.append("ban")
    if not _has_sentence(
        sentences, *(_squash(marker) for marker in ("`git -C`", "絶対パス"))
    ):
        missing.append("how")
    if not _has_sentence(
        sentences,
        *(
            _squash(marker)
            for marker in (
                "例外",
                "承認済みコマンドの実行",
                "だけ",
                "command-execution-protocol.md",
                "Verbatim execution rule",
            )
        ),
    ):
        missing.append("exception")
    return missing


def check_launch_paragraph(paragraph_text):
    """Missing parts of the launch paragraph of Step I.2.a."""
    if not paragraph_text:
        return list(LAUNCH_PARTS)
    sentences = _sentences_en(paragraph_text)
    missing = []
    if not _has_sentence(sentences, "Launch from the project root"):
        missing.append("launch-from-root")
    if not _has_sentence(
        sentences, "inside a worktree", "separate `cd {project_root}` call"
    ):
        missing.append("separate-cd-return")
    missing.extend(_precedence_missing_en(sentences))
    return missing


def check_orchestrator_item(item_text):
    """Missing parts of the orchestrator item of the Verbatim execution
    rule."""
    if not item_text:
        return list(PROTOCOL_PARTS)
    sentences = _sentences_en(item_text)
    missing = []
    if not _has_sentence(
        sentences,
        "returns to the project root with a separate `cd` call",
    ):
        missing.append("separate-call")
    if not _has_sentence(sentences, "directly follows", "approved command"):
        missing.append("next-call")
    if not _has_sentence(sentences, "succeeded, failed or was denied"):
        missing.append("any-outcome")
    missing.extend(_precedence_missing_en(sentences))
    return missing


def check_verify_step(step_text):
    """Missing parts of step 2 of the verify phase."""
    if not step_text:
        return list(VERIFY_PARTS)
    sentences = _sentences_ja(step_text)
    missing = []
    if not _has_sentence(
        sentences,
        *(
            _squash(marker)
            for marker in ("単独の cd", "プロジェクトのルートに戻る")
        ),
    ):
        missing.append("separate-call")
    if not _has_sentence(
        sentences, _squash("承認済みコマンドの次の Bash 呼び出し")
    ):
        missing.append("next-call")
    if not _has_sentence(
        sentences,
        *(_squash(marker) for marker in ("成功しても", "失敗しても", "deny されても")),
    ):
        missing.append("any-outcome")
    missing.extend(_precedence_missing_ja(sentences))
    if not _has_sentence(
        sentences,
        *(
            _squash(marker)
            for marker in ("deny されたら", "戻りを済ませてから", "Step A.5 を再実行")
        ),
    ):
        missing.append("denied-order")
    return missing


# --- forged copies -----------------------------------------------------------


def _forge_en(text, predicate, replacement=None):
    """A copy of English `text` without the sentences `predicate` accepts (or
    with `replacement` in place of the first of them). Fails when nothing
    matched, so a reworded document cannot turn a negative case into an empty
    one."""
    sentences = _sentences_en(text)
    matched = [s for s in sentences if predicate(s)]
    if not matched:
        raise AssertionError("forging removed nothing: " + repr(predicate))
    kept = []
    replaced = False
    for sentence in sentences:
        if predicate(sentence):
            if replacement is not None and not replaced:
                kept.append(replacement)
                replaced = True
            continue
        kept.append(sentence)
    return " ".join(kept)


def _forge_ja(text, predicate, replacement=None):
    """The same for Japanese text (sentences end with 。)."""
    sentences = _sentences_ja(text)
    matched = [s for s in sentences if predicate(s)]
    if not matched:
        raise AssertionError("forging removed nothing: " + repr(predicate))
    kept = []
    replaced = False
    for sentence in sentences:
        if predicate(sentence):
            if replacement is not None and not replaced:
                kept.append(_squash(replacement))
                replaced = True
            continue
        kept.append(sentence)
    return "".join(s + "。" for s in kept)


def _has(marker):
    return lambda sentence: _squash(marker) in sentence


# Claims that name the precedence but not the return to the project root.
FORGED_PRECEDENCE_EN = (
    "It takes precedence over Claude Code's instruction not to `cd` to the "
    "original repository root, and the precedence covers this return only."
)
FORGED_PRECEDENCE_JA = "Claude Code の「元のリポジトリのルートへ cd しない」指示より優先する"


class LiveTextCase(unittest.TestCase):
    """Base: finds one place in the live documents; fails when it is not
    found."""

    place = None

    @classmethod
    def setUpClass(cls):
        cls.live = cls.place()

    def setUp(self):
        self.assertIsNotNone(self.live, "the place was not found in the document")


# --- AC-1 ----------------------------------------------------------------------


class TestAc1CdItem(LiveTextCase):
    """AC-1: the item under `### してはならないこと` in SKILL.md."""

    place = staticmethod(live_cd_item)

    def test_ac1_live_item_states_every_part(self):
        self.assertEqual(check_cd_item(self.live), [])

    def test_ac1_item_is_one_item_of_the_list(self):
        section = _section(_read(SKILL_PATH), "してはならないこと")
        starts = [
            line
            for line in section.splitlines()
            if line.startswith(CD_ITEM_OPENING)
        ]
        self.assertEqual(len(starts), 1, starts)

    def test_ac1_copy_without_the_item_fails(self):
        document = _read(SKILL_PATH)
        forged = document.replace(self.live, "")
        self.assertNotEqual(forged, document, "forging removed nothing")
        section = _section(forged, "してはならないこと")
        self.assertIsNone(_item(section, CD_ITEM_OPENING))
        self.assertEqual(
            check_cd_item(_item(section, CD_ITEM_OPENING)),
            list(CD_ITEM_PARTS),
        )

    def test_ac1_copy_without_the_ban_fails(self):
        forged = _forge_ja(self.live, _has("状態の確認"))
        self.assertIn("ban", check_cd_item(forged))

    def test_ac1_copy_without_git_c_and_absolute_paths_fails(self):
        forged = _forge_ja(self.live, _has("`git -C`"))
        self.assertIn("how", check_cd_item(forged))

    def test_ac1_copy_without_only_the_exception_fails(self):
        forged = _forge_ja(self.live, _has("例外"))
        self.assertIn("exception", check_cd_item(forged))

    def test_ac1_copy_without_absolute_paths_fails(self):
        forged = _forge_ja(
            self.live,
            _has("絶対パス"),
            "git は worktree のパスを付けた `git -C` で行う",
        )
        self.assertIn("how", check_cd_item(forged))

    def test_ac1_copy_that_names_no_exception_target_fails(self):
        forged = _forge_ja(
            self.live,
            _has("例外"),
            "例外は承認済みコマンドの実行だけ",
        )
        self.assertIn("exception", check_cd_item(forged))


# --- AC-2 ----------------------------------------------------------------------


class TestAc2LaunchParagraph(LiveTextCase):
    """AC-2: the launch paragraph of Step I.2.a."""

    place = staticmethod(live_launch_paragraph)

    def test_ac2_live_paragraph_states_every_part(self):
        self.assertEqual(check_launch_paragraph(self.live), [])

    def test_ac2_copy_without_the_precedence_fails(self):
        forged = _forge_en(self.live, lambda s: "precedence" in s)
        missing = check_launch_paragraph(forged)
        self.assertIn("precedence", missing)

    def test_ac2_copy_without_the_separate_call_return_fails(self):
        forged = _forge_en(self.live, lambda s: "separate `cd" in s)
        self.assertIn("separate-cd-return", check_launch_paragraph(forged))

    def test_ac2_copy_without_the_launch_position_fails(self):
        forged = _forge_en(self.live, lambda s: "Launch from the project root" in s)
        self.assertIn("launch-from-root", check_launch_paragraph(forged))


# --- AC-3 ----------------------------------------------------------------------


class TestAc3OrchestratorItem(LiveTextCase):
    """AC-3: the orchestrator item of the Verbatim execution rule."""

    place = staticmethod(live_orchestrator_item)

    def test_ac3_live_item_states_every_element(self):
        self.assertEqual(check_orchestrator_item(self.live), [])

    def test_ac3_copy_without_next_call_and_any_outcome_fails(self):
        forged = _forge_en(self.live, lambda s: "directly follows" in s)
        missing = check_orchestrator_item(forged)
        self.assertIn("next-call", missing)
        self.assertIn("any-outcome", missing)

    def test_ac3_copy_without_the_precedence_fails(self):
        forged = _forge_en(self.live, lambda s: "precedence" in s)
        self.assertIn("precedence", check_orchestrator_item(forged))

    def test_ac3_copy_without_the_separate_call_fails(self):
        forged = _forge_en(
            self.live, lambda s: "returns to the project root" in s
        )
        self.assertIn("separate-call", check_orchestrator_item(forged))


# --- AC-4 ----------------------------------------------------------------------


class TestAc4VerifyStep(LiveTextCase):
    """AC-4: step 2 of the verify phase in SKILL.md."""

    place = staticmethod(live_verify_step)

    def test_ac4_live_step_states_every_element(self):
        self.assertEqual(check_verify_step(self.live), [])

    def test_ac4_copy_without_next_call_and_any_outcome_fails(self):
        forged = _forge_ja(self.live, _has("承認済みコマンドの次の Bash 呼び出し"))
        missing = check_verify_step(forged)
        self.assertIn("next-call", missing)
        self.assertIn("any-outcome", missing)

    def test_ac4_copy_without_the_precedence_fails(self):
        forged = _forge_ja(self.live, _has("優先"))
        self.assertIn("precedence", check_verify_step(forged))

    def test_ac4_copy_without_the_separate_call_fails(self):
        forged = _forge_ja(self.live, _has("単独の cd"))
        self.assertIn("separate-call", check_verify_step(forged))

    def test_ac4_copy_whose_gate_comes_before_the_return_fails(self):
        forged = _forge_ja(
            self.live,
            _has("deny されたら"),
            "deny されたら Step A.5 を再実行",
        )
        self.assertIn("denied-order", check_verify_step(forged))


# --- AC-5 ----------------------------------------------------------------------


class TestAc5ApprovedStringStaysUnchanged(unittest.TestCase):
    """AC-5: the existing requirements stay in the two places."""

    @classmethod
    def setUpClass(cls):
        protocol = _section(_read(PROTOCOL_PATH), "Verbatim execution rule")
        cls.protocol = _collapse(protocol) if protocol is not None else None
        cls.orchestrator = live_orchestrator_item()
        cls.verify = live_verify_step()

    def setUp(self):
        self.assertIsNotNone(self.protocol, "Verbatim execution rule not found")
        self.assertIsNotNone(self.orchestrator)
        self.assertIsNotNone(self.verify)

    def test_ac5_rule_requires_the_approved_string_unchanged(self):
        self.assertIn("byte-for-byte as recorded", self.protocol)

    def test_ac5_rule_binds_the_orchestrator_to_the_bound_form(self):
        self.assertIn(
            '`cd "{integration worktree}" && <approved string>`',
            _collapse(self.orchestrator),
        )

    def test_ac5_rule_describes_the_return_as_a_separate_call(self):
        text = _collapse(self.orchestrator)
        self.assertIn("returns to the project root with a separate `cd` call", text)
        self.assertIn("separate `cd` call", text)

    def test_ac5_rule_keeps_the_stop_while_inside_a_worktree(self):
        self.assertIn(
            "while the cwd is still inside a worktree",
            _collapse(self.orchestrator),
        )

    def test_ac5_verify_step_requires_the_approved_string_unchanged(self):
        self.assertIn(
            _squash("**承認された文字列を一字一句そのまま**実行する"),
            _squash(self.verify),
        )

    def test_ac5_verify_step_states_the_bound_form(self):
        self.assertIn(_squash('`cd "{integration worktree}" && <承認された文字列>`'), _squash(self.verify))

    def test_ac5_verify_step_describes_the_return_as_a_separate_call(self):
        sentences = _sentences_ja(self.verify)
        self.assertTrue(
            _has_sentence(
                sentences,
                _squash("実行後は単独の cd でプロジェクトのルートに戻る"),
            )
        )

    def test_ac5_new_text_never_claims_one_cd_in_the_whole_command(self):
        patterns = (
            re.compile(r"(only|exactly|at most)\s+one\s+`?cd`?", re.IGNORECASE),
            re.compile(r"コマンド全体で\s*`?cd`?\s*は\s*1\s*つ"),
        )
        for text in (self.orchestrator, self.verify, live_launch_paragraph()):
            normalized = _collapse(text)
            for pattern in patterns:
                self.assertIsNone(pattern.search(normalized), normalized)


# --- AC-6 ----------------------------------------------------------------------


class TestAc6PrecedenceNamesTheReturn(unittest.TestCase):
    """AC-6: each precedence statement names both the return to the project
    root and Claude Code's instruction against a `cd` to the original
    repository root."""

    def test_ac6_launch_paragraph_statement_names_both(self):
        sentences = _sentences_en(live_launch_paragraph())
        self.assertTrue(_has_sentence(sentences, *PRECEDENCE_EN))

    def test_ac6_orchestrator_item_statement_names_both(self):
        sentences = _sentences_en(live_orchestrator_item())
        self.assertTrue(_has_sentence(sentences, *PRECEDENCE_EN))

    def test_ac6_verify_step_statement_names_both(self):
        sentences = _sentences_ja(live_verify_step())
        self.assertTrue(_has_sentence(sentences, *PRECEDENCE_JA))

    def test_ac6_forged_claim_without_the_return_fails_in_the_launch_paragraph(self):
        forged = _forge_en(
            live_launch_paragraph(),
            lambda s: "precedence" in s,
            FORGED_PRECEDENCE_EN,
        )
        self.assertIn("precedence", check_launch_paragraph(forged))

    def test_ac6_forged_claim_without_the_return_fails_in_the_orchestrator_item(self):
        forged = _forge_en(
            live_orchestrator_item(),
            lambda s: "precedence" in s,
            FORGED_PRECEDENCE_EN,
        )
        self.assertIn("precedence", check_orchestrator_item(forged))

    def test_ac6_forged_claim_without_the_return_fails_in_the_verify_step(self):
        forged = _forge_ja(
            live_verify_step(),
            _has("優先"),
            FORGED_PRECEDENCE_JA,
        )
        self.assertIn("precedence", check_verify_step(forged))

    def test_ac6_forged_claim_without_claude_codes_instruction_fails(self):
        forged = _forge_en(
            live_orchestrator_item(),
            lambda s: "precedence" in s,
            "This return to the project root takes precedence, and the "
            "precedence covers this return only.",
        )
        self.assertIn("precedence", check_orchestrator_item(forged))


# --- AC-7 ----------------------------------------------------------------------


class TestAc7StandardLibraryOnly(unittest.TestCase):
    """AC-7: this module imports the standard library only."""

    def test_ac7_imports_are_standard_library(self):
        tree = ast.parse(_read(__file__))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                imported.add((node.module or "").split(".")[0])
        self.assertTrue(imported)
        self.assertFalse(
            imported - set(sys.stdlib_module_names),
            sorted(imported - set(sys.stdlib_module_names)),
        )


if __name__ == "__main__":
    unittest.main()
