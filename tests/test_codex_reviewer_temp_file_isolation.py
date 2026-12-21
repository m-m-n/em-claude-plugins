"""Tests for task0001 + task0002 rework: codex-reviewer temp-file discipline
in both plugins.

Covers task0001 Acceptance Criteria
(feature-docs/codex-reviewer-temp-file-isolation/tasks/task0001.md):

- AC-1: em-workflow/agents/codex-reviewer.md contains a temp-file discipline
  section stating all five required elements (when it applies, the hazard,
  the mktemp mechanism, the prohibition, the failure route).
- AC-2: em-review/agents/codex-reviewer.md contains the equivalent section,
  with the same five elements.
- AC-3: both sections name `mktemp` and show a template containing the
  `XXXXXX` placeholder.
- AC-4: both sections explicitly forbid fixed and perspective-derived names
  and state that uniqueness is per invocation, not per perspective.
- AC-5: both sections route allocation failure to the standard skip object.
- AC-6: this file asserts AC-1 through AC-5 over both files, plus the
  unchanged wrapper invocation (NFR1); the whole suite must stay green.

Covers task0002 Acceptance Criteria
(feature-docs/codex-reviewer-temp-file-isolation/tasks/task0002.md), which
reworked review round 1 residuals:

- AC-1: the mktemp example is self-contained -- no bare $IDENTIFIER left
  undefined by the repository (round 1 F-1: `$SCRATCHPAD_DIR` was never
  defined anywhere in either plugin).
- AC-2: the section states it applies to any file written into the session
  scratchpad (prompt, schema copy, intermediate output), not narrowed to
  `$PROMPT` alone (round 1 F-2).
- AC-3: the skip summary string is identical across both agent definitions
  and SPEC.md's Error Handling table (round 1 F-3).
- AC-5: every test in this module fails when the production artifact it
  claims to check is broken -- TestValidationDetectsRegressions now runs the
  actual production-check helpers against forged input inside
  `assertRaises`, instead of asserting on unrelated local literals (round 1
  F-5).
- AC-6: wording stays parallel between the two agent definitions, and
  `python3 -m unittest discover -s tests` passes with no regressions.

This is a documentation task (Test Notes: "the deliverable is prose... the
tests are structural checks over markdown text"), following the pattern of
tests/test_planner_designer_worktree_docs.py and
tests/test_review_implement_develop_lock_contracts.py: locate files relative
to this test file's own path, assert on required elements rather than whole
sentences, and extract the relevant section via literal heading/marker
anchors so assertions cannot pass against unrelated content elsewhere in the
file.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

AGENT_PATHS = {
    "em-workflow": REPO_ROOT / "em-workflow" / "agents" / "codex-reviewer.md",
    "em-review": REPO_ROOT / "em-review" / "agents" / "codex-reviewer.md",
}

SPEC_PATH = (
    REPO_ROOT / "feature-docs" / "codex-reviewer-temp-file-isolation" / "SPEC.md"
)

# Refreshed by feature-docs/classify-codex-output/tasks/task0001.md (FR5, FR9):
# the temp-file branch (the section under this heading) was removed from both
# agents. Every check that required the branch now asserts its absence, and the
# no-file instruction and the standard-input warning are asserted in Step 5.
SECTION_HEADING = "## Temp-file discipline (only if writing a file to disk)"
STEP5_HEADING = "## Step 5: Execute Codex"
STEP6_HEADING = "## Step 6: Parse and return"

WRAPPER_INVOCATION_LINE = (
    '"${CLAUDE_PLUGIN_ROOT}/scripts/run_codex_exec.sh" readonly -C '
    '"{project_root}" --output-schema "$SCHEMA" "$PROMPT"'
)

# The exact skip summary string the removed branch used to return. SPEC.md of
# codex-reviewer-temp-file-isolation still names it; the agents must not.
TEMP_FILE_SKIP_SUMMARY = "skipped: scratchpad temp file unavailable"

# What the removed branch said, by element. None of it may remain in an agent.
REMOVED_BRANCH_PHRASES = {
    "heading": (SECTION_HEADING,),
    "parallel-overwrite hazard": (
        "share the session scratchpad directory",
        "overwrite the file between your write and your read",
    ),
    "scope enumeration": ("schema copy", "intermediate output"),
    "mktemp allocation": ("mktemp", "XXXXXX"),
    "fixed-name ban": (
        "prompt.txt",
        "security-prompt.txt",
        "per invocation, not per perspective",
    ),
    "scratchpad_unavailable skip": (
        "scratchpad_unavailable",
        TEMP_FILE_SKIP_SUMMARY,
    ),
}

# What Step 5 says instead, whitespace-normalized.
NO_FILE_PHRASES = (
    "Do not write any file.",
    "This step passes `$PROMPT` straight to `run_codex_exec.sh` as a shell "
    "variable, which touches no file and needs no temp file at all.",
    "A command that writes a file without supplying its content (`cat > file` "
    "with no heredoc or input) reads the Bash tool's standard input, which is "
    "never closed, and blocks until the run is killed.",
)
NO_FILE_LEAD = "Do not write any file"
MODEL_PARAGRAPH_LEAD = "When the orchestrator supplies `model`"
EFFORT_PARAGRAPH_MARK = "--effort"


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize_whitespace(text):
    """Collapse all whitespace runs (including the line-wraps markdown
    prose uses at ~79 columns) to a single space, so multi-word phrase
    checks survive reflowing that does not change meaning."""
    return re.sub(r"\s+", " ", text)


def _assert_branch_element_absent(text, element, plugin_name):
    """The removed temp-file branch's `element` leaves no phrase in `text`."""
    flat = _normalize_whitespace(text)
    for phrase in REMOVED_BRANCH_PHRASES[element]:
        if phrase in flat:
            raise AssertionError(
                f"AC-5 ({plugin_name}): the removed temp-file branch element "
                f"{element!r} is still present: {phrase!r}"
            )


def _assert_temp_file_branch_absent(text, plugin_name):
    for element in REMOVED_BRANCH_PHRASES:
        _assert_branch_element_absent(text, element, plugin_name)


def _step5_section(text, plugin_name):
    """The Step 5 section, from its heading to the Step 6 heading. Raises
    AssertionError naming the plugin when either heading is missing."""
    for heading in (STEP5_HEADING, STEP6_HEADING):
        if heading not in text:
            raise AssertionError(f"({plugin_name}): missing heading {heading!r}")
    start = text.index(STEP5_HEADING)
    return text[start : text.index(STEP6_HEADING, start)]


def _prose_paragraphs(section):
    """The paragraphs of `section` outside ``` fences: runs of non-blank
    lines."""
    paragraphs, current, in_fence = [], [], False
    for line in section.splitlines():
        if line.startswith("```"):
            if current:
                paragraphs.append("\n".join(current))
                current = []
            in_fence = not in_fence
        elif in_fence:
            continue
        elif line.strip() == "":
            if current:
                paragraphs.append("\n".join(current))
                current = []
        else:
            current.append(line)
    if current:
        paragraphs.append("\n".join(current))
    return paragraphs


def _assert_step5_no_file_instruction(text, plugin_name):
    """FR5: Step 5 holds the no-file instruction and the standard-input
    warning in one prose paragraph, and that paragraph does not sit between
    the `model` paragraph and the `effort` paragraph."""
    paragraphs = _prose_paragraphs(_step5_section(text, plugin_name))
    holding = [i for i, p in enumerate(paragraphs) if NO_FILE_LEAD in p]
    if len(holding) != 1:
        raise AssertionError(
            f"FR5 ({plugin_name}): expected exactly one Step 5 paragraph with "
            f"{NO_FILE_LEAD!r}, found {len(holding)}"
        )
    flat = _normalize_whitespace(paragraphs[holding[0]])
    for phrase in NO_FILE_PHRASES:
        if phrase not in flat:
            raise AssertionError(
                f"FR5 ({plugin_name}): the Step 5 no-file paragraph lacks {phrase!r}"
            )
    model_at = [i for i, p in enumerate(paragraphs) if p.startswith(MODEL_PARAGRAPH_LEAD)]
    effort_at = [i for i, p in enumerate(paragraphs) if EFFORT_PARAGRAPH_MARK in p]
    if len(model_at) != 1 or len(effort_at) != 1:
        raise AssertionError(
            f"FR5 ({plugin_name}): expected one `model` paragraph and one "
            f"`effort` paragraph in Step 5, found {len(model_at)} and {len(effort_at)}"
        )
    if effort_at[0] != model_at[0] + 1:
        raise AssertionError(
            f"FR5 ({plugin_name}): the `effort` paragraph does not directly "
            "follow the `model` paragraph"
        )
    if model_at[0] < holding[0] < effort_at[0]:
        raise AssertionError(
            f"FR5 ({plugin_name}): the no-file paragraph sits between the "
            "`model` and `effort` paragraphs"
        )


def _assert_wrapper_invocation_unchanged(text, plugin_name):
    """NFR1: the real check behind the wrapper-invocation assertion,
    extracted into a helper so TestValidationDetectsRegressions can run it
    against forged input and prove it fails (task0002 AC-5)."""
    if WRAPPER_INVOCATION_LINE not in text:
        raise AssertionError(
            f"NFR1 ({plugin_name}): run_codex_exec.sh invocation must be "
            "byte-for-byte unchanged"
        )


class TestTempFileBranchIsGone(unittest.TestCase):
    """AC-5 (classify-codex-output): the temp-file branch is absent from both
    agents, element by element."""

    @classmethod
    def setUpClass(cls):
        cls.full_texts = {name: _read(path) for name, path in AGENT_PATHS.items()}

    def _assert_absent(self, element):
        for name, text in self.full_texts.items():
            with self.subTest(plugin=name):
                _assert_branch_element_absent(text, element, name)

    def test_the_temp_file_heading_is_gone_from_both_files(self):
        self._assert_absent("heading")

    def test_the_parallel_overwrite_hazard_is_gone_from_both_files(self):
        self._assert_absent("parallel-overwrite hazard")

    def test_the_scope_enumeration_is_gone_from_both_files(self):
        self._assert_absent("scope enumeration")

    def test_mktemp_and_the_xxxxxx_template_are_gone_from_both_files(self):
        self._assert_absent("mktemp allocation")

    def test_the_fixed_name_ban_is_gone_from_both_files(self):
        self._assert_absent("fixed-name ban")

    def test_the_scratchpad_unavailable_skip_is_gone_from_both_files(self):
        self._assert_absent("scratchpad_unavailable skip")

    def test_the_whole_branch_is_gone_from_both_files(self):
        for name, text in self.full_texts.items():
            with self.subTest(plugin=name):
                _assert_temp_file_branch_absent(text, name)


class TestStep5HoldsTheNoFileInstruction(unittest.TestCase):
    """FR5: the no-file instruction and the standard-input warning stay, in
    Step 5, outside the `model`-`effort` pair."""

    @classmethod
    def setUpClass(cls):
        cls.full_texts = {name: _read(path) for name, path in AGENT_PATHS.items()}

    def test_step5_says_not_to_write_any_file_in_both_files(self):
        for name, text in self.full_texts.items():
            with self.subTest(plugin=name):
                _assert_step5_no_file_instruction(text, name)

    def test_the_instruction_refers_to_this_step_in_both_files(self):
        for name, text in self.full_texts.items():
            with self.subTest(plugin=name):
                flat = _normalize_whitespace(_step5_section(text, name))
                self.assertIn("This step passes `$PROMPT`", flat)
                self.assertNotIn("Step 5 passes", flat)

    def test_the_instruction_is_not_left_outside_step5(self):
        for name, text in self.full_texts.items():
            with self.subTest(plugin=name):
                outside = text.replace(_step5_section(text, name), "")
                self.assertNotIn(NO_FILE_LEAD, outside)


class TestSkipSummaryStringMatchesSpec(unittest.TestCase):
    """task0002 AC-3 (F-3) of codex-reviewer-temp-file-isolation, re-pointed:
    the skip summary string lives only in that feature's SPEC.md; the agent
    definitions no longer carry it."""

    @classmethod
    def setUpClass(cls):
        cls.agent_texts = {name: _read(path) for name, path in AGENT_PATHS.items()}
        cls.spec_text = _read(SPEC_PATH)

    def test_skip_summary_string_is_absent_from_both_agent_files(self):
        for name, text in self.agent_texts.items():
            with self.subTest(plugin=name):
                self.assertNotIn(
                    TEMP_FILE_SKIP_SUMMARY,
                    _normalize_whitespace(text),
                    f"AC-5 ({name}): the agent must not carry the removed "
                    f"skip summary {TEMP_FILE_SKIP_SUMMARY!r}",
                )

    def test_skip_summary_string_matches_spec_error_handling_table(self):
        self.assertIn(
            TEMP_FILE_SKIP_SUMMARY,
            self.spec_text,
            "AC-3: SPEC.md's Error Handling table must use the same skip "
            f"summary string {TEMP_FILE_SKIP_SUMMARY!r}",
        )


class TestWrapperInvocationUnchanged(unittest.TestCase):
    """AC-6 (NFR1): the Codex wrapper invocation still uses the same mode,
    working-directory, output-schema and prompt arguments, and no
    prompt-file flag was introduced."""

    @classmethod
    def setUpClass(cls):
        cls.full_texts = {name: _read(path) for name, path in AGENT_PATHS.items()}

    def test_wrapper_invocation_line_is_unchanged_in_both_files(self):
        for name, text in self.full_texts.items():
            with self.subTest(plugin=name):
                _assert_wrapper_invocation_unchanged(text, name)

    def test_no_prompt_file_flag_was_introduced_in_either_file(self):
        for name, text in self.full_texts.items():
            with self.subTest(plugin=name):
                self.assertNotIn(
                    "--prompt-file",
                    text,
                    f"NFR1 ({name}): no prompt-file flag may be introduced "
                    "on the wrapper invocation",
                )


class TestValidationDetectsRegressions(unittest.TestCase):
    """Proof that the checks above fail meaningfully, per the tdd-testing
    discipline (a test that can never fail is not a test). Each regression
    test below runs the real production-check helper against the real text
    first (it passes) and then against forged input inside `assertRaises`."""

    @classmethod
    def setUpClass(cls):
        cls.real = {name: _read(path) for name, path in AGENT_PATHS.items()}

    def test_missing_step5_heading_is_detected(self):
        with self.assertRaises(AssertionError):
            _step5_section("## Step 6: Parse and return\nno step 5 here\n", "fake")

    def test_missing_step6_heading_is_detected(self):
        with self.assertRaises(AssertionError):
            _step5_section(f"{STEP5_HEADING}\nsome content but no next heading\n", "fake")

    def test_restored_temp_file_heading_is_detected(self):
        for name, real in self.real.items():
            with self.subTest(plugin=name):
                _assert_temp_file_branch_absent(real, name)
                forged = real.replace(STEP5_HEADING, SECTION_HEADING + "\n\n" + STEP5_HEADING)
                with self.assertRaises(AssertionError):
                    _assert_temp_file_branch_absent(forged, name)

    def test_restored_mktemp_template_is_detected(self):
        for name, real in self.real.items():
            with self.subTest(plugin=name):
                forged = real + '\n`mktemp "${TMPDIR:-/tmp}/codex-reviewer-prompt.XXXXXX"`\n'
                with self.assertRaises(AssertionError):
                    _assert_temp_file_branch_absent(forged, name)

    def test_restored_scratchpad_unavailable_object_is_detected(self):
        skip = (
            '{"findings": [], "summary": "skipped: scratchpad temp file '
            'unavailable", "skipped": true, "skip_reason": '
            '"scratchpad_unavailable", "source": "codex"}'
        )
        for name, real in self.real.items():
            with self.subTest(plugin=name):
                with self.assertRaises(AssertionError):
                    _assert_temp_file_branch_absent(real + "\n" + skip + "\n", name)

    def test_step5_without_the_no_file_instruction_is_detected(self):
        for name, real in self.real.items():
            with self.subTest(plugin=name):
                _assert_step5_no_file_instruction(real, name)
                start = real.index(NO_FILE_LEAD)
                end = real.index("\n\n", start) + 2
                forged = real[:start] + real[end:]
                self.assertNotEqual(real, forged)
                with self.assertRaises(AssertionError):
                    _assert_step5_no_file_instruction(forged, name)

    def test_step5_without_the_standard_input_warning_is_detected(self):
        for name, real in self.real.items():
            with self.subTest(plugin=name):
                forged = _normalize_replace(
                    real, "reads the Bash tool's standard input, which is never closed, and blocks until the run is killed.", "is fine."
                )
                with self.assertRaises(AssertionError):
                    _assert_step5_no_file_instruction(forged, name)

    def test_no_file_paragraph_between_model_and_effort_is_detected(self):
        for name, real in self.real.items():
            with self.subTest(plugin=name):
                start = real.index(NO_FILE_LEAD)
                end = real.index("\n\n", start) + 2
                paragraph = real[start:end]
                moved = real[:start] + real[end:]
                effort_lead = "When the orchestrator supplies `effort`"
                forged = moved.replace(effort_lead, paragraph + effort_lead, 1)
                self.assertNotEqual(real, forged)
                with self.assertRaises(AssertionError):
                    _assert_step5_no_file_instruction(forged, name)

    def test_prompt_file_flag_introduction_is_detected(self):
        # Forge the wrapper line broken by a --prompt-file flag and confirm
        # the real production-check helper rejects it.
        forged_text = WRAPPER_INVOCATION_LINE.replace(
            '"$PROMPT"', '--prompt-file "$PROMPT_FILE"'
        )
        with self.assertRaises(AssertionError):
            _assert_wrapper_invocation_unchanged(forged_text, "fake-plugin")


def _normalize_replace(text, phrase, replacement):
    """Replace `phrase` wherever it appears, whatever line wrapping splits
    it; the phrase must be present."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    forged, count = re.subn(pattern, lambda _match: replacement, text)
    if count == 0:
        raise AssertionError(f"forgery anchor not found: {phrase!r}")
    return forged


if __name__ == "__main__":
    unittest.main()
