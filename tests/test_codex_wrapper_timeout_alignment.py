"""Structural assertions for task0002: timeout nesting and caller-side doc
alignment.

See feature-docs/codex-wrapper-fallback-removal/tasks/task0002.md for the
acceptance criteria this module proves:

- AC-1: both plugins' codex-cli.yaml files report a wrapper timeout of
  86400 seconds, read as a key lookup -- never a whole-file substring match,
  so an unrelated occurrence of the number cannot satisfy it.
- AC-2: all three invocation sites -- both reviewer prompts' Step 5 and the
  consultation procedure's wrapper-invocation step -- launch the call with
  `run_in_background: true` and wait for its task notification, each scoped
  to its own section so one site cannot cover for another. No site declares
  a foreground Bash-tool timeout any more: the Bash tool moves a call past
  its 600 s limit to the background instead of killing it, so the wrapper
  timeout is no longer nested inside that limit.
- AC-4 (NFR6): the fenced wrapper-invocation command in each reviewer
  prompt is unchanged. The byte-level guarantee itself is
  tests/test_codex_reviewer_temp_file_isolation.py's job, run unmodified
  (Test Notes); this module adds a companion positive presence check.
- AC-7 (FR5): em-review/scripts/run_codex_exec.sh is not modified by this
  task; a positive structural check (IMPLEMENTATION.md D6) proves it still
  carries a single external launch, no fallback marker prefix, and no
  proxy-profile selection anywhere in its text.
- AC-8 (NFR5): this module imports only the standard library.

Per the Non-vacuity convention (IMPLEMENTATION.md), every matcher below has
a companion in TestValidationDetectsRegressions proving it fails
meaningfully against forged input.
"""

import os
import re
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EM_WORKFLOW_CONFIG = os.path.join(
    REPO_ROOT, "em-workflow", "references", "codex-cli.yaml"
)
EM_REVIEW_CONFIG = os.path.join(
    REPO_ROOT, "em-review", "references", "codex-cli.yaml"
)
EM_WORKFLOW_AGENT = os.path.join(
    REPO_ROOT, "em-workflow", "agents", "codex-reviewer.md"
)
EM_REVIEW_AGENT = os.path.join(REPO_ROOT, "em-review", "agents", "codex-reviewer.md")
QUESTION_RESOLUTION_DOC = os.path.join(
    REPO_ROOT, "em-workflow", "references", "question-resolution.md"
)
EM_REVIEW_WRAPPER_SCRIPT = os.path.join(
    REPO_ROOT, "em-review", "scripts", "run_codex_exec.sh"
)

# Byte-identical to the fenced invocation line inside each reviewer prompt's
# Step 5 (IMPLEMENTATION.md "Byte-identical invocation lines"; the same
# literal test_codex_reviewer_temp_file_isolation.py pins).
WRAPPER_INVOCATION_LINE = (
    '"${CLAUDE_PLUGIN_ROOT}/scripts/run_codex_exec.sh" readonly -C '
    '"{project_root}" --output-schema "$SCHEMA" "$PROMPT"'
)

STEP5_START = "## Step 5: Execute Codex"
STEP6_END = "## Step 6: Parse and return"

WRAPPER_INVOCATION_START = "2. **Wrapper invocation.**"
ONE_TURN_PER_CALL_END = "3. **One turn per call.**"

TIMEOUT_KEY_PATTERN = re.compile(r"^timeout:\s*(\d+)\s*$", re.MULTILINE)
BASH_TIMEOUT_MS_PATTERN = re.compile(r"timeout of (\d+) milliseconds")
BACKGROUND_LAUNCH_SENTENCE = "Run this Bash tool call with `run_in_background: true`."
NOTIFICATION_WAIT_SENTENCE = (
    "End the turn and wait for its task notification; do not read the output "
    "file, poll, or sleep before it arrives."
)
WRAPPER_TIMEOUT_SECONDS = 86400


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _parse_config_timeout_seconds(config_text, config_name):
    """Key lookup on the `timeout:` YAML key's own value line -- mirrors the
    parse `run_codex_exec.sh`'s own `parse_yaml_value()` shell function
    performs -- never a whole-file substring match on the number."""
    match = TIMEOUT_KEY_PATTERN.search(config_text)
    if not match:
        raise AssertionError(
            f"{config_name}: no `timeout:` key found in codex-cli.yaml"
        )
    return int(match.group(1))


def _extract_section(text, start_marker, end_marker, label):
    if start_marker not in text:
        raise AssertionError(f"{label}: missing start marker {start_marker!r}")
    if end_marker not in text:
        raise AssertionError(f"{label}: missing end marker {end_marker!r}")
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def _assert_background_launch(section_text, site_name):
    """Scoped to the caller's own section: the call is launched in the
    background, the caller waits for the task notification, and no
    foreground Bash-tool timeout is declared in its place."""
    flat = " ".join(section_text.split())
    for sentence in (BACKGROUND_LAUNCH_SENTENCE, NOTIFICATION_WAIT_SENTENCE):
        if sentence not in flat:
            raise AssertionError(f"{site_name}: missing {sentence!r}")
    if BASH_TIMEOUT_MS_PATTERN.search(section_text):
        raise AssertionError(
            f"{site_name}: still declares a foreground Bash-tool timeout"
        )


def _strip_full_line_comments(script_text):
    """Drop lines that are entirely a `#` comment, so a prose mention of a
    shell construct inside a comment (e.g. "stdin is redirected so `codex
    exec` does not block...") cannot masquerade as the construct itself."""
    return "\n".join(
        line for line in script_text.splitlines() if not line.strip().startswith("#")
    )


def _assert_single_external_launch_no_fallback_markers(script_text, label):
    """AC-7 / IMPLEMENTATION.md D6 positive side: exactly one external
    launch, no fallback marker prefix, no proxy-profile selection --
    scoped to non-comment lines only."""
    code_text = _strip_full_line_comments(script_text)
    launch_count = code_text.count("codex exec")
    if launch_count != 1:
        raise AssertionError(
            f"{label}: expected exactly one 'codex exec' launch, found "
            f"{launch_count}"
        )
    if "CODEX_FALLBACK" in code_text:
        raise AssertionError(f"{label}: fallback marker prefix present")
    if re.search(r"-p\s+litellm", code_text):
        raise AssertionError(f"{label}: proxy-profile selection present")


class TestConfigTimeoutIsWrapperValue(unittest.TestCase):
    """AC-1: both plugins' codex-cli.yaml report a wrapper timeout of
    86400 seconds, read as a key lookup."""

    def test_em_workflow_config_timeout_is_86400(self):
        text = _read(EM_WORKFLOW_CONFIG)
        self.assertEqual(
            _parse_config_timeout_seconds(text, "em-workflow"), WRAPPER_TIMEOUT_SECONDS
        )

    def test_em_review_config_timeout_is_86400(self):
        text = _read(EM_REVIEW_CONFIG)
        self.assertEqual(
            _parse_config_timeout_seconds(text, "em-review"), WRAPPER_TIMEOUT_SECONDS
        )


class TestBackgroundLaunchAtEachInvocationSite(unittest.TestCase):
    """AC-2: all three invocation sites each launch the call in the
    background and wait for its task notification, scoped to their own
    section."""

    def test_em_workflow_step5_launches_in_background(self):
        section = _extract_section(
            _read(EM_WORKFLOW_AGENT), STEP5_START, STEP6_END, "em-workflow Step 5"
        )
        _assert_background_launch(section, "em-workflow Step 5")

    def test_em_review_step5_launches_in_background(self):
        section = _extract_section(
            _read(EM_REVIEW_AGENT), STEP5_START, STEP6_END, "em-review Step 5"
        )
        _assert_background_launch(section, "em-review Step 5")

    def test_question_resolution_wrapper_invocation_launches_in_background(self):
        section = _extract_section(
            _read(QUESTION_RESOLUTION_DOC),
            WRAPPER_INVOCATION_START,
            ONE_TURN_PER_CALL_END,
            "question-resolution.md Wrapper invocation step",
        )
        _assert_background_launch(
            section, "question-resolution.md Wrapper invocation step"
        )


class TestStep6ReadsTheNotificationExitCode(unittest.TestCase):
    """The timeout rule of Step 6 takes the exit code from the task
    notification, since the call no longer runs in the foreground."""

    def test_both_reviewer_prompts(self):
        for label, path in (("em-workflow", EM_WORKFLOW_AGENT), ("em-review", EM_REVIEW_AGENT)):
            with self.subTest(plugin=label):
                text = " ".join(_read(path).split())
                step6 = text[text.index(STEP6_END):]
                self.assertIn("the exit code the task notification reports", step6)
                self.assertNotIn("the exit code the Bash tool reports", step6)


class TestFencedInvocationLinesUnchanged(unittest.TestCase):
    """AC-4 (NFR6): the fenced wrapper-invocation command in each reviewer
    prompt is byte-for-byte what it was before this task. The full
    byte-level guarantee is delegated to
    tests/test_codex_reviewer_temp_file_isolation.py (run unmodified, per
    Test Notes); these are a companion positive presence check."""

    def test_em_workflow_invocation_line_present(self):
        self.assertIn(WRAPPER_INVOCATION_LINE, _read(EM_WORKFLOW_AGENT))

    def test_em_review_invocation_line_present(self):
        self.assertIn(WRAPPER_INVOCATION_LINE, _read(EM_REVIEW_AGENT))


class TestEmReviewWrapperUntouched(unittest.TestCase):
    """AC-7 (FR5): em-review/scripts/run_codex_exec.sh is not modified by
    this task; positive structural proof that it still carries a single
    external launch, no fallback marker prefix, and no proxy-profile
    selection anywhere in its text (IMPLEMENTATION.md D6, positive side of
    the em-review no-change claim)."""

    def test_single_external_launch_no_fallback_markers_no_proxy_profile(self):
        text = _read(EM_REVIEW_WRAPPER_SCRIPT)
        _assert_single_external_launch_no_fallback_markers(text, "em-review wrapper")


class TestValidationDetectsRegressions(unittest.TestCase):
    """Non-vacuity companion (IMPLEMENTATION.md Conventions, Test Notes):
    every matcher above fails meaningfully against forged input."""

    def test_config_timeout_key_lookup_rejects_absent_key(self):
        forged = "# note: issue 540 was fixed\nother_key: 540\n"
        with self.assertRaises(AssertionError):
            _parse_config_timeout_seconds(forged, "forged")

    def test_config_timeout_key_lookup_is_a_key_not_a_substring_match(self):
        # A file with the target VALUE attached to comment text (not the
        # `timeout:` key) must not let that unrelated occurrence satisfy a
        # check for 540 -- proves the parser reads the key, never any
        # occurrence of the digits.
        forged = "timeout: 600\n# see comment referencing 540 elsewhere\n"
        self.assertEqual(_parse_config_timeout_seconds(forged, "forged"), 600)

    def test_section_extraction_rejects_missing_markers(self):
        with self.assertRaises(AssertionError):
            _extract_section("no headings here", "## Step 5", "## Step 6", "forged")

    def test_background_check_rejects_a_section_without_the_launch(self):
        with self.assertRaises(AssertionError):
            _assert_background_launch(NOTIFICATION_WAIT_SENTENCE, "forged")

    def test_background_check_rejects_a_section_without_the_wait(self):
        with self.assertRaises(AssertionError):
            _assert_background_launch(BACKGROUND_LAUNCH_SENTENCE, "forged")

    def test_background_check_rejects_a_leftover_foreground_timeout(self):
        forged = (
            BACKGROUND_LAUNCH_SENTENCE + " " + NOTIFICATION_WAIT_SENTENCE
            + " Run this Bash tool call with a timeout of 600000 milliseconds."
        )
        with self.assertRaises(AssertionError):
            _assert_background_launch(forged, "forged")

    def test_background_check_passes_for_wrapped_prose(self):
        # The sentences may wrap across lines in the Markdown source.
        wrapped = (
            BACKGROUND_LAUNCH_SENTENCE.replace(" with ", "\n   with ") + "\n"
            + NOTIFICATION_WAIT_SENTENCE.replace(" do not ", "\n   do not ")
        )
        _assert_background_launch(wrapped, "sanity")

    def test_single_launch_check_rejects_a_second_launch(self):
        forged = "codex exec ...\ncodex exec ...\n"
        with self.assertRaises(AssertionError):
            _assert_single_external_launch_no_fallback_markers(forged, "forged")

    def test_single_launch_check_ignores_comment_only_mentions(self):
        # A prose mention of "codex exec" inside a full-line `#` comment
        # (e.g. explaining stdin redirection) must not be counted as a
        # second launch alongside the real invocation.
        forged = (
            "# stdin is redirected so `codex exec` does not block\n"
            "timeout 540 codex exec --color never\n"
        )
        _assert_single_external_launch_no_fallback_markers(forged, "forged")

    def test_single_launch_check_rejects_fallback_marker(self):
        forged = "codex exec ...\necho CODEX_FALLBACK: entry 2 answered\n"
        with self.assertRaises(AssertionError):
            _assert_single_external_launch_no_fallback_markers(forged, "forged")

    def test_single_launch_check_rejects_proxy_profile_selection(self):
        forged = "codex exec -p litellm -m vertex-glm-5.2 ...\n"
        with self.assertRaises(AssertionError):
            _assert_single_external_launch_no_fallback_markers(forged, "forged")

    def test_single_launch_check_passes_for_the_real_script(self):
        _assert_single_external_launch_no_fallback_markers(
            _read(EM_REVIEW_WRAPPER_SCRIPT), "em-review wrapper"
        )


if __name__ == "__main__":
    unittest.main()
