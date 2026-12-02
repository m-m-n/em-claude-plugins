"""Tests for task0002 (batch-nonterminal-turn-result): `batch-mode.md` stops
defining the marker line. A turn that ends without the run reaching a
terminal state emits, as its final assistant message, only the result
`references/batch-terminal-line.md` defines under `## Result on a
non-terminal turn`, and `## Structured result` names those turns among the
occasions of a result.

Covers task0002 Acceptance Criteria
(feature-docs/batch-nonterminal-turn-result/tasks/task0002.md):

- AC-1: `## Structured result` states that a turn that ends as a non-terminal
  turn (stop condition 5's wait turn, the implement phase's launch turn, its
  wake turn) carries, as its final assistant message, the result the SSOT
  defines under `## Result on a non-terminal turn`; the terminal-state case,
  the occasions-not-limits wording, the sole-owner sentence and the
  Read-before-emitting sentence stay.
- AC-2: the `**Non-terminal turns.**` paragraph under `## Batch quiet output`
  names the same three turns, cites the SSOT path together with the section
  heading, and states that the final assistant message is that result and
  nothing else.
- AC-3: `batch-mode.md` carries no marker-line definition: no
  `EM_WORKFLOW_PROGRESS:` literal, no field list naming `phase` and `point`
  for a marker, no sentence that the two message shapes are disjoint.
- AC-4: no file under `em-workflow/` contains `EM_WORKFLOW_PROGRESS:`.
- AC-5 and AC-6 are carried by existing modules (the whole-file invariants in
  `tests/test_batch_quiet_output_discipline.py`, the exceptions-bullet count
  in `tests/test_batch_quiet_output_audit_persistence.py`, the level-2
  heading lists in `tests/test_sca_triage_receipt_partial_failure.py` and
  `tests/test_review_coverage_disclosure.py`) and by the whole-suite run.

Cross-task safety (IMPLEMENTATION.md Conventions): this module asserts
nothing about `batch-terminal-line.md`, `implement-phase.md` or
`develop/SKILL.md`, which other tasks edit. The em-workflow-wide sweep of
AC-4 is the single exception; it is safe because only `batch-mode.md` holds
the literal at `base_commit`. This module holds the old prefix as a forged
fixture; it lives under `tests/`, which the sweep does not cover.

Matcher -> negative-proof inventory (every matcher carries a negative proof
over a forged sample built from the real pre-change wording, and a
non-vacuity guard):

- `_assert_structured_result_covers_non_terminal_turns`:
  `TestStructuredResultMatcherNegativeProof`.
- `_assert_non_terminal_paragraph_states_result`:
  `TestNonTerminalParagraphMatcherNegativeProof`.
- `_find_marker_definition_violations`:
  `TestMarkerDefinitionMatcherNegativeProof`.
- `_sweep_for_marker_prefix`: `TestMarkerPrefixSweepNegativeProof`.

Test authoring follows `tests/test_batch_quiet_output_discipline.py`'s form:
standard library only, no import from another test module, constants
re-declared locally, prose assertions on whitespace-normalized text.
"""

import re
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
BATCH_MODE_PATH = PLUGIN_ROOT / "references" / "batch-mode.md"
BATCH_MODE_RELATIVE_PATH = "references/batch-mode.md"

SSOT_PATH_CITATION = "references/batch-terminal-line.md"
SSOT_SECTION_CITATION = "## Result on a non-terminal turn"

# The retired marker line's prefix literal (IMPLEMENTATION.md SC3, D7).
OLD_MARKER_PREFIX = "EM_WORKFLOW_PROGRESS:"

NON_TERMINAL_TURNS = (
    "stop condition 5's wait turn",
    "implement phase's launch turn",
    "its wake turn",
)

# ---------------------------------------------------------------------------
# Pre-change wording of batch-mode.md at base_commit, declared locally.
# ---------------------------------------------------------------------------

PRE_CHANGE_STRUCTURED_RESULT_SECTION = (
    "## Structured result\n"
    "\n"
    "A batch turn's final assistant message carries the structured result\n"
    "`references/batch-terminal-line.md` defines whenever the turn\n"
    "reaches one of the terminal states that document defines. Normal\n"
    "completion, every terminating stop, and a turn that ends at\n"
    "a `--once` phase boundary are occasions on which that condition\n"
    "holds, not additional limits on it.\n"
    "`references/batch-terminal-line.md` is the sole owner of the\n"
    "result's format and is referenced here rather than restated.\n"
    "Immediately before emitting it, Read\n"
    "`references/batch-terminal-line.md` and use the format it defines\n"
    "as-is.\n"
)

PRE_CHANGE_NON_TERMINAL_PARAGRAPH = (
    "**Non-terminal turns.** A turn that ends without the run reaching any\n"
    "terminal state `references/batch-terminal-line.md` defines emits ONLY the\n"
    "marker line below, and nothing else. The turns in scope: stop condition\n"
    "5's wait turn, the implement phase's launch turn, and its wake turn."
)

PRE_CHANGE_MARKER_PARAGRAPH = (
    "**The marker line.** Prefix literal `EM_WORKFLOW_PROGRESS:` followed by\n"
    "one ASCII space, then exactly two `key=value` fields in fixed order:\n"
    "`phase`, then `point`. No space appears around `=`; a single ASCII space\n"
    "separates the two fields; the line is always exactly one physical line\n"
    "and the message consists of this line and nothing else.\n"
    "\n"
    "- `phase` — the `workflow.yaml` step id in effect for that turn (domain\n"
    "  owned by `references/workflow-schema.md`).\n"
    "- `point` — one of the closed set `wait`, `launch`, `wake`."
)

PRE_CHANGE_DISJOINT_PARAGRAPH = (
    "A non-terminal turn's whole message is one line beginning with the prefix\n"
    "literal `EM_WORKFLOW_PROGRESS:`; a terminal turn's whole message is\n"
    "instead the structured result `references/batch-terminal-line.md`\n"
    "defines. The two message shapes are disjoint, so a consumer that applies\n"
    "that document's parse to a non-terminal turn's output does not obtain a\n"
    "result. A turn that reaches no terminal state therefore produces no\n"
    "result, and a consumer that sees no result at the end of a RUN reads that\n"
    "absence as an abnormal outcome."
)

# A field list for a marker that carries neither the prefix literal nor the
# "marker line" wording, so the field-list branch is proven on its own.
FORGED_FIELD_LIST_ONLY = (
    "Each such turn's message holds two fields in fixed order: `phase`, then\n"
    "`point`."
)

# ---------------------------------------------------------------------------
# Well-formed samples used as positive controls (non-vacuity guards).
# ---------------------------------------------------------------------------

WELL_FORMED_STRUCTURED_RESULT_SECTION = (
    "## Structured result\n"
    "\n"
    "A batch turn's final assistant message carries the structured result\n"
    "`references/batch-terminal-line.md` defines in two cases. In the second,\n"
    "the turn ends as a non-terminal turn (stop condition 5's wait turn, the\n"
    "implement phase's launch turn, or its wake turn), and its final assistant\n"
    "message is the result `references/batch-terminal-line.md` defines under\n"
    "`## Result on a non-terminal turn`. Normal completion and a non-terminal\n"
    "turn are occasions, not additional limits.\n"
)

WELL_FORMED_NON_TERMINAL_PARAGRAPH = (
    "**Non-terminal turns.** A turn that ends without the run reaching any\n"
    "terminal state `references/batch-terminal-line.md` defines emits, as its\n"
    "final assistant message, ONLY the result that document defines under\n"
    "`## Result on a non-terminal turn`, and nothing else. The turns in scope:\n"
    "stop condition 5's wait turn, the implement phase's launch turn, and its\n"
    "wake turn."
)

CLEAN_BATCH_MODE_BASE = (
    "# Batch Mode Protocol\n"
    "\n"
    "## Batch quiet output\n"
    "\n"
    f"{WELL_FORMED_NON_TERMINAL_PARAGRAPH}\n"
    "\n"
    "A consumer that sees no result at the end of a run reads that absence as\n"
    "an abnormal outcome.\n"
)

HEADING_RE = re.compile(r"^## (.+?)\s*$", re.MULTILINE)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    return re.sub(r"\s+", " ", text)


def _sections(text):
    """Level-2 heading text -> body, in document order."""
    matches = list(HEADING_RE.finditer(text))
    sections = {}
    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[match.group(1)] = text[start:end]
    return sections


def _labelled_paragraph(section_text, label):
    """The paragraph that starts at `label` and runs to the next blank line,
    or None when the label is absent."""
    start = section_text.find(label)
    if start < 0:
        return None
    end = section_text.find("\n\n", start)
    return section_text[start : end if end >= 0 else len(section_text)]


def _one_sentence_cites_ssot_section(normalized):
    """True iff one sentence of `normalized` names the SSOT path together
    with the section heading citation (IMPLEMENTATION.md SC2)."""
    for sentence in re.split(r"(?<=[.!?])\s+", normalized):
        if SSOT_PATH_CITATION in sentence and SSOT_SECTION_CITATION in sentence:
            return True
    return False


# ---------------------------------------------------------------------------
# AC-1: `## Structured result` names the non-terminal turns
# ---------------------------------------------------------------------------


def _assert_structured_result_covers_non_terminal_turns(test, section_text):
    normalized = _normalize(section_text)
    test.assertTrue(
        _one_sentence_cites_ssot_section(normalized),
        "no sentence names the SSOT path together with "
        f"{SSOT_SECTION_CITATION!r}",
    )
    test.assertIn("final assistant message", normalized)
    for turn in NON_TERMINAL_TURNS:
        test.assertIn(turn, normalized)
    test.assertIn("non-terminal turn", normalized)
    test.assertIn("not additional limits", normalized)


class TestStructuredResultNamesNonTerminalResult(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _sections(_read(BATCH_MODE_PATH))["Structured result"]
        cls.normalized = _normalize(cls.section)

    def test_states_the_non_terminal_case(self):
        _assert_structured_result_covers_non_terminal_turns(self, self.section)

    def test_occasions_sentence_lists_non_terminal_turns_among_occasions(self):
        sentence = next(
            s
            for s in re.split(r"(?<=[.!?])\s+", self.normalized)
            if "occasions" in s
        )
        for occasion in (
            "Normal completion",
            "every terminating stop",
            "`--once` phase boundary",
            "non-terminal turn",
        ):
            with self.subTest(occasion=occasion):
                self.assertIn(occasion, sentence)

    def test_keeps_the_terminal_state_case(self):
        self.assertIn("reaches one of the terminal states", self.normalized)

    def test_keeps_the_sole_owner_sentence(self):
        self.assertIn(
            f"`{SSOT_PATH_CITATION}` is the sole owner of the result's format "
            "and is referenced here rather than restated.",
            self.normalized,
        )

    def test_keeps_the_read_before_emitting_sentence(self):
        self.assertIn("Immediately before emitting it, Read", self.normalized)
        self.assertIn(
            f"`{SSOT_PATH_CITATION}` and use the format it defines as-is.",
            self.normalized,
        )


class TestStructuredResultMatcherNegativeProof(unittest.TestCase):
    """Negative proof + non-vacuity guard for
    `_assert_structured_result_covers_non_terminal_turns`."""

    PATH_AND_HEADING_IN_SEPARATE_SENTENCES = (
        "## Structured result\n"
        "\n"
        "A non-terminal turn (stop condition 5's wait turn, the implement\n"
        "phase's launch turn, or its wake turn) ends with a final assistant\n"
        "message. The result is defined in `references/batch-terminal-line.md`.\n"
        "It sits under `## Result on a non-terminal turn`. These are occasions,\n"
        "not additional limits.\n"
    )

    def test_well_formed_sample_is_accepted(self):
        _assert_structured_result_covers_non_terminal_turns(
            self, WELL_FORMED_STRUCTURED_RESULT_SECTION
        )

    def test_forged_pre_change_section_is_otherwise_well_formed(self):
        # Non-vacuity: the slicer finds the forged section and it still
        # carries the retained wording, so the rejection below comes from the
        # missing non-terminal wording alone.
        section = _sections(PRE_CHANGE_STRUCTURED_RESULT_SECTION)["Structured result"]
        normalized = _normalize(section)
        self.assertIn("reaches one of the terminal states", normalized)
        self.assertIn("not additional limits", normalized)
        self.assertIn("sole owner of the result's format", normalized)
        self.assertIn("Immediately before emitting it, Read", normalized)

    def test_pre_change_section_is_rejected(self):
        section = _sections(PRE_CHANGE_STRUCTURED_RESULT_SECTION)["Structured result"]
        with self.assertRaises(AssertionError):
            _assert_structured_result_covers_non_terminal_turns(self, section)

    def test_path_and_heading_in_separate_sentences_is_rejected(self):
        section = _sections(self.PATH_AND_HEADING_IN_SEPARATE_SENTENCES)[
            "Structured result"
        ]
        normalized = _normalize(section)
        self.assertIn(SSOT_PATH_CITATION, normalized)
        self.assertIn(SSOT_SECTION_CITATION, normalized)
        with self.assertRaises(AssertionError):
            _assert_structured_result_covers_non_terminal_turns(self, section)


# ---------------------------------------------------------------------------
# AC-2: the Non-terminal turns paragraph
# ---------------------------------------------------------------------------


def _assert_non_terminal_paragraph_states_result(test, paragraph):
    test.assertIsNotNone(paragraph, "the Non-terminal turns paragraph is missing")
    normalized = _normalize(paragraph)
    test.assertTrue(
        _one_sentence_cites_ssot_section(normalized),
        "no sentence names the SSOT path together with "
        f"{SSOT_SECTION_CITATION!r}",
    )
    test.assertIn("final assistant message", normalized)
    test.assertIn("and nothing else", normalized)
    for turn in NON_TERMINAL_TURNS:
        test.assertIn(turn, normalized)
    test.assertNotIn(OLD_MARKER_PREFIX, paragraph)
    test.assertNotIn("marker line", normalized)


class TestNonTerminalTurnsParagraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        section = _sections(_read(BATCH_MODE_PATH))["Batch quiet output"]
        cls.paragraph = _labelled_paragraph(section, "**Non-terminal turns.**")

    def test_paragraph_states_the_result_and_nothing_else(self):
        _assert_non_terminal_paragraph_states_result(self, self.paragraph)

    def test_paragraph_leaves_format_and_values_to_the_ssot(self):
        normalized = _normalize(self.paragraph)
        self.assertIn("not restated", normalized)

    def test_paragraph_keeps_the_narration_suppression(self):
        normalized = _normalize(self.paragraph)
        self.assertIn("narration", normalized)
        self.assertIn("unchanged", normalized)

    def test_paragraph_names_both_forms_of_the_wait_turn(self):
        self.assertIn("(both forms)", _normalize(self.paragraph))


class TestNonTerminalParagraphMatcherNegativeProof(unittest.TestCase):
    """Negative proof + non-vacuity guard for
    `_assert_non_terminal_paragraph_states_result`."""

    def test_well_formed_sample_is_accepted(self):
        _assert_non_terminal_paragraph_states_result(
            self, WELL_FORMED_NON_TERMINAL_PARAGRAPH
        )

    def test_forged_pre_change_paragraph_is_otherwise_well_formed(self):
        # Non-vacuity: the paragraph slicer finds the pre-change paragraph in
        # a document, and it names the SSOT path, the three turns and
        # "nothing else" -- only the new result wording is absent.
        document = (
            "## Batch quiet output\n\n" + PRE_CHANGE_NON_TERMINAL_PARAGRAPH + "\n"
        )
        paragraph = _labelled_paragraph(
            _sections(document)["Batch quiet output"], "**Non-terminal turns.**"
        )
        self.assertIsNotNone(paragraph)
        normalized = _normalize(paragraph)
        self.assertIn(SSOT_PATH_CITATION, normalized)
        self.assertIn("and nothing else", normalized)
        for turn in NON_TERMINAL_TURNS:
            self.assertIn(turn, normalized)

    def test_pre_change_marker_paragraph_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_non_terminal_paragraph_states_result(
                self, PRE_CHANGE_NON_TERMINAL_PARAGRAPH
            )

    def test_missing_paragraph_is_rejected(self):
        with self.assertRaises(AssertionError):
            _assert_non_terminal_paragraph_states_result(self, None)

    def test_heading_citation_without_the_path_is_rejected(self):
        forged = WELL_FORMED_NON_TERMINAL_PARAGRAPH.replace(
            SSOT_PATH_CITATION, "the contract document"
        )
        self.assertIn(SSOT_SECTION_CITATION, forged)
        with self.assertRaises(AssertionError):
            _assert_non_terminal_paragraph_states_result(self, forged)

    def test_path_without_the_heading_citation_is_rejected(self):
        forged = WELL_FORMED_NON_TERMINAL_PARAGRAPH.replace(
            SSOT_SECTION_CITATION, "its non-terminal section"
        )
        self.assertIn(SSOT_PATH_CITATION, forged)
        with self.assertRaises(AssertionError):
            _assert_non_terminal_paragraph_states_result(self, forged)

    def test_missing_nothing_else_is_rejected(self):
        forged = WELL_FORMED_NON_TERMINAL_PARAGRAPH.replace(", and nothing else", "")
        self.assertNotIn("nothing else", forged)
        with self.assertRaises(AssertionError):
            _assert_non_terminal_paragraph_states_result(self, forged)

    def test_a_missing_turn_is_rejected(self):
        forged = WELL_FORMED_NON_TERMINAL_PARAGRAPH.replace(
            ", and its\nwake turn", ""
        )
        self.assertNotIn("wake turn", forged)
        with self.assertRaises(AssertionError):
            _assert_non_terminal_paragraph_states_result(self, forged)


# ---------------------------------------------------------------------------
# AC-3: no marker-line definition in batch-mode.md
# ---------------------------------------------------------------------------


def _find_marker_definition_violations(text):
    """Tags of the marker-line definition parts that `text` still carries;
    empty when none remains."""
    normalized = _normalize(text)
    violations = []
    if OLD_MARKER_PREFIX in text:
        violations.append("prefix-literal")
    if "`phase`" in text and "`point`" in text:
        violations.append("marker-field-list")
    if "marker line" in normalized:
        violations.append("marker-line-wording")
    if "disjoint" in normalized or "two message shapes" in normalized:
        violations.append("disjoint-sentence")
    return violations


class TestMarkerLineDefinitionRetired(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(BATCH_MODE_PATH)

    def test_no_marker_definition_remains(self):
        self.assertEqual(_find_marker_definition_violations(self.text), [])

    def test_prefix_literal_absent(self):
        self.assertNotIn(OLD_MARKER_PREFIX, self.text)

    def test_no_field_list_naming_phase_and_point(self):
        self.assertFalse("`phase`" in self.text and "`point`" in self.text)

    def test_no_disjoint_shape_sentence(self):
        normalized = _normalize(self.text)
        self.assertNotIn("disjoint", normalized)
        self.assertNotIn("two message shapes", normalized)

    def test_absence_of_any_result_is_still_read_as_abnormal(self):
        normalized = _normalize(_sections(self.text)["Batch quiet output"])
        self.assertIn(
            "a consumer that sees no result at the end of a run reads that "
            "absence as an abnormal outcome",
            normalized.lower(),
        )


class TestMarkerDefinitionMatcherNegativeProof(unittest.TestCase):
    """Negative proofs + non-vacuity guards for
    `_find_marker_definition_violations`, over documents forged from the
    pre-change marker paragraph and the pre-change disjoint paragraph."""

    FORGED_WITH_MARKER_PARAGRAPH = (
        CLEAN_BATCH_MODE_BASE + "\n" + PRE_CHANGE_MARKER_PARAGRAPH + "\n"
    )
    FORGED_WITH_DISJOINT_PARAGRAPH = (
        CLEAN_BATCH_MODE_BASE + "\n" + PRE_CHANGE_DISJOINT_PARAGRAPH + "\n"
    )
    FORGED_WITH_FIELD_LIST_ONLY = CLEAN_BATCH_MODE_BASE + "\n" + FORGED_FIELD_LIST_ONLY

    def test_clean_base_has_no_violation(self):
        self.assertEqual(_find_marker_definition_violations(CLEAN_BATCH_MODE_BASE), [])

    def test_forged_documents_carry_the_pre_change_paragraphs(self):
        # Non-vacuity: each forged document holds the real pre-change
        # fragment its rejection below is about.
        self.assertIn(OLD_MARKER_PREFIX, self.FORGED_WITH_MARKER_PARAGRAPH)
        self.assertIn("`point` — one of the closed set", self.FORGED_WITH_MARKER_PARAGRAPH)
        self.assertIn(
            "The two message shapes are disjoint",
            _normalize(self.FORGED_WITH_DISJOINT_PARAGRAPH),
        )
        self.assertNotIn(OLD_MARKER_PREFIX, self.FORGED_WITH_FIELD_LIST_ONLY)

    def test_pre_change_marker_paragraph_is_rejected(self):
        violations = _find_marker_definition_violations(
            self.FORGED_WITH_MARKER_PARAGRAPH
        )
        self.assertIn("prefix-literal", violations)
        self.assertIn("marker-field-list", violations)
        self.assertIn("marker-line-wording", violations)

    def test_pre_change_disjoint_paragraph_is_rejected(self):
        violations = _find_marker_definition_violations(
            self.FORGED_WITH_DISJOINT_PARAGRAPH
        )
        self.assertIn("disjoint-sentence", violations)

    def test_field_list_alone_is_rejected(self):
        self.assertEqual(
            _find_marker_definition_violations(self.FORGED_WITH_FIELD_LIST_ONLY),
            ["marker-field-list"],
        )

    def test_disjoint_sentence_alone_is_rejected(self):
        forged = CLEAN_BATCH_MODE_BASE + "\nThe two message shapes differ.\n"
        self.assertEqual(
            _find_marker_definition_violations(forged), ["disjoint-sentence"]
        )


# ---------------------------------------------------------------------------
# AC-4: the sweep of em-workflow/ for the retired prefix
# ---------------------------------------------------------------------------


def _sweep_for_marker_prefix(root):
    """Walks `root` recursively, reads text files only (a file holding a NUL
    byte is binary and skipped, as is a symlink), and returns
    (visited, hits): the root-relative POSIX paths of the files read, and of
    those that contain the retired prefix."""
    visited = []
    hits = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        data = path.read_bytes()
        if b"\x00" in data:
            continue
        relative = path.relative_to(root).as_posix()
        visited.append(relative)
        if OLD_MARKER_PREFIX in data.decode("utf-8", errors="replace"):
            hits.append(relative)
    return visited, hits


class TestNoMarkerPrefixUnderEmWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.visited, cls.hits = _sweep_for_marker_prefix(PLUGIN_ROOT)

    def test_sweep_visits_batch_mode_md(self):
        # Non-vacuity: the sweep covers the one document that held the
        # literal at base_commit.
        self.assertIn(BATCH_MODE_RELATIVE_PATH, self.visited)

    def test_no_file_under_em_workflow_contains_the_prefix(self):
        self.assertEqual(self.hits, [])


class TestMarkerPrefixSweepNegativeProof(unittest.TestCase):
    """Negative proof + non-vacuity guards for `_sweep_for_marker_prefix`."""

    def _tree(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for relative, data in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return root

    def test_clean_tree_has_no_hit_and_is_visited(self):
        root = self._tree({"references/clean.md": b"nothing here\n"})
        visited, hits = _sweep_for_marker_prefix(root)
        self.assertEqual(visited, ["references/clean.md"])
        self.assertEqual(hits, [])

    def test_forged_file_with_the_prefix_is_detected(self):
        root = self._tree(
            {
                "references/clean.md": b"nothing here\n",
                "references/deep/forged.md": (
                    f"line one\n{OLD_MARKER_PREFIX} phase=implement point=wait\n"
                ).encode("utf-8"),
            }
        )
        visited, hits = _sweep_for_marker_prefix(root)
        self.assertIn("references/deep/forged.md", visited)
        self.assertEqual(hits, ["references/deep/forged.md"])

    def test_forged_file_in_a_non_markdown_text_file_is_detected(self):
        root = self._tree(
            {"scripts/forged.py": f"# {OLD_MARKER_PREFIX}\n".encode("utf-8")}
        )
        _, hits = _sweep_for_marker_prefix(root)
        self.assertEqual(hits, ["scripts/forged.py"])

    def test_binary_file_is_not_read(self):
        root = self._tree(
            {"bin/blob.pyc": b"\x00\x01" + OLD_MARKER_PREFIX.encode("utf-8")}
        )
        visited, hits = _sweep_for_marker_prefix(root)
        self.assertEqual(visited, [])
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
