"""Recurrence tests for the source of `expected.status` in the rework-planner's
`step_patches` (feature rework-review-expected-status, task0001).

A rework patch whose `review` entry carried the status of the top-level
`review:` summary block (`pending`) instead of the status of the `review`
step in `workflow[]` (`in_progress`) was rejected by the validator's
application rule 3 with `expected-mismatch`. `agents/rework-planner.md` now
states where the value comes from. This module pins that statement and
reproduces the failure state through the validator's `--dry-run-apply`, so a
recurrence is detected.

Covers task0001 Acceptance Criteria:

- AC-1: the `## Workflow patch, never a direct write` section states that
  `expected.status` is the current status of the `workflow[]` step with the
  same `step_id` (claim C1) and that the status of the `review:` summary
  block is not used (claim C2).
- AC-2: the same section states, for rework that starts from review, the
  current values `completed` for `implement` and `in_progress` for `review`
  (claim C3).
- AC-3: the docs-only round paragraph of that section states that its single
  `step_patches` entry follows the same rule (claim C4).
- AC-4: one matcher per claim, each rejecting a negative sample that lacks
  its claim, including the section text as it stood before this task.
- AC-5: under `--dry-run-apply`, the patch whose `review` entry expects the
  summary block's status is rejected with exactly one `expected-mismatch`
  error naming `step_patches[1]` and the current value `in_progress`; the
  patch that differs only in that value is accepted.

Standard-library imports only. Nothing is read from the repository's feature
docs: the workflow, the digest source and the patches are built in a
temporary directory.
"""

import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

AGENT_PATH = REPO_ROOT / "em-workflow" / "agents" / "rework-planner.md"
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "validate-worker-output.py"

SECTION_HEADING = "## Workflow patch, never a direct write"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def read(path):
    return Path(path).read_text(encoding="utf-8")


def collapse(text):
    """Whitespace-collapsed text, so the matchers survive line wraps."""
    return re.sub(r"\s+", " ", text).strip()


def section_text(text):
    """The section whose heading line is SECTION_HEADING, up to (excluding)
    the next `##` heading. Raises AssertionError when the heading is absent."""
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.strip() == SECTION_HEADING)
    except StopIteration:
        raise AssertionError(f"heading not found: {SECTION_HEADING!r}")
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if re.match(r"^##\s", lines[index]):
            end = index
            break
    return "\n".join(lines[start:end])


def paragraphs(text):
    """Blank-line separated blocks, each whitespace-collapsed."""
    return [collapse(block) for block in re.split(r"\n\s*\n", text) if block.strip()]


def docs_only_paragraphs(text):
    """The paragraphs that describe the docs-only round's patch shape: the
    ones holding both "docs-only round" and "origin step"."""
    return [p for p in paragraphs(text) if "docs-only round" in p and "origin step" in p]


# ---------------------------------------------------------------------------
# Matchers, one per claim (all work on whitespace-collapsed text)
# ---------------------------------------------------------------------------

# C1: expected.status comes from the workflow[] step with the same step_id.
C1_PATTERN = re.compile(
    r"`expected\.status` of (?:each|every) `step_patches` entry is the current "
    r"`status` of the step in `workflow\.yaml`'s `workflow\[\]` whose `id` "
    r"equals the entry's `step_id`"
)

# C2: the status of the review: summary block is not used.
C2_PATTERN = re.compile(
    r"the `status` of the `review:` summary block is not used", re.IGNORECASE
)

# C3: for rework that starts from review, implement is completed and review
# is in_progress.
C3_PATTERN = re.compile(
    r"for rework that starts from review, the current values are `completed` "
    r"for `implement` and `in_progress` for `review`",
    re.IGNORECASE,
)

# C4: the docs-only round's single entry follows the same rule.
C4_RULE_PATTERN = re.compile(
    r"`expected\.status` of that single entry follows the same rule"
)
C4_SOURCE_PATTERN = re.compile(
    r"current `status` of the origin step in `workflow\[\]`"
)


def states_c1(text):
    return bool(C1_PATTERN.search(collapse(text)))


def states_c2(text):
    return bool(C2_PATTERN.search(collapse(text)))


def states_c3(text):
    return bool(C3_PATTERN.search(collapse(text)))


def states_c4(paragraph):
    flat = collapse(paragraph)
    return bool(C4_RULE_PATTERN.search(flat)) and bool(C4_SOURCE_PATTERN.search(flat))


# ---------------------------------------------------------------------------
# Samples
# ---------------------------------------------------------------------------

GOOD_C1 = (
    "The `expected.status` of each `step_patches` entry is the current "
    "`status` of the step in `workflow.yaml`'s `workflow[]` whose `id` "
    "equals the entry's `step_id`."
)
GOOD_C2 = "The `status` of the `review:` summary block is not used for it."
GOOD_C3 = (
    "For rework that starts from review, the current values are `completed` "
    "for `implement` and `in_progress` for `review`."
)
GOOD_C4 = (
    "The `expected.status` of that single entry follows the same rule: it is "
    "the current `status` of the origin step in `workflow[]`, not the "
    "`status` of the `review:` summary block."
)

# The section as it stood at base_commit of this task (before the claims were
# added). Every matcher must reject it.
BASE_COMMIT_SECTION = """\
## Workflow patch, never a direct write

You never write `workflow.yaml`. Your `completed` result carries a
`workflow_patch` with `operation: append_rework`
(`tasks_patch.mode: append`, `expected_next_task_id` equal to the input's
`next_task_id`, `step_patches` returning `implement` — and `review` /
`verify` when applicable — to `pending`, and
`workflow.implement.base_commit` listed in `preserve`) per
`references/workflow-patch.md`; the orchestrator validates and applies it —
you propose the patch, you never apply it.

The shape above is the one for a round that has tasks. A docs-only round (the
round whose result corrects documents only, with no task) carries the same
operation in this shape instead: `tasks_patch.mode: append` with
`expected_next_task_id` equal to the input's `next_task_id` and empty
`tasks_patch.entries`; `step_patches` holds one entry, for the origin step only
(`verify` for a verify-sourced round, `review` for a review-sourced round),
returning it to `pending`; no `step_patches` entry targets `implement`;
`workflow.implement.base_commit` stays listed in `preserve`; and
`payload.rework_index` is present as an empty mapping.
"""


# ---------------------------------------------------------------------------
# Text pins (AC-1 to AC-4)
# ---------------------------------------------------------------------------


class MatcherNonVacuityTests(unittest.TestCase):
    """AC-4: each matcher accepts its claim and rejects samples lacking it."""

    def test_c1_accepts_its_claim(self):
        self.assertTrue(states_c1(GOOD_C1))

    def test_c1_accepts_a_line_wrapped_claim(self):
        self.assertTrue(states_c1(GOOD_C1.replace(" the current ", "\nthe current\n")))

    def test_c1_rejects_a_sample_that_lacks_it(self):
        self.assertFalse(states_c1(" ".join([GOOD_C2, GOOD_C3])))

    def test_c1_rejects_the_summary_block_as_the_source(self):
        sample = (
            "The `expected.status` of each `step_patches` entry is the `status` "
            "of the `review:` summary block."
        )
        self.assertFalse(states_c1(sample))

    def test_c1_rejects_the_base_commit_section(self):
        self.assertFalse(states_c1(BASE_COMMIT_SECTION))

    def test_c2_accepts_its_claim(self):
        self.assertTrue(states_c2(GOOD_C2))

    def test_c2_rejects_a_sample_that_lacks_it(self):
        self.assertFalse(states_c2(" ".join([GOOD_C1, GOOD_C3])))

    def test_c2_rejects_the_opposite_statement(self):
        sample = "The `status` of the `review:` summary block is used for it."
        self.assertFalse(states_c2(sample))

    def test_c2_rejects_the_base_commit_section(self):
        self.assertFalse(states_c2(BASE_COMMIT_SECTION))

    def test_c3_accepts_its_claim(self):
        self.assertTrue(states_c3(GOOD_C3))

    def test_c3_rejects_a_sample_that_lacks_it(self):
        self.assertFalse(states_c3(" ".join([GOOD_C1, GOOD_C2])))

    def test_c3_rejects_a_wrong_review_value(self):
        sample = (
            "For rework that starts from review, the current values are "
            "`completed` for `implement` and `pending` for `review`."
        )
        self.assertFalse(states_c3(sample))

    def test_c3_rejects_the_base_commit_section(self):
        self.assertFalse(states_c3(BASE_COMMIT_SECTION))

    def test_c4_accepts_its_claim(self):
        self.assertTrue(states_c4(GOOD_C4))

    def test_c4_rejects_a_paragraph_that_lacks_it(self):
        self.assertFalse(states_c4(" ".join([GOOD_C1, GOOD_C2, GOOD_C3])))

    def test_c4_rejects_the_base_commit_docs_only_paragraph(self):
        found = docs_only_paragraphs(BASE_COMMIT_SECTION)
        self.assertEqual(len(found), 1)
        self.assertFalse(states_c4(found[0]))

    def test_the_base_commit_section_has_the_docs_only_paragraph_to_locate(self):
        # The C4 matcher is only meaningful if the locator finds a paragraph.
        self.assertTrue(docs_only_paragraphs(BASE_COMMIT_SECTION))


class AgentSectionTests(unittest.TestCase):
    """AC-1, AC-2 and AC-3 over the real rework-planner.md."""

    @classmethod
    def setUpClass(cls):
        cls.section = section_text(read(AGENT_PATH))

    def test_ac1_states_the_source_of_expected_status(self):
        self.assertTrue(states_c1(self.section))

    def test_ac1_states_the_summary_block_is_not_used(self):
        self.assertTrue(states_c2(self.section))

    def test_ac2_states_the_review_started_values(self):
        self.assertTrue(states_c3(self.section))

    def test_ac3_docs_only_paragraph_states_the_same_rule(self):
        found = docs_only_paragraphs(self.section)
        self.assertTrue(found, "no paragraph describes the docs-only round")
        for paragraph in found:
            self.assertTrue(states_c4(paragraph), paragraph)


# ---------------------------------------------------------------------------
# Dry-run reproduction (AC-5)
# ---------------------------------------------------------------------------


def _load_validator():
    spec = importlib.util.spec_from_file_location("validate_worker_output", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


VWO = _load_validator()

NEXT_TASK_ID = "task0002"
IMPLEMENT_COMPLETED_TO_PENDING = {
    "expected": {"status": "completed"},
    "set": {"status": "pending"},
    "step_id": "implement",
}


def _fixture_workflow():
    """The state at the time of the failure: `review` is in_progress in
    `workflow[]` while the top-level `review:` summary block is pending."""
    return {
        "feature": "example",
        "project": {"license": "MIT"},
        "requirements": {"FR1": {"status": "ok", "tasks": [], "tests": [], "title": "x"}},
        "review": {"needs_rework": True, "status": "pending"},
        "schema_version": 1,
        "tasks": {
            "task0001": {
                "branch": "em-workflow/example/task0001",
                "complexity": "low",
                "domains": [],
                "files": ["x.go"],
                "notes": None,
                "plan": "tasks/task0001.md",
                "requirements": ["FR1"],
                "skills": [],
                "status": "merged",
                "title": "existing",
            }
        },
        "workflow": [
            {"completed_at_commit": "aaa", "id": "create-spec", "status": "completed"},
            {"id": "design", "skipped_reason": "no UI", "status": "skipped"},
            {"completed_at_commit": "bbb", "id": "create-plan", "status": "completed"},
            {"base_commit": "deadbeef", "id": "implement", "status": "completed"},
            {"id": "review", "status": "in_progress"},
            {"id": "verify", "status": "pending"},
            {"id": "retrospect", "status": "pending"},
        ],
    }


def _fixture_digest_source():
    return {
        "answers_digest": "sha256:" + "2" * 64,
        "digest_inputs": {"feature-docs/example/SPEC.md": "sha256:" + "1" * 64},
        "mode": "interactive",
        "value_inputs": {"task_description": None},
        "worker": "rework-planner",
        "workflow_blob": "8f17c04",
        "write_policy_digest": "sha256:" + "3" * 64,
    }


def _rework_patch(review_expected_status, digest_source):
    """An `append_rework` patch registering one new rework task and returning
    `implement` and `review` to pending. Its digest fields are bound to
    `digest_source` by the validator's own normalization."""
    return {
        "base_input_digest": VWO.normalize_json_sha256(digest_source),
        "base_workflow_blob": digest_source["workflow_blob"],
        "operation": "append_rework",
        "patch_id": "rework-p0001",
        "preserve": ["workflow.implement.base_commit"],
        "requirements_patch": None,
        "schema_version": 1,
        "step_patches": [
            copy.deepcopy(IMPLEMENT_COMPLETED_TO_PENDING),
            {
                "expected": {"status": review_expected_status},
                "set": {"status": "pending"},
                "step_id": "review",
            },
        ],
        "tasks_patch": {
            "entries": {
                NEXT_TASK_ID: {
                    "complexity": "medium",
                    "domains": ["auth"],
                    "files": ["src/auth.go"],
                    "initial_status": "pending",
                    "plan": "tasks/task0002.md",
                    "provenance": {
                        "review_round": 1,
                        "source": "review",
                        "source_ids": ["abc123"],
                    },
                    "requirements": ["FR1"],
                    "skills": ["backend-impl"],
                    "title": "Fix auth bypass",
                }
            },
            "expected_next_task_id": NEXT_TASK_ID,
            "mode": "append",
        },
    }


def _write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def _run_dry_run_apply(patch, workflow, digest_source):
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        _write_json(tmp_path / "input.json", patch)
        _write_json(tmp_path / "workflow.json", workflow)
        _write_json(tmp_path / "digest-source.json", digest_source)
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--kind", "workflow-patch",
                "--worker", "rework-planner",
                "--input", str(tmp_path / "input.json"),
                "--workflow", str(tmp_path / "workflow.json"),
                "--digest-source", str(tmp_path / "digest-source.json"),
                "--dry-run-apply",
            ],
            capture_output=True,
            text=True,
        )


def _errors_of(completed):
    """The validator prints its JSON report only when it has errors; an
    accepted patch prints nothing."""
    if not completed.stdout.strip():
        return []
    return json.loads(completed.stdout)["errors"]


class DryRunReproductionTests(unittest.TestCase):
    """AC-5: the failure state is reproduced through the validator."""

    def setUp(self):
        self.workflow = _fixture_workflow()
        self.digest_source = _fixture_digest_source()
        # P-bad carries the summary block's status; P-good the step's.
        self.bad = _rework_patch("pending", self.digest_source)
        self.good = _rework_patch("in_progress", self.digest_source)

    def test_fixture_review_statuses_differ_as_in_the_failure(self):
        review_step = next(s for s in self.workflow["workflow"] if s["id"] == "review")
        self.assertEqual(review_step["status"], "in_progress")
        self.assertEqual(self.workflow["review"]["status"], "pending")
        self.assertIs(self.workflow["review"]["needs_rework"], True)
        self.assertNotEqual(review_step["status"], self.workflow["review"]["status"])

    def test_fixture_implement_step_is_completed_with_a_base_commit(self):
        implement = next(s for s in self.workflow["workflow"] if s["id"] == "implement")
        self.assertEqual(implement["status"], "completed")
        self.assertTrue(implement["base_commit"])

    def test_the_two_patches_differ_only_in_the_review_expected_status(self):
        self.assertNotEqual(self.bad, self.good)
        aligned = copy.deepcopy(self.bad)
        aligned["step_patches"][1]["expected"]["status"] = self.good["step_patches"][1][
            "expected"
        ]["status"]
        self.assertEqual(aligned, self.good)
        self.assertEqual(self.bad["step_patches"][1]["step_id"], "review")

    def test_patch_with_the_summary_block_status_is_rejected_for_the_review_entry(self):
        completed = _run_dry_run_apply(self.bad, self.workflow, self.digest_source)
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        errors = _errors_of(completed)
        self.assertEqual([e["code"] for e in errors], ["expected-mismatch"], errors)
        message = errors[0]["message"]
        self.assertIn("step_patches[1]", message)
        self.assertIn("'in_progress'", message)

    def test_patch_with_the_step_status_is_accepted(self):
        completed = _run_dry_run_apply(self.good, self.workflow, self.digest_source)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(_errors_of(completed), [])


if __name__ == "__main__":
    unittest.main()
