"""Consistency and threshold checks for `em-workflow/scripts/next-action.py`
(develop-next-action-script task0001: FR11, TS-11, SPEC A5).

Two document-reading checks, each with a negative proof on forged text:

1. Stop point coverage. The script declares, in one module-level collection
   (`DECLARED_STOP_PAIRS`), every (stop_point, reason_code) pair it can return
   with a non-null stop_point. This module reads the Stop point coverage table
   of `references/batch-terminal-line.md` and checks that every declared pair
   is a coverage row, that every non-null stop_point result the case table of
   `tests/test_next_action.py` produces is a declared pair, that every
   declared pair is produced by some row, and that every non-null reason_code
   returned is `none` or a code of the table's Reason code column. (The
   document has no separate Stop reason codes table since
   emit-batch-result-script/task0002: the reason-code set is that column plus
   `none`.) The matcher is shown to report a mismatch on a copy of the
   document with one coverage row rewritten.

2. Verify cap thresholds. The lineage cap count and the hard cap round count
   are read from SKILL.md's `**batch 自動 rework の系譜 cap**` paragraph; the
   script's constants equal them and its result flips exactly at them (one
   below: stop condition 3; at the value: `run_step` for `retrospect`). The
   reader is shown to yield another value on a forged paragraph.

The script is loaded in-process only to read its declared collection and
constants; the load turns bytecode writing off for the execution of the module
body and puts the caller's value back on every exit, so no `__pycache__`
appears under `em-workflow/scripts/` (the plugin directory is shipped whole).
Behavior is checked by running the script as a separate process through the
runner of `tests/test_next_action.py`. Nothing is loaded when this module is
imported.
"""

import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
SCRIPT = SCRIPTS_DIR / "next-action.py"
BATCH_TERMINAL_LINE = (
    REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md")
SKILL = REPO_ROOT / "em-workflow" / "skills" / "develop" / "SKILL.md"

COVERAGE_HEADING = "## Stop point coverage"
CAP_LABEL = "**batch 自動 rework の系譜 cap**"

_CASE_TABLE = None


def case_table():
    """The case table module, loaded once. Under `discover` the sibling is
    already imported as a top-level module; otherwise it is loaded by path."""
    global _CASE_TABLE
    if _CASE_TABLE is None:
        module = sys.modules.get("test_next_action")
        if module is None or not hasattr(module, "run_row"):
            spec = importlib.util.spec_from_file_location(
                "_next_action_case_table", TESTS_DIR / "test_next_action.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        _CASE_TABLE = module
    return _CASE_TABLE


def load_script():
    """Load the script by path with bytecode writing off for the execution of
    its body; the caller's value is put back on every exit."""
    spec = importlib.util.spec_from_file_location("_next_action_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def section_lines(text, heading):
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.rstrip() == heading:
            body = []
            for following in lines[index + 1:]:
                if following.startswith("## "):
                    break
                body.append(following)
            return body
    raise ValueError("heading not found")


def split_row(line):
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def table_cells(lines):
    rows = [split_row(line) for line in lines if line.strip().startswith("|")]
    rows = [cells for cells in rows
            if not all(re.fullmatch(r":?-+:?", cell) for cell in cells)]
    return rows[1:]


def unticked(cell):
    match = re.fullmatch(r"`([^`]*)`", cell)
    return match.group(1) if match else None


def coverage_rows(text):
    pairs = []
    for cells in table_cells(section_lines(text, COVERAGE_HEADING)):
        if len(cells) >= 2:
            stop_point, reason_code = unticked(cells[0]), unticked(cells[1])
            if stop_point and reason_code:
                pairs.append((stop_point, reason_code))
    return pairs


def reason_codes(text):
    """The Reason code column of the coverage table, each code once, in table
    order. `none` is not in the column; callers add it."""
    codes = []
    for _, reason_code in coverage_rows(text):
        if reason_code not in codes:
            codes.append(reason_code)
    return codes


def coverage_mismatches(text, declared_pairs):
    rows = set(coverage_rows(text))
    return [pair for pair in declared_pairs if tuple(pair) not in rows]


def rewrite_row(text, pair, stop_point=None, reason_code=None):
    old = "| `%s` | `%s` |" % pair
    if old not in text:
        raise ValueError("row not found")
    new = "| `%s` | `%s` |" % (stop_point or pair[0], reason_code or pair[1])
    return text.replace(old, new, 1)


def read_cap_values(text):
    """(lineage cap count, hard cap round count) read from the paragraph that
    starts at the cap label and ends at the next heading."""
    start = text.find(CAP_LABEL)
    if start < 0:
        raise ValueError("cap label not found")
    rest = text[start:]
    heading = re.search(r"^#{1,6} ", rest, re.MULTILINE)
    paragraph = rest[:heading.start()] if heading else rest
    flat = re.sub(r"\s+", " ", paragraph)
    lineage = re.search(
        r"系譜 cap（値 \d+）[:：].*?累積出現\s*回数が\s*(\d+)\s*に達した時点", flat)
    hard = re.search(
        r"hard cap（値 \d+）[:：].*?rounds`[^。]*?が\s*(\d+)\s*に達した時点", flat)
    if lineage is None or hard is None:
        raise ValueError("cap value not found")
    return int(lineage.group(1)), int(hard.group(1))


FORGED_DOCUMENT = """\
# Forged

## Stop point coverage

| Stop point | Reason code | Source |
|---|---|---|
| `a-stop` | `a_code` | `x.md` |
| `b-stop` | `b_code` | `y.md` |
| `c-stop` | `a_code` | `z.md` |

Prose after the table.

## Later section

| `d-stop` | `d_code` | `z.md` |
"""

FORGED_CAP_PARAGRAPH = """\
**batch 自動 rework の系譜 cap**: forged intro.

- 系譜 cap（値 3）: `batch.verify_rework.failed_id_counts` が保持する
  failed item ID ごとの累積出現回数が 4 に達した時点で到達する。
- hard cap（値 6）: `batch.verify_rework.rounds`（rework を実行した
  ラウンド数）が 7 に達した時点で到達する。

#### Next heading
"""


class TestStopPointCoverage(unittest.TestCase):
    """TS-11: the pairs the script can return match the coverage table."""

    def setUp(self):
        self.text = BATCH_TERMINAL_LINE.read_text(encoding="utf-8")
        self.script = load_script()

    def success_results(self):
        table = case_table()
        results = []
        for case_row in table.ROWS:
            if case_row.expect == table.NONZERO:
                continue
            outcome = table.run_row(case_row)
            self.assertEqual(outcome.code, 0, case_row.name)
            results.append((case_row.name, json.loads(outcome.stdout)))
        self.assertTrue(results)
        return results

    def test_the_declared_collection_is_not_empty_and_has_no_repeat(self):
        declared = [tuple(pair) for pair in self.script.DECLARED_STOP_PAIRS]
        self.assertTrue(declared)
        self.assertEqual(len(declared), len(set(declared)))

    def test_every_declared_pair_is_a_coverage_row(self):
        self.assertEqual(
            coverage_mismatches(self.text, self.script.DECLARED_STOP_PAIRS), [])

    def test_the_live_tables_are_read_non_vacuously(self):
        rows = coverage_rows(self.text)
        declared = [tuple(pair) for pair in self.script.DECLARED_STOP_PAIRS]
        self.assertGreaterEqual(len(rows), len(declared))
        self.assertGreaterEqual(
            len(reason_codes(self.text)), len({code for _, code in declared}))
        for _, reason_code in declared:
            self.assertIn(reason_code, reason_codes(self.text))

    def test_the_reason_code_set_is_the_coverage_column_and_no_other_table(self):
        """emit-batch-result-script/task0002 AC-6: the document has no
        `## Stop reason codes` table, so the closed reason-code set this
        module checks against is the coverage table's Reason code column
        (each code once, in table order) plus `none`."""
        self.assertNotIn("## Stop reason codes", self.text)
        self.assertEqual(
            reason_codes(self.text),
            [
                "step_stuck",
                "step_needs_intervention",
                "workflow_yaml_unparseable",
                "git_setup_aborted",
                "gate_fail_closed",
                "gate_option_unavailable",
                "implement_task_failed",
                "verify_rework_cap_reached",
                "completion_aborted",
                "feature_resolution_aborted",
                "docs_commit_conflict_aborted",
                "no_work_required",
                "git_binding_changed",
                "unmapped_stop",
            ],
        )

    def test_every_stop_point_result_of_the_case_table_is_a_declared_pair(self):
        declared = {tuple(pair) for pair in self.script.DECLARED_STOP_PAIRS}
        seen = 0
        for name, result in self.success_results():
            if result["stop_point"] is None:
                continue
            seen += 1
            with self.subTest(row=name):
                self.assertIn(
                    (result["stop_point"], result["reason_code"]), declared)
        self.assertGreater(seen, 0)

    def test_every_reason_code_returned_is_none_or_a_stop_reason_code(self):
        codes = set(reason_codes(self.text))
        for name, result in self.success_results():
            if result["reason_code"] is None:
                continue
            with self.subTest(row=name):
                self.assertTrue(
                    result["reason_code"] == "none"
                    or result["reason_code"] in codes)

    def test_every_declared_pair_is_produced_by_a_case_table_row(self):
        produced = {
            (result["stop_point"], result["reason_code"])
            for _, result in self.success_results()
            if result["stop_point"] is not None
        }
        for pair in self.script.DECLARED_STOP_PAIRS:
            with self.subTest(pair=pair):
                self.assertIn(tuple(pair), produced)

    def test_a_rewritten_reason_code_is_reported(self):
        for pair in self.script.DECLARED_STOP_PAIRS:
            with self.subTest(pair=pair):
                forged = rewrite_row(
                    self.text, tuple(pair), reason_code="unmapped_stop")
                self.assertEqual(
                    coverage_mismatches(forged, self.script.DECLARED_STOP_PAIRS),
                    [tuple(pair)])

    def test_a_rewritten_stop_point_is_reported(self):
        for pair in self.script.DECLARED_STOP_PAIRS:
            with self.subTest(pair=pair):
                forged = rewrite_row(
                    self.text, tuple(pair), stop_point="forged-stop-point")
                self.assertEqual(
                    coverage_mismatches(forged, self.script.DECLARED_STOP_PAIRS),
                    [tuple(pair)])

    def test_the_readers_read_a_forged_document(self):
        self.assertEqual(
            coverage_rows(FORGED_DOCUMENT),
            [("a-stop", "a_code"), ("b-stop", "b_code"), ("c-stop", "a_code")])
        # Each code once: `a_code` names two rows.
        self.assertEqual(reason_codes(FORGED_DOCUMENT), ["a_code", "b_code"])
        self.assertEqual(
            coverage_mismatches(FORGED_DOCUMENT, [("a-stop", "a_code")]), [])
        self.assertEqual(
            coverage_mismatches(FORGED_DOCUMENT, [("a-stop", "b_code")]),
            [("a-stop", "b_code")])

    def test_a_missing_heading_is_an_error(self):
        with self.assertRaises(ValueError):
            coverage_rows("# No tables here\n")


class TestVerifyCapThresholds(unittest.TestCase):
    """SPEC A5: the script's caps equal the ones SKILL.md's verify phase
    states, and its result flips exactly at them."""

    def setUp(self):
        self.text = SKILL.read_text(encoding="utf-8")
        self.lineage, self.hard = read_cap_values(self.text)

    def verify_result(self, rounds, counts):
        table = case_table()
        workflow = table.wf(
            table.at("verify", "failed"),
            batch=table.batch_yaml(
                table.verify_rework(rounds=rounds, counts=counts)))
        outcome = table.run_script(workflow, None, table.BATCH)
        self.assertEqual(outcome.code, 0, outcome.stderr)
        return json.loads(outcome.stdout)

    def assert_below(self, result):
        self.assertEqual(result["action"], "stop")
        self.assertEqual(result["step"], "verify")
        self.assertEqual(result["stop_point"], "stop-condition-3")
        self.assertEqual(result["reason_code"], "step_needs_intervention")

    def assert_at(self, result):
        self.assertEqual(result["action"], "run_step")
        self.assertEqual(result["step"], "retrospect")
        self.assertIsNone(result["stop_point"])
        self.assertIsNone(result["reason_code"])

    def test_the_label_appears_once_and_the_values_are_positive(self):
        self.assertEqual(self.text.count(CAP_LABEL), 1)
        self.assertGreaterEqual(self.lineage, 1)
        self.assertGreaterEqual(self.hard, 1)

    def test_the_script_constants_equal_the_values_read_from_skill_md(self):
        script = load_script()
        self.assertEqual(script.LINEAGE_CAP, self.lineage)
        self.assertEqual(script.HARD_CAP, self.hard)

    def test_the_result_flips_exactly_at_the_lineage_cap(self):
        self.assert_below(self.verify_result(0, "{a: %d}" % (self.lineage - 1)))
        self.assert_at(self.verify_result(0, "{a: %d}" % self.lineage))

    def test_the_result_flips_exactly_at_the_hard_cap(self):
        self.assert_below(self.verify_result(self.hard - 1, "{}"))
        self.assert_at(self.verify_result(self.hard, "{}"))

    def test_the_reader_yields_other_values_on_a_forged_paragraph(self):
        self.assertEqual(read_cap_values(FORGED_CAP_PARAGRAPH), (4, 7))
        self.assertNotEqual(
            read_cap_values(FORGED_CAP_PARAGRAPH), (self.lineage, self.hard))

    def test_the_reader_rejects_a_paragraph_without_a_value(self):
        without_hard = FORGED_CAP_PARAGRAPH.replace("hard cap", "other cap")
        with self.assertRaises(ValueError):
            read_cap_values(without_hard)
        with self.assertRaises(ValueError):
            read_cap_values("no label here\n")


class TestInProcessLoad(unittest.TestCase):
    """The in-process load leaves no bytecode and restores the flag."""

    def test_a_load_restores_the_flag_and_writes_no_bytecode(self):
        for starting_value in (False, True):
            with self.subTest(starting_value=starting_value):
                previous = sys.dont_write_bytecode
                sys.dont_write_bytecode = starting_value
                try:
                    load_script()
                    self.assertEqual(sys.dont_write_bytecode, starting_value)
                finally:
                    sys.dont_write_bytecode = previous
                self.assertEqual(
                    list(SCRIPTS_DIR.glob("__pycache__/next-action*")), [])


if __name__ == "__main__":
    unittest.main()
