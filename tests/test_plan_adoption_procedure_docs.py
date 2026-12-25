"""Document tests for interrupted-planner-plan-repair/task0002: the procedure
by which create-plan adopts the plan of an interrupted planner.

Covers task0002's Acceptance Criteria
(feature-docs/interrupted-planner-plan-repair/tasks/task0002.md):

- AC-1: section 3 of `create-plan-phase.md` holds the labelled part before
  "Resume after the planner's self-writes.", with its scope of application.
- AC-2: the part names every position of D2, and the clean-worktree bullet of
  section 2 says that the adoption runs first.
- AC-3: the invocation, the escaping of each value and the handling of paths.
- AC-4: the outcomes for a script failure, blocking paths and files that are
  not recognized.
- AC-5: the records, the one commit before the dispatch and the two failures.
- AC-6: the action rule is cited and no action is named.
- AC-7: the matchers fire on forged text.

Method: the part is located by its label and ends at the next paragraph of
section 3 that the document already held, so text elsewhere in the document
cannot satisfy a check. Comparison is on whitespace-normalized text. Standard
library only; the module reads documents and never runs a script.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
CREATE_PLAN_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"

LABEL = "**Adoption of an interrupted planner's plan.**"
NEXT_PARAGRAPH = "**Resume after the planner's self-writes.**"
INVOCATION = (
    "python3 {adoption_script} --worktree {integration worktree} --feature {feature}"
)
ACTION_RULE = "How the orchestrator chooses each target's action before dispatch"
UPSERT_MANY = "phase-state.py upsert-many"

# Decision D2 of IMPLEMENTATION.md: everything the adoption runs before.
D2_POSITIONS = (
    "before the clean check of section 2",
    "before the commit of section 2's reclassification gate",
    "before the `in_progress` reset of section 3",
    "before the action choice of section 4",
    "before the Precheck of the Dispatch order",
)

ACTION_NAMES = (
    "create_new",
    "replace_own",
    "replace_authorized",
    "preserve",
    "extend_only",
    "amend_other_feature",
    "replace_all",
)


def _norm(text):
    return " ".join(text.split())


def _section(text, title):
    """The body of the one `## ` section titled `title`."""
    parts = re.split(r"(?m)^## ", text)
    hits = [p for p in parts if p.split("\n", 1)[0] == title]
    if len(hits) != 1:
        raise AssertionError(f"expected one section {title!r}, found {len(hits)}")
    return hits[0].split("\n", 1)[1]


def _part(section):
    """The labelled part, up to the paragraph that follows it; empty when the
    label or that paragraph is absent or they are out of order."""
    start = section.find(LABEL)
    end = section.find(NEXT_PARAGRAPH)
    return section[start:end] if 0 <= start < end else ""


def _sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", _norm(text)) if s]


def _sentence_with(text, *tokens):
    for sentence in _sentences(text):
        if all(t in sentence for t in tokens):
            return sentence
    raise AssertionError(f"no sentence contains all of {tokens!r}")


def _in_order(text, tokens):
    flat = _norm(text)
    positions = [flat.find(t) for t in tokens]
    return -1 not in positions and positions == sorted(set(positions))


def _missing_positions(text):
    flat = _norm(text)
    return [p for p in D2_POSITIONS if p not in flat]


def _named_actions(text):
    return [n for n in ACTION_NAMES if f"`{n}`" in text]


def _order_of_outcomes(text):
    """The outcomes are decided before anything is recorded or committed."""
    return _in_order(
        text,
        (
            "exit code other than 0",
            "`blocking` is not empty",
            "both `recognized` and `blocking` are empty",
            UPSERT_MANY,
            "one `commit-docs.sh` commit",
            "dispatch the planner",
        ),
    )


_DOCUMENT = CREATE_PLAN_PATH.read_text(encoding="utf-8")
SECTION_2 = _section(_DOCUMENT, "2. Preconditions")
SECTION_3 = _section(_DOCUMENT, "3. Reconcile on entry")
PART = _part(SECTION_3)


class _PartTestCase(unittest.TestCase):
    def setUp(self):
        self.assertTrue(PART, "section 3 holds no adoption part")


class TestAC1PartAndItsScope(_PartTestCase):
    def test_the_label_is_used_once_and_adds_no_heading(self):
        self.assertEqual(_DOCUMENT.count(LABEL), 1)
        self.assertIsNone(re.search(r"(?m)^#", PART))

    def test_the_part_follows_the_opening_paragraph_of_section_3(self):
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", SECTION_3) if p.strip()]
        self.assertTrue(paragraphs[0].startswith("Apply the Resume decision table"))
        self.assertTrue(paragraphs[1].startswith(LABEL))

    def test_it_applies_only_to_a_batch_resume_with_a_phase_state_file(self):
        sentence = _sentence_with(PART, "only", "`--batch` resume")
        self.assertIn("`phase-state/create-plan.yaml` exists", sentence)

    def test_interactive_execution_keeps_its_handling(self):
        sentence = _sentence_with(PART, "Interactive execution")
        self.assertIn("performs no adoption", sentence)
        self.assertIn("keeps its handling", sentence)

    def test_legacy_case_and_section_13_do_not_change(self):
        sentence = _sentence_with(PART, "Legacy feature compatibility", "section 13")
        self.assertIn("does not exist", sentence)
        self.assertIn("do not change", sentence)


class TestAC2Position(_PartTestCase):
    def test_the_part_names_every_position_of_d2(self):
        self.assertEqual(_missing_positions(PART), [])

    def test_the_clean_bullet_of_section_2_says_the_adoption_runs_first(self):
        start = SECTION_2.index("- **The integration worktree must be clean")
        bullet = SECTION_2[start:SECTION_2.index("\n- ", start + 2)]
        sentence = _sentence_with(bullet, "`--batch` resume", "adoption of section 3")
        self.assertIn("before this check", sentence)
        self.assertIn("applies as written", sentence)

    def test_probe_fires_on_a_text_that_drops_one_position(self):
        for dropped in D2_POSITIONS:
            forged = ", ".join(p for p in D2_POSITIONS if p != dropped)
            with self.subTest(dropped=dropped):
                self.assertEqual(_missing_positions(forged), [dropped])


class TestAC3CallAndPaths(_PartTestCase):
    def test_the_invocation_of_c1(self):
        self.assertIn(INVOCATION, [line.strip() for line in PART.splitlines()])
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/scripts/plan-adoption.py", PART)

    def test_each_value_is_escaped_as_one_whole_argument(self):
        sentence = _sentence_with(PART, "escaped for the shell", "one whole argument")
        self.assertIn("Each substituted value", sentence)
        self.assertIn("no placeholder is left", sentence)

    def test_the_result_members_and_the_read_only_script(self):
        self.assertTrue(_sentence_with(PART, "`recognized`", "may be adopted"))
        self.assertTrue(_sentence_with(PART, "`blocking`", "prevent the adoption"))
        sentence = _sentence_with(PART, "read-only")
        self.assertIn("conditions of recognition", sentence)

    def test_no_returned_path_reaches_a_command_line(self):
        sentence = _sentence_with(PART, "No returned path", "command line")
        self.assertTrue(sentence)
        sentence = _sentence_with(PART, "quoting rule", "`references/artifact-digest.md`")
        self.assertTrue(sentence)


class TestAC4Outcomes(_PartTestCase):
    def test_a_script_failure_adopts_nothing_and_continues(self):
        sentence = _sentence_with(PART, "exit code other than 0", "adopt nothing")
        for token in (
            "continue the existing processing",
            "clean check of section 2",
            "create-plan.artifact-overwrite",
        ):
            self.assertIn(token, sentence)

    def test_blocking_paths_abort_without_dispatching(self):
        sentence = _sentence_with(PART, "`blocking` is not empty")
        for token in (
            "adopt nothing",
            "commit nothing",
            "abort without dispatching",
            "report the paths",
        ):
            self.assertIn(token, sentence)

    def test_nothing_recognized_writes_nothing(self):
        sentence = _sentence_with(PART, "both `recognized` and `blocking` are empty")
        self.assertIn("write nothing", sentence)
        self.assertIn("continue the existing processing", sentence)

    def test_an_unrecognized_tracked_file_keeps_the_overwrite_decision(self):
        sentence = _sentence_with(PART, "tracked file", "not recognized")
        for token in (
            "create-plan.artifact-overwrite",
            "file by file",
            "other files are adopted",
        ):
            self.assertIn(token, sentence)

    def test_the_outcomes_come_before_the_writes(self):
        self.assertTrue(_order_of_outcomes(PART))

    def test_probe_fires_on_a_part_that_commits_before_the_blocking_check(self):
        forged = (
            "exit code other than 0. Store with phase-state.py upsert-many, make "
            "one `commit-docs.sh` commit, then when `blocking` is not empty stop; "
            "both `recognized` and `blocking` are empty; dispatch the planner."
        )
        self.assertFalse(_order_of_outcomes(forged))


class TestAC5RecordingAndCommit(_PartTestCase):
    def test_the_artifact_record_of_each_recognized_file(self):
        sentence = _sentence_with(PART, "one `artifact` record", "recognized file")
        for token in ("`path`", "`sha256`", "`produced_by`", "`request_id`"):
            self.assertIn(token, sentence)

    def test_the_status_change_of_each_dispatched_run(self):
        sentence = _sentence_with(PART, "one `worker_run` record", "`dispatched`")
        for token in ("in full", "only `status`", "`failed`"):
            self.assertIn(token, sentence)

    def test_the_records_are_one_document_and_one_call(self):
        self.assertEqual(_norm(PART).count(UPSERT_MANY), 1)
        sentence = _sentence_with(PART, UPSERT_MANY, "one document")
        for token in ("its file-writing tool", "outside the integration worktree"):
            self.assertIn(token, sentence)
        self.assertTrue(_sentence_with(PART, "`references/phase-state.md`", "records"))

    def test_active_request_id_is_reset_and_no_self_write_set_is_written(self):
        sentence = _sentence_with(PART, "`active_request_id` to null", "interrupted run")
        self.assertTrue(sentence)
        self.assertTrue(_sentence_with(PART, "No `self_write_set` is written"))

    def test_a_recording_failure_stops_the_phase_without_a_commit(self):
        sentence = _sentence_with(PART, "`protocol_error`", "exit other than 0")
        for token in ("do not commit", "stop the phase", "report"):
            self.assertIn(token, sentence)

    def test_one_commit_holds_all_of_it(self):
        sentence = _sentence_with(PART, "one `commit-docs.sh` commit", "expected base tip")
        self.assertIn("phase-state write requires", sentence)
        sentence = _sentence_with(PART, "The commit holds")
        for token in (
            "recognized untracked files",
            "`artifacts` records",
            "status change to `failed`",
            "`active_request_id` change",
        ):
            self.assertIn(token, sentence)

    def test_exit_4_follows_the_phase_state_recovery(self):
        sentence = _sentence_with(PART, "exit 4", "Phase-state exit-4 recovery")
        self.assertIn("`references/phase-state.md`", sentence)

    def test_the_planner_is_dispatched_after_the_commit_with_a_new_request_id(self):
        sentence = _sentence_with(PART, "After the commit", "new `request_id`")
        for token in (
            "Resume decision table",
            "Dispatch order",
            "`references/phases/create-spec-phase.md`",
        ):
            self.assertIn(token, sentence)


class TestAC6ActionRuleIsCited(_PartTestCase):
    def test_the_action_rule_is_cited(self):
        sentence = _sentence_with(PART, ACTION_RULE)
        self.assertIn("`references/contracts/spec-writer-contract.md`", sentence)

    def test_no_action_is_named(self):
        self.assertEqual(_named_actions(PART), [])

    def test_probe_fires_on_a_part_that_names_an_action(self):
        self.assertEqual(
            _named_actions("give each adopted file `replace_own`"), ["replace_own"]
        )


class TestAC7PartSlicing(unittest.TestCase):
    """Text outside the part cannot satisfy a check."""

    def test_probe_the_part_is_empty_without_the_label(self):
        self.assertEqual(_part(NEXT_PARAGRAPH + " text"), "")

    def test_probe_the_part_is_empty_when_it_follows_the_next_paragraph(self):
        self.assertEqual(_part(NEXT_PARAGRAPH + "\n\n" + LABEL), "")

    def test_probe_the_part_stops_before_the_next_paragraph(self):
        forged = LABEL + " inside.\n\n" + NEXT_PARAGRAPH + " outside."
        self.assertNotIn("outside", _part(forged))


if __name__ == "__main__":
    unittest.main()
