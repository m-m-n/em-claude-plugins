"""Document tests for interrupted-planner-plan-repair/task0003 (TS-14, TS-16):
the recording rules of the adoption in `references/phase-state.md`, and the
three row filters that find the abandoned-dispatch row.

Covers task0003's Acceptance Criteria
(feature-docs/interrupted-planner-plan-repair/tasks/task0003.md):

- AC-1: the `artifacts` row says that the adoption writes entries as well as
  the layer-5 recording, with the interrupted run's `request_id` as
  `produced_by`.
- AC-2: the `worker_runs` row says that the run the adoption moved to `failed`
  has no `self_write_set`.
- AC-3: the transitions table has exactly one adoption row from `dispatched`
  to `failed`, and it cites the procedure.
- AC-4: the lifecycle section says, after the "Exception" paragraph, that
  `active_request_id` returns to `null` in the adoption's commit.
- AC-6: each of the three row filters leaves out the adoption row only.

Every added sentence cites the procedure and is compared on
whitespace-normalized text. Standard library only.
"""

import re
import sys
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import test_git_binding_change_stop_create_spec_docs as binding_docs  # noqa: E402
import test_scope_verify_dispatch_order_docs as dispatch_docs  # noqa: E402
import test_scope_verify_precheck_order_docs as precheck_docs  # noqa: E402

PHASE_STATE_PATH = (
    TESTS_DIR.parent / "em-workflow" / "references" / "phase-state.md"
)

PROCEDURE_LABEL = "Adoption of an interrupted planner's plan"
CITATION = (
    "`references/phases/create-plan-phase.md`, section 3, "
    f'"{PROCEDURE_LABEL}"'
)


def _norm(text):
    return " ".join(text.split())


def _section(text, level, title):
    """The body of the heading `title`, up to the next heading of the same or
    a higher level; empty when the heading is absent."""
    mark = "#" * level
    match = re.search(
        rf"^{mark} {re.escape(title)}\n(.*?)(?=^#{{1,{level}}} |\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    return match.group(1) if match else ""


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _field_row(section, field):
    """The description cell of the field table's `field` row, or empty."""
    rows = [
        line for line in section.splitlines()
        if line.startswith(f"| `{field}` |")
    ]
    return _norm(rows[0].split("|", 2)[2]) if len(rows) == 1 else ""


def _adoption_rows(table):
    return [
        line for line in table.splitlines()
        if line.startswith("|")
        and _cells(line)[:2] == ["`dispatched`", "`failed`"]
        and PROCEDURE_LABEL in _norm(line)
    ]


def _sentence_with(text, *tokens):
    """The first sentence of `text` holding every token, or empty."""
    for sentence in re.split(r"(?<=\.)\s+(?=[A-Z`])", _norm(text)):
        if all(token in sentence for token in tokens):
            return sentence
    return ""


_DOCUMENT = PHASE_STATE_PATH.read_text(encoding="utf-8")
SCHEMA = _section(_DOCUMENT, 2, "Schema")
TRANSITIONS = _section(_DOCUMENT, 3, "worker_runs[].status transitions")
LIFECYCLE = _section(_DOCUMENT, 3, "active_request_id lifecycle")


class TestAC1ArtifactsRow(unittest.TestCase):
    def test_ac1_the_adoption_writes_entries_besides_the_layer5_recording(self):
        sentence = _sentence_with(
            _field_row(SCHEMA, "artifacts"),
            "layer-5 recording",
            "the adoption",
            "writes entries",
            "one per adopted file",
        )
        self.assertIn(CITATION, sentence)

    def test_ac1_produced_by_is_the_interrupted_runs_request_id(self):
        sentence = _sentence_with(
            _field_row(SCHEMA, "artifacts"),
            "the adoption",
            "`produced_by` is then the `request_id` of the interrupted run",
        )
        self.assertIn(CITATION, sentence)


class TestAC2WorkerRunsRow(unittest.TestCase):
    def test_ac2_the_run_the_adoption_failed_has_no_self_write_set(self):
        sentence = _sentence_with(
            _field_row(SCHEMA, "worker_runs"),
            "A run the adoption moved to `failed` has no `self_write_set`",
        )
        self.assertIn(CITATION, sentence)


class TestAC3TransitionRow(unittest.TestCase):
    def test_ac3_exactly_one_adoption_row_goes_from_dispatched_to_failed(self):
        self.assertEqual(len(_adoption_rows(TRANSITIONS)), 1, TRANSITIONS)

    def test_ac3_the_row_names_the_trigger_and_cites_the_procedure(self):
        rows = _adoption_rows(TRANSITIONS)
        self.assertEqual(len(rows), 1, TRANSITIONS)
        trigger = _norm(_cells(rows[0])[2])
        for token in (
            "plan files of an interrupted planner run are adopted",
            "`--batch` resume",
            CITATION,
        ):
            self.assertIn(token, trigger)

    def test_ac3_the_row_follows_the_other_dispatched_to_failed_rows(self):
        lines = [l for l in TRANSITIONS.splitlines() if l.startswith("| `")]
        pair = [
            i for i, l in enumerate(lines)
            if _cells(l)[:2] == ["`dispatched`", "`failed`"]
        ]
        self.assertEqual(pair, list(range(pair[0], pair[0] + len(pair))), lines)
        self.assertIn(PROCEDURE_LABEL, lines[pair[-1]])

    def test_the_row_finder_on_forged_tables(self):
        other = "| `dispatched` | `failed` | Dispatch abandoned |\n"
        adoption = f"| `dispatched` | `failed` | {PROCEDURE_LABEL} |\n"
        self.assertEqual(_adoption_rows(other), [])
        self.assertEqual(len(_adoption_rows(other + adoption + adoption)), 2)


class TestAC4Lifecycle(unittest.TestCase):
    def test_ac4_the_reset_is_in_the_adoptions_commit_after_the_exception(self):
        self.assertIn("**Exception**", LIFECYCLE)
        after = LIFECYCLE[LIFECYCLE.index("**Exception**"):]
        sentence = _sentence_with(
            after,
            "The adoption resets `active_request_id` to `null`",
            "points at the interrupted run",
            "in the same `commit-docs.sh` commit as the records",
        )
        self.assertIn(CITATION, sentence)


class TestAC6RowFilters(unittest.TestCase):
    """Each of the three filters leaves out the adoption row, and still finds
    a further `dispatched` -> `failed` row that no filter names."""

    ABANDONED = (
        "| `dispatched` | `failed` | Dispatch abandoned: the pinned `snapshot` "
        "exits `1` or `2`, or `Pre-dispatch verification` finds a mismatch "
        "(`references/phases/create-spec-phase.md`, \"Abandoned dispatch\") |"
    )
    TABLE = "\n".join((
        "| `dispatched` | `failed` / `completed` | Worker returns |",
        ABANDONED,
        f"| `dispatched` | `failed` | {PROCEDURE_LABEL} |",
    ))
    UNNAMED = TABLE + "\n| `dispatched` | `failed` | Some further trigger |"

    def _run_dispatch_order_check(self, table):
        check = dispatch_docs.TestAC3AbandonedDispatchPhaseState(
            "test_the_transition_table_names_the_abandoned_dispatch_trigger"
        )
        with mock.patch.object(dispatch_docs, "TRANSITIONS", table):
            getattr(check, check._testMethodName)()

    def test_ac6_the_dispatch_order_filter(self):
        self._run_dispatch_order_check(self.TABLE)
        with self.assertRaises(AssertionError):
            self._run_dispatch_order_check(self.UNNAMED)

    def test_ac6_the_precheck_order_filter(self):
        self.assertEqual(precheck_docs._abandoned_row(self.TABLE), self.ABANDONED)
        self.assertEqual(precheck_docs._abandoned_row(self.UNNAMED), "")

    def test_ac6_the_binding_change_filter(self):
        self.assertEqual(
            binding_docs._abandoned_rows(self.TABLE), [self.ABANDONED]
        )
        self.assertEqual(len(binding_docs._abandoned_rows(self.UNNAMED)), 2)


if __name__ == "__main__":
    unittest.main()
