"""Tests for feature "paren-unseparated-then-body"
(feature-docs/paren-unseparated-then-body/tasks/task0001.md): destructive-guard
reads the word after a bare `then` / `do` / `else` / `elif` that directly
follows the closer of a command-position subshell `( ... )` or of an
arithmetic command `(( ... ))` as a command position, so the body command gets
the decision and rule ID of the form with `;` written before the reserved word.

The deciding mechanism, from the lexer pass down:

- the lexer pass records a body boundary, the offset of such a reserved word
  with the kind of closer before it, in the one record of the map
  (`LexMap.boundaries`), which it shares with the closer `]]`
  (dbracket-unseparated-then-body); `LexMap.body_bounds` and `LexMap.bodies`
  are the views of the two kinds;
- `_MarkedText` carries the boundaries as offsets of its text
  (`body_bounds`) and of its source (`source_bounds`);
- `_lex_layout()` turns them into statement ends -- with the empty string as
  the separator -- on the lexed path and on the parse-failure path, and cuts
  the one tokenizer token a masked arithmetic word fuses with the reserved
  word (`((1))then`) into two;
- the statement readers take the statements from the layout only.

Forms in FORMS carry a marker (BOUND) at every offset the lexer must record
as a body boundary; the marker is removed before the text is read. The pairs
in PAIRS are written out by hand: a form and its semicolon form.

The hook runs as a subprocess with PreToolUse JSON on standard input, with
HOME and PATH supplied by the test and CLAUDE_BATCH absent. The function-level
checks load the hook as a module with bytecode writing off. Only the standard
library is used.

Covers task0001 Acceptance Criteria:

- AC-1 (FR1, FR2, FR3, NFR3): TestBoundaryRecord.
- AC-2 (FR1, NFR3): TestLayoutEquivalence, TestReaderEquivalence.
- AC-3 (FR1, FR2, FR4): TestCaseTable, TestVerdicts.
- AC-4 (FR3, FR5): TestCaseTable, TestVerdicts.
- AC-5 (NFR1, NFR2): TestCaseTable.
- AC-7 (NFR5): TestLinearWork.

Covers task0002 Acceptance Criteria (one record after the merge from main):

- AC-1: TestBoundaryRecord (restart tests), TestOneRecord.
- AC-2 (FR1, FR3, NFR3): TestOneRecord.
- AC-3 (TM-1): TestMixedForms.
- AC-4: the split reserved word in MORE_FORMS and PAIRS.
- AC-5 (FR4, FR5): TestCaseTable.
"""

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = REPO_ROOT / "em-workflow" / "hooks"
GUARD_PATH = HOOKS_DIR / "destructive-guard.py"
CASES_PATH = HOOKS_DIR / "tests" / "destructive-guard-cases.json"

FEATURE = "paren-unseparated-then-body"
LABEL_PREFIX = FEATURE + " TS-"

# The rows of the case table that existed before this feature: their number
# and the digest of their JSON form, computed at the task base. They are still
# the unchanged prefix of the table, and the feature's rows stand behind them,
# after any rows that came in from main.
PRE_EXISTING_CASE_COUNT = 2247
PRE_EXISTING_CASES_DIGEST = (
    "cdc7c59ba067c8b2b1fc113c4d4b1b4be397842a6b96e1ac5c149a11348d29b2"
)

FIXED_HOME = "/home/paren-body-test-home"
NO_GIO_PATH = ""
REASON_ID = re.compile(r"^\[destructive-guard/([\w-]+)\]")

# The offset of a body boundary in a FORMS entry.
BOUND = "¦"


def load_hook():
    """A hook module of its own, loaded with bytecode writing off."""
    spec = importlib.util.spec_from_file_location(
        "destructive_guard_paren_body_under_test", GUARD_PATH
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


H = load_hook()


def split_marks(form):
    """(text, offsets): FORM with every BOUND removed, and the offsets of the
    text where the markers stood."""
    offsets = []
    out = []
    size = 0
    for piece in form.split(BOUND):
        if out:
            offsets.append(size)
        out.append(piece)
        size += len(piece)
    return "".join(out), offsets


def run_guard(command):
    env = {"HOME": FIXED_HOME, "PATH": NO_GIO_PATH, "PYTHONDONTWRITEBYTECODE": "1"}
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    return subprocess.run(
        [sys.executable, str(GUARD_PATH)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )


def verdict(command):
    """(decision, reason id) of the hook for COMMAND; a hook that prints
    nothing allows."""
    proc = run_guard(command)
    assert proc.returncode == 0, proc.stderr
    if not proc.stdout.strip():
        return ("allow", None)
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    match = REASON_ID.match(out.get("permissionDecisionReason", ""))
    return (out["permissionDecision"], match.group(1) if match else None)


def clear_lex_cache():
    H._LEX_CACHE.clear()


def marked_text(chunk):
    """CHUNK with its top-level substitutions marked, the way statements()
    marks them."""
    spans, parent_of = H.scan_structure(chunk, mode="shell", honor_single_quotes=False)[:2]
    return H._mark_substitutions(chunk, H._top_level_spans(spans, parent_of), 0)


# --- The forms: scenario id -> a form with BOUND at every expected boundary ---

# Rows of the case table, and the payload texts of the rows whose command is a
# receiver of one (TS-11, TS-31, TS-32, TS-34). The key is the scenario id.
FORMS = {
    "TS-1": "if (( 1 )) " + BOUND + "then git branch -D foo; fi",
    "TS-2": "if ( true ) " + BOUND + "then git branch -D foo; fi",
    "TS-3": "while (( 1 )) " + BOUND + "do git branch -D foo; done",
    "TS-4": "until ( false ) " + BOUND + "do rm -rf /home/user/valuable; done",
    "TS-5": "if true; then ( true ) " + BOUND + "else git branch -D foo; fi",
    "TS-6": (
        "if true; then (( 0 )) " + BOUND + "elif ( true ) " + BOUND
        + "then git branch -D foo; fi"
    ),
    "TS-7": "if (true)" + BOUND + "then git branch -D foo; fi",
    "TS-8": "if ((1))" + BOUND + "then git branch -D foo; fi",
    "TS-9": "if ( ( true ) ) " + BOUND + "then git branch -D foo; fi",
    "TS-10": "for (( i=0; i<1; i++ )) " + BOUND + "do git branch -D foo; done",
    "TS-11": "if ( true ) " + BOUND + "then git branch -D foo; fi",
    "TS-17": "if ( true ) " + BOUND + "then echo ok; fi",
    "TS-18": "if ( (( 1 )) ) " + BOUND + "then git branch -D foo; fi",
    "TS-19": "while ( true ) " + BOUND + "do git branch -D foo; done",
    "TS-20": "until (( 0 )) " + BOUND + "do git branch -D foo; done",
    "TS-21": "if true; then (( 0 )) " + BOUND + "else git branch -D foo; fi",
    "TS-22": "if false; then ( true ) " + BOUND + "elif git branch -D foo; then :; fi",
    "TS-24": "true; if ( true ) " + BOUND + "then git branch -D foo; fi",
    "TS-25": "true && if (( 1 )) " + BOUND + "then git branch -D foo; fi",
    "TS-26": "true\nwhile ( true ) " + BOUND + "do git branch -D foo; done",
    "TS-27": "if true; then if (( 1 )) " + BOUND + "then git branch -D foo; fi; fi",
    "TS-28": "( if ( true ) " + BOUND + "then git branch -D foo; fi )",
    "TS-29": "{ if ( true ) " + BOUND + "then git branch -D foo; fi; }",
    "TS-30": "echo $( if ( true ) " + BOUND + "then git branch -D foo; fi )",
    "TS-31": "if (( 1 )) " + BOUND + "then git branch -D foo; fi",
    "TS-32": "if ( true ) " + BOUND + "then git branch -D foo; fi",
    "TS-33": "if ( true ) " + BOUND + "then bash <<'EOF'\ngit branch -D foo\nEOF\nfi",
    "TS-34": "if ( true ) " + BOUND + "then git branch -D example; fi",
    "TS-35": 'if ( true ) ' + BOUND + 'then git branch -D foo; fi\necho "unterminated',
    "TS-36": "if ( true ) " + BOUND + "then echo ok; fi; git branch -D foo",
    "TS-45": "if ( true ) " + BOUND + "then cat <<'EOF'\ngit branch -D foo\nEOF\nfi",
}

# Forms the lexer records no boundary in (the rows of the case table whose
# commands hold a reserved word that is no body boundary).
EMPTY_FORMS = {
    "TS-12": "echo ')' then git branch -D foo",
    "TS-13": "echo \\) then git branch -D foo",
    "TS-14": "cat <(true) then git branch -D foo",
    "TS-15": "echo $(true) then git branch -D foo",
    "TS-16": "echo then git branch -D foo",
    "TS-37": "if { true; } then git branch -D foo; fi",
    "TS-38": "cat >(true) then git branch -D foo",
    "TS-39": "a=( x ) then git branch -D foo",
    "TS-40": "case x in a) then echo ok;; esac",
    "TS-41": "echo ( true ) then git branch -D foo",
    "TS-42": "echo $(( 1 )) then git branch -D foo",
    "TS-43": "if ( true ) 'then' git branch -D foo; fi",
    "TS-44": "if ( true ) \\then git branch -D foo; fi",
}

# More forms of the boundary definition. The first group holds a boundary, the
# second none.
MORE_FORMS = {
    "continued": "if ((1))\\\n" + BOUND + "then git branch -D foo; fi",
    "redirection-between": "if ( true ) >/dev/null " + BOUND + "then echo ok; fi",
    "descriptor-redirection-between": "if ( true ) 2>/dev/null " + BOUND + "then echo ok; fi",
    "blanks-and-tabs": "if ( true )\t \t" + BOUND + "then git branch -D foo; fi",
    "fused-arithmetic": "if ((1))" + BOUND + "then git branch -D foo; fi",
    "two-fused": "if ((1))" + BOUND + "then((1))" + BOUND + "then :; fi",
    "arithmetic-after-bang": "if !((1))" + BOUND + "then git branch -D foo; fi",
    "nested-group-and-arithmetic": "if ( ( (( 1 )) ) ) " + BOUND + "then :; fi",
    "pair-reread-at-command-position": "if ((true) ) " + BOUND + "then :; fi",
    "after-case-body": "case x in a) if ( true ) " + BOUND + "then :; fi ;; esac",
    "else-after-arithmetic-in-group": "if true; then ( (( 0 )) ) " + BOUND + "else :; fi",
    "while-in-cmdsub-in-arithmetic-reread": (
        "x=$(( $(if ( true ) " + BOUND + "then :; fi) | cat ) )"
    ),
    "arithmetic-command-reread-twice": (
        "if (( $(if ( true ) " + BOUND + "then :; fi) ) ) " + BOUND + "then :; fi"
    ),
    "second-reserved-word-after-body": (
        "if ( true ) " + BOUND + "then ( true ) " + BOUND + "else :; fi"
    ),
    "word-split-by-continuation": (
        "if (true) " + BOUND + "th\\\nen git branch -D foo; fi"
    ),
}
MORE_EMPTY_FORMS = {
    "after-semicolon": "if ( true ); then echo ok; fi",
    "after-newline": "if ( true )\nthen echo ok; fi",
    "after-and": "( true ) && then",
    "fi-closer": "if true; then :; fi then echo ok",
    "done-closer": "while true; do :; done do echo ok",
    "esac-closer": "case x in a) :;; esac then echo ok",
    "brace-closer": "{ :; } then echo ok",
    "dbracket-closer": "[[ x ]] then echo ok",
    "for-name": "for x do echo ok; done",
    "select-name": "select x do echo ok; done",
    "array-assignment": "a=( x ) then echo ok",
    "group-in-dbracket": "[[ ( a ) then echo ok",
    "group-after-command-word": "echo ( true ) then echo ok",
    "redirection-then-word-after-target": "if ( true ) >/dev/null echo then echo ok; fi",
    "reserved-fi-after-group": "if ( true ) fi",
    "reserved-brace-after-group": "( true ) { :; }",
    "for-header-reread-as-groups": "for ((true) ) do :; done",
    "arithmetic-expansion-closer": "echo $(( 1 )) do echo ok",
    "command-substitution-closer": "echo $( true ) do echo ok",
    "quoted-paren": "echo \"(\" ) then echo ok",
}


# --- Forms that hold both kinds of closer (task0002 M-1 to M-4) -----------------

PAREN, DBRACKET = "paren", "]]"

# id: (form with BOUND, the kind of closer before each BOUND in order, the
# semicolon form written out).
MIXED = {
    "M-1": (
        "if [[ x ]] " + BOUND + "then if ( true ) " + BOUND
        + "then git branch -D foo; fi; fi",
        (DBRACKET, PAREN),
        "if [[ x ]] ;then if ( true ) ;then git branch -D foo; fi; fi",
    ),
    "M-2": (
        "if ( true ) " + BOUND + "then if [[ x ]] " + BOUND
        + "then git branch -D foo; fi; fi",
        (PAREN, DBRACKET),
        "if ( true ) ;then if [[ x ]] ;then git branch -D foo; fi; fi",
    ),
    "M-3": (
        "if [[ x ]] " + BOUND + "then (( 0 )) " + BOUND
        + "else git branch -D foo; fi",
        (DBRACKET, PAREN),
        "if [[ x ]] ;then (( 0 )) ;else git branch -D foo; fi",
    ),
    "M-4": (
        "if ((1))" + BOUND + "then [[ x ]] " + BOUND + "else git branch -D foo; fi",
        (PAREN, DBRACKET),
        "if ((1));then [[ x ]] ;else git branch -D foo; fi",
    ),
}

# A span that is read again, with one closer of either kind inside.
RESUMED = {
    PAREN: MORE_FORMS["while-in-cmdsub-in-arithmetic-reread"],
    DBRACKET: "x=$(( $(if [[ x ]] " + BOUND + "then :; fi) | cat ) )",
}


def record_of(form, kinds):
    """(text, record): the marked FORM without its markers, and the entries
    the lexer must record for it."""
    text, offsets = split_marks(form)
    assert len(offsets) == len(kinds)
    return text, list(zip(offsets, kinds))


def of_kind(record, kind):
    return [at for at, entry_kind in record if entry_kind == kind]


def whole_text_restart_result(text):
    settled = set()
    reparen = set()
    while True:
        result = H._lex_pass(
            text, "shell", settled, reparen, None, 1 << 60, whole_restart=True
        )
        if result.status == "done":
            return result
        settled.update(result.settle)
        reparen.update(result.reparen)


class TestBoundaryRecord(unittest.TestCase):
    """AC-1 (FR1, FR2, FR3, NFR3): the lexer map's body boundary field."""

    def setUp(self):
        clear_lex_cache()
        self.addCleanup(clear_lex_cache)

    def test_each_form_lists_the_offsets_of_the_reserved_words_after_a_qualifying_closer(self):
        for name, form in {**FORMS, **MORE_FORMS}.items():
            text, offsets = split_marks(form)
            with self.subTest(form=name):
                self.assertEqual(list(H.lex_shell(text).body_bounds), offsets)

    def test_each_marker_stands_at_a_reserved_word(self):
        for name, form in {**FORMS, **MORE_FORMS}.items():
            text, offsets = split_marks(form)
            for at in offsets:
                with self.subTest(form=name, at=at):
                    self.assertRegex(
                    text[at:].replace("\\\n", ""), r"^(?:then|else|elif|do)\b"
                )

    def test_a_form_without_a_qualifying_closer_lists_none(self):
        for name, text in {**EMPTY_FORMS, **MORE_EMPTY_FORMS}.items():
            with self.subTest(form=name):
                self.assertEqual(list(H.lex_shell(text).body_bounds), [])

    def test_the_boundaries_are_ascending_offsets_of_the_text_read(self):
        text, offsets = split_marks(FORMS["TS-6"])
        got = list(H.lex_shell(text).body_bounds)
        self.assertEqual(got, sorted(got))
        self.assertEqual(len(got), 2)
        self.assertTrue(all(0 <= at < len(text) for at in got))

    def test_a_cached_map_and_a_fresh_map_carry_the_same_field(self):
        for name, form in {**FORMS, **MORE_FORMS}.items():
            text, _offsets = split_marks(form)
            with self.subTest(form=name):
                clear_lex_cache()
                fresh = H.lex_shell(text)
                cached = H.lex_shell(text)
                self.assertIs(cached, fresh)
                self.assertEqual(list(cached.body_bounds), list(fresh.body_bounds))
                clear_lex_cache()
                again = H.lex_shell(text)
                self.assertIsNot(again, fresh)
                self.assertEqual(list(again.body_bounds), list(fresh.body_bounds))
                self.assertEqual(again.as_tuple(), fresh.as_tuple())

    def test_the_field_is_part_of_what_the_tuple_form_compares(self):
        with_bounds = H.LexMap([], [], [], [], None, 0, 0, boundaries=((7, PAREN),))
        without = H.LexMap([], [], [], [], None, 0, 0)
        self.assertEqual(list(without.body_bounds), [])
        self.assertNotEqual(with_bounds.as_tuple(), without.as_tuple())
        self.assertEqual(
            with_bounds.as_tuple(),
            H.LexMap([], [], [], [], None, 0, 0, boundaries=[(7, PAREN)]).as_tuple(),
        )

    def test_the_collection_is_restored_by_a_resume_like_every_other_pass_collection(self):
        self.assertIn("boundaries", H._LexResumeSnapshot.COLLECTIONS)
        self.assertIn("boundaries", H._LexPassState.__slots__)

    def test_a_resume_leaves_no_entry_of_the_abandoned_reading(self):
        # `$((` closes without an adjacent `))`: the span is read again as a
        # command substitution that starts with a group. The `then` inside it
        # is recorded by the reading that stays, once.
        text, offsets = split_marks(MORE_FORMS["while-in-cmdsub-in-arithmetic-reread"])
        self.assertEqual(len(offsets), 1)
        lexmap = H.lex_shell(text)
        self.assertEqual(list(lexmap.body_bounds), offsets)
        self.assertEqual(lexmap.rounds, 1)

    def test_a_restarted_pass_leaves_no_entry_of_the_abandoned_pass(self):
        # An unclosed `${` ends the first pass to be settled and the text is
        # read again from the start.
        form = "if ( true ) " + BOUND + "then :; fi; echo ${x"
        text, offsets = split_marks(form)
        lexmap = H.lex_shell(text)
        self.assertGreater(lexmap.rounds, 1)
        self.assertEqual(list(lexmap.body_bounds), offsets)

    def test_the_whole_text_restart_reading_gives_the_same_boundaries(self):
        for form in (
            MORE_FORMS["while-in-cmdsub-in-arithmetic-reread"],
            MORE_FORMS["arithmetic-command-reread-twice"],
            MORE_FORMS["pair-reread-at-command-position"],
        ):
            text, offsets = split_marks(form)
            with self.subTest(form=form):
                result = whole_text_restart_result(text)
                self.assertEqual(
                    list(result.boundaries), [(at, PAREN) for at in offsets]
                )

    def test_a_group_opened_at_a_non_command_position_records_none_inside_a_pair(self):
        # Two parentheses of a `((` that stood at a `for` header are no
        # command-position subshell, and neither is the second of them.
        text = "for ((true) ) do :; done"
        self.assertEqual(list(H.lex_shell(text).body_bounds), [])


class TestOneRecord(unittest.TestCase):
    """task0002 AC-1, AC-2 (FR1, FR3, NFR3): one record for both kinds of
    closer, in the pass state, the snapshot, the pass result and the map."""

    def setUp(self):
        clear_lex_cache()
        self.addCleanup(clear_lex_cache)

    def test_each_holder_has_exactly_one_boundary_collection(self):
        holders = {
            "pass state": H._LexPassState.__slots__,
            "snapshot": H._LexResumeSnapshot.COLLECTIONS,
            "pass result": H._LexPassResult._fields,
            "map": H.LexMap.__slots__,
        }
        for holder, names in holders.items():
            with self.subTest(holder=holder):
                self.assertEqual(
                    [n for n in names if re.search("bound|bodies", n)], ["boundaries"]
                )

    def test_a_mixed_form_lists_each_offset_with_the_kind_of_its_closer(self):
        for name, (form, kinds, _semicolon) in MIXED.items():
            text, record = record_of(form, kinds)
            with self.subTest(form=name):
                lexmap = H.lex_shell(text)
                self.assertEqual(list(lexmap.boundaries), record)
                self.assertEqual(list(lexmap.body_bounds), of_kind(record, PAREN))
                self.assertEqual(list(lexmap.bodies), of_kind(record, DBRACKET))

    def test_the_marked_text_takes_each_kind_from_the_record(self):
        for name, (form, kinds, _semicolon) in MIXED.items():
            text, record = record_of(form, kinds)
            with self.subTest(form=name):
                marked = H._MarkedText.plain(text)
                self.assertEqual(list(marked.body_bounds), of_kind(record, PAREN))
                self.assertEqual(list(marked.source_bounds), of_kind(record, PAREN))
                self.assertEqual(sorted(marked.body_starts), of_kind(record, DBRACKET))

    def test_maps_that_differ_in_one_entry_of_either_kind_differ_in_tuple_form(self):
        def make(*entries):
            return H.LexMap([], [], [], [], None, 0, 0, boundaries=entries).as_tuple()

        base = make((3, PAREN), (9, DBRACKET))
        self.assertEqual(base, make((3, PAREN), (9, DBRACKET)))
        self.assertNotEqual(base, make((4, PAREN), (9, DBRACKET)))
        self.assertNotEqual(base, make((3, PAREN), (10, DBRACKET)))
        self.assertNotEqual(base, make((3, DBRACKET), (9, DBRACKET)))
        self.assertNotEqual(base, make((3, PAREN)))
        self.assertNotEqual(base, make((9, DBRACKET)))

    def test_a_pass_that_asks_for_a_restart_supplies_every_field(self):
        # An unclosed `${` asks for the restart by an opener to settle.
        result = H._lex_pass("echo ${x", "shell", set(), set(), None, 1 << 60)
        self.assertEqual(result.status, "restart")
        self.assertTrue(result.settle)
        self.assertEqual(list(result.boundaries), [])
        # The reference reading asks for it at a close that is not adjacent.
        text, _offsets = split_marks(RESUMED[PAREN])
        result = H._lex_pass(
            text, "shell", set(), set(), None, 1 << 60, whole_restart=True
        )
        self.assertEqual(result.status, "restart")
        self.assertTrue(result.reparen)
        self.assertEqual(list(result.boundaries), [])

    def test_a_restart_leaves_each_entry_of_either_kind_once(self):
        form, kinds, _semicolon = MIXED["M-1"]
        text, record = record_of(form + "; echo ${x", kinds)
        lexmap = H.lex_shell(text)
        self.assertGreater(lexmap.rounds, 1)
        self.assertEqual(list(lexmap.boundaries), record)

    def test_a_resume_leaves_each_entry_of_either_kind_once(self):
        for kind, form in RESUMED.items():
            text, record = record_of(form, (kind,))
            with self.subTest(kind=kind):
                lexmap = H.lex_shell(text)
                self.assertEqual(lexmap.rounds, 1)
                self.assertEqual(list(lexmap.boundaries), record)
                self.assertEqual(list(whole_text_restart_result(text).boundaries), record)


class TestMixedForms(unittest.TestCase):
    """task0002 AC-3 (TM-1, FR1, NFR3): a form that holds both kinds of closer
    is laid out and judged as its semicolon form."""

    def setUp(self):
        clear_lex_cache()
        self.addCleanup(clear_lex_cache)

    def test_the_layout_is_that_of_the_semicolon_form(self):
        for name, (form, kinds, semicolon) in MIXED.items():
            text, record = record_of(form, kinds)
            with self.subTest(form=name):
                got, layout, _ops = H._lex_layout(text, True)
                want = H._lex_layout(semicolon, True)[0]
                self.assertEqual(len(got), len(want))
                self.assertEqual(words_of(got), words_of(want))
                differing = [
                    k for k, ((_w1, _l1, sep1), (_w2, _l2, sep2))
                    in enumerate(zip(got, want)) if sep1 != sep2
                ]
                self.assertEqual(len(differing), len(record))
                self.assertEqual(
                    [k for k, (_w, _l, sep) in enumerate(got) if sep == ""], differing
                )
                for k, (at, _kind) in zip(differing, record):
                    self.assertEqual(want[k][2], ";")
                    self.assertEqual(layout[k + 1], at)

    def test_the_form_and_its_semicolon_form_are_denied(self):
        for name, (form, _kinds, semicolon) in MIXED.items():
            with self.subTest(form=name):
                want = ("deny", "git-branch-force-delete")
                self.assertEqual(verdict(split_marks(form)[0]), want)
                self.assertEqual(verdict(semicolon), want)


class TestMarkedText(unittest.TestCase):
    """The marked text carries the boundaries in the offsets of its own text."""

    def setUp(self):
        clear_lex_cache()
        self.addCleanup(clear_lex_cache)

    def test_a_plain_marked_text_carries_the_boundaries_of_its_source(self):
        text, offsets = split_marks(FORMS["TS-6"])
        marked = H._MarkedText.plain(text)
        self.assertEqual(list(marked.body_bounds), offsets)
        self.assertEqual(list(marked.source_bounds), offsets)

    def test_a_boundary_inside_a_marked_substitution_is_dropped_there(self):
        text, offsets = split_marks(FORMS["TS-30"])
        self.assertEqual(len(offsets), 1)
        marked = marked_text(text)
        self.assertEqual(list(marked.body_bounds), [])
        self.assertEqual(list(marked.source_bounds), [])

    def test_a_boundary_after_a_marked_substitution_is_moved_to_the_marked_text(self):
        form = "echo $(true) ; if ( true ) " + BOUND + "then git branch -D foo; fi"
        text, offsets = split_marks(form)
        marked = marked_text(text)
        self.assertEqual(list(marked.source_bounds), offsets)
        (at,) = marked.body_bounds
        self.assertEqual(marked.text[at:at + 4], "then")
        self.assertNotEqual(at, offsets[0])


# --- AC-2: a form and its semicolon form ---------------------------------------

# (id, form with BOUND, the same text with a `;` written directly before every
# boundary reserved word). The semicolon forms are written out; they are not
# derived from the boundary record.
PAIRS = [
    ("TS-1", FORMS["TS-1"], "if (( 1 )) ;then git branch -D foo; fi"),
    ("TS-2", FORMS["TS-2"], "if ( true ) ;then git branch -D foo; fi"),
    ("TS-3", FORMS["TS-3"], "while (( 1 )) ;do git branch -D foo; done"),
    ("TS-4", FORMS["TS-4"], "until ( false ) ;do rm -rf /home/user/valuable; done"),
    ("TS-5", FORMS["TS-5"], "if true; then ( true ) ;else git branch -D foo; fi"),
    (
        "TS-6", FORMS["TS-6"],
        "if true; then (( 0 )) ;elif ( true ) ;then git branch -D foo; fi",
    ),
    ("TS-7", FORMS["TS-7"], "if (true);then git branch -D foo; fi"),
    ("TS-8", FORMS["TS-8"], "if ((1));then git branch -D foo; fi"),
    ("TS-9", FORMS["TS-9"], "if ( ( true ) ) ;then git branch -D foo; fi"),
    ("TS-10", FORMS["TS-10"], "for (( i=0; i<1; i++ )) ;do git branch -D foo; done"),
    ("TS-17", FORMS["TS-17"], "if ( true ) ;then echo ok; fi"),
    ("TS-18", FORMS["TS-18"], "if ( (( 1 )) ) ;then git branch -D foo; fi"),
    ("TS-19", FORMS["TS-19"], "while ( true ) ;do git branch -D foo; done"),
    ("TS-20", FORMS["TS-20"], "until (( 0 )) ;do git branch -D foo; done"),
    ("TS-21", FORMS["TS-21"], "if true; then (( 0 )) ;else git branch -D foo; fi"),
    (
        "TS-22", FORMS["TS-22"],
        "if false; then ( true ) ;elif git branch -D foo; then :; fi",
    ),
    ("TS-24", FORMS["TS-24"], "true; if ( true ) ;then git branch -D foo; fi"),
    ("TS-25", FORMS["TS-25"], "true && if (( 1 )) ;then git branch -D foo; fi"),
    ("TS-26", FORMS["TS-26"], "true\nwhile ( true ) ;do git branch -D foo; done"),
    (
        "TS-27", FORMS["TS-27"],
        "if true; then if (( 1 )) ;then git branch -D foo; fi; fi",
    ),
    ("TS-28", FORMS["TS-28"], "( if ( true ) ;then git branch -D foo; fi )"),
    ("TS-29", FORMS["TS-29"], "{ if ( true ) ;then git branch -D foo; fi; }"),
    (
        "TS-33", FORMS["TS-33"],
        "if ( true ) ;then bash <<'EOF'\ngit branch -D foo\nEOF\nfi",
    ),
    (
        "TS-35", FORMS["TS-35"],
        'if ( true ) ;then git branch -D foo; fi\necho "unterminated',
    ),
    ("TS-36", FORMS["TS-36"], "if ( true ) ;then echo ok; fi; git branch -D foo"),
    (
        "TS-45", FORMS["TS-45"],
        "if ( true ) ;then cat <<'EOF'\ngit branch -D foo\nEOF\nfi",
    ),
    ("TS-8-continued", MORE_FORMS["continued"], "if ((1))\\\n;then git branch -D foo; fi"),
    (
        "two-fused", MORE_FORMS["two-fused"],
        "if ((1));then((1));then :; fi",
    ),
    ("after-bang", MORE_FORMS["arithmetic-after-bang"], "if !((1));then git branch -D foo; fi"),
    (
        "second-after-body", MORE_FORMS["second-reserved-word-after-body"],
        "if ( true ) ;then ( true ) ;else :; fi",
    ),
    (
        "pair-reread", MORE_FORMS["pair-reread-at-command-position"],
        "if ((true) ) ;then :; fi",
    ),
    (
        "blanks-and-tabs", MORE_FORMS["blanks-and-tabs"],
        "if ( true )\t \t;then git branch -D foo; fi",
    ),
    (
        "split-word", MORE_FORMS["word-split-by-continuation"],
        "if (true) ;th\\\nen git branch -D foo; fi",
    ),
]

# The pair whose chunk does not lex: it is read by the parse-failure path.
PARSE_FAILURE_IDS = {"TS-35"}


def words_of(segments):
    return [[str(word) for word in words] for words, _lexed, _sep in segments]


class TestLayoutEquivalence(unittest.TestCase):
    """AC-2 (FR1, NFR3): the layout of a form and of its semicolon form."""

    def setUp(self):
        clear_lex_cache()
        self.addCleanup(clear_lex_cache)

    def test_the_statement_count_and_the_token_values_are_those_of_the_semicolon_form(self):
        for name, form, semicolon in PAIRS:
            text, offsets = split_marks(form)
            with self.subTest(pair=name):
                got = H._lex_layout(text, True)[0]
                want = H._lex_layout(semicolon, True)[0]
                self.assertEqual(len(got), len(want))
                self.assertEqual(words_of(got), words_of(want))
                self.assertEqual([lexed for _w, lexed, _s in got],
                                 [lexed for _w, lexed, _s in want])

    def test_the_separators_differ_only_where_the_form_has_the_empty_string(self):
        for name, form, semicolon in PAIRS:
            text, offsets = split_marks(form)
            with self.subTest(pair=name):
                got = H._lex_layout(text, True)[0]
                want = H._lex_layout(semicolon, True)[0]
                differing = []
                for k, ((_w1, _l1, sep1), (_w2, _l2, sep2)) in enumerate(zip(got, want)):
                    if sep1 != sep2:
                        differing.append(k)
                        self.assertEqual(sep1, "")
                        self.assertEqual(sep2, ";")
                    if name not in PARSE_FAILURE_IDS:
                        self.assertEqual(sep1 is None, sep2 is None)
                if name not in PARSE_FAILURE_IDS:
                    self.assertEqual(len(differing), len(offsets))
                    self.assertEqual(
                        [k for k, (_w, _l, sep) in enumerate(got) if sep == ""],
                        differing,
                    )

    def test_the_empty_separator_is_the_empty_string(self):
        text, _offsets = split_marks(FORMS["TS-2"])
        segments = H._lex_layout(text, True)[0]
        self.assertEqual([sep for _w, _l, sep in segments], ["", ";", None])
        self.assertIsInstance(segments[0][2], str)

    def test_the_parse_failure_path_splits_at_the_boundaries_too(self):
        text, offsets = split_marks(FORMS["TS-35"])
        segments, layout, operators = H._lex_layout(text, True)
        self.assertIsNone(layout)
        self.assertIsNone(operators)
        self.assertTrue(all(lexed is False for _w, lexed, _s in segments))
        want = H._lex_layout(dict((n, s) for n, _f, s in PAIRS)["TS-35"], True)[0]
        self.assertEqual(words_of(segments), words_of(want))
        self.assertEqual(len(segments), 4)

    def test_the_layout_holds_one_start_per_statement(self):
        for name, form, _semicolon in PAIRS:
            if name in PARSE_FAILURE_IDS:
                continue
            text, offsets = split_marks(form)
            with self.subTest(pair=name):
                segments, layout, operators = H._lex_layout(text, True)
                self.assertIsNotNone(layout)
                self.assertEqual(len(layout), len(segments))
                self.assertEqual(layout[0], 0)
                self.assertEqual(layout, sorted(layout))
                for at in offsets:
                    self.assertIn(at, layout)

    def test_a_statement_ended_by_a_boundary_ends_where_the_next_one_begins(self):
        for name, form, _semicolon in PAIRS:
            if name in PARSE_FAILURE_IDS:
                continue
            text, offsets = split_marks(form)
            with self.subTest(pair=name):
                segments, ends = H._lex_segments_with_ends(text)
                _s, layout, _o = H._lex_layout(text, True)
                for k, (_w, _l, sep) in enumerate(segments[:-1]):
                    self.assertEqual(ends[k], layout[k + 1] - len(sep))
                for at in offsets:
                    self.assertIn(at, ends)

    def test_the_layout_without_tracking_yields_the_same_segments(self):
        for name, form, _semicolon in PAIRS:
            text, _offsets = split_marks(form)
            with self.subTest(pair=name):
                tracked = H._lex_layout(text, True)[0]
                plain = H._lex_layout(text, False)[0]
                self.assertEqual(words_of(tracked), words_of(plain))
                self.assertEqual([s for _w, _l, s in tracked], [s for _w, _l, s in plain])

    def test_here_document_operator_records_follow_the_split(self):
        for name in ("TS-33", "TS-45"):
            form = dict((n, f) for n, f, _s in PAIRS)[name]
            semicolon = dict((n, s) for n, _f, s in PAIRS)[name]
            # The body is taken off the chunk before it is lexed.
            stripped = re.sub(r"\n[^\n]*\nEOF\n", "\n", form)
            stripped_semicolon = re.sub(r"\n[^\n]*\nEOF\n", "\n", semicolon)
            with self.subTest(form=name):
                text, offsets = split_marks(stripped)
                _s1, layout1, ops1 = H._lex_layout(text, True)
                _s2, layout2, ops2 = H._lex_layout(stripped_semicolon, True)
                self.assertEqual(list(ops1), list(ops2))
                self.assertEqual(list(ops1), [1])
                self.assertEqual(text[ops1[1][0]:ops1[1][0] + 2], "<<")

    def test_a_cut_token_has_two_tokens_with_the_spans_and_flags_of_their_own(self):
        text, offsets = split_marks(FORMS["TS-8"])
        (at,) = offsets
        segments, layout, _ops = H._lex_layout(text, True)
        first, second = segments[0][0], segments[1][0]
        self.assertEqual([str(w) for w in first], ["if", "((1))"])
        self.assertEqual([str(w) for w in second][:2], ["then", "git"])
        arithmetic, word = first[1], second[0]
        self.assertEqual(arithmetic.span, (at - 5, at))
        self.assertEqual(word.span, (at, at + 4))
        for tok in (arithmetic, word):
            self.assertFalse(tok.is_operator)
            self.assertFalse(tok.quoted)
            self.assertFalse(tok.escaped)
            self.assertNotIn(H._mask_char_for(text), str(tok))
        self.assertEqual(layout[1], at)

    def test_a_cut_token_after_a_line_continuation_keeps_each_part_span_and_value(self):
        text, offsets = split_marks(MORE_FORMS["continued"])
        (at,) = offsets
        segments, layout, _ops = H._lex_layout(text, True)
        arithmetic = segments[0][0][1]
        word = segments[1][0][0]
        self.assertEqual(str(arithmetic), "((1))")
        self.assertEqual(str(word), "then")
        self.assertEqual(arithmetic.span, (text.index("(("), at))
        self.assertEqual(word.span, (at, at + 4))
        self.assertEqual(layout[1], at)

    def test_several_fused_boundaries_cut_one_token_into_a_piece_per_boundary(self):
        text, offsets = split_marks(MORE_FORMS["two-fused"])
        segments = H._lex_layout(text, True)[0]
        # The word a boundary begins is fused with the masked arithmetic word
        # after it, as it is in the semicolon form.
        self.assertEqual(
            words_of(segments),
            [["if", "((1))"], ["then((1))"], ["then", ":"], ["fi"]],
        )
        self.assertEqual([sep for _w, _l, sep in segments], ["", "", ";", None])
        self.assertEqual(len(offsets), 2)
        first = segments[1][0][0]
        self.assertEqual(first.span, (offsets[0], offsets[1]))
        self.assertFalse(first.quoted or first.escaped or first.is_operator)
        last = segments[2][0][0]
        self.assertEqual(last.span, (offsets[1], offsets[1] + 4))
        self.assertFalse(last.quoted or last.escaped or last.is_operator)

    def test_a_boundary_at_the_start_of_a_token_cuts_no_token(self):
        text, offsets = split_marks(FORMS["TS-2"])
        segments, layout, _ops = H._lex_layout(text, True)
        self.assertEqual(words_of(segments)[0], ["if", "(", "true", ")"])
        self.assertEqual(layout, [0, offsets[0], text.index(";") + 1])


def statement_view(command):
    """What statements() yields per statement, without the positions."""
    return [
        (
            [str(t) for t in tokens],
            bool(lexed),
            [str(w) for w in shaped],
            [str(r) for r in redirects],
        )
        for _text, tokens, lexed, shaped, redirects, _origin in H.statements(command)
    ]


class TestReaderEquivalence(unittest.TestCase):
    """AC-2 (FR1, NFR3): every reader that takes statements from the layout
    sees the statements of the semicolon form."""

    def setUp(self):
        clear_lex_cache()
        self.addCleanup(clear_lex_cache)

    def test_statements_yields_the_statements_of_the_semicolon_form(self):
        for name, form, semicolon in PAIRS:
            text, _offsets = split_marks(form)
            with self.subTest(pair=name):
                self.assertEqual(statement_view(text), statement_view(semicolon))

    def test_the_statement_table_holds_the_same_shaped_words(self):
        for name, form, semicolon in PAIRS:
            text, _offsets = split_marks(form)
            with self.subTest(pair=name):
                got = H._build_statement_table(text, H._MarkedText.plain(text))[0]
                want = H._build_statement_table(semicolon, H._MarkedText.plain(semicolon))[0]
                self.assertEqual(len(got), len(want))
                self.assertEqual(
                    [[str(w) for w in s.shaped_words] for s in got],
                    [[str(w) for w in s.shaped_words] for s in want],
                )
                self.assertEqual([s.word for s in got], [s.word for s in want])

    def test_the_empty_separator_is_no_pipe_no_list_operator_no_case_terminator(self):
        self.assertFalse(H._is_pipe_sep(""))
        self.assertFalse(H._sep_has_list_operator(""))
        text, _offsets = split_marks(FORMS["TS-2"])
        table = H._build_statement_table(text, H._MarkedText.plain(text))[0]
        self.assertEqual(table[0].sep, "")
        self.assertFalse(H._is_pipe_sep(table[0].sep))

    def test_the_parse_failure_statement_counter_counts_the_same_statement_ends(self):
        for name, form, semicolon in PAIRS:
            text, _offsets = split_marks(form)
            with self.subTest(pair=name):
                counts = []
                for chunk in (text, semicolon):
                    marked = H._MarkedText.plain(chunk)
                    opaque = H.scan_structure(chunk)[3]
                    ended_by = H._statements_ended_by(chunk, marked, None, opaque)
                    probe = chunk.index("git") if "git" in chunk else len(chunk)
                    counts.append((ended_by(probe), ended_by(len(chunk))))
                self.assertEqual(counts[0], counts[1])

    def test_a_here_document_body_is_anchored_between_the_same_two_statements(self):
        # The parse-failure counter and the layout's own offsets give the
        # body of TS-33 the same place: after the statement of its operator.
        text, _offsets = split_marks(
            "if ( true ) " + BOUND + "then bash <<'EOF'\nfi"
        )
        marked = H._MarkedText.plain(text)
        segments, seg_ends = H._lex_segments_with_ends(marked)
        by_layout = H._statements_ended_by(text, marked, seg_ends, [])
        by_scan = H._statements_ended_by(text, marked, None, [])
        newline = text.index("\n")
        self.assertEqual(by_layout(newline), 2)
        self.assertEqual(by_scan(newline), 2)

    def test_the_statements_of_the_quoted_substitution_reading_follow_the_split(self):
        text, _offsets = split_marks(
            'echo "$( if ( true ) ' + BOUND + 'then git branch -D foo; fi )"'
        )
        self.assertTrue(
            any(
                words[:1] == ["then"]
                for words, _lexed, _shaped, _redirects in statement_view(text)
            )
        )


# --- AC-3, AC-4, AC-5: the case table and the hook's decisions -----------------

# (scenario id, command, tier, rule). The commands are the Design's, as the
# table holds them. TS-23 has no row: bash rejects its form.
ROWS = [
    ("TS-1", "if (( 1 )) then git branch -D foo; fi", "deny", "git-branch-force-delete"),
    ("TS-2", "if ( true ) then git branch -D foo; fi", "deny", "git-branch-force-delete"),
    ("TS-3", "while (( 1 )) do git branch -D foo; done", "deny", "git-branch-force-delete"),
    ("TS-4", "until ( false ) do rm -rf /home/user/valuable; done", "deny", "rm-recursive"),
    (
        "TS-5", "if true; then ( true ) else git branch -D foo; fi",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-6", "if true; then (( 0 )) elif ( true ) then git branch -D foo; fi",
        "deny", "git-branch-force-delete",
    ),
    ("TS-7", "if (true)then git branch -D foo; fi", "deny", "git-branch-force-delete"),
    ("TS-8", "if ((1))then git branch -D foo; fi", "deny", "git-branch-force-delete"),
    (
        "TS-9", "if ( ( true ) ) then git branch -D foo; fi",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-10", "for (( i=0; i<1; i++ )) do git branch -D foo; done",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-11", "bash -c 'if ( true ) then git branch -D foo; fi'",
        "deny", "git-branch-force-delete",
    ),
    ("TS-12", "echo ')' then git branch -D foo", "allow", None),
    ("TS-13", "echo \\) then git branch -D foo", "allow", None),
    ("TS-14", "cat <(true) then git branch -D foo", "allow", None),
    ("TS-15", "echo $(true) then git branch -D foo", "allow", None),
    ("TS-16", "echo then git branch -D foo", "allow", None),
    ("TS-17", "if ( true ) then echo ok; fi", "allow", None),
    (
        "TS-18", "if ( (( 1 )) ) then git branch -D foo; fi",
        "deny", "git-branch-force-delete",
    ),
    ("TS-19", "while ( true ) do git branch -D foo; done", "deny", "git-branch-force-delete"),
    ("TS-20", "until (( 0 )) do git branch -D foo; done", "deny", "git-branch-force-delete"),
    (
        "TS-21", "if true; then (( 0 )) else git branch -D foo; fi",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-22", "if false; then ( true ) elif git branch -D foo; then :; fi",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-24", "true; if ( true ) then git branch -D foo; fi",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-25", "true && if (( 1 )) then git branch -D foo; fi",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-26", "true\nwhile ( true ) do git branch -D foo; done",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-27", "if true; then if (( 1 )) then git branch -D foo; fi; fi",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-28", "( if ( true ) then git branch -D foo; fi )",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-29", "{ if ( true ) then git branch -D foo; fi; }",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-30", "echo $( if ( true ) then git branch -D foo; fi )",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-31", "eval 'if (( 1 )) then git branch -D foo; fi'",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-32", "bash <<'EOF'\nif ( true ) then git branch -D foo; fi\nEOF",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-33", "if ( true ) then bash <<'EOF'\ngit branch -D foo\nEOF\nfi",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-34",
        "mcp-bridge run --mcp desktop-commander --tool start_process --args-json "
        "'{\"command\":\"if ( true ) then git branch -D example; fi\"}'",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-35", "if ( true ) then git branch -D foo; fi\necho \"unterminated",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-36", "if ( true ) then echo ok; fi; git branch -D foo",
        "deny", "git-branch-force-delete",
    ),
    (
        "TS-37", "if { true; } then git branch -D foo; fi",
        "deny", "git-branch-force-delete",
    ),
    ("TS-38", "cat >(true) then git branch -D foo", "allow", None),
    ("TS-39", "a=( x ) then git branch -D foo", "allow", None),
    ("TS-40", "case x in a) then echo ok;; esac", "allow", None),
    ("TS-41", "echo ( true ) then git branch -D foo", "allow", None),
    ("TS-42", "echo $(( 1 )) then git branch -D foo", "allow", None),
    ("TS-43", "if ( true ) 'then' git branch -D foo; fi", "allow", None),
    ("TS-44", "if ( true ) \\then git branch -D foo; fi", "allow", None),
    (
        "TS-45", "if ( true ) then cat <<'EOF'\ngit branch -D foo\nEOF\nfi",
        "allow", None,
    ),
]

# The rows that hold a body boundary have a semicolon form in PAIRS; the other
# rows hold none and pin the base hook's verdict.
PAIR_TEXT = {name: (form, semicolon) for name, form, semicolon in PAIRS}
# The receivers' rows (TS-11, TS-31, TS-32, TS-34) carry the form as a payload.
RECEIVER_SEMICOLON = {
    "TS-11": "bash -c 'if ( true ) ;then git branch -D foo; fi'",
    "TS-31": "eval 'if (( 1 )) ;then git branch -D foo; fi'",
    "TS-32": "bash <<'EOF'\nif ( true ) ;then git branch -D foo; fi\nEOF",
    "TS-30": "echo $( if ( true ) ;then git branch -D foo; fi )",
    "TS-34": (
        "mcp-bridge run --mcp desktop-commander --tool start_process --args-json "
        "'{\"command\":\"if ( true ) ;then git branch -D example; fi\"}'"
    ),
}


def semicolon_form_of(scenario, command):
    if scenario in RECEIVER_SEMICOLON:
        return RECEIVER_SEMICOLON[scenario]
    if scenario in PAIR_TEXT:
        return PAIR_TEXT[scenario][1]
    return None


def feature_rows(cases):
    """The rows of this feature, in the order of the table CASES."""
    return [case for case in cases if case[1].startswith(LABEL_PREFIX)]


class TestCaseTable(unittest.TestCase):
    """AC-3, AC-4, AC-5 (FR1-FR5, NFR1, NFR2): the rows the feature appends to
    the case table. The rows are found by their label prefix: nothing is said
    about the length of the table or the rows of other features."""

    @classmethod
    def setUpClass(cls):
        with open(CASES_PATH, encoding="utf-8") as f:
            cls.cases = json.load(f)
        cls.new = feature_rows(cls.cases)

    def assert_feature_run(self, cases):
        positions = [i for i, case in enumerate(cases) if case[1].startswith(LABEL_PREFIX)]
        self.assertEqual(len(positions), len(ROWS))
        self.assertGreaterEqual(positions[0], PRE_EXISTING_CASE_COUNT)
        self.assertEqual(positions, list(range(positions[0], positions[0] + len(ROWS))))
        got = [
            (case[2], case[0], case[3]["rule"] if len(case) == 4 else None)
            for case in feature_rows(cases)
        ]
        self.assertEqual(got, [(command, tier, rule) for _id, command, tier, rule in ROWS])

    def test_every_existing_row_is_present_unchanged_and_first(self):
        existing = self.cases[:PRE_EXISTING_CASE_COUNT]
        self.assertEqual(len(existing), PRE_EXISTING_CASE_COUNT)
        digest = hashlib.sha256(json.dumps(existing, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(digest.hexdigest(), PRE_EXISTING_CASES_DIGEST)

    def test_the_feature_rows_are_one_run_behind_the_existing_rows(self):
        self.assert_feature_run(self.cases)

    def test_a_row_of_another_feature_after_the_run_is_accepted(self):
        other = ["allow", "another-feature TS-1: a later row", "echo ok"]
        self.assert_feature_run(self.cases + [other])

    def test_the_rows_are_the_scenarios_in_ascending_order_with_their_commands(self):
        got = [
            (case[2], case[0], case[3]["rule"] if len(case) == 4 else None)
            for case in self.new
        ]
        want = [(command, tier, rule) for _id, command, tier, rule in ROWS]
        self.assertEqual(got, want)
        numbers = [int(scenario.split("-")[1]) for scenario, *_rest in ROWS]
        self.assertEqual(numbers, sorted(numbers))
        self.assertNotIn(23, numbers)

    def test_each_label_begins_with_the_feature_name_and_the_scenario_id(self):
        self.assertEqual(len(self.new), len(ROWS))
        for case, (scenario, _command, _tier, _rule) in zip(self.new, ROWS):
            with self.subTest(label=case[1]):
                self.assertRegex(case[1], rf"^{re.escape(FEATURE)} {scenario}: \S")

    def test_a_deny_row_has_a_rule_and_an_allow_row_has_none(self):
        for case in self.new:
            with self.subTest(label=case[1]):
                if case[0] == "allow":
                    self.assertEqual(len(case), 3)
                else:
                    self.assertEqual(case[0], "deny")
                    self.assertEqual(len(case), 4)
                    self.assertEqual(list(case[3]), ["rule"])
                    self.assertTrue(case[3]["rule"])

    def test_the_deny_rows_are_the_scenarios_of_the_deny_set(self):
        deny = {scenario for scenario, _c, tier, _r in ROWS if tier == "deny"}
        want = (
            {"TS-%d" % n for n in range(1, 12)}
            | {"TS-%d" % n for n in range(18, 23)}
            | {"TS-%d" % n for n in range(24, 38)}
        )
        self.assertEqual(deny, want)

    def test_the_allow_rows_are_the_scenarios_of_the_allow_set(self):
        allow = {scenario for scenario, _c, tier, _r in ROWS if tier == "allow"}
        want = {"TS-%d" % n for n in range(12, 18)} | {"TS-%d" % n for n in range(38, 46)}
        self.assertEqual(allow, want)

    def test_no_row_holds_a_machine_path_or_a_home_path_of_a_person(self):
        for case in self.new:
            with self.subTest(label=case[1]):
                self.assertNotRegex(case[2], r"/home/(?!user/)")
                self.assertNotIn("/Users/", case[2])


class TestVerdicts(unittest.TestCase):
    """AC-3, AC-4 (FR1-FR5): the hook's decision and rule ID for every row, and
    for every row that holds a boundary the decision and rule ID of its
    semicolon form."""

    def test_each_row_gets_its_decision_and_rule(self):
        for scenario, command, tier, rule in ROWS:
            with self.subTest(row=scenario):
                self.assertEqual(verdict(command), (tier, rule))

    def test_each_row_with_a_boundary_gets_the_decision_of_its_semicolon_form(self):
        checked = 0
        for scenario, command, tier, rule in ROWS:
            semicolon = semicolon_form_of(scenario, command)
            if semicolon is None:
                continue
            checked += 1
            with self.subTest(row=scenario):
                self.assertEqual(verdict(command), verdict(semicolon))
                self.assertEqual(verdict(semicolon), (tier, rule))
        self.assertEqual(checked, 31)

    def test_the_rows_without_a_boundary_are_allowed_or_keep_their_base_verdict(self):
        # TS-37 holds no boundary (`}` is no qualifying closer) and keeps the
        # deny the hook gave before the change.
        self.assertEqual(verdict("if { true; } then git branch -D foo; fi"),
                         ("deny", "git-branch-force-delete"))


# --- AC-7: linear work -----------------------------------------------------------

UNITS = [
    ("if ( true ) then :; fi", 3),
    ("if ((1))then :; fi", 3),
    ("while (( 1 )) do :; done", 3),
    ("if ( ( ( true ) ) ) then :; fi", 3),
]


class TestLinearWork(unittest.TestCase):
    """AC-7 (NFR5): constant work per recorded word, one ordered walk in the
    layout."""

    def setUp(self):
        clear_lex_cache()
        self.addCleanup(clear_lex_cache)

    def assert_linear(self, small_text, large_text):
        small = H.lex_shell(small_text)
        large = H.lex_shell(large_text)
        self.assertLessEqual(large.work, 2.5 * small.work + 100)
        self.assertLessEqual(large.work, H.LEX_WORK_FACTOR * len(large_text) + 1024)
        return small, large

    def test_repeated_units_cost_lexer_work_in_proportion_to_their_number(self):
        for unit, per_unit in UNITS:
            with self.subTest(unit=unit):
                small_text = "\n".join([unit] * 200)
                large_text = "\n".join([unit] * 400)
                small, large = self.assert_linear(small_text, large_text)
                self.assertEqual(len(small.body_bounds), 200)
                self.assertEqual(len(large.body_bounds), 400)
                self.assertEqual(len(H._lex_layout(small_text, True)[0]), 200 * per_unit)
                self.assertEqual(len(H._lex_layout(large_text, True)[0]), 400 * per_unit)

    def test_one_line_of_fused_units_costs_lexer_work_in_proportion_to_their_number(self):
        small_text = "if " + "((1))then" * 200
        large_text = "if " + "((1))then" * 400
        small, large = self.assert_linear(small_text, large_text)
        self.assertEqual(len(small.body_bounds), 200)
        self.assertEqual(len(large.body_bounds), 400)
        self.assertEqual(len(H._lex_layout(small_text, True)[0]), 201)
        self.assertEqual(len(H._lex_layout(large_text, True)[0]), 401)
        small_text_layout = H._lex_layout(small_text, True)
        self.assertEqual(len(small_text_layout[1]), 201)

    def test_the_parse_failure_split_counts_every_boundary_once(self):
        text = "\n".join(["if ( true ) then :; fi"] * 200) + '\necho "open'
        segments, layout, _ops = H._lex_layout(text, True)
        self.assertIsNone(layout)
        self.assertEqual(len(segments), 200 * 3 + 1)


if __name__ == "__main__":
    unittest.main()
