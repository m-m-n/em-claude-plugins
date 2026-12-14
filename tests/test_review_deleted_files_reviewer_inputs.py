"""Tests for task0003 (review-deleted-paths): the reviewer and evaluator
contracts define `deleted_files`.

Covers the task0003 Acceptance Criteria
(feature-docs/review-deleted-paths/tasks/task0003.md):

- AC-1 (FR4): the review protocol's Inputs section has a `deleted_files`
  bullet directly after the `changed_files` bullet, stating the paths the diff
  reports as deleted, validated by the orchestrator, as project_root-based
  absolute paths, always present; `threat_model_path` still directly follows
  `spec_path`.
- AC-2 (FR4, TM-6): the protocol's Review Target Resolution states that a path
  in `deleted_files` is reviewed as a deletion through the `diff_cmd_quoted`
  output and is never Read, and that the Read fallbacks (a path missing from
  the diff headers; whole-codebase mode) apply to `changed_files` only.
- AC-3 (FR4): the protocol's Path-List Validation names `deleted_files` with
  its orchestrator checks: the same character rejection, nothing existing at
  the path, and real path containment under `project_root`.
- AC-4 (FR5, TM-6): the evaluation contract's Input Block has a
  `deleted_files` bullet directly after `changed_files`, and its Independent
  Inspection Duty states that the evaluator never Reads a deleted path and
  inspects the deletion through the diff.
- AC-6 (FR4, FR5): this module pins the wording of AC-1 to AC-4, and for each
  pinned phrase a copy of the document with that phrase broken fails the
  check.

Task0004 of review-deleted-paths adds two more pinned groups (FR4, FR5, TM-6):

- AC-4: the protocol's Review Target Resolution, diff mode, states that for a
  path in `deleted_files` only the deletion shown by `diff_cmd_quoted` is review
  input, and that when the output shows no deletion for the path or any line
  for it other than a removed line, the reviewer does not review that content,
  does not `Read` the path and states the path and what it observed in the
  `summary` of its output.
- AC-5: the evaluation contract's Independent Inspection Duty states that the
  evaluator's read-only git inspection of a deletion runs with rename detection
  off and that content at a deleted path other than the deletion, or a missing
  deletion, is never used as evidence.
- AC-6: each of those phrases has a check that a copy of the document with the
  phrase broken fails.

Sections are cut by their headings. Phrase checks compare whitespace-normalized
text; the bullet-order checks compare the positions of the bullets within the
section, not their full text. Every check is a function of the document text,
so the same function runs on the real file and on a broken copy of it.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PROTOCOL_PATH = REPO_ROOT / "em-workflow" / "references" / "review-protocol.md"
CONTRACT_PATH = REPO_ROOT / "em-workflow" / "references" / "review-evaluation-contract.md"

INPUTS = "## Inputs (all reviewers)"
STEP0 = "## Step 0 Fail-Closed Resolution"
TARGET = "## Review Target Resolution"
DIFF_MODE = "1. **Diff mode**"
WHOLE_CODEBASE_MODE = "2. **Whole-codebase mode**"
PATH_LIST = "## Path-List Validation (orchestrator-owned)"
BUDGET = "## Investigation Budget"
INPUT_BLOCK = "## Input Block"
OUTPUT_OBJECT = "## Output Object"
DUTY = "## Independent Inspection Duty"
REPRODUCTION = "## Reproduction Verification"

# ---------------------------------------------------------------------------
# Pinned phrases (whitespace-normalized)
# ---------------------------------------------------------------------------

PROTOCOL_INPUTS_PHRASES = (
    "path list (validated by the orchestrator)",
    "the paths the diff reports as deleted",
    "`project_root`-based absolute paths",
    "Always present; an empty list when nothing is deleted",
    "reviewed only as a deletion, through the diff",
)

PROTOCOL_TARGET_PHRASES = (
    "A path in `deleted_files` is reviewed as a deletion through the output "
    "of `diff_cmd_quoted`",
    "it is never `Read`",
    "The `Read` fallback above applies to `changed_files` only",
    "This `Read` applies to `changed_files` only",
    "a path in `deleted_files` is never `Read`",
)

# Task0004: what a reviewer does when the diff of a deleted path is missing or
# holds content other than the deletion.
PROTOCOL_DELETED_DIFF_PHRASES = (
    "only the deletion that the output of `diff_cmd_quoted` shows is review "
    "input",
    "shows no deletion for the path, or shows any line for it other than a "
    "removed line",
    "does not review that content",
    "does not `Read` the path",
    "states the path and what it observed in the `summary` of its output",
)

PROTOCOL_PATH_LIST_PHRASES = (
    "`deleted_files` is validated by the orchestrator as well",
    "the same character rejection",
    "nothing exists at the path",
    "without following symlinks",
    "its real path stays under `project_root`",
)

CONTRACT_INPUT_BLOCK_PHRASES = (
    "the paths the round's diff reports as deleted",
    "`project_root`-based absolute paths",
    "always present, an empty list when nothing is deleted",
    "A deleted path is never `Read`",
)

CONTRACT_DUTY_PHRASES = (
    "never uses `Read` on a path in `deleted_files`",
    "inspects a deletion through the diff, by read-only git inspection",
    "the Read-Only Constraint below forbids writes only",
)

# Task0004: how the evaluator inspects a deletion and what it never uses as
# evidence.
CONTRACT_DUTY_DELETION_PHRASES = (
    "That git inspection runs with rename detection off",
    "the old path of a rename shows as a deletion",
    "Content at a deleted path other than the deletion, or a missing "
    "deletion, is never used as evidence",
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    return re.sub(r"\s+", " ", text).strip()


def _slice(text, start_marker, end_marker):
    """text[start_marker:end_marker); a missing marker fails loudly."""
    if start_marker not in text:
        raise AssertionError(f"missing start marker {start_marker!r}")
    start = text.index(start_marker)
    if end_marker not in text[start + len(start_marker) :]:
        raise AssertionError(f"missing end marker {end_marker!r}")
    end = text.index(end_marker, start + len(start_marker))
    return text[start:end]


def _assert_phrases(text, phrases, label):
    normalized = _norm(text)
    missing = [p for p in phrases if p not in normalized]
    if missing:
        raise AssertionError(f"{label}: missing phrase(s) {missing!r}")


BULLET_NAME_RE = re.compile(r"- `([^`]+)`")


def _bullet_spans(lines):
    """(name, start, end) line indexes of each top-level bullet that opens with
    a backtick-quoted name; a bullet runs over its indented continuation
    lines."""
    spans = []
    for i, line in enumerate(lines):
        match = BULLET_NAME_RE.match(line)
        if not match:
            continue
        end = i + 1
        while end < len(lines) and lines[end].startswith("  ") and lines[end].strip():
            end += 1
        spans.append((match.group(1), i, end))
    return spans


def _bullet_order(section):
    return [name for name, _, _ in _bullet_spans(section.splitlines(keepends=True))]


def _bullet_text(section, name, label):
    lines = section.splitlines(keepends=True)
    for bullet, start, end in _bullet_spans(lines):
        if bullet == name:
            return _norm("".join(lines[start:end]))
    raise AssertionError(f"{label}: bullet {name!r} not found")


def _assert_directly_follows(section, earlier, later, label):
    order = _bullet_order(section)
    for name in (earlier, later):
        if name not in order:
            raise AssertionError(f"{label}: bullet {name!r} not found")
    index = order.index(earlier)
    if index + 1 >= len(order) or order[index + 1] != later:
        raise AssertionError(
            f"{label}: bullet {later!r} does not directly follow {earlier!r} "
            f"(order: {order!r})"
        )


def _move_bullet_after(section, name, after_name):
    """A copy of `section` with the bullet `name` moved behind the bullet
    `after_name`."""
    lines = section.splitlines(keepends=True)
    spans = {n: (s, e) for n, s, e in _bullet_spans(lines)}
    start, end = spans[name]
    moved = lines[start:end]
    rest = lines[:start] + lines[end:]
    rest_spans = {n: (s, e) for n, s, e in _bullet_spans(rest)}
    insert_at = rest_spans[after_name][1]
    return "".join(rest[:insert_at] + moved + rest[insert_at:])


def _break_phrase(text, phrase):
    """A copy of `text` with every occurrence of `phrase` broken, whether the
    phrase sits on one line or wraps across lines. A phrase that is not in
    `text` fails loudly, so a broken-copy test is never vacuous."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split(" "))
    middle = len(phrase) // 2
    broken = phrase[:middle] + "~" + phrase[middle:]
    result, count = re.subn(pattern, lambda _match: broken, text)
    if count == 0:
        raise AssertionError(f"phrase not found in the text: {phrase!r}")
    return result


def _drop_bullet(section, name):
    lines = section.splitlines(keepends=True)
    for bullet, start, end in _bullet_spans(lines):
        if bullet == name:
            return "".join(lines[:start] + lines[end:])
    raise AssertionError(f"bullet {name!r} not found")


# ---------------------------------------------------------------------------
# Checks: each takes the full text of a document and raises AssertionError
# ---------------------------------------------------------------------------


def check_protocol_inputs(text):
    """AC-1."""
    section = _slice(text, INPUTS, STEP0)
    _assert_directly_follows(section, "changed_files", "deleted_files", "AC-1")
    _assert_directly_follows(section, "spec_path", "threat_model_path", "AC-1")
    bullet = _bullet_text(section, "deleted_files", "AC-1")
    _assert_phrases(bullet, PROTOCOL_INPUTS_PHRASES, "AC-1 (deleted_files bullet)")


def check_protocol_review_target(text):
    """AC-2."""
    section = _slice(text, TARGET, PATH_LIST)
    _assert_phrases(section, PROTOCOL_TARGET_PHRASES, "AC-2 (Review Target Resolution)")


def check_protocol_deleted_diff(text):
    """AC-4 (task0004): the handling of a deleted path whose diff is missing or
    holds content other than the deletion, in the diff mode item."""
    section = _slice(text, DIFF_MODE, WHOLE_CODEBASE_MODE)
    _assert_phrases(
        section, PROTOCOL_DELETED_DIFF_PHRASES, "AC-4 (Review Target Resolution, diff mode)"
    )


def check_protocol_path_list(text):
    """AC-3."""
    section = _slice(text, PATH_LIST, BUDGET)
    _assert_phrases(section, PROTOCOL_PATH_LIST_PHRASES, "AC-3 (Path-List Validation)")


def check_contract_input_block(text):
    """AC-4 (Input Block)."""
    section = _slice(text, INPUT_BLOCK, OUTPUT_OBJECT)
    _assert_directly_follows(section, "changed_files", "deleted_files", "AC-4")
    bullet = _bullet_text(section, "deleted_files", "AC-4")
    _assert_phrases(bullet, CONTRACT_INPUT_BLOCK_PHRASES, "AC-4 (deleted_files bullet)")


def check_contract_duty(text):
    """AC-4 (Independent Inspection Duty)."""
    section = _slice(text, DUTY, REPRODUCTION)
    _assert_phrases(section, CONTRACT_DUTY_PHRASES, "AC-4 (Independent Inspection Duty)")


def check_contract_duty_deletion(text):
    """AC-5 (task0004): the evaluator inspects a deletion with rename detection
    off and never uses content other than the deletion as evidence."""
    section = _slice(text, DUTY, REPRODUCTION)
    _assert_phrases(
        section, CONTRACT_DUTY_DELETION_PHRASES, "AC-5 (Independent Inspection Duty)"
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class _DocumentChecks:
    """Mixin: the document under test and the check it feeds. A subclass sets
    PATH and PHRASES and defines check()."""

    PATH = None
    PHRASES = ()

    @classmethod
    def setUpClass(cls):
        cls.text = _read(cls.PATH)

    def check(self, text):
        raise NotImplementedError

    def test_real_document_passes(self):
        self.check(self.text)

    def test_every_pinned_phrase_is_checked_by_a_broken_copy(self):
        for phrase in self.PHRASES:
            with self.subTest(phrase=phrase):
                broken = _break_phrase(self.text, phrase)
                with self.assertRaises(AssertionError):
                    self.check(broken)


class TestProtocolInputsAC1(_DocumentChecks, unittest.TestCase):
    """AC-1: the Inputs section's `deleted_files` bullet."""

    PATH = PROTOCOL_PATH
    PHRASES = PROTOCOL_INPUTS_PHRASES

    def check(self, text):
        check_protocol_inputs(text)

    def test_a_copy_without_the_bullet_fails(self):
        section = _slice(self.text, INPUTS, STEP0)
        broken = self.text.replace(section, _drop_bullet(section, "deleted_files"))
        with self.assertRaises(AssertionError):
            self.check(broken)

    def test_a_copy_with_the_bullet_moved_behind_diff_cmd_quoted_fails(self):
        section = _slice(self.text, INPUTS, STEP0)
        moved = _move_bullet_after(section, "deleted_files", "diff_cmd_quoted")
        with self.assertRaises(AssertionError):
            self.check(self.text.replace(section, moved))

    def test_a_copy_with_threat_model_path_moved_away_from_spec_path_fails(self):
        section = _slice(self.text, INPUTS, STEP0)
        moved = _move_bullet_after(section, "threat_model_path", "project_root")
        with self.assertRaises(AssertionError):
            self.check(self.text.replace(section, moved))


class TestProtocolReviewTargetAC2(_DocumentChecks, unittest.TestCase):
    """AC-2: a deleted path is reviewed through the diff and never Read."""

    PATH = PROTOCOL_PATH
    PHRASES = PROTOCOL_TARGET_PHRASES

    def check(self, text):
        check_protocol_review_target(text)


class TestProtocolPathListAC3(_DocumentChecks, unittest.TestCase):
    """AC-3: Path-List Validation names `deleted_files` and its checks."""

    PATH = PROTOCOL_PATH
    PHRASES = PROTOCOL_PATH_LIST_PHRASES

    def check(self, text):
        check_protocol_path_list(text)


class TestContractInputBlockAC4(_DocumentChecks, unittest.TestCase):
    """AC-4: the Input Block's `deleted_files` bullet."""

    PATH = CONTRACT_PATH
    PHRASES = CONTRACT_INPUT_BLOCK_PHRASES

    def check(self, text):
        check_contract_input_block(text)

    def test_a_copy_without_the_bullet_fails(self):
        section = _slice(self.text, INPUT_BLOCK, OUTPUT_OBJECT)
        broken = self.text.replace(section, _drop_bullet(section, "deleted_files"))
        with self.assertRaises(AssertionError):
            self.check(broken)

    def test_a_copy_with_the_bullet_moved_behind_round_fails(self):
        section = _slice(self.text, INPUT_BLOCK, OUTPUT_OBJECT)
        moved = _move_bullet_after(section, "deleted_files", "round")
        with self.assertRaises(AssertionError):
            self.check(self.text.replace(section, moved))


class TestContractDutyAC4(_DocumentChecks, unittest.TestCase):
    """AC-4: the evaluator never Reads a deleted path."""

    PATH = CONTRACT_PATH
    PHRASES = CONTRACT_DUTY_PHRASES

    def check(self, text):
        check_contract_duty(text)


class TestProtocolDeletedDiffAC4(_DocumentChecks, unittest.TestCase):
    """AC-4 (task0004): only the deletion shown by `diff_cmd_quoted` is review
    input for a deleted path."""

    PATH = PROTOCOL_PATH
    PHRASES = PROTOCOL_DELETED_DIFF_PHRASES

    def check(self, text):
        check_protocol_deleted_diff(text)

    def test_the_statement_is_in_the_diff_mode_item_not_the_whole_codebase_item(
        self,
    ):
        whole = _slice(self.text, WHOLE_CODEBASE_MODE, PATH_LIST)
        for phrase in self.PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, _norm(whole))

    def test_the_read_fallbacks_stay_limited_to_changed_files(self):
        section = _norm(_slice(self.text, TARGET, PATH_LIST))
        self.assertIn("The `Read` fallback above applies to `changed_files` only", section)
        self.assertIn("This `Read` applies to `changed_files` only", section)


class TestContractDutyDeletionAC5(_DocumentChecks, unittest.TestCase):
    """AC-5 (task0004): the evaluator's git inspection of a deletion runs with
    rename detection off; other content is never evidence."""

    PATH = CONTRACT_PATH
    PHRASES = CONTRACT_DUTY_DELETION_PHRASES

    def check(self, text):
        check_contract_duty_deletion(text)

    def test_the_never_read_sentence_is_unchanged(self):
        section = _norm(_slice(self.text, DUTY, REPRODUCTION))
        self.assertIn(
            "The evaluator never uses `Read` on a path in `deleted_files`.",
            section,
        )


class TestBrokenCopyHelper(unittest.TestCase):
    """The broken-copy helper itself: it breaks a phrase that wraps across
    lines, and it refuses a phrase the text does not contain."""

    def test_breaks_a_phrase_that_wraps_across_lines(self):
        text = "the paths the\n  diff reports as deleted"
        broken = _break_phrase(text, "the paths the diff reports as deleted")
        self.assertNotIn("the paths the diff reports as deleted", _norm(broken))

    def test_refuses_a_phrase_the_text_does_not_contain(self):
        with self.assertRaises(AssertionError):
            _break_phrase("some other text", "the paths the diff reports as deleted")


if __name__ == "__main__":
    unittest.main()
