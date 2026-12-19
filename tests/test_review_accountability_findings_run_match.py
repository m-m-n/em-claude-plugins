"""Tests for task0001 (review-accountability-findings-run-match): the findings
side of the evaluator accountability floor (Phase R3b of
`em-workflow/references/review-phase.md`) accepts an entry of the evaluation's
`findings` for a critical/high site only when the entry is `same_site` with the
site, names the run that reported the site in its `sources`, and has the
severity critical or high.

Covers the Acceptance Criteria of
feature-docs/review-accountability-findings-run-match/tasks/task0001.md
(scenario IDs TS-1 to TS-13 of its VERIFICATION.md):

- AC-1: the matcher accepts the shipped floor paragraph and rejects the copy
  with the old findings-side sentence, each forged copy that loses one of the
  seven findings-side statements, a forged copy that reads the rebuilt source
  identities and a forged copy that reads the severity after the dedupe merge.
- AC-2: a reader takes from the floor paragraph the findings-side conditions it
  states; a predicate built from them runs the decision table (TS-1, TS-2). With
  the old findings-side sentence the TS-1 and TS-2 sites come out as accounted
  for; with a forged paragraph that lacks the exact `file` and `line` clause the
  TS-2 line 40 site does. The reader raises an error on a paragraph that states
  no findings-side condition.
- AC-3, AC-4: the other rows of the decision table (TS-3 to TS-12), and the
  forged paragraphs without the run, severity, own-severity, written-ids and
  gates statements that each change the result of at least one row.
- AC-7: this module imports only the standard library.

Every check takes a document text as its input, so the same check runs on the
shipped document and on a forged copy. A forged copy is made by a replacement
that fails when it changes nothing. Phrases are compared on
whitespace-normalized text cut from the floor paragraph.

The dismissal side is the match of the earlier feature (C3 of IMPLEMENTATION.md):
the reporting run's `run_id`, the exact `file` and the exact `line`. The decision
table applies it unchanged; the earlier feature's own module checks its text.
"""

import ast
import re
import sys
import unittest
from collections import namedtuple
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"
THIS_FILE = Path(__file__).resolve()


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalized text: any run of whitespace is one space."""
    return re.sub(r"\s+", " ", text).strip()


def _forge(text, old, new):
    """Replace the first occurrence of `old` with `new`. Fails when `old` is
    absent or the replacement changes nothing, so a forged copy is never
    accidentally identical to the real text."""
    assert old in text, f"cannot forge: {old!r} is not in the text"
    forged = text.replace(old, new, 1)
    assert forged != text, "the replacement changed nothing"
    return forged


def _level2_section(text, name):
    """The level-2 section whose heading starts with `## name`, heading line
    included, up to the next level-2 heading. Empty string when absent."""
    match = re.search(r"(?m)^## " + re.escape(name) + r"\b.*$", text)
    if not match:
        return ""
    following = re.search(r"(?m)^## ", text[match.end():])
    end = match.end() + following.start() if following else len(text)
    return text[match.start():end]


# ---------------------------------------------------------------------------
# The floor paragraph and its findings side
# ---------------------------------------------------------------------------

FLOOR_LEAD = "**Evaluator accountability floor**"
LIFT_SENTENCE_LEAD = "A site matched by neither"
FINDINGS_SIDE_LEAD = "On the `findings` side only,"
DISMISSAL_SIDE_LEAD = "On the `dismissed_sites` side,"

# The findings-side sentence of the floor paragraph at the base commit: the
# site is `same_site` with an entry of `findings`, nothing else.
OLD_FINDINGS_SIDE_SENTENCE = (
    "On the `findings` side only, the site is `same_site` — the predicate "
    "step 5 defines, never a bucketed site reduction — with an entry of the "
    "evaluation's `findings`."
)

# The sentence that states the exact `file` and `line` clause (statement 4).
EXACT_SITE_SENTENCE = (
    "When that run reported more than one critical/high site (distinct `file` "
    "and `line` pairs) that is `same_site` with the entry, the entry accounts "
    "only for the site whose `file` and `line` equal the entry's own."
)

# The findings-side statements the paragraph must make, as (condition the
# reader reports, statement numbers of the Design, phrases). A condition is
# stated when every one of its phrases is in the findings-side text.
STATEMENTS = (
    (
        "same_site",
        "1",
        (
            "On the `findings` side only, the site is `same_site`",
            "the predicate step 5 defines",
            "never a bucketed site reduction",
            "with an entry of the evaluation's `findings`",
        ),
    ),
    (
        "run",
        "2",
        ("whose `sources` name the run that reported the site",),
    ),
    (
        "severity",
        "3",
        ("whose severity is critical or high",),
    ),
    (
        "exact_site",
        "4",
        (
            "more than one critical/high site (distinct `file` and `line` "
            "pairs) that is `same_site` with the entry",
            "the entry accounts only for the site whose `file` and `line` "
            "equal the entry's own",
        ),
    ),
    (
        "written_ids",
        "5",
        (
            "the ones the evaluator wrote in `sources`, read before step 6 "
            "rebuilds `sources` into source identities",
            "only ids the orchestrator assigned this round count",
            "an entry that names no such id accounts for no site",
        ),
    ),
    (
        "own_severity",
        "6",
        (
            "The severity is the entry's own, read before the dedupe merge "
            "takes the maximum",
        ),
    ),
    (
        "gates",
        "7",
        (
            "Only an entry that passed the per-finding gates of steps 1 to 3 "
            "(file check, severity, category) accounts for a site",
        ),
    ),
)

ALL_CONDITIONS = {name for name, _, _ in STATEMENTS}


def _phrases(condition):
    for name, _, phrases in STATEMENTS:
        if name == condition:
            return phrases
    raise KeyError(condition)


def r3b_text(document):
    return _level2_section(document, "Phase R3b")


def floor_paragraph(document):
    """The paragraph (to the next blank line) that starts at the floor lead."""
    start = document.find(FLOOR_LEAD)
    if start == -1:
        return ""
    end = document.find("\n\n", start)
    return document[start:] if end == -1 else document[start:end]


def _decision_sentences(paragraph):
    """The sentences of the paragraph before the sentence that lifts a site
    matched by neither side."""
    decision, _, _ = _norm(paragraph).partition(LIFT_SENTENCE_LEAD)
    return [s for s in re.split(r"(?<=\.)\s+", decision.strip()) if s]


def findings_side_text(paragraph):
    """The decision sentences that do not name `dismissed_sites`, joined. A
    statement that sits in a sentence of the dismissal side is not read as a
    statement of the findings side."""
    return " ".join(
        s for s in _decision_sentences(paragraph) if "`dismissed_sites`" not in s
    )


def findings_side_problems(paragraph):
    """The matcher: the findings-side phrases the paragraph lacks, one problem
    per phrase, in the order of STATEMENTS."""
    if not paragraph.strip():
        return ["the floor paragraph is empty"]
    text = findings_side_text(paragraph)
    return [
        f"the findings side lacks {phrase!r}"
        for _, _, phrases in STATEMENTS
        for phrase in phrases
        if phrase not in text
    ]


def findings_conditions(paragraph):
    """The reader: the conditions the floor paragraph states for the findings
    side, a subset of ALL_CONDITIONS.

    Precondition: the paragraph is not empty. Postcondition: at least one
    condition is returned; when none is recognized the reader raises
    ValueError instead of returning a default."""
    if not paragraph.strip():
        raise ValueError("the floor paragraph is empty")
    text = findings_side_text(paragraph)
    conditions = {
        name
        for name, _, phrases in STATEMENTS
        if all(phrase in text for phrase in phrases)
    }
    if not conditions:
        raise ValueError("no condition is stated for the findings side")
    return conditions


def with_findings_side(paragraph, findings_side):
    """The paragraph, whitespace-normalized, with its findings-side sentences
    (from the findings lead up to the dismissal-side lead) replaced by
    `findings_side`."""
    norm = _norm(paragraph)
    start = norm.find(FINDINGS_SIDE_LEAD)
    assert start != -1, "the findings-side lead is not in the paragraph"
    end = norm.find(DISMISSAL_SIDE_LEAD, start)
    assert end != -1, "the dismissal-side lead is not in the paragraph"
    forged = norm[:start] + findings_side + " " + norm[end:]
    assert forged != norm, "the replacement changed nothing"
    return forged


# ---------------------------------------------------------------------------
# The floor as a predicate, and the decision table
# ---------------------------------------------------------------------------

# `run` is the run id the orchestrator assigned. `sources` of an entry are the
# run ids the evaluator wrote. `dropped` marks an entry that a gate of steps 1
# to 3 drops.
Site = namedtuple("Site", "run severity file line")
Entry = namedtuple("Entry", "sources severity file line dropped", defaults=(False,))
Dismissal = namedtuple("Dismissal", "run file line reason")

CRITICAL_HIGH = ("critical", "high")
SEVERITY_RANK = {"medium": 0, "high": 1, "critical": 2}


def same_site(a_file, a_line, b_file, b_line):
    """The predicate of step 5: the same `file` and either two null lines or
    two numbers at most 5 apart."""
    if a_file != b_file:
        return False
    if a_line is None and b_line is None:
        return True
    if a_line is None or b_line is None:
        return False
    return abs(a_line - b_line) <= 5


def _merge_group(entry, entries):
    """The entries the dedupe merge joins with `entry`: itself and every entry
    that passed steps 1 to 3 and is `same_site` with it."""
    return [entry] + [
        other
        for other in entries
        if other is not entry
        and not other.dropped
        and same_site(other.file, other.line, entry.file, entry.line)
    ]


def _names_the_run(conditions, site, entry, group, assigned):
    own = set(entry.sources) & assigned
    if "written_ids" in conditions:
        return site.run in own
    # A paragraph that does not say "the ids the evaluator wrote, only ids the
    # orchestrator assigned, no such id: no site" reads the sources after
    # step 6 and the merge, and keeps an entry that names no run on `same_site`
    # alone, the way an entry the evaluator originated was kept before the run
    # condition existed.
    merged = set().union(*(set(other.sources) & assigned for other in group))
    return site.run in merged or not own


def _severity_is_critical_or_high(conditions, entry, group):
    if "own_severity" in conditions:
        severity = entry.severity
    else:
        # The severity after the dedupe merge takes the maximum.
        severity = max((e.severity for e in group), key=SEVERITY_RANK.get)
    return severity in CRITICAL_HIGH


def _accounts_for_the_exact_site(site, entry, reported):
    near = {
        (s.file, s.line)
        for s in reported
        if s.run == site.run
        and s.severity in CRITICAL_HIGH
        and same_site(s.file, s.line, entry.file, entry.line)
    }
    return len(near) <= 1 or (site.file, site.line) == (entry.file, entry.line)


def findings_entry_accounts_for(conditions, site, entry, entries, reported, assigned):
    """An entry of `findings` accounts for a site only when it meets every
    condition the reader returned."""
    assert conditions, "no condition: the entry would account for every site"
    group = _merge_group(entry, entries)
    checks = {
        "gates": lambda: not entry.dropped,
        "same_site": lambda: same_site(
            site.file, site.line, entry.file, entry.line
        ),
        "run": lambda: _names_the_run(conditions, site, entry, group, assigned),
        "severity": lambda: _severity_is_critical_or_high(conditions, entry, group),
        "exact_site": lambda: _accounts_for_the_exact_site(site, entry, reported),
    }
    return all(check() for name, check in checks.items() if name in conditions)


def dismissal_accounts_for(site, dismissal):
    """The dismissal side (C3), unchanged: the reporting run's `run_id`, the
    exact `file`, the exact `line` (two null lines are equal)."""
    return (
        dismissal.run == site.run
        and dismissal.file == site.file
        and dismissal.line == site.line
    )


def sites_to_lift(conditions, reported, findings, dismissed, assigned):
    """The critical/high sites a floor with these findings-side conditions
    lifts."""
    lifted = []
    for site in reported:
        if site.severity not in CRITICAL_HIGH:
            continue
        if any(
            findings_entry_accounts_for(
                conditions, site, entry, findings, reported, assigned
            )
            for entry in findings
        ):
            continue
        if any(dismissal_accounts_for(site, d) for d in dismissed):
            continue
        lifted.append((site.run, site.file, site.line))
    return lifted


SRC = "src/x"
RUNS = frozenset({"A", "B"})
SHARDS = frozenset({"security@s1#0", "security@s2#0"})
DEMOTED = "demoted"
DUPLICATE = "duplicate of another finding"

# (scenario, reported sites, findings, dismissed_sites, run ids assigned this
# round, expected lifted)
DECISION_TABLE = (
    (
        "TS-1",
        [Site("A", "high", SRC, 40), Site("B", "medium", SRC, 43)],
        [Entry(("B",), "medium", SRC, 43)],
        [],
        RUNS,
        [("A", SRC, 40)],
    ),
    (
        "TS-2",
        [Site("A", "high", SRC, 40), Site("A", "high", SRC, 43)],
        [Entry(("A",), "high", SRC, 43)],
        [],
        RUNS,
        [("A", SRC, 40)],
    ),
    (
        "TS-3",
        [Site("A", "high", SRC, 40)],
        [Entry(("B",), "high", SRC, 43)],
        [],
        RUNS,
        [("A", SRC, 40)],
    ),
    (
        "TS-4, first",
        [Site("A", "high", SRC, 40)],
        [Entry(("A",), "medium", SRC, 40)],
        [],
        RUNS,
        [("A", SRC, 40)],
    ),
    (
        "TS-4, second",
        [Site("A", "high", SRC, 40)],
        [Entry(("A",), "medium", SRC, 40)],
        [Dismissal("A", SRC, 40, DEMOTED)],
        RUNS,
        [],
    ),
    (
        "TS-5",
        [Site("A", "high", SRC, 40), Site("B", "high", SRC, 43)],
        [Entry(("A", "B"), "high", SRC, 40)],
        [],
        RUNS,
        [],
    ),
    (
        "TS-6",
        [Site("A", "high", SRC, 40), Site("B", "high", SRC, 40)],
        [Entry(("A",), "high", SRC, 40)],
        [],
        RUNS,
        [("B", SRC, 40)],
    ),
    (
        "TS-7",
        [Site("A", "high", SRC, 40)],
        [Entry(("A",), "high", SRC, 43)],
        [],
        RUNS,
        [],
    ),
    (
        "TS-8, first",
        [Site("A", "high", SRC, 40), Site("A", "high", SRC, 43)],
        [Entry(("A",), "high", SRC, 42)],
        [],
        RUNS,
        [("A", SRC, 40), ("A", SRC, 43)],
    ),
    (
        "TS-8, second",
        [Site("A", "high", SRC, 40), Site("A", "high", SRC, 43)],
        [Entry(("A",), "high", SRC, 40)],
        [Dismissal("A", SRC, 43, DUPLICATE)],
        RUNS,
        [],
    ),
    (
        "TS-9",
        [Site("security@s1#0", "high", SRC, 40)],
        [Entry(("security@s2#0",), "high", SRC, 43)],
        [],
        SHARDS,
        [("security@s1#0", SRC, 40)],
    ),
    (
        "TS-10, first",
        [Site("A", "high", SRC, 40)],
        [Entry((), "high", SRC, 40)],
        [],
        RUNS,
        [("A", SRC, 40)],
    ),
    (
        "TS-10, second",
        [Site("A", "high", SRC, 40)],
        [Entry(("ghost#9",), "high", SRC, 40)],
        [],
        RUNS,
        [("A", SRC, 40)],
    ),
    (
        "TS-11",
        [Site("A", "high", SRC, 40)],
        [Entry(("A",), "medium", SRC, 40), Entry(("B",), "high", SRC, 43)],
        [],
        RUNS,
        [("A", SRC, 40)],
    ),
    (
        "TS-12",
        [Site("A", "high", SRC, 40)],
        [Entry(("A",), "high", SRC, 40, True)],
        [],
        RUNS,
        [("A", SRC, 40)],
    ),
)


def _row(scenario):
    for row in DECISION_TABLE:
        if row[0] == scenario:
            return row
    raise KeyError(scenario)


def run_row(conditions, row):
    _, reported, findings, dismissed, assigned, _ = row
    return sites_to_lift(conditions, reported, findings, dismissed, assigned)


def changed_rows(conditions):
    """The scenarios whose result differs from the expected one."""
    return [row[0] for row in DECISION_TABLE if run_row(conditions, row) != row[5]]


# ---------------------------------------------------------------------------
# Imports (AC-7)
# ---------------------------------------------------------------------------


def non_stdlib_imports(source):
    """The top-level module names the source imports that are not in the
    standard library. Relative imports count as non-standard."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                found.add("." * node.level + (node.module or ""))
            else:
                found.add((node.module or "").split(".")[0])
    return sorted(found - set(sys.stdlib_module_names))


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class ReviewPhaseCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = _read(REVIEW_PHASE_PATH)
        cls.r3b = r3b_text(cls.document)
        cls.floor = floor_paragraph(cls.r3b)
        cls.norm_floor = _norm(cls.floor)

    def forge_phrase(self, phrase, replacement="changed"):
        """The normalized floor paragraph with `phrase` replaced."""
        return _forge(self.norm_floor, phrase, replacement)

    def lacks(self, phrase):
        return f"the findings side lacks {phrase!r}"

    def conditions_without(self, condition):
        """The conditions the reader returns for a paragraph that loses the
        first phrase of `condition`."""
        return findings_conditions(self.forge_phrase(_phrases(condition)[0]))


class TestAC1Matcher(ReviewPhaseCase):
    """AC-1 (TS-13)."""

    def test_the_floor_paragraph_is_cut_out_and_non_empty(self):
        self.assertTrue(self.r3b)
        self.assertGreater(len(self.floor), 600)
        self.assertTrue(self.floor.startswith(FLOOR_LEAD))

    def test_shipped_paragraph_states_every_findings_side_statement(self):
        self.assertEqual(findings_side_problems(self.floor), [])

    def test_the_matcher_reports_an_empty_paragraph(self):
        self.assertEqual(
            findings_side_problems(""), ["the floor paragraph is empty"]
        )

    def test_the_copy_with_the_old_findings_side_sentence_is_rejected(self):
        forged = with_findings_side(self.floor, OLD_FINDINGS_SIDE_SENTENCE)
        expected = [
            self.lacks(phrase)
            for name, _, phrases in STATEMENTS
            if name != "same_site"
            for phrase in phrases
        ]
        self.assertEqual(findings_side_problems(forged), expected)

    def test_each_forged_copy_that_loses_one_phrase_is_rejected(self):
        for name, number, phrases in STATEMENTS:
            for phrase in phrases:
                with self.subTest(statement=number, condition=name, phrase=phrase):
                    forged = self.forge_phrase(phrase)
                    self.assertEqual(
                        findings_side_problems(forged), [self.lacks(phrase)]
                    )

    def test_a_copy_that_reads_the_rebuilt_source_identities_is_rejected(self):
        phrase = _phrases("written_ids")[0]
        forged = self.forge_phrase(
            phrase, phrase.replace("read before step 6", "read after step 6")
        )
        self.assertEqual(findings_side_problems(forged), [self.lacks(phrase)])

    def test_a_copy_that_reads_the_severity_after_the_merge_is_rejected(self):
        phrase = _phrases("own_severity")[0]
        forged = self.forge_phrase(
            phrase,
            phrase.replace("read before the dedupe merge", "read after the dedupe merge"),
        )
        self.assertEqual(findings_side_problems(forged), [self.lacks(phrase)])

    def test_a_statement_moved_into_a_dismissal_side_sentence_is_rejected(self):
        phrase = _phrases("run")[0]
        forged = self.forge_phrase(phrase, "changed")
        forged = _forge(
            forged,
            DISMISSAL_SIDE_LEAD,
            DISMISSAL_SIDE_LEAD + " (" + phrase + ")",
        )
        self.assertEqual(findings_side_problems(forged), [self.lacks(phrase)])

    def test_the_findings_side_text_leaves_out_the_dismissal_side(self):
        text = findings_side_text(self.floor)
        self.assertNotIn("`dismissed_sites`", text)
        self.assertNotIn("A site matched by neither", text)
        self.assertIn(FINDINGS_SIDE_LEAD, text)


class TestAC2Reader(ReviewPhaseCase):
    """AC-2: the reader."""

    def test_the_reader_returns_every_condition_for_the_shipped_paragraph(self):
        self.assertEqual(findings_conditions(self.floor), ALL_CONDITIONS)

    def test_the_old_sentence_reads_as_same_site_alone(self):
        forged = with_findings_side(self.floor, OLD_FINDINGS_SIDE_SENTENCE)
        self.assertEqual(findings_conditions(forged), {"same_site"})

    def test_a_paragraph_without_the_exact_clause_keeps_the_other_conditions(self):
        forged = _norm(_forge(self.norm_floor, EXACT_SITE_SENTENCE, ""))
        self.assertEqual(findings_conditions(forged), ALL_CONDITIONS - {"exact_site"})

    def test_the_reader_loses_exactly_the_condition_whose_phrase_is_changed(self):
        for name, number, phrases in STATEMENTS:
            with self.subTest(statement=number, condition=name):
                self.assertEqual(
                    self.conditions_without(name), ALL_CONDITIONS - {name}
                )

    def test_the_reader_raises_on_an_empty_paragraph(self):
        with self.assertRaises(ValueError):
            findings_conditions("")
        with self.assertRaises(ValueError):
            findings_conditions("   \n  ")

    def test_the_reader_raises_on_a_paragraph_with_no_findings_side_condition(self):
        forged = with_findings_side(
            self.floor, "On the `findings` side only, the site is accounted for."
        )
        with self.assertRaises(ValueError):
            findings_conditions(forged)

    def test_the_reader_raises_on_a_paragraph_that_does_not_name_the_side(self):
        forged = with_findings_side(self.floor, "The site is accounted for.")
        with self.assertRaises(ValueError):
            findings_conditions(forged)

    def test_the_predicate_refuses_an_empty_condition_set(self):
        with self.assertRaises(AssertionError):
            run_row(set(), _row("TS-3"))


class TestAC2DecisionTable(ReviewPhaseCase):
    """AC-2, AC-3, AC-4 (TS-1 to TS-12)."""

    def test_every_row_gives_its_expected_result_with_the_shipped_conditions(self):
        conditions = findings_conditions(self.floor)
        for row in DECISION_TABLE:
            with self.subTest(scenario=row[0]):
                self.assertEqual(run_row(conditions, row), row[5])

    def test_the_table_covers_every_scenario_of_the_plan(self):
        scenarios = [row[0] for row in DECISION_TABLE]
        for expected in (
            "TS-1", "TS-2", "TS-3", "TS-4, first", "TS-4, second", "TS-5",
            "TS-6", "TS-7", "TS-8, first", "TS-8, second", "TS-9",
            "TS-10, first", "TS-10, second", "TS-11", "TS-12",
        ):
            self.assertIn(expected, scenarios)
        self.assertEqual(len(scenarios), len(set(scenarios)))

    def test_with_the_old_sentence_the_ts1_and_ts2_sites_are_accounted_for(self):
        conditions = findings_conditions(
            with_findings_side(self.floor, OLD_FINDINGS_SIDE_SENTENCE)
        )
        for scenario in ("TS-1", "TS-2"):
            with self.subTest(scenario=scenario):
                row = _row(scenario)
                self.assertEqual(run_row(conditions, row), [])
                self.assertNotEqual(run_row(conditions, row), row[5])

    def test_without_the_exact_clause_the_ts2_line_40_site_is_accounted_for(self):
        conditions = findings_conditions(
            _norm(_forge(self.norm_floor, EXACT_SITE_SENTENCE, ""))
        )
        self.assertEqual(
            conditions, {"same_site", "run", "severity", "written_ids",
                         "own_severity", "gates"},
        )
        row = _row("TS-2")
        self.assertEqual(run_row(conditions, row), [])
        self.assertNotEqual(run_row(conditions, row), row[5])

    def test_ts2_lifts_the_line_40_site_and_not_the_line_43_site(self):
        conditions = findings_conditions(self.floor)
        self.assertEqual(run_row(conditions, _row("TS-2")), [("A", SRC, 40)])

    def test_a_site_kept_below_high_is_lifted_without_the_demoted_record(self):
        conditions = findings_conditions(self.floor)
        self.assertEqual(run_row(conditions, _row("TS-4, first")), [("A", SRC, 40)])
        self.assertEqual(run_row(conditions, _row("TS-4, second")), [])

    def test_a_paragraph_without_the_run_condition_changes_a_row(self):
        changed = changed_rows(self.conditions_without("run"))
        self.assertTrue(changed)
        self.assertIn("TS-3", changed)
        self.assertIn("TS-9", changed)

    def test_a_paragraph_without_the_severity_condition_changes_a_row(self):
        changed = changed_rows(self.conditions_without("severity"))
        self.assertTrue(changed)
        self.assertIn("TS-4, first", changed)

    def test_a_paragraph_without_the_own_severity_changes_ts11(self):
        changed = changed_rows(self.conditions_without("own_severity"))
        self.assertEqual(changed, ["TS-11"])

    def test_a_paragraph_without_the_written_ids_changes_ts10_and_ts11(self):
        changed = changed_rows(self.conditions_without("written_ids"))
        self.assertEqual(changed, ["TS-10, first", "TS-10, second", "TS-11"])

    def test_a_paragraph_without_the_steps_1_to_3_condition_changes_ts12(self):
        changed = changed_rows(self.conditions_without("gates"))
        self.assertEqual(changed, ["TS-12"])

    def test_a_paragraph_without_the_exact_clause_changes_ts2_and_ts8(self):
        changed = changed_rows(self.conditions_without("exact_site"))
        self.assertIn("TS-2", changed)
        self.assertIn("TS-8, first", changed)

    def test_the_shipped_conditions_change_no_row(self):
        self.assertEqual(changed_rows(findings_conditions(self.floor)), [])


class TestAC7StandardLibraryOnly(unittest.TestCase):
    """AC-7 (NFR4)."""

    def test_this_module_imports_the_standard_library_only(self):
        self.assertEqual(non_stdlib_imports(_read(THIS_FILE)), [])

    def test_the_check_rejects_a_third_party_import(self):
        self.assertEqual(non_stdlib_imports("import re\nimport yaml\n"), ["yaml"])

    def test_the_check_rejects_a_from_import_of_a_third_party_module(self):
        self.assertEqual(
            non_stdlib_imports("from pytest import fixture\n"), ["pytest"]
        )

    def test_the_check_rejects_a_relative_import(self):
        self.assertEqual(non_stdlib_imports("from . import helper\n"), ["."])


if __name__ == "__main__":
    unittest.main()
