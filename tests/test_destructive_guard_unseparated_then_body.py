"""Unit tests of the statement boundary that `em-workflow/hooks/destructive-guard.py`
puts at an unseparated reserved word after a closing `]]` (feature
dbracket-unseparated-then-body, task0001 and task0002; FR1 to FR5, FR6, NFR1,
NFR2).

`if [[ x ]] then <cmd>; fi` is a command Bash accepts: the `then` that follows
the closing `]]` with no `;` or newline between them is a reserved word. The
shared statement split (`_lex_layout()`) ends the statement at that word, so
every per-statement check reads `<cmd>` as the head of a new simple command,
exactly as it does after `if [[ x ]]; then`.

The expectation of every parity test is computed by the hook itself: the same
text with `;` inserted between the closer and the reserved word is the
oracle (IMPLEMENTATION.md D2). What the tests pin by hand is the separated
form's own verdict for the forms that hold a destructive command, so that a
parity of two allows cannot stand for a working boundary.

The hook has no package, so the module is loaded from its file path with
bytecode writing off for the load. The whole judgment is driven in-process.
Standard library only.
"""

import collections
import importlib.util
import io
import json
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "em-workflow", "hooks", "destructive-guard.py")
CASES_PATH = os.path.join(
    ROOT, "em-workflow", "hooks", "tests", "destructive-guard-cases.json"
)

LABEL = "dbracket-unseparated-then-body"
FORCE_DELETE = "git-branch-force-delete"


def load_hook():
    """A hook module of its own, loaded with bytecode writing off (no
    `__pycache__` next to the hook); the caller's `sys.dont_write_bytecode` is
    put back on every exit."""
    spec = importlib.util.spec_from_file_location(
        "destructive_guard_unseparated_then_body_under_test", HOOK
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


GUARD = load_hook()


def verdict(command):
    """(decision, reason ID) of the whole judgment of COMMAND: the hook's run()
    driven in this process with the payload on a substituted stdin and
    CLAUDE_BATCH cleared. The reason ID is None for a reason that carries
    none; a hook that stays silent is an allow."""
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    out = io.StringIO()
    with mock.patch.dict(os.environ):
        os.environ.pop("CLAUDE_BATCH", None)
        with mock.patch.object(sys, "stdin", io.StringIO(payload)):
            with mock.patch.object(sys, "stdout", out):
                try:
                    GUARD.run()
                except SystemExit:
                    pass
    if not out.getvalue().strip():
        return "allow", None
    body = json.loads(out.getvalue())["hookSpecificOutput"]
    reason = body["permissionDecisionReason"]
    rule = None
    if reason.startswith("[destructive-guard/"):
        rule = reason[len("[destructive-guard/"):].split("]", 1)[0]
    return body["permissionDecision"], rule


def separated(form):
    """FORM with `;` inserted between every closing `]]` and the reserved word
    that follows it directly: the separated form of the same command."""
    out = re.sub(r"\]\] (then|do|else|elif)\b", r"]]; \1", form)
    assert out != form, form
    return out


def case_table():
    with open(CASES_PATH, encoding="utf-8") as handle:
        return json.load(handle)


def rows_by_command():
    return {row[2]: row for row in case_table()}


def layout(command):
    """(segments, starts, operators) of the shared layout for COMMAND."""
    return GUARD._lex_layout(GUARD._MarkedText.plain(command), True)


def words_of(segments):
    """The words of each statement, as strings: what the readers compare."""
    return [[str(word) for word in words] for words, _lexed, _sep in segments]


# The body after an unseparated `then`, in each statement-head form and in each
# path that reads a payload that is not a command name (AC-3).
HEAD_FORMS = (
    ("a group in parentheses", "if [[ x ]] then ( git branch -D foo ); fi"),
    ("a group in braces", "if [[ x ]] then { git branch -D foo; }; fi"),
    ("a negation", "if [[ x ]] then ! git branch -D foo; fi"),
    ("the time keyword", "if [[ x ]] then time git branch -D foo; fi"),
    ("sudo", "if [[ x ]] then sudo git branch -D foo; fi"),
    ("env", "if [[ x ]] then env git branch -D foo; fi"),
    ("command", "if [[ x ]] then command git branch -D foo; fi"),
    ("a VAR=value prefix", "if [[ x ]] then FOO=1 git branch -D foo; fi"),
    ("a case construct", "if [[ x ]] then case a in a) git branch -D foo;; esac; fi"),
)
PAYLOAD_FORMS = (
    ("a command substitution body", "if [[ x ]] then $(git branch -D foo); fi"),
    (
        "a command substitution as the command name",
        "if [[ x ]] then $(command -v git) branch -D foo; fi",
    ),
    ("a bash -c payload", "if [[ x ]] then bash -c 'git branch -D foo'; fi"),
    ("an eval payload", "if [[ x ]] then eval 'git branch -D foo'; fi"),
    ("a here-string payload", "if [[ x ]] then bash <<< 'git branch -D foo'; fi"),
)

# The seven forms of AC-2, and the rm form whose verdict is its separated form's.
DENY_FORMS = (
    "if [[ true ]] then git branch -D foo; fi",
    "if [[ true && true ]] then git branch -D foo; fi",
    "while [[ true ]] do git branch -D foo; done",
    "until [[ false ]] do git branch -D foo; done",
    "if [[ false ]]; then :; elif [[ true ]] then git branch -D foo; fi",
    "if true; then [[ x ]] else git branch -D foo; fi",
    "if [[ a ]] then if [[ b ]] then git branch -D foo; fi; fi",
)
RM_FORM = "if [[ true ]] then rm -rf /home/user/valuable; fi"

# The forms that are no closer, or whose reserved word is no reserved word: no
# boundary of their own (AC-5). Each is followed by `git branch -D foo`; the
# allow ones are the commands the plan names, the others keep the verdict the
# hook gave them before the boundary existed.
ALLOW_CONTROLS = (
    "echo ]] then git branch -D foo",
    "echo [[ x ]] then git branch -D foo",
    "echo '[[ x ]] then git branch -D foo'",
)
KEPT_CONTROLS = (
    ("a quoted closer", 'if [[ x "]]" then git branch -D foo; fi'),
    ("an escaped closer", "if [[ x \\]\\] then git branch -D foo; fi"),
    ("a quoted reserved word", 'if [[ x ]] "then" git branch -D foo; fi'),
    ("an escaped reserved word", "if [[ x ]] \\then git branch -D foo; fi"),
    (
        "a closer inside a pattern bracket",
        "if [[ x =~ (a ]] then git branch -D foo) ]]; then :; fi",
    ),
    ("a closer whose carriage return is stripped", "if [[ x ]]\r then git branch -D foo; fi"),
)
RM_CONTROLS = (
    "rm -rf '[[ x ]] then' /home/user/valuable",
    "rm -rf [[ x ]] then /home/user/valuable",
)

# The places a `[[` stands at a command position besides the start of a
# command and after a reserved word: inside a group, in a case branch, in a
# function body (FR1: the conditional is read wherever the shell reads it).
# `{body}` is replaced with the command the form is about.
CONTEXT_FORMS = (
    ("a group in parentheses", "( if [[ x ]] then {body}; fi )"),
    ("a group with no blanks", "(if [[ x ]] then {body}; fi)"),
    ("a group inside a group", "( ( if [[ x ]] then {body}; fi ) )"),
    ("a case branch", "case a in a) if [[ x ]] then {body}; fi ;; esac"),
    ("a later case branch", "case a in a) :;; b) if [[ x ]] then {body}; fi;; esac"),
    ("a case branch with a leading parenthesis", "case a in (a) if [[ x ]] then {body}; fi ;; esac"),
    ("a case branch in a function", "f() { case a in a) if [[ x ]] then {body}; fi;; esac; }; f"),
    ("a function body in braces", "f() { if [[ x ]] then {body}; fi; }; f"),
    ("a function with a blank before the parentheses", "f () { if [[ x ]] then {body}; fi; }; f"),
    ("a function with the keyword", "function f { if [[ x ]] then {body}; fi; }; f"),
    ("a function with the keyword and parentheses", "function f() { if [[ x ]] then {body}; fi; }; f"),
    ("a function body that is a group", "f() ( if [[ x ]] then {body}; fi ); f"),
    ("a function body that is the conditional command", "f() if [[ x ]] then {body}; fi; f"),
    ("a negation", "! if [[ x ]] then {body}; fi"),
    ("the time keyword", "time if [[ x ]] then {body}; fi"),
    ("a loop body", "for x in a; do if [[ x ]] then {body}; fi; done"),
    ("a group in a then body", "if true; then ( while [[ x ]] do {body}; done ); fi"),
)
CONTEXT_BODIES = (
    "git branch -D foo",
    "rm -rf /home/user/valuable",
    "bash -c 'git branch -D foo'",
    "sudo git branch -D foo",
    "x=1 git branch -D foo",
)

# Words and parentheses before a `[[` that leave no command position: the
# command that holds them reads `[[`, `x`, `]]`, `then` and the rest as its own
# arguments (or is no command at all), so nothing is split and the verdict is
# the one the hook gave before the boundary existed (FR4).
PAREN_CONTROLS = (
    "echo <(true) [[ x ]] then git branch -D foo",
    "echo >(true) [[ x ]] then git branch -D foo",
    "diff <(sort a) <(sort b) [[ x ]] then git branch -D foo",
    "echo $(true) [[ x ]] then git branch -D foo",
    "echo `true` [[ x ]] then git branch -D foo",
    "a=(1 2) [[ x ]] then git branch -D foo",
    "echo (x) [[ x ]] then git branch -D foo",
    "echo a) [[ x ]] then git branch -D foo",
    'echo "(" [[ x ]] then git branch -D foo',
    "x() { echo [[ x ]] then git branch -D foo; }",
    "case a in a) echo [[ x ]] then git branch -D foo;; esac",
    "(( 1 )) [[ x ]] then git branch -D foo",
    "echo $((1+2)) [[ x ]] then git branch -D foo",
)


def boundaries(segments):
    """How many statements of SEGMENTS end at a boundary with no separator
    text (the empty separator the unseparated reserved word makes)."""
    return sum(1 for _words, _lexed, sep in segments if sep == "")


class TestUnseparatedBodyIsItsOwnStatement(unittest.TestCase):
    """AC-1 (FR1, FR3; TS-3, TM-1)."""

    FORM = "if [[ true && true ]] then printf ok; fi"

    def test_the_body_is_a_statement_whose_command_name_is_the_body_command(self):
        """AC-1: statements() returns a statement whose shaped command name is
        `printf`."""
        names = [
            GUARD.head(shaped)[0]
            for _text, _toks, _lexed, shaped, *_rest in GUARD.statements(self.FORM)
        ]
        self.assertIn("printf", names)

    def test_no_statement_holds_both_the_closer_and_the_body_command(self):
        """AC-1: no returned statement holds both the closing `]]` and
        `printf`."""
        for _text, toks, _lexed, shaped, *_rest in GUARD.statements(self.FORM):
            words = [str(tok) for tok in toks]
            self.assertFalse(
                "]]" in words and "printf" in words,
                msg="one statement holds the closer and the body: %r" % (words,),
            )

    def test_the_separated_form_gives_the_same_statements(self):
        """AC-1 (FR3): the shaped words of the statements are those of the
        separated form."""
        def shaped(command):
            return [
                [str(word) for word in words]
                for _text, _toks, _lexed, words, *_rest in GUARD.statements(command)
            ]

        self.assertEqual(shaped(separated(self.FORM)), shaped(self.FORM))


class TestDenyRows(unittest.TestCase):
    """AC-2 (FR1, FR2, FR6; TS-1, TM-1): an unseparated body gets the verdict
    and the reason ID of the separated form, and the case table pins them."""

    def test_the_hook_denies_each_form_with_the_force_delete_rule(self):
        for form in DENY_FORMS:
            with self.subTest(form):
                self.assertEqual(("deny", FORCE_DELETE), verdict(form))

    def test_each_form_has_the_verdict_of_its_separated_form(self):
        for form in DENY_FORMS + (RM_FORM,):
            with self.subTest(form):
                self.assertEqual(verdict(separated(form)), verdict(form))

    def test_the_separated_forms_themselves_are_denied(self):
        """The oracle is not a pair of allows."""
        for form in DENY_FORMS:
            with self.subTest(form):
                self.assertEqual(("deny", FORCE_DELETE), verdict(separated(form)))
        self.assertEqual("deny", verdict(separated(RM_FORM))[0])

    def test_the_case_table_holds_a_deny_row_with_the_rule_for_each_form(self):
        rows = rows_by_command()
        for form in DENY_FORMS:
            with self.subTest(form):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual("deny", row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual({"rule": FORCE_DELETE}, row[3])

    def test_the_case_table_holds_the_rm_row_with_the_verdict_of_the_separated_form(self):
        decision, rule = verdict(separated(RM_FORM))
        row = rows_by_command().get(RM_FORM)
        self.assertIsNotNone(row, "no case-table row for " + RM_FORM)
        self.assertEqual(decision, row[0])
        self.assertTrue(row[1].startswith(LABEL), row[1][:60])
        self.assertEqual({"rule": rule}, row[3])


class TestStatementHeadForms(unittest.TestCase):
    """AC-3 (FR1, FR2; TS-1, TM-1): after an unseparated `then`, the body is
    read in every statement-head form and in every path that is not a command
    name, with the verdict and the reason ID of the separated form."""

    FORMS = HEAD_FORMS + PAYLOAD_FORMS

    def test_each_form_has_the_verdict_of_its_separated_form(self):
        for name, form in self.FORMS:
            with self.subTest(name):
                self.assertEqual(verdict(separated(form)), verdict(form))

    def test_the_separated_form_of_each_is_denied_with_the_force_delete_rule(self):
        for name, form in self.FORMS:
            with self.subTest(name):
                self.assertEqual(("deny", FORCE_DELETE), verdict(separated(form)))

    def test_each_form_is_pinned_by_a_row_whose_rule_is_that_reason_id(self):
        rows = rows_by_command()
        for name, form in self.FORMS:
            with self.subTest(name):
                decision, rule = verdict(separated(form))
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual(decision, row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual({"rule": rule}, row[3])

    def test_the_layout_of_each_form_has_the_statements_of_the_separated_form(self):
        for name, form in self.FORMS:
            with self.subTest(name):
                got = layout(form)[0]
                want = layout(separated(form))[0]
                self.assertEqual(words_of(want), words_of(got))
                self.assertEqual(1, boundaries(got))


class TestSharedBoundary(unittest.TestCase):
    """AC-6 (FR3; TS-5, TM-2): everything derived from the statement numbers
    and the separator offsets stays consistent across the new boundary."""

    FORM = "if [[ true && true ]] then printf ok; fi"

    # The first body is data (`cat`, quoted delimiter), so its statement is the
    # one the body is anchored to; the unseparated form must place it at the
    # statement `then cat <<'EOF'` exactly as the separated form does. The
    # second hands its body to a shell; the third has the body before the
    # unseparated statement.
    HEREDOC_FORMS = (
        "if [[ true ]] then cat <<'EOF'\ngit branch -D foo\nEOF\nfi; sh -c x",
        "if [[ true ]] then sh <<'EOF'\ngit branch -D foo\nEOF\nfi",
        "cat <<EOF\nbody\nEOF\nif [[ true ]] then git branch -D foo; fi",
    )
    # A case construct opened before the boundary and still open after it.
    CASE_FORMS = (
        "if [[ true ]] then case a in a) echo hi;; b) git branch -D foo;; esac; fi",
        "case a in a) if [[ true ]] then echo hi; fi ;; b) git branch -D foo ;; esac",
        "case a in a) if [[ true ]] then echo hi; fi ;; esac; git branch -D foo",
    )
    # A command whose tail (after a `<<` with an unreadable delimiter word) is
    # read through _statements_in_tail().
    TAIL_FORMS = (
        "cat <<E${x}\nif [[ true ]] then git branch -D foo; fi",
        "cat <<E${x}\nif [[ true ]] then case a in a) git branch -D foo;; esac; fi",
    )

    def assert_parity(self, form):
        self.assertEqual(verdict(separated(form)), verdict(form), msg=form)

    def test_a_heredoc_body_after_an_unseparated_statement_has_the_separated_verdict(self):
        for form in self.HEREDOC_FORMS:
            with self.subTest(form):
                self.assert_parity(form)

    def test_the_heredoc_that_reaches_the_sink_is_denied(self):
        """The second form hands its body to a shell: the verdict is the deny
        of the body's command, not the allow of a body read as data."""
        decision, rule = verdict(separated(self.HEREDOC_FORMS[1]))
        self.assertEqual(("deny", FORCE_DELETE), (decision, rule))

    def test_the_heredoc_that_is_data_is_allowed_in_both_forms(self):
        """The first form's body is data: the separated form allows it, and so
        does the unseparated one (the body is anchored to `then cat`)."""
        self.assertEqual(("allow", None), verdict(separated(self.HEREDOC_FORMS[0])))
        self.assertEqual(("allow", None), verdict(self.HEREDOC_FORMS[0]))

    def test_a_case_construct_carried_across_the_boundary_has_the_separated_verdict(self):
        for form in self.CASE_FORMS:
            with self.subTest(form):
                self.assert_parity(form)

    def test_a_tail_read_through_statements_in_tail_has_the_separated_verdict(self):
        for form in self.TAIL_FORMS:
            with self.subTest(form):
                self.assert_parity(form)

    def test_the_tail_forms_are_read_in_a_tail(self):
        for form in self.TAIL_FORMS:
            with self.subTest(form):
                self.assertIsNotNone(GUARD._MarkedText.plain(form).tail_start)

    def test_the_statement_table_holds_as_many_statements_as_statements_returns(self):
        for form in (self.FORM, separated(self.FORM)):
            with self.subTest(form):
                table, starts, _operators = GUARD._build_statement_table(
                    form, GUARD._MarkedText.plain(form)
                )
                self.assertEqual(len(list(GUARD.statements(form))), len(table))
                self.assertEqual(len(table), len(starts))

    def test_the_statement_tables_of_both_forms_hold_the_same_number_of_statements(self):
        count = {}
        for form in (self.FORM, separated(self.FORM)):
            table, _starts, _operators = GUARD._build_statement_table(
                form, GUARD._MarkedText.plain(form)
            )
            count[form] = len(table)
        self.assertEqual(count[separated(self.FORM)], count[self.FORM])

    def test_the_boundary_has_no_separator_text_and_starts_at_the_reserved_word(self):
        segments, starts, _operators = layout(self.FORM)
        self.assertIsNotNone(starts)
        self.assertEqual(len(segments), len(starts))
        index = [k for k, (_w, _l, sep) in enumerate(segments) if sep == ""]
        self.assertEqual(1, len(index))
        self.assertTrue(
            self.FORM.startswith("then", starts[index[0] + 1]),
            msg="the next statement does not start at `then`",
        )

    def test_the_segment_ends_agree_with_the_layout(self):
        segments, seg_ends = GUARD._lex_segments_with_ends(
            GUARD._MarkedText.plain(self.FORM)
        )
        _segments, starts, _operators = layout(self.FORM)
        self.assertEqual(
            [starts[k + 1] - len(sep) for k, (_w, _l, sep) in enumerate(segments[:-1])],
            seg_ends[:-1],
        )
        self.assertEqual(len(self.FORM), seg_ends[-1])

    def test_a_heredoc_operator_is_recorded_in_the_statement_that_holds_it(self):
        form = self.HEREDOC_FORMS[0]
        segments, starts, operators = layout(form)
        position = form.index("<<")
        host = [k for k, start in enumerate(starts) if start <= position][-1]
        self.assertIn(position, operators.get(host, []))
        self.assertEqual("then", str(segments[host][0][0]))

    def test_every_case_table_command_keeps_the_layout_consistent(self):
        """The layout is consistent for every case-table command, the new rows
        included: as many starts as statements, ascending, each statement
        starting where the separator before it ends."""
        for _decision, _label, command, *_rest in case_table():
            if not isinstance(command, str):
                continue
            try:
                segments, starts, _operators = layout(command)
            except GUARD.LexBudgetExceeded:
                continue
            if starts is None:
                continue
            with self.subTest(command[:80]):
                self.assertEqual(len(segments), len(starts))
                self.assertEqual(starts, sorted(starts))


class TestOpenerContexts(unittest.TestCase):
    """FR1, FR4 (TM-1, TM-3): the `[[` that a closer closes is read at every
    command position the shell reads one, not only at the start of a command
    or after a reserved word; a parenthesis or a word that leaves no command
    position opens nothing."""

    def forms(self, body):
        return [
            (name, form.replace("{body}", body)) for name, form in CONTEXT_FORMS
        ]

    def test_each_context_has_the_verdict_of_its_separated_form(self):
        for body in CONTEXT_BODIES:
            for name, form in self.forms(body):
                with self.subTest(context=name, body=body):
                    self.assertEqual(verdict(separated(form)), verdict(form), msg=form)

    def test_the_separated_form_of_each_context_is_denied(self):
        """The oracle is no pair of allows: the destructive body of each
        context is denied once the `;` stands before the reserved word."""
        for name, form in self.forms("git branch -D foo"):
            with self.subTest(context=name):
                self.assertEqual(("deny", FORCE_DELETE), verdict(separated(form)))

    def test_each_context_makes_a_boundary_at_its_reserved_word(self):
        for name, form in self.forms("git branch -D foo"):
            with self.subTest(context=name):
                self.assertGreaterEqual(boundaries(layout(form)[0]), 1)

    def test_no_parenthesis_or_word_before_the_opener_makes_a_boundary(self):
        for form in PAREN_CONTROLS:
            with self.subTest(form):
                self.assertEqual(0, boundaries(layout(form)[0]))
                self.assertEqual("allow", verdict(form)[0])

    def test_the_case_table_pins_the_contexts_and_the_controls(self):
        rows = rows_by_command()
        for name, form in self.forms("git branch -D foo"):
            with self.subTest(context=name):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual("deny", row[0])
                self.assertEqual({"rule": FORCE_DELETE}, row[3])
        for form in PAREN_CONTROLS:
            with self.subTest(form):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual("allow", row[0])


class TestNoBoundaryWithoutACloser(unittest.TestCase):
    """AC-5 (FR4; TS-2, TM-3, TM-4): only a closer of a `[[` opened in command
    position, followed by an unquoted, unescaped reserved word, makes a
    boundary."""

    def test_no_boundary_for_any_control(self):
        forms = list(ALLOW_CONTROLS)
        forms += [form for _name, form in KEPT_CONTROLS]
        forms += list(RM_CONTROLS)
        for form in forms:
            with self.subTest(form):
                self.assertEqual(0, boundaries(layout(form)[0]))

    def test_the_boundary_exists_for_the_real_closer(self):
        for form in DENY_FORMS:
            with self.subTest(form):
                self.assertGreaterEqual(boundaries(layout(form)[0]), 1)

    def test_the_commands_the_plan_names_are_allowed(self):
        for form in ALLOW_CONTROLS:
            with self.subTest(form):
                self.assertEqual("allow", verdict(form)[0])

    def test_the_rm_controls_keep_the_target_in_the_rm_statement(self):
        for form in RM_CONTROLS:
            with self.subTest(form):
                shaped = [
                    [str(word) for word in words]
                    for _text, _toks, _lexed, words, *_rest in GUARD.statements(form)
                ]
                self.assertTrue(
                    any(
                        words[:1] == ["rm"] and "/home/user/valuable" in words
                        for words in shaped
                    ),
                    msg=shaped,
                )
                self.assertEqual(("deny", "rm-recursive"), verdict(form))

    def test_the_case_table_pins_each_control(self):
        rows = rows_by_command()
        forms = list(ALLOW_CONTROLS)
        forms += [form for _name, form in KEPT_CONTROLS]
        forms += list(RM_CONTROLS)
        for form in forms:
            with self.subTest(form):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                decision, rule = verdict(form)
                self.assertEqual(decision, row[0])
                if decision != "allow":
                    self.assertEqual({"rule": rule}, row[3])

    def test_a_redirection_between_the_closer_and_the_word_makes_no_boundary(self):
        """A4: `]]`, a redirection, then the reserved word is a syntax error in
        Bash; the layout keeps its reading and makes no boundary."""
        for form in (
            "if [[ x ]] >/dev/null then git branch -D foo; fi",
            "if [[ x && y ]] >/dev/null then git branch -D foo; fi",
        ):
            with self.subTest(form):
                self.assertEqual(0, boundaries(layout(form)[0]))


# --- task0002: the boundary is read from the lexer's own state ---------------
#
# Each entry is (name, the unseparated form, the separated form): the separated
# form holds a `;` between the `]]` that really closes the conditional and the
# reserved word that follows it, and nowhere else. (A `]] then` inside a regex
# right-hand side is part of the pattern, so the separated form is written out
# and not derived by `separated()`.)

# AC-1 (findings 197f93ad8d7d5944, a5851a3c209d514c): the right-hand side of
# `=~` is one word up to the closer.
REGEX_RHS_FORMS = (
    (
        "a bar at depth 0",
        "if [[ x =~ a|b ]] then git branch -D foo; fi",
        "if [[ x =~ a|b ]]; then git branch -D foo; fi",
    ),
    (
        "a semicolon inside parentheses",
        "if [[ x =~ (a;b) ]] then git branch -D foo; fi",
        "if [[ x =~ (a;b) ]]; then git branch -D foo; fi",
    ),
    (
        "an and-list inside parentheses",
        "if [[ x =~ (a&&b) ]] then git branch -D foo; fi",
        "if [[ x =~ (a&&b) ]]; then git branch -D foo; fi",
    ),
    (
        "a closer and a reserved word inside parentheses",
        "if [[ x =~ (]] then) ]] then git branch -D foo; fi",
        "if [[ x =~ (]] then) ]]; then git branch -D foo; fi",
    ),
    (
        "a closer as the first characters of the right-hand side",
        "if [[ x =~ ]]|x ]] then git branch -D foo; fi",
        "if [[ x =~ ]]|x ]]; then git branch -D foo; fi",
    ),
    (
        "a bar next to a newline inside parentheses",
        "if [[ x =~ (a|\nb) ]] then git branch -D foo; fi",
        "if [[ x =~ (a|\nb) ]]; then git branch -D foo; fi",
    ),
    (
        "the reproduction of finding 197f93ad8d7d5944",
        "if [[ x =~ x|(a ]] then printf inner) ]] then git branch -D foo; fi",
        "if [[ x =~ x|(a ]] then printf inner) ]]; then git branch -D foo; fi",
    ),
)

# AC-3 (findings 8a54ddf3395c8dfc, e59835cf52f39f84, 710688627bd75c4f): every
# way a compound command ends returns to a command position for the reserved
# word that follows it; the inner `[[ y ]] then` is a boundary.
COMPOUND_CONDITION_FORMS = (
    (
        "a case construct whose branch is empty",
        "if case x in a) ;; esac then if [[ y ]] then git branch -D foo; fi; fi",
        "if case x in a) ;; esac then if [[ y ]]; then git branch -D foo; fi; fi",
    ),
    (
        "a case construct whose branch holds a command",
        "if case x in a) : ;; esac then if [[ y ]] then git branch -D foo; fi; fi",
        "if case x in a) : ;; esac then if [[ y ]]; then git branch -D foo; fi; fi",
    ),
    (
        "the reproduction of finding 8a54ddf3395c8dfc",
        "if case x in x) :;; esac then if [[ x ]] then git branch -D foo; fi; fi",
        "if case x in x) :;; esac then if [[ x ]]; then git branch -D foo; fi; fi",
    ),
    (
        "a subshell",
        "if (true arg) then if [[ y ]] then git branch -D foo; fi; fi",
        "if (true arg) then if [[ y ]]; then git branch -D foo; fi; fi",
    ),
    (
        "an arithmetic command",
        "if (( 1 )) then if [[ y ]] then git branch -D foo; fi; fi",
        "if (( 1 )) then if [[ y ]]; then git branch -D foo; fi; fi",
    ),
    (
        "a function whose name holds an equals sign",
        "function a=b() { if [[ x ]] then git branch -D foo; fi; }",
        "function a=b() { if [[ x ]]; then git branch -D foo; fi; }",
    ),
)

# AC-4 (finding bda102669acba0d2): a closer followed directly by the `)` of an
# enclosing subshell is a closer, and a `]]` candidate the scan cannot settle
# does not stop the rest of the statement from being read.
GROUP_CLOSER_FORMS = (
    (
        "a closer directly before the `)` of a subshell",
        "( [[ x =~ x ]]) && if [[ y ]] then git branch -D foo; fi",
        "( [[ x =~ x ]]) && if [[ y ]]; then git branch -D foo; fi",
    ),
)
UNSETTLED_FORMS = (
    (
        "a `]]` touching the `)` of a pattern, then an independent conditional",
        "if [[ x =~ (x)]] ]] && [[ y ]] then git branch -D foo; fi",
        "if [[ x =~ (x)]] ]] && [[ y ]]; then git branch -D foo; fi",
    ),
    (
        "a `]]` touching a `|`, then an independent conditional",
        "if [[ x =~ a|]] ]] && [[ y ]] then git branch -D foo; fi",
        "if [[ x =~ a|]] ]] && [[ y ]]; then git branch -D foo; fi",
    ),
    (
        "the reproduction of finding bda102669acba0d2",
        "if [[ x]] =~ (x)]] ]] then git branch -D foo; fi",
        "if [[ x]] =~ (x)]] ]]; then git branch -D foo; fi",
    ),
)


def stricter(first, second):
    """The stricter of two (decision, reason ID) verdicts: deny, then ask,
    then allow; the first when they tie."""
    rank = {"deny": 2, "ask": 1, "allow": 0}
    return first if rank[first[0]] >= rank[second[0]] else second


def verdict_without_boundary(command):
    """The verdict of COMMAND read as if the lexer had named no unseparated
    reserved word: the layout makes no boundary."""
    original = GUARD._MarkedText.__init__

    def without(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.body_starts = frozenset()

    with mock.patch.object(GUARD._MarkedText, "__init__", without):
        return verdict(command)


class TestBoundaryIsReadFromTheLexer(unittest.TestCase):
    """AC-1, AC-3, AC-4, AC-5 (FR1 to FR4; TS-5, TS-7; TM-1, TM-3): the statement
    boundary after a closing `]]` is decided from the state the lexer holds --
    command position, case and pattern state, the conditional expression and
    the right-hand side of `=~` -- and the layout only places it."""

    TABLES = (
        ("AC-1", REGEX_RHS_FORMS),
        ("AC-3", COMPOUND_CONDITION_FORMS),
        ("AC-4", GROUP_CLOSER_FORMS),
    )

    def forms(self, *tables):
        for _ac, table in self.TABLES:
            if not tables or _ac in tables:
                for name, form, sep in table:
                    yield name, form, sep

    def test_each_form_has_the_verdict_and_reason_of_its_separated_form(self):
        for name, form, sep in self.forms():
            with self.subTest(name):
                self.assertEqual(verdict(sep), verdict(form), msg=form)

    def test_the_separated_form_of_each_is_denied_with_the_force_delete_rule(self):
        """The oracle is no pair of allows."""
        for name, form, sep in self.forms():
            with self.subTest(name):
                self.assertEqual(("deny", FORCE_DELETE), verdict(sep), msg=sep)

    def test_the_body_after_the_boundary_is_a_statement_of_its_own(self):
        """The statement that starts at the reserved word holds the body
        command and nothing of the conditional."""
        for name, form, _sep in self.forms():
            with self.subTest(name):
                statements = words_of(layout(form)[0])
                self.assertIn(["then", "git", "branch", "-D", "foo"], statements)

    def test_the_boundary_is_one_the_lexer_names(self):
        """The layout splits where the lexer's map names an unseparated
        reserved word, nowhere else (AC-5)."""
        for name, form, _sep in self.forms():
            with self.subTest(name):
                marked = GUARD._MarkedText.plain(form)
                self.assertEqual(
                    [form.rindex("then git branch")], sorted(marked.body_starts)
                )

    def test_each_form_has_a_case_table_row_with_the_reason_of_its_separated_form(self):
        rows = rows_by_command()
        for name, form, sep in self.forms():
            with self.subTest(name):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual("deny", row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual({"rule": verdict(sep)[1]}, row[3])


class TestRegexRightHandSide(unittest.TestCase):
    """AC-1, AC-2 (FR4; TS-7; TM-3, TM-4): after `=~` the right-hand side is one
    word up to the closer; a `]]` inside it is no closer."""

    FORM = "if [[ x =~ (]] then git branch -D foo) ]]; then :; fi"

    def test_a_closer_and_a_reserved_word_inside_the_pattern_make_no_boundary(self):
        """AC-2: nothing is split, and the case table pins the verdict the base
        commit gave (allow)."""
        self.assertEqual(0, boundaries(layout(self.FORM)[0]))
        self.assertEqual(set(), GUARD._MarkedText.plain(self.FORM).body_starts)
        self.assertEqual(("allow", None), verdict(self.FORM))
        row = rows_by_command().get(self.FORM)
        self.assertIsNotNone(row, "no case-table row for " + self.FORM)
        self.assertEqual("allow", row[0])
        self.assertTrue(row[1].startswith(LABEL), row[1][:60])

    def test_the_state_waiting_for_the_right_hand_side_is_not_the_state_waiting_for_the_closer(self):
        """A `]]` that is the first character of the right-hand side belongs to
        the pattern: the closer is the second `]]`."""
        form = "if [[ x =~ ]]|x ]] then git branch -D foo; fi"
        marked = GUARD._MarkedText.plain(form)
        self.assertEqual([form.index("then")], sorted(marked.body_starts))
        self.assertEqual(1, boundaries(layout(form)[0]))

    def test_a_closer_touching_a_parenthesis_of_the_pattern_is_part_of_the_pattern(self):
        form = "if [[ x =~ (a)]] ]] then git branch -D foo; fi"
        marked = GUARD._MarkedText.plain(form)
        self.assertEqual([form.index("then")], sorted(marked.body_starts))

    def test_a_pattern_ending_at_a_closing_parenthesis_leaves_the_closer_a_closer(self):
        form = "if [[ ( x =~ a) ]] then git branch -D foo; fi"
        marked = GUARD._MarkedText.plain(form)
        self.assertEqual([form.index("then")], sorted(marked.body_starts))


class TestCommandPositionRecovery(unittest.TestCase):
    """AC-3 (FR1, FR2; TS-7; TM-1): a reserved word that follows a compound
    command that just ended is read at a command position, whichever way the
    compound command ended and whichever stage of a `case` construct was read
    last."""

    def test_esac_read_at_any_stage_of_a_case_construct_returns_to_command_position(self):
        for form in (
            "if case x in a) ;; esac then if [[ y ]] then git branch -D foo; fi; fi",
            "if case x in a) : ;; esac then if [[ y ]] then git branch -D foo; fi; fi",
            "if case x in a) :;; b) :;; esac then if [[ y ]] then git branch -D foo; fi; fi",
            "if case x in a) : ;& b) : ;; esac then if [[ y ]] then git branch -D foo; fi; fi",
        ):
            with self.subTest(form):
                marked = GUARD._MarkedText.plain(form)
                self.assertEqual([form.rindex("then git")], sorted(marked.body_starts))
                self.assertEqual(
                    ("deny", FORCE_DELETE),
                    verdict(form),
                )

    def test_a_function_name_with_an_equals_sign_starts_a_function_body_at_command_position(self):
        form = "function a=b() { if [[ x ]] then git branch -D foo; fi; }"
        self.assertEqual(
            [form.index("then")], sorted(GUARD._MarkedText.plain(form).body_starts)
        )


class TestUnsettledCloser(unittest.TestCase):
    """AC-4 (FR3; TS-7; TM-1): a `]]` candidate whose closer status the scan
    cannot settle never makes the verdict more permissive, and the rest of its
    statement is still read."""

    def candidates(self, command):
        """Whether the shared closing scan reports an unsettled closer for any
        statement of COMMAND."""
        for words, _lexed, _sep in GUARD.lex_segments(GUARD._MarkedText.plain(command)):
            scan = GUARD._ClosingScan(GUARD._MarkedText.plain(command))
            for tok in words:
                if scan.feed(tok) == GUARD._CLOSER_UNSETTLED:
                    return True
        return False

    def test_the_scan_reports_the_candidate_as_unsettled(self):
        for name, form, _sep in UNSETTLED_FORMS[:2]:
            with self.subTest(name):
                self.assertTrue(self.candidates(form))

    def test_the_verdict_is_the_stricter_of_the_reading_with_and_without_a_boundary(self):
        for name, form, sep in UNSETTLED_FORMS:
            with self.subTest(name):
                want = stricter(verdict(sep), verdict_without_boundary(form))
                self.assertEqual(want, verdict(form), msg=form)

    def test_the_independent_conditional_after_the_candidate_is_still_read(self):
        for name, form, sep in UNSETTLED_FORMS:
            with self.subTest(name):
                self.assertEqual(("deny", FORCE_DELETE), verdict(form), msg=form)
                self.assertEqual(("deny", FORCE_DELETE), verdict(sep), msg=sep)
                self.assertGreaterEqual(boundaries(layout(form)[0]), 1)

    def test_each_form_has_a_case_table_row_with_the_reason_of_its_separated_form(self):
        rows = rows_by_command()
        for name, form, sep in UNSETTLED_FORMS:
            with self.subTest(name):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual("deny", row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual({"rule": verdict(sep)[1]}, row[3])


class TestBoundaryKeepsNoStateOfItsOwn(unittest.TestCase):
    """AC-5 (FR3; TS-5, TS-7): the hook holds no tracker of command position,
    `case` / pattern state or the conditional expression for the boundary; the
    layout reads the offsets the lexer's map names."""

    def test_the_boundary_reader_class_is_gone(self):
        self.assertFalse(hasattr(GUARD, "_DbracketBoundary"))

    def test_the_head_word_table_of_the_boundary_reader_is_gone(self):
        self.assertFalse(hasattr(GUARD, "_DBRACKET_HEAD_WORDS"))

    def test_the_layout_does_not_read_tokens_through_the_closing_scan(self):
        import inspect

        source = inspect.getsource(GUARD._lex_layout)
        self.assertNotIn("_ClosingScan", source)
        self.assertNotIn("_args_json_word_source", source)

    def test_the_lexer_map_carries_the_reserved_word_offsets(self):
        form = "if [[ x ]] then git branch -D foo; fi"
        lex_map = GUARD.lex_shell(form, "shell", False)
        self.assertEqual((form.index("then"),), tuple(lex_map.bodies))

    def test_a_reserved_word_after_a_redirection_is_named_by_no_map(self):
        for form in (
            "if [[ x ]] >/dev/null then git branch -D foo; fi",
            "echo ]] then git branch -D foo",
            "echo [[ x ]] then git branch -D foo",
            "if [[ x ]]; then git branch -D foo; fi",
        ):
            with self.subTest(form):
                self.assertEqual((), tuple(GUARD.lex_shell(form, "shell", False).bodies))

    def test_a_closer_and_a_reserved_word_spelled_with_line_continuations_are_named(self):
        for form in (
            "if [[ x ]\\\n] then git branch -D foo; fi",
            "if [[ x ]] t\\\nhen git branch -D foo; fi",
            "if [[ x ]] \\\nthen git branch -D foo; fi",
        ):
            with self.subTest(form):
                marked = GUARD._MarkedText.plain(form)
                self.assertEqual(1, len(marked.body_starts))
                self.assertEqual(1, boundaries(layout(form)[0]))
                self.assertEqual(("deny", FORCE_DELETE), verdict(form))

    def test_a_boundary_inside_a_substitution_is_read_in_the_chunk_of_the_substitution(self):
        """The body of a substitution is a chunk of its own: the lexer names
        its reserved word in that chunk's map, and the whole command has the
        verdict of the separated form."""
        form = "echo $(if [[ x ]] then git branch -D foo; fi)"
        inner = "if [[ x ]] then git branch -D foo; fi"
        self.assertEqual([inner.index("then")], sorted(GUARD._MarkedText.plain(inner).body_starts))
        self.assertEqual(verdict(separated(form)), verdict(form))
        self.assertEqual(("deny", FORCE_DELETE), verdict(form))

    def test_a_boundary_inside_a_group_is_named(self):
        form = "( ( [[ x ]] ) ) && if [[ y ]] then git branch -D foo; fi"
        self.assertEqual(
            [form.index("then")], sorted(GUARD._MarkedText.plain(form).body_starts)
        )


class TestCaseTableLabels(unittest.TestCase):
    """FR6, A6: the rows this feature adds carry its label and nothing else
    does. The rows of the feature before it keep their own label, which
    another test (tests.test_destructive_guard_args_json) pins to exactly its
    eight rows."""

    def rows(self):
        return [row for row in case_table() if row[1].startswith(LABEL)]

    def test_the_label_is_followed_by_a_colon_as_in_every_other_feature(self):
        rows = self.rows()
        self.assertGreater(len(rows), 0)
        for row in rows:
            with self.subTest(row[1][:60]):
                self.assertTrue(row[1].startswith(LABEL + ": "), row[1][:60])

    def test_each_command_of_this_feature_appears_once_in_the_whole_table(self):
        counts = collections.Counter(row[2] for row in case_table())
        for row in self.rows():
            with self.subTest(row[2][:80]):
                self.assertEqual(1, counts[row[2]])

    def test_every_form_the_tests_above_pin_is_under_the_label(self):
        forms = list(DENY_FORMS) + list(ALLOW_CONTROLS) + list(RM_CONTROLS)
        forms += [form for _name, form in KEPT_CONTROLS]
        by_command = rows_by_command()
        for form in forms:
            with self.subTest(form[:80]):
                self.assertTrue(by_command[form][1].startswith(LABEL))


class TestBoundaryWork(unittest.TestCase):
    """AC-7 (NFR1; TM-6): the boundary reads each token a constant number of
    times, so the work grows with the length of the command and no scan limit
    needs to change. The work is counted in calls, never in time."""

    FORMS = {
        "closed conditionals": lambda n: "if [[ a ]] then :; fi; " * n,
        "one long conditional": lambda n: "[[ " + "a && " * n + "b ]] then :",
        "patterns": lambda n: "[[ x =~ " + "(a|b) " * n + "]] then :",
        "nested bodies": lambda n: "if [[ a ]] then " * n + ":" + "; fi" * n,
        "closers with no opener": lambda n: "]] then " * n,
        "openers with no closer": lambda n: "[[ then " * n,
    }

    def counted(self, command):
        """(calls of the closer scan and the word-source reader, tokens) for
        one pass of the layout over COMMAND."""
        calls = []
        feed = GUARD._ClosingScan.feed
        source = GUARD._args_json_word_source

        def counting_feed(scan, tok):
            calls.append("feed")
            return feed(scan, tok)

        def counting_source(marked, word):
            calls.append("source")
            return source(marked, word)

        with mock.patch.object(GUARD._ClosingScan, "feed", counting_feed), \
                mock.patch.object(GUARD, "_args_json_word_source", counting_source):
            segments, _starts, _operators = layout(command)
        tokens = sum(len(words) for words, _lexed, _sep in segments)
        return len(calls), tokens

    def test_the_calls_per_token_stay_bounded_as_the_command_grows(self):
        for name, build in self.FORMS.items():
            for size in (100, 200, 400):
                with self.subTest(form=name, size=size):
                    calls, tokens = self.counted(build(size))
                    self.assertLessEqual(calls, 4 * tokens + 16)

    def test_doubling_the_command_at_most_doubles_the_calls(self):
        for name, build in self.FORMS.items():
            with self.subTest(form=name):
                small, _ = self.counted(build(200))
                large, _ = self.counted(build(400))
                self.assertLessEqual(large, 2.2 * small + 32)

    def test_the_layout_reads_no_token_through_the_closing_scan(self):
        """task0002 AC-5: the boundary is read from the lexer's map, so the
        layout makes no call of the closer scan or the word-source reader."""
        for name, build in self.FORMS.items():
            with self.subTest(form=name):
                calls, _tokens = self.counted(build(100))
                self.assertEqual(0, calls)

    def test_the_lexer_work_grows_with_the_length_of_the_command(self):
        """task0002 AC-5 (NFR1): the lexer's own work counter, the one the scan
        caps read, at most doubles when the command doubles, also for the
        right-hand sides of `=~`."""
        forms = dict(self.FORMS)
        forms["parenthesised right-hand sides"] = (
            lambda n: "[[ x =~ " + "(a;b) " * n + "]] then :"
        )
        forms["right-hand sides with a bar"] = (
            lambda n: "if [[ x =~ a|b ]] then :; fi; " * n
        )
        for name, build in forms.items():
            with self.subTest(form=name):
                small = GUARD.lex_shell(build(200), "shell", False).work
                large = GUARD.lex_shell(build(400), "shell", False).work
                self.assertLessEqual(large, 2.2 * small + 32)


# --- task0003: conditional operands, regex parentheses and case terminators --
#
# Four decisions of the lexer pass that the review round 2 findings showed did
# not read the form the way Bash does, and the forms the three auto-fix loops of
# that round fixed. `CONT` is a line continuation (a backslash directly
# followed by a newline).
CONT = "\\\n"


def command_names(command):
    """The shaped command name of every statement statements() returns for
    COMMAND."""
    return [
        GUARD.head(shaped)[0]
        for _text, _toks, _lexed, shaped, *_rest in GUARD.statements(command)
    ]


def region_kinds(command):
    """The kinds of the regions the lexer records for COMMAND, in order."""
    return [region.kind for region in GUARD.lex_shell(command, "shell", True).regions]


def body_starts_of(command):
    """The offsets the lexer's map names as unseparated reserved words."""
    return sorted(GUARD._MarkedText.plain(command).body_starts)


def heredoc_body_starts(command):
    """The body start of every here-document operator the lexer records for
    COMMAND (None for an operator that takes no body)."""
    return [op.body_start for op in GUARD.lex_shell(command, "shell", True).heredocs]


# AC-1 (findings c4b811a55fef6d10, 11d5e7f496cd65a2): a `[[` read while a
# conditional expression is open is an ordinary operand. Each entry is (name,
# the unseparated form, the separated form).
OPERAND_BRACKET_FORMS = (
    (
        "a `[[` as the left operand of `=~`",
        "if [[ [[ =~ ]]|x ]] then git branch -D foo; fi",
        "if [[ [[ =~ ]]|x ]]; then git branch -D foo; fi",
    ),
    (
        "a `[[` as the left operand of `=~` after `&&`",
        "if [[ a && [[ =~ ]]|x ]] then git branch -D foo; fi",
        "if [[ a && [[ =~ ]]|x ]]; then git branch -D foo; fi",
    ),
)

# AC-2 (finding 40a5de9cf3507a25): inside the parentheses of a `=~` right-hand
# side a `<` or `>` followed by `(` opens a process substitution at that
# position, whatever character precedes it.
REGEX_PROCSUB_FORMS = (
    "if [[ x =~ (a<<(git branch -D foo)) ]]; then :; fi",
    "if [[ x =~ (<<(git branch -D foo)) ]] then :; fi",
    "[[ x =~ a(<<(git branch -D foo))b ]]",
    "[[ x =~ (a<>(git branch -D foo)) ]]",
    "[[ x =~ (a>>(git branch -D foo)) ]]",
    "[[ x =~ (a><(git branch -D foo)) ]]",
)

# AC-3 (finding 27c6beb77d073d0a): a newline inside the parentheses of a `=~`
# right-hand side starts no pending here-document body.
REGEX_HEREDOC_DENY_FORMS = (
    "cat <<EOF; [[ x =~ (a\nb) ]] || git branch -D foo\nEOF",
    "cat <<EOF; if [[ x =~ (a\nb) ]] then git branch -D foo; fi\nEOF",
)
REGEX_HEREDOC_ALLOW_FORM = "cat <<EOF; [[ x =~ (a\nb) ]] || printf ok\ngit branch -D foo\nEOF"

# AC-4 (finding 8f75f5a85969bc6b): a `case` item terminator is read on the text
# with the line continuations removed. Each entry is (name, the form with the
# continuation); the comparison text is the same form without it.
CASE_TERMINATOR_TAIL = " b) if [[ y ]] then git branch -D foo; fi;; esac"
CASE_TERMINATOR_FORMS = (
    ("`;;` split between its characters", "case x in a) : ;" + CONT + ";" + CASE_TERMINATOR_TAIL),
    ("`;&` split between its characters", "case x in a) : ;" + CONT + "&" + CASE_TERMINATOR_TAIL),
    ("`;;&` split after its second character", "case x in a) : ;;" + CONT + "&" + CASE_TERMINATOR_TAIL),
    ("`;;&` split after its first character", "case x in a) : ;" + CONT + ";&" + CASE_TERMINATOR_TAIL),
    (
        "`;;&` split after each of its first two characters",
        "case x in a) : ;" + CONT + ";" + CONT + "&" + CASE_TERMINATOR_TAIL,
    ),
)

# AC-5: the forms the three auto-fix loops of review round 2 fixed, each with
# the stable_id of its finding. The third element is the reason ID the row
# carries, or None for the reason ID of the separated form.
ROUND2_FORMS = (
    ("9a531a57d5968c21", "if [[ ( case != x && a ) ]] then git branch -D foo; fi", FORCE_DELETE),
    ("9a531a57d5968c21", "if [[ ( a[0 != 1 ) ]] then git branch -D foo; fi # ]", FORCE_DELETE),
    ("68dd45869d171f18", "if [[ =~ ]] then git branch -D foo; fi", FORCE_DELETE),
    ("68dd45869d171f18", "if [[ -a =~ ]] then git branch -D foo; fi", FORCE_DELETE),
    ("68dd45869d171f18", "if [[ x != =~ ]] then rm -rf /srv/valuable; fi", None),
    ("16b2b7d252bcbee1", "if [[ a != @(case x in a) ]] then git branch -D foo; fi", FORCE_DELETE),
    ("16b2b7d252bcbee1", "if [[ a != @( #) ]] then git branch -D foo; fi", FORCE_DELETE),
    ("16b2b7d252bcbee1", "if [[ x == @(a #b) ]] then git branch -D foo; fi", FORCE_DELETE),
    (
        "f7120ff01e5e85ea",
        "case esac in a) :;; (esac) if [[ y ]] then git branch -D foo; fi;; esac",
        FORCE_DELETE,
    ),
    (
        "f7120ff01e5e85ea",
        "case esac in (esac|other) if [[ y ]] then git branch -D foo; fi;; esac",
        FORCE_DELETE,
    ),
    (
        "f7120ff01e5e85ea",
        "case esac in (esac" + CONT + ") if [[ y ]] then git branch -D foo; fi;; esac",
        FORCE_DELETE,
    ),
    ("8300072a2b346c42", "f(" + CONT + ") if [[ x ]] then git branch -D foo; fi; f", FORCE_DELETE),
    ("aa07e4bb80d0d43a", "if [[ x =~ (<(git branch -D foo)) ]]; then :; fi", FORCE_DELETE),
    ("aa07e4bb80d0d43a", "if [[ x =~ (a<(git branch -D foo)) ]]; then :; fi", FORCE_DELETE),
    ("aa07e4bb80d0d43a", "[[ x =~ (a >(git branch -D foo)) ]]", FORCE_DELETE),
    (
        "01a311193bcb2b18",
        'if [[ a && (( "#" =~ (#) ) && y ) ]] then git branch -D foo; fi',
        FORCE_DELETE,
    ),
    # A `-J` is no unary operator: the `=~` after it is the binary operator.
    ("913884ad0440dc26", "if [[ -J =~ ]]|x ]] then git branch -D foo; fi", FORCE_DELETE),
    # An extended-glob prefix and its `(` with a line continuation between them.
    ("874cf1a1505b84f4", "if [[ x == @" + CONT + "(a #b) ]] then git branch -D foo; fi", FORCE_DELETE),
    # `&` CONT `&` is `&&`: the next term starts with no operator pending, so
    # its left operand `=~` is an operand and the second `=~` the operator.
    (
        "05a5fbd564eeeb0a",
        "if [[ a &" + CONT + "& =~ =~ ]]|x ]] then git branch -D foo; fi",
        FORCE_DELETE,
    ),
    # An even number of backslashes leaves the prefix unescaped, with a line
    # continuation between the prefix and its `(`.
    (
        "c47cd1c0983039bd",
        "if [[ x == \\\\@" + CONT + "(a #b) ]] then git branch -D foo; fi",
        FORCE_DELETE,
    ),
    # A process substitution after a line continuation inside an extended-glob
    # pattern of `[[ ]]`.
    ("ded91b6ca911b58c", "[[ x == @(<" + CONT + "(git branch -D foo)) ]]", FORCE_DELETE),
)


class TestOperandBracketIsNoOpener(unittest.TestCase):
    """AC-1 (FR1, FR4; TS-9, TM-1): a `[[` read while a conditional expression
    is open is an ordinary operand: it neither resets the operator state nor
    opens a nested conditional, so the `=~` after it is the binary operator and
    its right-hand side, here beginning with a `]]`, is a regex word."""

    def test_each_form_has_the_verdict_and_reason_of_its_separated_form(self):
        for name, form, sep in OPERAND_BRACKET_FORMS:
            with self.subTest(name):
                self.assertEqual(verdict(sep), verdict(form), msg=form)

    def test_the_separated_form_of_each_is_denied_with_the_force_delete_rule(self):
        """The oracle is no pair of allows."""
        for name, form, sep in OPERAND_BRACKET_FORMS:
            with self.subTest(name):
                self.assertEqual(("deny", FORCE_DELETE), verdict(sep), msg=sep)

    def test_the_lexer_names_the_reserved_word_after_the_real_closer(self):
        for name, form, _sep in OPERAND_BRACKET_FORMS:
            with self.subTest(name):
                self.assertEqual([form.index("then")], body_starts_of(form))
                self.assertEqual(1, boundaries(layout(form)[0]))

    def test_the_body_after_the_boundary_is_a_statement_of_its_own(self):
        """AC-1: statements() on `if [[ [[ =~ ]]|x ]] then printf ok; fi`
        returns a statement whose shaped command name is `printf`."""
        for form in (
            "if [[ [[ =~ ]]|x ]] then printf ok; fi",
            "if [[ a && [[ =~ ]]|x ]] then printf ok; fi",
        ):
            with self.subTest(form):
                self.assertIn("printf", command_names(form))

    def test_a_bracket_pair_that_is_a_real_conditional_still_closes_at_its_closer(self):
        """The operand `[[` changes nothing for the ordinary reading: a
        conditional whose right-hand side is a plain word closes at its first
        `]]`."""
        form = "if [[ [[ == x ]] then git branch -D foo; fi"
        self.assertEqual([form.index("then")], body_starts_of(form))
        self.assertEqual(("deny", FORCE_DELETE), verdict(form))

    def test_each_form_is_pinned_by_a_deny_row_with_the_force_delete_rule(self):
        rows = rows_by_command()
        for name, form, _sep in OPERAND_BRACKET_FORMS:
            with self.subTest(name):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual("deny", row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual({"rule": FORCE_DELETE}, row[3])


class TestProcessSubstitutionInRegexParentheses(unittest.TestCase):
    """AC-2 (FR1, FR4; TS-9, TM-1): inside the parentheses of a `=~` right-hand
    side, a `<` or `>` followed by `(` opens a process substitution at that
    position whatever character precedes it, and the substitution body is
    checked as an independent command; a `<` or `>` not followed by `(` stays a
    pattern character."""

    def test_each_form_is_denied_with_the_force_delete_rule(self):
        for form in REGEX_PROCSUB_FORMS:
            with self.subTest(form):
                self.assertEqual(("deny", FORCE_DELETE), verdict(form))

    def test_the_region_starts_at_the_angle_bracket_that_opens_the_substitution(self):
        for form in REGEX_PROCSUB_FORMS:
            with self.subTest(form):
                regions = [
                    region
                    for region in GUARD.lex_shell(form, "shell", True).regions
                    if region.kind == "process-substitution"
                ]
                self.assertEqual(1, len(regions))
                self.assertEqual(form.index("(git branch") - 1, regions[0].start)
                self.assertEqual(form.index("foo)") + len("foo)"), regions[0].end)

    def test_an_angle_bracket_that_is_not_followed_by_a_parenthesis_is_a_pattern_character(self):
        """AC-2: statements() on `if [[ x =~ (a<b) ]] then printf ok; fi`
        returns a statement whose shaped command name is `printf` and the
        lexer records no process-substitution region for the command."""
        for form in (
            "if [[ x =~ (a<b) ]] then printf ok; fi",
            "if [[ x =~ (a>b) ]] then printf ok; fi",
            "if [[ x =~ (a<<b) ]] then printf ok; fi",
            "if [[ x =~ (a<>b) ]] then printf ok; fi",
        ):
            with self.subTest(form):
                self.assertIn("printf", command_names(form))
                self.assertNotIn("process-substitution", region_kinds(form))
                self.assertEqual([form.index("then")], body_starts_of(form))

    def test_the_two_angle_brackets_before_a_parenthesis_make_one_substitution(self):
        """The `<` before the opening one is a pattern character, never the
        operator of a here-document."""
        form = "[[ x =~ (a<<(git branch -D foo)) ]]"
        lex_map = GUARD.lex_shell(form, "shell", True)
        self.assertEqual((), tuple(lex_map.heredocs))

    def test_each_form_is_pinned_by_a_deny_row_with_the_force_delete_rule(self):
        rows = rows_by_command()
        for form in REGEX_PROCSUB_FORMS:
            with self.subTest(form):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual("deny", row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual({"rule": FORCE_DELETE}, row[3])


class TestHeredocBodyAfterRegexParentheses(unittest.TestCase):
    """AC-3 (FR3; TS-9, TM-2): a newline inside the parentheses of a `=~`
    right-hand side starts no pending here-document body: the bodies start at
    the first newline that would start them once the parentheses have closed,
    which is where Bash starts them, and every reader that places them reads
    that position."""

    def test_each_deny_form_is_denied_with_the_force_delete_rule(self):
        for form in REGEX_HEREDOC_DENY_FORMS:
            with self.subTest(form):
                self.assertEqual(("deny", FORCE_DELETE), verdict(form))

    def test_the_form_whose_command_is_in_the_body_stays_allow(self):
        self.assertEqual(("allow", None), verdict(REGEX_HEREDOC_ALLOW_FORM))

    def test_the_body_starts_at_the_line_after_the_one_the_parentheses_close_on(self):
        """AC-3: for the first form the body the lexer records for `EOF`
        starts at the beginning of the line after the line on which the regex
        parentheses close."""
        form = REGEX_HEREDOC_DENY_FORMS[0]
        self.assertEqual([form.index("\nEOF") + 1], heredoc_body_starts(form))

    def test_the_body_of_the_allow_form_starts_after_the_line_the_parentheses_close_on(self):
        form = REGEX_HEREDOC_ALLOW_FORM
        self.assertEqual([form.index("git branch -D foo")], heredoc_body_starts(form))

    def test_a_regex_that_spans_three_lines_starts_the_body_after_the_last_of_them(self):
        form = "cat <<EOF; [[ x =~ (a\nb\nc) ]] || printf ok\nbody\nEOF"
        self.assertEqual([form.index("body")], heredoc_body_starts(form))

    def test_every_pending_operator_takes_its_body_from_the_same_start(self):
        form = "cat <<A; [[ x =~ (a\nb) ]]; cat <<B\nbodyA\nA\nbodyB\nB"
        self.assertEqual(
            [form.index("bodyA"), form.index("bodyB")], heredoc_body_starts(form)
        )

    def test_a_regex_closed_on_the_line_of_the_operator_changes_nothing(self):
        form = "cat <<EOF; [[ x =~ (a) ]]\nbody\nEOF"
        self.assertEqual([form.index("body")], heredoc_body_starts(form))

    def test_a_regex_closed_at_the_end_of_its_line_starts_the_body_on_the_next_line(self):
        form = "cat <<EOF; [[ x =~ (a\nb)\nbody\nEOF"
        self.assertEqual([form.index("body")], heredoc_body_starts(form))

    def test_the_heredoc_stripping_cuts_the_body_from_the_same_start(self):
        """The stripping is built on the lexer's map: the command that sits on
        the line the parentheses close on stays in the stripped text, and the
        body of the allow form is cut."""
        stripped, records = GUARD.strip_heredocs(REGEX_HEREDOC_DENY_FORMS[0])
        self.assertIn("git branch -D foo", stripped)
        self.assertEqual([""], [record.body for record in records])
        stripped, records = GUARD.strip_heredocs(REGEX_HEREDOC_ALLOW_FORM)
        self.assertNotIn("git branch -D foo", stripped)
        self.assertEqual(["git branch -D foo\n"], [record.body for record in records])

    def test_each_form_is_pinned_by_a_row(self):
        rows = rows_by_command()
        for form in REGEX_HEREDOC_DENY_FORMS:
            with self.subTest(form):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual("deny", row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual({"rule": FORCE_DELETE}, row[3])
        row = rows.get(REGEX_HEREDOC_ALLOW_FORM)
        self.assertIsNotNone(row, "no case-table row for " + REGEX_HEREDOC_ALLOW_FORM)
        self.assertEqual("allow", row[0])
        self.assertTrue(row[1].startswith(LABEL), row[1][:60])


class TestCaseTerminatorWithLineContinuation(unittest.TestCase):
    """AC-4 (FR1, FR3; TS-9, TM-1): a `case` item terminator (`;;`, `;&`,
    `;;&`) is recognized on the text with the line continuations removed, so
    the lexer pass and the shared layout start reading the next item from the
    same position, the `case` state carried across statements is the one Bash
    uses, and a `]] then` in that item makes the boundary."""

    def test_each_form_has_the_verdict_and_reason_of_the_same_text_without_the_continuation(self):
        for name, form in CASE_TERMINATOR_FORMS:
            with self.subTest(name):
                plain = form.replace(CONT, "")
                self.assertNotEqual(plain, form)
                self.assertEqual(verdict(plain), verdict(form), msg=form)

    def test_the_text_without_the_continuation_is_denied_with_the_force_delete_rule(self):
        """The oracle is no pair of allows."""
        for name, form in CASE_TERMINATOR_FORMS:
            with self.subTest(name):
                self.assertEqual(
                    ("deny", FORCE_DELETE), verdict(form.replace(CONT, "")), msg=form
                )

    def test_each_form_is_denied_with_the_force_delete_rule(self):
        for name, form in CASE_TERMINATOR_FORMS:
            with self.subTest(name):
                self.assertEqual(("deny", FORCE_DELETE), verdict(form), msg=form)

    def test_the_lexer_names_the_reserved_word_of_the_second_item(self):
        for name, form in CASE_TERMINATOR_FORMS:
            with self.subTest(name):
                self.assertEqual([form.rindex("then git")], body_starts_of(form))
                self.assertEqual(1, boundaries(layout(form)[0]))

    def test_the_body_of_the_second_item_is_a_statement_of_its_own(self):
        """AC-4: statements() on the `;;` form with `printf ok` in place of
        `git branch -D foo` returns a statement whose shaped command name is
        `printf`."""
        for name, form in CASE_TERMINATOR_FORMS:
            with self.subTest(name):
                self.assertIn(
                    "printf", command_names(form.replace("git branch -D foo", "printf ok"))
                )

    def test_a_terminator_split_by_a_continuation_is_one_terminator_for_a_pending_heredoc(self):
        """A continuation that ends the line a here-document operator waits on
        is no line start for its body: the terminator is read across it and the
        body starts at the next real line."""
        form = "case x in a) cat <<EOF ;" + CONT + "; b) :;; esac\nbody\nEOF"
        self.assertEqual([form.index("body")], heredoc_body_starts(form))

    def test_a_semicolon_before_a_continuation_that_is_no_terminator_is_unchanged(self):
        """A `;` that a continuation separates from a character that is no
        terminator character ends the command alone."""
        form = "case x in a) : ;" + CONT + " b) if [[ y ]] then git branch -D foo; fi;; esac"
        self.assertEqual(verdict(form.replace(CONT, "")), verdict(form), msg=form)

    def test_each_form_is_pinned_by_a_deny_row_with_the_force_delete_rule(self):
        rows = rows_by_command()
        for name, form in CASE_TERMINATOR_FORMS:
            with self.subTest(name):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual("deny", row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertEqual({"rule": FORCE_DELETE}, row[3])


class TestRound2AutoFixForms(unittest.TestCase):
    """AC-5 (FR6, FR7; TS-9): the forms the auto-fix loops of review round 2
    fixed are pinned by a case-table deny row whose label starts with the
    feature label and holds the stable_id of the finding."""

    def reason_of(self, form, rule):
        if rule is not None:
            return rule
        decision, got = verdict(separated(form))
        self.assertEqual("deny", decision, msg=form)
        return got

    def test_the_hook_denies_each_form_with_the_reason_of_its_row(self):
        for stable_id, form, rule in ROUND2_FORMS:
            with self.subTest(stable_id=stable_id, form=form[:60]):
                self.assertEqual(
                    ("deny", self.reason_of(form, rule)), verdict(form), msg=form
                )

    def test_each_form_is_pinned_by_a_deny_row_that_names_its_finding(self):
        rows = rows_by_command()
        for stable_id, form, rule in ROUND2_FORMS:
            with self.subTest(stable_id=stable_id, form=form[:60]):
                row = rows.get(form)
                self.assertIsNotNone(row, "no case-table row for " + form)
                self.assertEqual("deny", row[0])
                self.assertTrue(row[1].startswith(LABEL), row[1][:60])
                self.assertIn(stable_id, row[1])
                self.assertEqual({"rule": self.reason_of(form, rule)}, row[3])

    def test_every_finding_of_the_round_has_a_row(self):
        named = {stable_id for stable_id, _form, _rule in ROUND2_FORMS}
        for stable_id in (
            "9a531a57d5968c21", "68dd45869d171f18", "16b2b7d252bcbee1",
            "f7120ff01e5e85ea", "8300072a2b346c42", "aa07e4bb80d0d43a",
            "01a311193bcb2b18", "913884ad0440dc26", "874cf1a1505b84f4",
            "05a5fbd564eeeb0a", "c47cd1c0983039bd", "ded91b6ca911b58c",
        ):
            with self.subTest(stable_id):
                self.assertIn(stable_id, named)
                self.assertTrue(
                    any(stable_id in row[1] for row in case_table()),
                    "no case-table row names " + stable_id,
                )

class TestTask0003Work(unittest.TestCase):
    """AC-6 (NFR1; TS-5, TM-6): the four decisions stay inside the one pass,
    with constant work per character or token, so the lexer's own work counter
    (the one the scan caps read) at most doubles when the command doubles. The
    work is counted, never timed."""

    FORMS = {
        "operand brackets": lambda n: "[[ " + "[[ =~ ]]|x && " * n + "a ]]",
        "process substitutions in regex parentheses": lambda n: (
            "[[ x =~ (" + "a<<(:)" * n + ") ]]"
        ),
        "newlines in regex parentheses with a pending operator": lambda n: (
            "cat <<EOF; [[ x =~ (" + "a\n" * n + ") ]]\nbody\nEOF"
        ),
        "case terminators split by a continuation": lambda n: (
            "case x in " + ("a) : ;" + CONT + "; ") * n + "esac"
        ),
        "a semicolon followed by many continuations": lambda n: ";" + CONT * n + ";",
        "a semicolon followed by continuations, then more": lambda n: (
            (";" + CONT * 3 + " x ") * n
        ),
    }

    def work(self, command):
        return GUARD.lex_shell(command, "shell", True).work

    def test_doubling_the_command_at_most_doubles_the_lexer_work(self):
        for name, build in self.FORMS.items():
            with self.subTest(form=name):
                small = self.work(build(200))
                large = self.work(build(400))
                self.assertLessEqual(large, 2.2 * small + 32)

    def test_the_lexer_work_stays_within_a_constant_per_character(self):
        for name, build in self.FORMS.items():
            with self.subTest(form=name):
                command = build(400)
                self.assertLessEqual(self.work(command), 8 * len(command) + 64)


class TestTask0003Rows(unittest.TestCase):
    """AC-6 (FR7; A5, A6): the rows this task adds carry the feature label,
    each command once in the table, every deny or ask row with its reason ID."""

    FORMS = (
        [form for _name, form, _sep in OPERAND_BRACKET_FORMS]
        + list(REGEX_PROCSUB_FORMS)
        + list(REGEX_HEREDOC_DENY_FORMS)
        + [REGEX_HEREDOC_ALLOW_FORM]
        + [form for _name, form in CASE_TERMINATOR_FORMS]
        + [form for _id, form, _rule in ROUND2_FORMS]
    )

    def test_every_form_has_exactly_one_row_under_the_label(self):
        counts = collections.Counter(row[2] for row in case_table())
        by_command = rows_by_command()
        for form in self.FORMS:
            with self.subTest(form[:70]):
                self.assertEqual(1, counts[form])
                self.assertTrue(by_command[form][1].startswith(LABEL + ": "))
                self.assertFalse(
                    by_command[form][1].startswith("dbracket-was-open-close-scan")
                )

    def test_every_deny_row_of_the_label_carries_a_reason_id(self):
        for row in case_table():
            if row[1].startswith(LABEL) and row[0] in ("deny", "ask"):
                with self.subTest(row[1][:60]):
                    self.assertEqual(4, len(row))
                    self.assertTrue(row[3].get("rule"))


class TestStandardLibraryOnly(unittest.TestCase):
    """NFR2: the hook and this module import standard-library modules only."""

    def imported(self, path):
        import ast

        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names.add((node.module or "").split(".")[0])
        return names

    def test_the_hook_and_this_module_import_only_the_standard_library(self):
        standard = set(sys.stdlib_module_names)
        for path in (HOOK, os.path.abspath(__file__)):
            with self.subTest(os.path.basename(path)):
                self.assertEqual(set(), self.imported(path) - standard)


if __name__ == "__main__":
    unittest.main()
