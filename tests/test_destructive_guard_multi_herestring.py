"""Unit tests for feature "destructive-guard-multi-herestring", task0002
(feature-docs/destructive-guard-multi-herestring/tasks/task0002.md): a
descriptor prefix is recognized from the raw command text, and the payload
extraction decides without the source text.

The cases of the enumeration (TS-21 to TS-26) are in the case table
(em-workflow/hooks/tests/destructive-guard-cases.json) and run under the case
runner. This module holds what the runner cannot show:

- TS-27 (AC-5): extract_shell_payload_anchored() called without the source
  text returns the last stdin here-string as the additional candidate, for a
  segment with no `{name}` word and for one with a `{name}`-shaped word; a
  non-zero digit prefix that the lexer read from the raw text still aims its
  here-string at another descriptor.
- AC-5: the Named-descriptor-prefix test is one function, and the tokenizer,
  the payload extraction, the feeds-stdin test and
  _args_json_strip_redirections() all call it.

The hook is loaded as a module with bytecode writing off (no `__pycache__`
next to it); nothing is evaluated or run.
"""

import importlib.util
import inspect
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "em-workflow", "hooks", "destructive-guard.py")

# A line continuation: a backslash followed by a newline.
LC = "\\\n"


def _load_hook():
    spec = importlib.util.spec_from_file_location(
        "destructive_guard_multi_herestring_under_test", HOOK
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


H = _load_hook()


def extraction_toks(command):
    """The tokens statements() hands the payload extraction for the single
    statement of COMMAND: its words, then its redirections."""
    segments = H.lex_segments(command)
    assert len(segments) == 1, segments
    toks, lexed, _sep = segments[0]
    assert lexed, command
    words, redirects = H.split_redirects(toks, lexed)
    return words + redirects


def extract_without_source(command):
    """(first candidate, additional candidate) of COMMAND, the extraction
    called without the source text."""
    payload, _anchor, extra, _extra_anchor = H.extract_shell_payload_anchored(
        extraction_toks(command), True
    )
    return payload, extra


class TestExtractionWithoutSourceText(unittest.TestCase):
    """TS-27 (AC-5): the extraction called without the source text."""

    def test_ts27_two_stdin_here_strings(self):
        self.assertEqual(
            extract_without_source("bash <<< 'echo hi' <<< 'rm -rf /var/b'"),
            ("echo hi", "rm -rf /var/b"),
        )

    def test_ts27_a_named_shaped_word_before_the_last_here_string(self):
        self.assertEqual(
            extract_without_source("bash <<< 'echo hi' {fd}<<< 'rm -rf /var/b'"),
            ("echo hi", "rm -rf /var/b"),
        )

    def test_three_stdin_here_strings_keep_the_last_one(self):
        self.assertEqual(
            extract_without_source("sh <<< 'a' <<< 'b' <<< 'rm -rf /var/b'"),
            ("a", "rm -rf /var/b"),
        )

    def test_a_touching_zero_prefix_feeds_stdin(self):
        self.assertEqual(
            extract_without_source("bash <<< 'echo hi' 0<<< 'rm -rf /var/b'"),
            ("echo hi", "rm -rf /var/b"),
        )

    def test_a_touching_nonzero_prefix_aims_the_here_string_elsewhere(self):
        self.assertEqual(
            extract_without_source("bash <<< 'echo hi' 3<<< 'rm -rf /var/b'"),
            ("echo hi", None),
        )

    def test_an_escaped_digit_is_no_prefix_even_without_the_source_text(self):
        # The tokenizer's own descriptor mark follows the raw text: `\3` is an
        # argument, so the here-string behind it feeds stdin.
        self.assertEqual(
            extract_without_source("bash -s <<< 'echo hi' \\3<<< 'rm -rf /var/b'"),
            ("echo hi", "rm -rf /var/b"),
        )

    def test_a_blank_between_a_digit_and_the_operator_is_no_prefix(self):
        self.assertEqual(
            extract_without_source("bash -s <<< 'echo hi' 3 <<< 'rm -rf /var/b'"),
            ("echo hi", "rm -rf /var/b"),
        )


class TestNamedDescriptorPrefixTest(unittest.TestCase):
    """The one determination: a digit run or a `{name}` word, written with no
    quoting and no escaping, that touches the operator once line
    continuations are removed from the raw text."""

    def kind(self, text):
        """The kind of the word that runs from the start of TEXT up to its
        first redirect character."""
        end = min(text.index(c) for c in "<>" if c in text)
        return H._descriptor_prefix_kind(text, (0, end))

    def test_a_digit_run_touching_the_operator(self):
        self.assertEqual(self.kind("3<<< x"), "digits")
        self.assertEqual(self.kind("12>f"), "digits")

    def test_a_name_word_touching_the_operator(self):
        self.assertEqual(self.kind("{fd}<<< x"), "name")
        self.assertEqual(self.kind("{_a1}>f"), "name")

    def test_a_blank_before_the_operator_makes_an_ordinary_word(self):
        self.assertIsNone(H._descriptor_prefix_kind("3 <<< x", (0, 1)))
        self.assertIsNone(H._descriptor_prefix_kind("{fd} <<< x", (0, 4)))

    def test_a_line_continuation_in_the_gap_is_no_blank(self):
        text = "3" + LC + "<<< x"
        self.assertEqual(H._descriptor_prefix_kind(text, (0, 1)), "digits")
        text = "{fd}" + LC + LC + ">f"
        self.assertEqual(H._descriptor_prefix_kind(text, (0, 4)), "name")

    def test_a_line_continuation_inside_the_word_is_removed(self):
        text = "{f" + LC + "d}<<< x"
        self.assertEqual(H._descriptor_prefix_kind(text, (0, 6)), "name")
        text = "1" + LC + "2<<< x"
        self.assertEqual(H._descriptor_prefix_kind(text, (0, 4)), "digits")

    def test_quoted_and_escaped_words_are_ordinary(self):
        for raw in ("\\3", '"3"', "'3'", "\\{fd}", "\\{fd\\}", "'{fd}'", '"{fd}"'):
            with self.subTest(raw=raw):
                text = raw + "<<< x"
                self.assertIsNone(H._descriptor_prefix_kind(text, (0, len(raw))))

    def test_a_trailing_carriage_return_makes_an_ordinary_word(self):
        self.assertIsNone(H._descriptor_prefix_kind("{fd}\r<<< x", (0, 5)))
        self.assertIsNone(H._descriptor_prefix_kind("3\r<<< x", (0, 2)))

    def test_other_shapes_are_ordinary(self):
        for raw in ("{}", "{1a}", "{a-b}", "a", "x3", "3x", "{fd}x", "{fd", "fd}"):
            with self.subTest(raw=raw):
                text = raw + "<<< x"
                self.assertIsNone(H._descriptor_prefix_kind(text, (0, len(raw))))

    def test_a_word_not_followed_by_an_operator_is_ordinary(self):
        self.assertIsNone(H._descriptor_prefix_kind("3", (0, 1)))
        self.assertIsNone(H._descriptor_prefix_kind("3;x", (0, 1)))

    def test_missing_evidence_is_an_ordinary_word(self):
        self.assertIsNone(H._descriptor_prefix_kind(None, (0, 1)))
        self.assertIsNone(H._descriptor_prefix_kind("3<<< x", None))


class TestOneDeterminationIsCalled(unittest.TestCase):
    """AC-5: no second touching or shape check for descriptor prefixes."""

    CALLERS = (
        "_tokenize_marked",
        "extract_shell_payload_anchored",
        "_here_string_feeds_stdin",
        "_args_json_strip_redirections",
    )

    def test_each_reader_calls_the_one_determination(self):
        for name in self.CALLERS:
            with self.subTest(function=name):
                self.assertIn(
                    "_descriptor_prefix_kind(", inspect.getsource(getattr(H, name))
                )

    def test_the_earlier_second_checks_are_gone(self):
        self.assertFalse(hasattr(H, "_named_fd_target_starts"))
        self.assertFalse(hasattr(H, "_NAMED_FD_WORD"))

    def test_only_the_feeds_stdin_test_handles_missing_evidence(self):
        source = inspect.getsource(H.extract_shell_payload_anchored)
        self.assertNotIn("undecidable", source)
        self.assertNotIn("isinstance(source_text", source)


if __name__ == "__main__":
    unittest.main()
