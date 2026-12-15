"""Tests for task0001 (classify-codex-output): the classification script
`scripts/classify-codex-output.py` shipped in em-workflow and em-review.

Covers the task0001 Acceptance Criteria
(feature-docs/classify-codex-output/tasks/task0001.md):

- AC-1 (TS-13, TS-16, TS-17): both copies exist and are byte-identical, import
  the standard library only and no network module, print exactly one JSON
  object and a newline with exit status 0 for every classification outcome,
  exit non-zero with empty stdout for a wrong argument count or a non-integer
  exit code, and give the same stdout for the same input run twice.
- AC-2 (TS-1 to TS-12, TS-14, TS-15; TM-1 to TM-4): every rule of the
  classification, in order, on both copies, byte-exact.
- AC-3 (TS-12, TS-16; TM-5): a missing file, a directory, empty output and
  undecodable bytes give the non-JSON skip; every skip result equals its
  literal and holds no text from the output, the arguments or the
  environment. The ten sample runs of the base-commit reference evaluator are
  carried over with the classification the evaluator gave each of them.

Each scenario writes its output into a file under a temporary directory and
runs each script copy as a subprocess (never imported in-process, so no
bytecode cache lands in a plugin directory). Every case runs against both
copies and compares stdout byte-exact. Standard library only.
"""

import ast
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PLUGINS = ("em-workflow", "em-review")

SCRIPT_PATHS = {
    plugin: REPO_ROOT / plugin / "scripts" / "classify-codex-output.py"
    for plugin in PLUGINS
}

# The five skip objects, byte-exact (IMPLEMENTATION.md "Skip vocabulary").
TIMEOUT_OBJECT = (
    '{"findings": [], "summary": "skipped: codex timed out", "skipped": true, '
    '"skip_reason": "harness_unavailable", "source": "codex"}'
)
CYBER_POLICY_OBJECT = (
    '{"findings": [], "summary": "skipped: codex refused by cyber_policy", '
    '"skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}'
)
RATE_LIMIT_OBJECT = (
    '{"findings": [], "summary": "skipped: codex rate limited", "skipped": true, '
    '"skip_reason": "rate_limited", "source": "codex"}'
)
MODEL_UNSUPPORTED_OBJECT = (
    '{"findings": [], "summary": "skipped: codex model unsupported", '
    '"skipped": true, "skip_reason": "harness_unavailable", "source": "codex"}'
)
NON_JSON_OBJECT = (
    '{"findings": [], "summary": "skipped: codex returned non-JSON output", '
    '"skipped": true, "skip_reason": "harness_unavailable", "source": "codex"}'
)

# A distinctive text that no skip object may ever carry.
MARKER = "MARKER-7f3a9c41"

REFUSAL_LINE = (
    "ERROR: This content was flagged for possible cybersecurity risk. "
    "If this seems wrong, try rephrasing your request."
)
CODEX_JSON = '{"findings": [], "summary": "no issues found", "source": "codex"}'
BANNER = "OpenAI Codex v0.0.0 (research preview)"
EXITED_LINE = "[exited with code 1]"

NETWORK_MODULES = frozenset(
    {
        "socket",
        "ssl",
        "http",
        "urllib",
        "ftplib",
        "smtplib",
        "poplib",
        "imaplib",
        "nntplib",
        "telnetlib",
        "xmlrpc",
        "socketserver",
        "asyncio",
        "selectors",
        "select",
        "webbrowser",
        "requests",
        "httpx",
        "aiohttp",
        "urllib3",
    }
)


def _imported_top_level_modules(source):
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module is not None and node.level == 0:
                modules.add(node.module.split(".")[0])
    return modules


class ScriptTestCase(unittest.TestCase):
    """Runs each script copy as a subprocess on an output file written into
    a temporary directory."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name)
        self._file_count = 0

    def output_file(self, content):
        self._file_count += 1
        path = self.tmp / f"output-{self._file_count}.txt"
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        path.write_bytes(data)
        return path

    def run_script(self, plugin, args, env=None):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT_PATHS[plugin]), *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
            cwd=self.tmp,
            env=env,
        )

    def classify(self, plugin, exit_code, content, model=None):
        path = self.output_file(content)
        args = [str(exit_code), str(path)]
        if model is not None:
            args.append(model)
        return self.run_script(plugin, args)

    def assert_prints(self, expected_text, exit_code, content, model=None):
        """Both copies print `expected_text` and one newline, exit 0 and
        write nothing to stderr."""
        expected = expected_text.encode("utf-8") + b"\n"
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                result = self.classify(plugin, exit_code, content, model)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, expected)
                self.assertEqual(result.stderr, b"")

    def assert_prints_at_path(self, expected_text, exit_code, path, model=None):
        """Like `assert_prints`, for a path that is not a plain output file."""
        expected = expected_text.encode("utf-8") + b"\n"
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                args = [str(exit_code), str(path)]
                if model is not None:
                    args.append(model)
                result = self.run_script(plugin, args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, expected)
                self.assertEqual(result.stderr, b"")


# ---------------------------------------------------------------------------
# Rule 1: exit code 124 (TS-1, TS-2, TS-14; TM-1)
# ---------------------------------------------------------------------------


class TestTimeoutRule(ScriptTestCase):
    def test_ts1_exit_124_with_valid_codex_json_is_the_timeout_skip(self):
        self.assert_prints(TIMEOUT_OBJECT, 124, CODEX_JSON + "\n")

    def test_ts1_exit_124_discards_partial_findings(self):
        partial = '{"findings": [{"title": "partial"}], "summary": "partial"}\n'
        self.assert_prints(TIMEOUT_OBJECT, 124, partial)

    def test_ts2_exit_124_with_a_refusal_line_is_the_timeout_skip(self):
        self.assert_prints(TIMEOUT_OBJECT, 124, REFUSAL_LINE + "\n")

    def test_exit_124_wins_over_rate_limit_and_unsupported_model_wording(self):
        output = (
            "ERROR: rate limit exceeded\n"
            "ERROR: The model is not supported when using Codex\n"
        )
        self.assert_prints(TIMEOUT_OBJECT, 124, output, model="some-model")

    def test_exit_124_does_not_read_the_output_file(self):
        missing = self.tmp / "no-such-file.txt"
        self.assert_prints_at_path(TIMEOUT_OBJECT, 124, missing)

    def test_exit_124_does_not_read_a_directory_path(self):
        self.assert_prints_at_path(TIMEOUT_OBJECT, 124, self.tmp)

    def test_ts14_timeout_marker_line_with_exit_1_is_not_the_timeout_skip(self):
        output = "CODEX_TIMEOUT: Codex did not respond within 86400 seconds\n"
        self.assert_prints(NON_JSON_OBJECT, 1, output)

    def test_ts14_timeout_marker_line_with_exit_0_is_not_the_timeout_skip(self):
        output = "CODEX_TIMEOUT: Codex did not respond within 86400 seconds\n"
        self.assert_prints(NON_JSON_OBJECT, 0, output)

    def test_ts14_timeout_marker_line_after_a_findings_object_changes_nothing(self):
        output = (
            CODEX_JSON
            + "\nCODEX_TIMEOUT: Codex did not respond within 86400 seconds\n"
        )
        self.assert_prints(CODEX_JSON, 1, output)


# ---------------------------------------------------------------------------
# Rule 2: the Codex JSON object at the start (TS-3, TS-4, TS-12; TM-2)
# ---------------------------------------------------------------------------


class TestCodexObjectRule(ScriptTestCase):
    WORDING_OBJECT = (
        '{"findings": [{"title": "retry on HTTP 429", "detail": "rate limit '
        'and flagged for possible cybersecurity risk text"}], '
        '"summary": "usage limit 429", "source": "codex"}'
    )

    def test_ts3_findings_object_with_refusal_rate_limit_and_429_wording(self):
        for exit_code in (0, 1, 2, 137):
            with self.subTest(exit_code=exit_code):
                self.assert_prints(
                    self.WORDING_OBJECT, exit_code, self.WORDING_OBJECT + "\n"
                )

    def test_ts3_findings_object_wins_over_a_refusal_line_after_it(self):
        output = self.WORDING_OBJECT + "\n" + REFUSAL_LINE + "\n"
        self.assert_prints(self.WORDING_OBJECT, 1, output)

    def test_ts3_findings_object_is_returned_with_a_model_supplied(self):
        self.assert_prints(CODEX_JSON, 1, CODEX_JSON + "\n", model="some-model")

    def test_ts4_object_followed_by_a_banner_and_an_exit_line_is_returned(self):
        output = f"{CODEX_JSON}\n{BANNER}\nERROR: stream disconnected\n{EXITED_LINE}\n"
        self.assert_prints(CODEX_JSON, 1, output)

    def test_object_after_leading_whitespace_is_returned_without_it(self):
        self.assert_prints(CODEX_JSON, 0, " \t\r\n  " + CODEX_JSON + "\n")

    def test_pretty_printed_object_with_non_ascii_text_is_returned_exactly(self):
        pretty = (
            '{\r\n  "findings": [\r\n    {"title": "問題あり", "line": null}\r\n'
            '  ],\r\n  "summary": "日本語 \\u00e9 é",  "source": "codex"\r\n}'
        )
        self.assert_prints(pretty, 0, pretty + "\r\n" + EXITED_LINE + "\r\n")

    def test_only_the_first_object_is_returned(self):
        second = '{"findings": [{"title": "second"}], "summary": "second"}'
        self.assert_prints(CODEX_JSON, 0, CODEX_JSON + "\n" + second + "\n")

    def test_an_object_that_does_not_start_the_output_is_not_read(self):
        self.assert_prints(NON_JSON_OBJECT, 0, BANNER + "\n" + CODEX_JSON + "\n")

    def test_ts12_findings_that_is_not_an_array_gives_the_non_json_skip(self):
        for text in (
            '{"findings": {}, "summary": "x"}',
            '{"findings": null, "summary": "x"}',
            '{"findings": "none", "summary": "x"}',
            '{"findings": 0, "summary": "x"}',
            '{"summary": "no findings key", "source": "codex"}',
            "{}",
        ):
            with self.subTest(text=text):
                self.assert_prints(NON_JSON_OBJECT, 0, text + "\n")

    def test_ts12_a_json_array_gives_the_non_json_skip(self):
        for text in ('[{"findings": []}]', "[]", '["findings"]'):
            with self.subTest(text=text):
                self.assert_prints(NON_JSON_OBJECT, 0, text + "\n")

    def test_ts12_a_json_scalar_gives_the_non_json_skip(self):
        for text in ('"findings"', "123", "null", "true"):
            with self.subTest(text=text):
                self.assert_prints(NON_JSON_OBJECT, 0, text + "\n")

    def test_ts12_a_truncated_object_gives_the_non_json_skip(self):
        self.assert_prints(NON_JSON_OBJECT, 1, '{"findings": [{"title": "cut')

    def test_a_non_standard_constant_inside_the_object_is_not_json(self):
        for text in (
            '{"findings": [], "score": NaN}',
            '{"findings": [], "score": Infinity}',
            '{"findings": [], "score": -Infinity}',
        ):
            with self.subTest(text=text):
                self.assert_prints(NON_JSON_OBJECT, 0, text + "\n")

    def test_a_deeply_nested_object_gives_the_non_json_skip(self):
        depth = 100000
        text = '{"findings": [], "deep": ' + "[" * depth + "]" * depth + "}\n"
        self.assert_prints(NON_JSON_OBJECT, 0, text)


# ---------------------------------------------------------------------------
# Rule 3: the cyber_policy refusal (TS-5, TS-6, TS-7; TM-3)
# ---------------------------------------------------------------------------


class TestRefusalRule(ScriptTestCase):
    def test_ts5_error_line_with_the_phrase_is_the_refusal_skip(self):
        self.assert_prints(
            CYBER_POLICY_OBJECT, 1, BANNER + "\n" + REFUSAL_LINE + "\n"
        )

    def test_ts5_mixed_and_upper_case_phrase_is_the_refusal_skip(self):
        for line in (
            "ERROR: This content was Flagged For Possible Cybersecurity Risk.",
            "ERROR: FLAGGED FOR POSSIBLE CYBERSECURITY RISK",
            "ERROR: flagged for possible cybersecurity risk",
        ):
            with self.subTest(line=line):
                self.assert_prints(CYBER_POLICY_OBJECT, 1, line + "\n")

    def test_ts5_refusal_does_not_depend_on_the_exit_code(self):
        for exit_code in (0, 1, 2, 137):
            with self.subTest(exit_code=exit_code):
                self.assert_prints(CYBER_POLICY_OBJECT, exit_code, REFUSAL_LINE + "\n")

    def test_ts5_refusal_line_ending_in_a_carriage_return(self):
        self.assert_prints(CYBER_POLICY_OBJECT, 1, REFUSAL_LINE + "\r\n")

    def test_ts5_refusal_comes_before_the_unsupported_model_rule(self):
        output = (
            "ERROR: The model `some-model` does not exist\n" + REFUSAL_LINE + "\n"
        )
        self.assert_prints(CYBER_POLICY_OBJECT, 1, output, model="some-model")

    def test_ts6_phrase_on_a_line_without_the_prefix_is_not_a_refusal(self):
        output = (
            "The reviewed file says: this content was flagged for possible "
            "cybersecurity risk.\n"
            "ERROR: stream disconnected before completion\n"
        )
        self.assert_prints(NON_JSON_OBJECT, 1, output)

    def test_ts6_leading_whitespace_before_the_prefix_is_not_a_refusal(self):
        for prefix in ("  ", "\t", " "):
            with self.subTest(prefix=repr(prefix)):
                self.assert_prints(NON_JSON_OBJECT, 1, prefix + REFUSAL_LINE + "\n")

    def test_ts6_the_prefix_must_match_exactly(self):
        phrase = "flagged for possible cybersecurity risk"
        for line in (
            f"error: {phrase}",
            f"Error: {phrase}",
            f"ERROR:{phrase}",
            f"ERROR : {phrase}",
            f"WARNING: {phrase}",
            f"> ERROR: {phrase}",
        ):
            with self.subTest(line=line):
                self.assert_prints(NON_JSON_OBJECT, 1, line + "\n")

    def test_ts6_a_phrase_split_over_two_lines_is_not_a_refusal(self):
        output = "ERROR: flagged for possible\ncybersecurity risk\n"
        self.assert_prints(NON_JSON_OBJECT, 1, output)

    def test_ts7_refusal_line_with_rate_limit_wording_is_the_refusal_skip(self):
        output = REFUSAL_LINE + "\nusage limit reached: rate limit exceeded\n"
        self.assert_prints(CYBER_POLICY_OBJECT, 1, output)

    def test_ts7_rate_limit_wording_before_the_refusal_line_changes_nothing(self):
        output = "usage limit reached: rate limit exceeded\n" + REFUSAL_LINE + "\n"
        self.assert_prints(CYBER_POLICY_OBJECT, 1, output)


# ---------------------------------------------------------------------------
# Rule 4: rate limit (TS-8, TS-9; TM-4)
# ---------------------------------------------------------------------------


class TestRateLimitRule(ScriptTestCase):
    PHRASES = ("usage limit", "rate limit", "too many requests")

    def test_ts8_each_phrase_in_any_case_is_the_rate_limit_skip(self):
        for phrase in self.PHRASES:
            for variant in (phrase, phrase.upper(), phrase.title()):
                with self.subTest(variant=variant):
                    self.assert_prints(
                        RATE_LIMIT_OBJECT, 1, f"ERROR: {variant} exceeded\n"
                    )

    def test_ts8_the_phrase_may_sit_on_any_line_of_the_output(self):
        for phrase in self.PHRASES:
            with self.subTest(phrase=phrase):
                output = f"{BANNER}\nretrying after a {phrase} response\n"
                self.assert_prints(RATE_LIMIT_OBJECT, 1, output)

    def test_ts8_rate_limit_does_not_depend_on_the_exit_code(self):
        for exit_code in (0, 1, 2):
            with self.subTest(exit_code=exit_code):
                self.assert_prints(
                    RATE_LIMIT_OBJECT, exit_code, "ERROR: rate limit exceeded\n"
                )

    def test_ts8_rate_limit_comes_before_the_unsupported_model_rule(self):
        output = (
            "ERROR: rate limit exceeded\n"
            "ERROR: The model is not supported when using Codex\n"
        )
        self.assert_prints(RATE_LIMIT_OBJECT, 1, output, model="some-model")

    def test_ts9_a_bare_429_is_not_a_rate_limit(self):
        for output in (
            "429\n",
            "ERROR: 429\n",
            "HTTP status 429\n",
            "the reviewed code returns 429 when it retries\n",
            "ERROR: unexpected status 429 Slow Down\n",
        ):
            with self.subTest(output=output):
                self.assert_prints(NON_JSON_OBJECT, 1, output)

    def test_ts9_a_429_beside_a_rate_limit_phrase_is_a_rate_limit(self):
        self.assert_prints(RATE_LIMIT_OBJECT, 1, "ERROR: 429 Too Many Requests\n")


# ---------------------------------------------------------------------------
# Rule 5: unsupported model (TS-10, TS-11, TS-15; TM-3)
# ---------------------------------------------------------------------------


class TestUnsupportedModelRule(ScriptTestCase):
    MODEL = "some-model"

    def test_ts10_model_is_not_supported_line(self):
        output = "ERROR: The model is not supported when using Codex\n"
        self.assert_prints(MODEL_UNSUPPORTED_OBJECT, 1, output, model=self.MODEL)

    def test_ts10_unsupported_model_line(self):
        output = "ERROR: Unsupported Model requested\n"
        self.assert_prints(MODEL_UNSUPPORTED_OBJECT, 1, output, model=self.MODEL)

    def test_ts10_does_not_exist_together_with_the_model_name(self):
        output = f"ERROR: The model `{self.MODEL}` does not exist or no access\n"
        self.assert_prints(MODEL_UNSUPPORTED_OBJECT, 1, output, model=self.MODEL)

    def test_ts10_the_match_ignores_case(self):
        output = "ERROR: THE MODEL `SOME-MODEL` DOES NOT EXIST\n"
        self.assert_prints(MODEL_UNSUPPORTED_OBJECT, 1, output, model=self.MODEL)

    def test_ts10_any_non_zero_exit_code_other_than_124_applies(self):
        output = "ERROR: The model is not supported when using Codex\n"
        for exit_code in (1, 2, 137):
            with self.subTest(exit_code=exit_code):
                self.assert_prints(
                    MODEL_UNSUPPORTED_OBJECT, exit_code, output, model=self.MODEL
                )

    def test_ts11_no_model_supplied_is_not_an_unsupported_model(self):
        for output in (
            "ERROR: The model is not supported when using Codex\n",
            "ERROR: unsupported model\n",
            f"ERROR: The model `{self.MODEL}` does not exist\n",
        ):
            with self.subTest(output=output):
                self.assert_prints(NON_JSON_OBJECT, 1, output)

    def test_ts11_exit_code_0_is_not_an_unsupported_model(self):
        for output in (
            "ERROR: The model is not supported when using Codex\n",
            f"ERROR: The model `{self.MODEL}` does not exist\n",
        ):
            with self.subTest(output=output):
                self.assert_prints(NON_JSON_OBJECT, 0, output, model=self.MODEL)

    def test_ts11_a_line_without_the_error_prefix_is_ignored(self):
        for output in (
            "The model is not supported when using Codex\n",
            f"  ERROR: The model `{self.MODEL}` does not exist\n",
            "error: unsupported model\n",
        ):
            with self.subTest(output=output):
                self.assert_prints(NON_JSON_OBJECT, 1, output, model=self.MODEL)

    def test_ts11_does_not_exist_without_the_model_name_is_no_signal(self):
        self.assert_prints(
            NON_JSON_OBJECT, 1, "ERROR: file x does not exist\n", model=self.MODEL
        )

    def test_ts11_the_model_name_without_does_not_exist_is_no_signal(self):
        self.assert_prints(
            NON_JSON_OBJECT,
            1,
            f"ERROR: request for {self.MODEL} failed\n",
            model=self.MODEL,
        )

    def test_ts15_an_empty_model_argument_counts_as_no_model(self):
        for output in (
            "ERROR: The model is not supported when using Codex\n",
            "ERROR: nothing does not exist\n",
            "ERROR: does not exist\n",
        ):
            with self.subTest(output=output):
                self.assert_prints(NON_JSON_OBJECT, 1, output, model="")

    def test_ts15_the_model_name_is_matched_as_a_literal(self):
        cases = (
            # (model name, ERROR line, expected object)
            ("gpt.5", "ERROR: model gptx5 does not exist", NON_JSON_OBJECT),
            ("gpt.5", "ERROR: model gpt.5 does not exist", MODEL_UNSUPPORTED_OBJECT),
            ("a|b", "ERROR: b does not exist", NON_JSON_OBJECT),
            ("a|b", "ERROR: a|b does not exist", MODEL_UNSUPPORTED_OBJECT),
            (".*", "ERROR: anything does not exist", NON_JSON_OBJECT),
            (".*", "ERROR: model .* does not exist", MODEL_UNSUPPORTED_OBJECT),
            ("(", "ERROR: ( does not exist", MODEL_UNSUPPORTED_OBJECT),
            ("[a-z", "ERROR: [a-z does not exist", MODEL_UNSUPPORTED_OBJECT),
            ("^gpt$", "ERROR: gpt does not exist", NON_JSON_OBJECT),
        )
        for model, line, expected in cases:
            with self.subTest(model=model, line=line):
                self.assert_prints(expected, 1, line + "\n", model=model)


# ---------------------------------------------------------------------------
# Rule 6: the non-JSON skip (TS-12; TM-5)
# ---------------------------------------------------------------------------


class TestNonJsonRule(ScriptTestCase):
    def test_ts12_a_failure_that_matches_no_rule_is_the_non_json_skip(self):
        self.assert_prints(NON_JSON_OBJECT, 1, "ERROR: stream disconnected\n")

    def test_ts12_empty_output_is_the_non_json_skip(self):
        for exit_code in (0, 1):
            with self.subTest(exit_code=exit_code):
                self.assert_prints(NON_JSON_OBJECT, exit_code, "")

    def test_ts12_whitespace_only_output_is_the_non_json_skip(self):
        self.assert_prints(NON_JSON_OBJECT, 0, " \n\t\r\n")

    def test_ts12_a_missing_output_file_is_the_non_json_skip(self):
        missing = self.tmp / "no-such-file.txt"
        self.assert_prints_at_path(NON_JSON_OBJECT, 1, missing)
        self.assert_prints_at_path(NON_JSON_OBJECT, 0, missing)

    def test_ts12_a_directory_path_is_the_non_json_skip(self):
        self.assert_prints_at_path(NON_JSON_OBJECT, 1, self.tmp)

    def test_ts12_an_empty_path_is_the_non_json_skip(self):
        self.assert_prints_at_path(NON_JSON_OBJECT, 1, "")

    def test_ts12_the_skip_with_a_model_supplied_and_no_signal(self):
        self.assert_prints(
            NON_JSON_OBJECT, 1, "ERROR: stream disconnected\n", model="some-model"
        )


# ---------------------------------------------------------------------------
# Hostile output (TS-16; TM-5)
# ---------------------------------------------------------------------------


class TestUndecodableBytes(ScriptTestCase):
    def test_ts16_undecodable_bytes_without_json_give_the_non_json_skip(self):
        self.assert_prints(NON_JSON_OBJECT, 1, b"\xff\xfe\x80garbage\n\xc3\x28\n")

    def test_ts16_undecodable_bytes_before_the_object_hide_it(self):
        self.assert_prints(
            NON_JSON_OBJECT, 0, b"\xff" + CODEX_JSON.encode("utf-8") + b"\n"
        )

    def test_ts16_valid_json_followed_by_undecodable_bytes_is_returned(self):
        output = CODEX_JSON.encode("utf-8") + b"\n\xff\xfe\x80\n" + EXITED_LINE.encode()
        self.assert_prints(CODEX_JSON, 1, output)

    def test_ts16_undecodable_bytes_inside_the_object_make_it_unreadable(self):
        output = b'{"findings": [], "summary": "x\xffy", "source": "codex"}\n'
        self.assert_prints(NON_JSON_OBJECT, 0, output)

    def test_ts16_an_encoded_surrogate_inside_the_object_makes_it_unreadable(self):
        output = b'{"findings": [], "summary": "x\xed\xa0\x80y"}\n'
        self.assert_prints(NON_JSON_OBJECT, 0, output)

    def test_ts16_a_real_replacement_character_in_the_object_is_returned(self):
        text = '{"findings": [], "summary": "caf�", "source": "codex"}'
        self.assert_prints(text, 0, text + "\n")

    def test_ts16_undecodable_bytes_do_not_hide_an_error_line(self):
        output = b"\xff\xfe\n" + REFUSAL_LINE.encode("utf-8") + b"\n"
        self.assert_prints(CYBER_POLICY_OBJECT, 1, output)

    def test_ts16_undecodable_bytes_beside_rate_limit_wording(self):
        output = b"\xff\xfe rate limit \x80\n"
        self.assert_prints(RATE_LIMIT_OBJECT, 1, output)


class TestSkipObjectsCarryNoOutputText(ScriptTestCase):
    """Every skip result equals its literal; nothing from the output, the
    arguments or the environment is written into it."""

    def test_ts16_each_skip_equals_its_literal_and_holds_no_marker(self):
        cases = (
            ("timeout", TIMEOUT_OBJECT, 124, f"{MARKER}\n", None),
            (
                "cyber_policy refusal",
                CYBER_POLICY_OBJECT,
                1,
                f"ERROR: {MARKER} flagged for possible cybersecurity risk\n",
                None,
            ),
            (
                "rate limit",
                RATE_LIMIT_OBJECT,
                1,
                f"ERROR: {MARKER} rate limit exceeded\n",
                None,
            ),
            (
                "unsupported model",
                MODEL_UNSUPPORTED_OBJECT,
                1,
                f"ERROR: {MARKER} model is not supported\n",
                f"model-{MARKER}",
            ),
            ("non-JSON output", NON_JSON_OBJECT, 1, f"ERROR: {MARKER}\n", None),
        )
        for name, literal, exit_code, output, model in cases:
            with self.subTest(outcome=name):
                self.assert_prints(literal, exit_code, output, model=model)
                self.assertNotIn(MARKER, literal)

    def test_ts16_a_marker_in_the_path_and_the_environment_is_not_written(self):
        directory = self.tmp / MARKER
        directory.mkdir()
        path = directory / "output.txt"
        path.write_bytes(b"ERROR: stream disconnected\n")
        env = {"PATH": "/usr/bin:/bin", "CLASSIFY_MARKER": MARKER}
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                result = self.run_script(plugin, ["1", str(path), MARKER], env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, NON_JSON_OBJECT.encode() + b"\n")
                self.assertNotIn(MARKER.encode(), result.stdout)

    def test_ts16_every_skip_result_is_one_json_object_with_a_newline(self):
        cases = (
            (124, "", None),
            (1, REFUSAL_LINE, None),
            (1, "ERROR: rate limit exceeded", None),
            (1, "ERROR: unsupported model", "some-model"),
            (1, "ERROR: stream disconnected", None),
        )
        for plugin in PLUGINS:
            for exit_code, content, model in cases:
                with self.subTest(plugin=plugin, exit_code=exit_code, content=content):
                    result = self.classify(plugin, exit_code, content, model)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue(result.stdout.endswith(b"\n"))
                    self.assertEqual(result.stdout.count(b"\n"), 1)
                    parsed = json.loads(result.stdout.decode("utf-8"))
                    self.assertEqual(parsed["findings"], [])
                    self.assertIs(parsed["skipped"], True)
                    self.assertEqual(parsed["source"], "codex")
                    self.assertEqual(
                        list(parsed),
                        ["findings", "summary", "skipped", "skip_reason", "source"],
                    )


class TestArgumentErrors(ScriptTestCase):
    def assert_argument_error(self, plugin, args):
        result = self.run_script(plugin, args)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr.startswith(b"usage:"), result.stderr)

    def test_ts16_a_wrong_argument_count_is_an_error_with_empty_stdout(self):
        path = str(self.output_file(CODEX_JSON))
        for args in ([], ["1"], ["1", path, "model", "extra"]):
            for plugin in PLUGINS:
                with self.subTest(plugin=plugin, args=len(args)):
                    self.assert_argument_error(plugin, args)

    def test_ts16_a_non_integer_exit_code_is_an_error_with_empty_stdout(self):
        path = str(self.output_file(CODEX_JSON))
        for bad in (
            "abc",
            "",
            "1.5",
            "0x7c",
            "12a",
            " 124",
            "124 ",
            "1_0",
            "１２４",
            "-",
            "--help",
        ):
            for plugin in PLUGINS:
                with self.subTest(plugin=plugin, exit_code=bad):
                    self.assert_argument_error(plugin, [bad, path])


# ---------------------------------------------------------------------------
# Both copies (TS-13, TS-17)
# ---------------------------------------------------------------------------


class TestBothCopies(ScriptTestCase):
    def test_ts13_the_two_script_files_are_byte_identical(self):
        copies = {plugin: path.read_bytes() for plugin, path in SCRIPT_PATHS.items()}
        self.assertTrue(copies["em-workflow"])
        self.assertEqual(copies["em-workflow"], copies["em-review"])

    def test_ts17_imports_are_the_standard_library_only(self):
        for plugin, path in SCRIPT_PATHS.items():
            with self.subTest(plugin=plugin):
                modules = _imported_top_level_modules(path.read_text(encoding="utf-8"))
                self.assertEqual(
                    sorted(m for m in modules if m not in sys.stdlib_module_names), []
                )

    def test_ts17_no_network_module_is_imported(self):
        for plugin, path in SCRIPT_PATHS.items():
            with self.subTest(plugin=plugin):
                modules = _imported_top_level_modules(path.read_text(encoding="utf-8"))
                self.assertEqual(sorted(modules & NETWORK_MODULES), [])

    def test_ts17_the_script_never_reads_standard_input(self):
        for plugin, path in SCRIPT_PATHS.items():
            with self.subTest(plugin=plugin):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                names = {
                    node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
                } | {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
                self.assertNotIn("stdin", names)
                self.assertNotIn("input", names)

    def test_ts17_the_same_input_gives_the_same_stdout_twice(self):
        output = BANNER + "\n" + REFUSAL_LINE + "\n"
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                first = self.classify(plugin, 1, output)
                second = self.classify(plugin, 1, output)
                self.assertEqual(first.returncode, 0)
                self.assertEqual(first.stdout, second.stdout)
                self.assertEqual(first.stdout, CYBER_POLICY_OBJECT.encode() + b"\n")

    def test_ts13_both_copies_print_the_same_bytes_for_every_outcome(self):
        outputs = (
            (124, CODEX_JSON),
            (0, CODEX_JSON),
            (1, REFUSAL_LINE),
            (1, "ERROR: rate limit exceeded"),
            (1, "ERROR: unsupported model"),
            (1, "ERROR: stream disconnected"),
            (1, b"\xff\xfe"),
        )
        for exit_code, content in outputs:
            with self.subTest(exit_code=exit_code, content=content):
                results = [
                    self.classify(plugin, exit_code, content, model="some-model")
                    for plugin in PLUGINS
                ]
                self.assertEqual(results[0].returncode, 0)
                self.assertEqual(results[0].stdout, results[1].stdout)

    def test_the_script_names_neither_shards_nor_a_dispatch_cap(self):
        for plugin, path in SCRIPT_PATHS.items():
            with self.subTest(plugin=plugin):
                text = path.read_text(encoding="utf-8").lower()
                self.assertNotIn("shard", text)
                self.assertNotIn("dispatch cap", text)


# ---------------------------------------------------------------------------
# The ten sample runs of the base-commit reference evaluator (FR3)
# ---------------------------------------------------------------------------

# Carried over from the reference evaluator of
# tests/test_codex_reviewer_cyber_policy_rule.py as it stood at the base
# commit. Each run keeps the classification the evaluator gave it.
TS4_PARSED_LINE = (
    '{"findings": [{"title": "echoes flagged for possible cybersecurity '
    'risk"}], "summary": "flagged for possible cybersecurity risk"}'
)


class TestBaseCommitReferenceRuns(ScriptTestCase):
    def test_reference_run_refusal_is_the_cyber_policy_skip(self):
        output = f"{BANNER}\n{REFUSAL_LINE}\n"
        self.assert_prints(CYBER_POLICY_OBJECT, 1, output)

    def test_reference_run_phrase_on_a_line_without_the_prefix(self):
        output = (
            "The reviewed file says: this content was flagged for possible "
            "cybersecurity risk.\nERROR: stream disconnected before completion\n"
        )
        self.assert_prints(NON_JSON_OBJECT, 1, output)

    def test_reference_run_refusal_line_with_leading_whitespace(self):
        self.assert_prints(NON_JSON_OBJECT, 1, "  " + REFUSAL_LINE + "\n")

    def test_reference_run_mixed_case_phrase_is_the_cyber_policy_skip(self):
        output = (
            "ERROR: This content was Flagged For Possible Cybersecurity Risk. "
            "If this seems wrong, try rephrasing your request.\n"
        )
        self.assert_prints(CYBER_POLICY_OBJECT, 1, output)

    def test_reference_run_parsed_output_carrying_the_phrase_is_returned(self):
        self.assert_prints(TS4_PARSED_LINE, 0, TS4_PARSED_LINE + "\n")

    def test_reference_run_exit_124_with_a_refusal_line_is_the_timeout_skip(self):
        self.assert_prints(TIMEOUT_OBJECT, 124, REFUSAL_LINE + "\n")

    def test_reference_run_refusal_line_with_rate_limit_text(self):
        output = REFUSAL_LINE + "\nusage limit reached: rate limit exceeded\n"
        self.assert_prints(CYBER_POLICY_OBJECT, 1, output)

    def test_reference_run_plain_rate_limit_is_the_rate_limit_skip(self):
        self.assert_prints(RATE_LIMIT_OBJECT, 1, "ERROR: rate limit exceeded\n")

    def test_reference_run_plain_unsupported_model_is_the_model_skip(self):
        output = "ERROR: The model is not supported when using Codex\n"
        self.assert_prints(MODEL_UNSUPPORTED_OBJECT, 1, output, model="some-model")

    def test_reference_run_plain_failure_is_the_non_json_skip(self):
        self.assert_prints(NON_JSON_OBJECT, 1, "ERROR: stream disconnected\n")


if __name__ == "__main__":
    unittest.main()
