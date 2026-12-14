"""Case table and CLI contract checks for `em-workflow/scripts/next-action.py`
(develop-next-action-script task0001: FR1-FR11, TS-1 to TS-10, TM-1 to TM-3).

The script returns the develop orchestrator's next action as one JSON object
(IMPLEMENTATION.md C1, C2, D2). The expected result of every row of the case
table below was derived from the prose at base_commit, and each row names the
passage it was derived from (IMPLEMENTATION.md D5): a stop condition number or
a Step B bold label of `skills/develop/SKILL.md`, the Precedence rule of
`references/batch-terminal-line.md`, or, for undecidable input, SPEC.md A9 and
IMPLEMENTATION.md C1 (no base prose decides those).

Every row runs the script as a separate `python3` process against a temporary
fixture directory (`workflow.yaml`, optional `phase-state/rework.yaml`), so no
bytecode of the script is ever written and no YAML library is imported here.
Fixtures are YAML text. The outcome of a row is computed once per process and
reused by every check that reads it.

The case table, the helpers and the runner are also read by
`tests/test_next_action_stop_point_coverage.py`.
"""

import ast
import collections
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
SCRIPT = REPO_ROOT / "em-workflow" / "scripts" / "next-action.py"
COVERAGE_MODULE = TESTS_DIR / "test_next_action_stop_point_coverage.py"

STEP_IDS = (
    "create-spec", "design", "create-plan", "implement", "review", "verify",
    "retrospect",
)
STATUSES = (
    "pending", "in_progress", "completed", "failed", "needs_update", "skipped",
)
ACTIONS = ("run_step", "auto_resume", "stop", "step_c")
MEMBERS = ("action", "step", "stop_point", "reason_code", "write_set")
LAST_COMMIT_KINDS = (
    "step-completed", "retrospect-completed", "verify-rework", "auto-reentry",
)

# The closed vocabularies of IMPLEMENTATION.md C1 for the output: the stop
# points of the Stop point coverage table and the reason codes of the Stop
# reason codes table of batch-terminal-line.md, plus `none`.
STOP_POINT_VOCABULARY = (
    "stop-condition-2", "stop-condition-3", "stop-condition-4",
    "stop-condition-6", "fail-closed-abort", "policy-option-unavailable",
    "command-refusal", "implement-second-failure", "verify-rework-cap",
    "step-c-abort", "step-a-abort", "docs-commit-conflict",
    "no-work-required", "unmapped-terminating-stop",
)
REASON_CODE_VOCABULARY = (
    "none", "step_stuck", "step_needs_intervention",
    "workflow_yaml_unparseable", "git_setup_aborted", "gate_fail_closed",
    "gate_option_unavailable", "implement_task_failed",
    "verify_rework_cap_reached", "completion_aborted",
    "feature_resolution_aborted", "docs_commit_conflict_aborted",
    "no_work_required", "unmapped_stop",
)
WRITE_SET_KEYS = (
    "workflow.implement.status", "workflow.implement.failed_kind",
    "batch.infra_resume.rounds",
)

# The shell-free canary of the object-construction rows: a loader that built
# the tagged object would create this entry in the fixture directory (the
# script runs with the fixture directory as its working directory).
CANARY = "tm1-canary"

NONZERO = "non-zero exit, empty stdout, one stderr line"
DIRECTORY = "a directory stands where workflow.yaml should be"
NO_FIELD = object()

# The base_commit passages the rows are derived from (IMPLEMENTATION.md D5).
SOURCES = {
    "sc1": "SKILL.md stop condition 1",
    "sc2": "SKILL.md stop condition 2",
    "sc3": "SKILL.md stop condition 3",
    "sc4": "SKILL.md stop condition 4",
    "sc7": "SKILL.md stop condition 7 and the --once phase boundary section",
    "step-b": "SKILL.md Step B: the first step that is neither completed nor skipped",
    "priority": "SKILL.md Step B label 停止条件 3 との優先関係",
    "verify-cap": "SKILL.md Step B label batch: verify の cap 到達に対する停止条件の例外",
    "failed-kind": "SKILL.md Step B label batch: implement の failed_kind による自動再開",
    "precedence": "batch-terminal-line.md Precedence rule",
    "undecidable": "SPEC.md A9 and IMPLEMENTATION.md C1 undecidable input (no base prose decides it)",
}

# Every branch of the evaluation flow (IMPLEMENTATION.md C2, D2) needs a row.
REQUIRED_BRANCHES = (
    "fr4-yaml-error", "fr4-all-done", "fr4-first-open-step", "fr4-run-step",
    "fr5-create-spec-unconsumed", "fr5-create-spec-consumed",
    "fr5-create-spec-no-record", "fr5-create-spec-no-rework-file",
    "fr5-create-plan", "fr5-other-needs-update",
    "fr6-decision", "fr6-absent", "fr6-infra-interactive",
    "fr6-infra-batch-below-cap", "fr6-infra-batch-at-cap",
    "fr6-abort-stop-point", "fr6-unset-defaults",
    "fr7-lineage-cap", "fr7-hard-cap", "fr7-below-caps", "fr7-interactive",
    "fr7-next-step-run", "fr7-no-step-remaining", "fr7-other-failed",
    "fr8-stuck", "fr8-single-execution", "fr8-different-steps",
    "fr9-step-completed", "fr9-retrospect-completed", "fr9-verify-rework",
    "fr9-auto-reentry", "fr9-once-no-last-commit", "fr9-no-once",
    "fr10-boundary-before-yaml", "fr10-boundary-before-stop-condition-3",
    "fr10-stop-condition-3-before-stuck", "fr10-abort-stop-point-before-stuck",
    "a9-undecidable", "tm1-object-tag",
)
# The SPEC.md Edge Case rows that concern the script (the last one, about the
# FORBIDDEN_LITERALS of an existing SKILL.md test, concerns documents only).
SPEC_EDGE_CASES = (
    "edge-1-no-batch-block", "edge-2-failed-without-failed-kind",
    "edge-3-second-failure-abort", "edge-4-control-character-or-plan-path",
    "edge-5-same-cause-write-rejection", "edge-6-cap-reached-to-retrospect",
    "edge-7-retrospect-completed",
)

Row = collections.namedtuple(
    "Row",
    "name group source tags workflow rework args expect offender field raw",
)
Outcome = collections.namedtuple(
    "Outcome", "code stdout stderr fixture unchanged canary",
)


def row(name, group, source, tags, workflow, expect, *, rework=None, args=(),
        offender=None, field=None, raw=False):
    return Row(name, group, SOURCES[source], tuple(tags), workflow, rework,
               tuple(args), expect, offender, field, raw)


def res(action, step=None, stop_point=None, reason_code=None, write_set=()):
    return {
        "action": action, "step": step, "stop_point": stop_point,
        "reason_code": reason_code, "write_set": list(write_set),
    }


def resume_write_set(rounds):
    return [
        {"key": "workflow.implement.status", "value": "pending"},
        {"key": "workflow.implement.failed_kind", "value": None},
        {"key": "batch.infra_resume.rounds", "value": rounds},
    ]


def at(step, status, *, before="completed", after="pending", override=None):
    """Statuses of the seven steps: `before` ahead of `step`, `status` on it,
    `after` behind it, then the explicit `override` entries."""
    index = STEP_IDS.index(step)
    statuses = {}
    for position, step_id in enumerate(STEP_IDS):
        if position < index:
            statuses[step_id] = before
        elif position == index:
            statuses[step_id] = status
        else:
            statuses[step_id] = after
    statuses.update(override or {})
    return statuses


def all_steps(status):
    return {step_id: status for step_id in STEP_IDS}


def wf(statuses, *, failed_kind=NO_FIELD, batch=None, head=""):
    lines = ["schema_version: 1", "feature: demo"]
    if head:
        lines.append(head)
    lines.append("workflow:")
    for step_id in STEP_IDS:
        lines.append("- id: %s" % step_id)
        lines.append("  status: %s" % statuses[step_id])
        if step_id == "implement" and failed_kind is not NO_FIELD:
            lines.append("  failed_kind: %s" % failed_kind)
    text = "\n".join(lines) + "\n"
    if batch is not None:
        text += batch
    return text


def batch_yaml(*sections, raw=None):
    if raw is not None:
        return raw
    if not sections:
        return "batch: {}\n"
    return "batch:\n" + "".join(sections)


def infra_resume(rounds=None, cap=None):
    if rounds is None and cap is None:
        return "  infra_resume: {}\n"
    text = "  infra_resume:\n"
    if rounds is not None:
        text += "    rounds: %s\n" % rounds
    if cap is not None:
        text += "    cap: %s\n" % cap
    return text


def verify_rework(rounds=None, counts=None):
    if rounds is None and counts is None:
        return "  verify_rework: {}\n"
    text = "  verify_rework:\n"
    if rounds is not None:
        text += "    rounds: %s\n" % rounds
    if counts is not None:
        text += "    failed_id_counts: %s\n" % counts
    return text


def spec_change_record(consumed=None):
    text = (
        "schema_version: 1\nphase: rework\nspec_change:\n"
        "  reason: demo\n  origin_kind: verify\n  origin_id: abc123\n"
        "  recorded_at_commit: a3c91f2\n  replan_authorized: true\n"
    )
    if consumed is not None:
        text += "  consumed: %s\n" % consumed
    return text


def hist(step, before, after):
    return ("--history", step, before, after)


def last_commit(kind, step):
    return ("--last-commit", kind, step)


BATCH = ("--batch",)
ONCE = ("--once",)
ABORT = ("--abort-stop-point", "implement-second-failure")


def run(step):
    return res("run_step", step)


def stop3(step):
    return res("stop", step, "stop-condition-3", "step_needs_intervention")


def stuck(step):
    return res("stop", step, "stop-condition-2", "step_stuck")


def boundary(step):
    return res("stop", step, None, "none")


def resume(rounds):
    return res("auto_resume", "implement", None, None, resume_write_set(rounds))


YAML_STOP = res("stop", None, "stop-condition-4", "workflow_yaml_unparseable")
SECOND_FAILURE = res(
    "stop", "implement", "implement-second-failure", "implement_task_failed")
ALL_DONE = res("step_c", None, None, "none")
CAP_DONE = res("step_c", None, "verify-rework-cap", "verify_rework_cap_reached")


def build_rows():
    rows = []
    add = rows.append
    done = all_steps("completed")

    # --- Stop condition 1 and Step B's selection: completion (TS-1) --------
    add(row("all-steps-completed", "completion", "sc1", ("fr4-all-done",),
            wf(done), ALL_DONE))
    add(row("design-skipped-others-completed", "completion", "sc1",
            ("fr4-all-done",),
            wf(at("design", "skipped", after="completed")), ALL_DONE))
    add(row("tier-skipped-design-and-create-plan", "completion", "sc1",
            ("fr4-all-done",),
            wf({**done, "design": "skipped", "create-plan": "skipped"}),
            ALL_DONE))

    # --- Stop condition 4: YAML parse error (TS-2) -------------------------
    for name, text in (
        ("yaml-unterminated-flow-sequence", "workflow: [\n"),
        ("yaml-mapping-value-not-allowed", "a: b: c\n"),
        ("yaml-sequence-then-mapping", "- a\nb: c\n"),
        ("yaml-two-documents", "a: 1\n---\nb: 2\n"),
        ("yaml-impossible-date", "created: 2026-13-45\nworkflow: []\n"),
        ("yaml-invalid-utf8", b"workflow: [\x80\x81]\n"),
    ):
        add(row(name, "yaml", "sc4", ("fr4-yaml-error",), text, YAML_STOP))

    # --- TM-1: object-construction tags are never built --------------------
    tag = "!!python/object/apply:os.mkdir [%s]" % CANARY
    add(row("workflow-carries-an-object-construction-tag", "object-tags", "sc4",
            ("fr4-yaml-error", "tm1-object-tag"),
            "workflow: %s\n" % tag, YAML_STOP, offender="python/object"))
    add(row("object-construction-tag-in-a-field-the-decision-does-not-read",
            "object-tags", "sc4", ("fr4-yaml-error", "tm1-object-tag"),
            "schema_version: %s\nworkflow: []\n" % tag, YAML_STOP,
            offender="python/object"))
    add(row("rework-carries-an-object-construction-tag", "object-tags",
            "undecidable", ("a9-undecidable", "tm1-object-tag"),
            wf(at("create-spec", "needs_update")), NONZERO,
            rework="spec_change: %s\n" % tag, offender="python/object",
            field="rework.yaml"))

    # --- Create-spec needs_update and the spec_change record (TS-3) --------
    needs_spec = wf(at("create-spec", "needs_update"))
    add(row("create-spec-needs-update-record-unconsumed", "spec-change",
            "priority", ("fr5-create-spec-unconsumed",), needs_spec,
            run("create-spec"), rework=spec_change_record("false")))
    add(row("create-spec-needs-update-record-without-consumed-flag",
            "spec-change", "priority", ("fr5-create-spec-unconsumed",),
            needs_spec, run("create-spec"), rework=spec_change_record()))
    add(row("create-spec-needs-update-record-consumed", "spec-change",
            "priority", ("fr5-create-spec-consumed",), needs_spec,
            stop3("create-spec"), rework=spec_change_record("true")))
    add(row("create-spec-needs-update-rework-without-spec-change",
            "spec-change", "priority", ("fr5-create-spec-no-record",),
            needs_spec, stop3("create-spec"),
            rework="schema_version: 1\nphase: rework\n"))
    add(row("create-spec-needs-update-spec-change-null", "spec-change",
            "priority", ("fr5-create-spec-no-record",), needs_spec,
            stop3("create-spec"), rework="spec_change:\n"))
    add(row("create-spec-needs-update-no-rework-file", "spec-change",
            "priority", ("fr5-create-spec-no-rework-file",), needs_spec,
            stop3("create-spec")))
    add(row("create-spec-needs-update-unconsumed-ignores-the-abort-flag",
            "spec-change", "priority", ("fr5-create-spec-unconsumed",),
            needs_spec, run("create-spec"),
            rework=spec_change_record("false"), args=ABORT))
    add(row("create-spec-needs-update-unconsumed-but-stuck", "spec-change",
            "sc2", ("fr8-stuck",), needs_spec, stuck("create-spec"),
            rework=spec_change_record("false"),
            args=hist("create-spec", "needs_update", "needs_update") * 2))
    add(row("create-spec-pending-does-not-read-rework", "spec-change",
            "step-b", ("fr4-run-step",), wf(at("create-spec", "pending")),
            run("create-spec"), rework="a: [\n"))

    # --- Create-plan needs_update (TS-4) -----------------------------------
    needs_plan = wf(at("create-plan", "needs_update"))
    add(row("create-plan-needs-update-no-rework-file", "create-plan",
            "priority", ("fr5-create-plan",), needs_plan, run("create-plan")))
    add(row("create-plan-needs-update-consumed-record-is-not-consulted",
            "create-plan", "priority", ("fr5-create-plan",), needs_plan,
            run("create-plan"), rework=spec_change_record("true")))
    add(row("create-plan-needs-update-unparseable-rework-is-not-read",
            "create-plan", "priority", ("fr5-create-plan",), needs_plan,
            run("create-plan"), rework="a: [\n"))
    add(row("create-plan-needs-update-but-stuck", "create-plan", "sc2",
            ("fr8-stuck",), needs_plan, stuck("create-plan"),
            args=hist("create-plan", "needs_update", "needs_update") * 2))

    # --- Other steps: needs_update / failed stop (TS-5) --------------------
    for step in ("design", "implement", "review", "verify", "retrospect"):
        add(row("%s-needs-update" % step, "other-steps", "sc3",
                ("fr5-other-needs-update",),
                wf(at(step, "needs_update")), stop3(step)))
    for step in ("create-spec", "design", "create-plan", "review",
                 "retrospect"):
        add(row("%s-failed" % step, "other-steps", "sc3", ("fr7-other-failed",),
                wf(at(step, "failed")), stop3(step)))
        add(row("%s-failed-batch" % step, "other-steps", "sc3",
                ("fr7-other-failed",), wf(at(step, "failed")), stop3(step),
                args=BATCH))
    add(row("review-failed-ignores-the-abort-flag", "other-steps", "sc3",
            ("fr7-other-failed",), wf(at("review", "failed")), stop3("review"),
            args=ABORT))
    add(row("implement-needs-update-ignores-the-abort-flag", "other-steps",
            "sc3", ("fr5-other-needs-update",),
            wf(at("implement", "needs_update")), stop3("implement"),
            args=ABORT))
    add(row("stop-condition-3-wins-over-stop-condition-2", "other-steps", "sc3",
            ("fr10-stop-condition-3-before-stuck",),
            wf(at("review", "needs_update")), stop3("review"),
            args=hist("review", "needs_update", "needs_update") * 2))
    add(row("first-open-step-wins-over-a-later-failed-step", "other-steps",
            "step-b", ("fr4-first-open-step",),
            wf(at("design", "pending", override={"implement": "failed"}),
               failed_kind="decision"),
            run("design")))
    add(row("skipped-step-is-passed-over", "other-steps", "step-b",
            ("fr4-first-open-step",),
            wf(at("create-plan", "pending", override={"design": "skipped"})),
            run("create-plan")))

    # --- The step to run: pending and in_progress of every step ------------
    for step in STEP_IDS:
        for status in ("pending", "in_progress"):
            add(row("%s-%s" % (step, status.replace("_", "-")), "run-step",
                    "step-b", ("fr4-run-step",), wf(at(step, status)),
                    run(step)))

    # --- Stop condition 2: stuck (TS-9) ------------------------------------
    add(row("stuck-implement-in-progress-twice", "stuck", "sc2",
            ("fr8-stuck",), wf(at("implement", "in_progress")),
            stuck("implement"),
            args=hist("implement", "in_progress", "in_progress") * 2))
    add(row("stuck-create-plan-pending-twice", "stuck", "sc2", ("fr8-stuck",),
            wf(at("create-plan", "pending")), stuck("create-plan"),
            args=hist("create-plan", "pending", "pending") * 2))
    add(row("stuck-with-a-different-status-pair-each-time", "stuck", "sc2",
            ("fr8-stuck",), wf(at("review", "pending")), stuck("review"),
            args=hist("review", "in_progress", "in_progress")
            + hist("review", "pending", "pending")))
    add(row("stuck-in-batch-mode", "stuck", "sc2", ("fr8-stuck",),
            wf(at("implement", "in_progress")), stuck("implement"),
            args=BATCH + hist("implement", "in_progress", "in_progress") * 2))
    add(row("stuck-is-decided-without-a-once-boundary", "stuck", "sc2",
            ("fr8-stuck",), wf(at("implement", "in_progress")),
            stuck("implement"),
            args=ONCE + hist("implement", "in_progress", "in_progress") * 2))
    add(row("one-non-advancing-execution-is-not-stuck", "stuck", "sc2",
            ("fr8-single-execution",), wf(at("implement", "in_progress")),
            run("implement"),
            args=hist("implement", "in_progress", "in_progress")))
    add(row("two-executions-of-different-steps-are-not-stuck", "stuck", "sc2",
            ("fr8-different-steps",), wf(at("design", "in_progress")),
            run("design"),
            args=hist("create-spec", "in_progress", "in_progress")
            + hist("design", "in_progress", "in_progress")))
    add(row("history-names-another-step-than-the-evaluated-one", "stuck",
            "sc2", ("fr8-different-steps",),
            wf(at("implement", "in_progress")), run("implement"),
            args=hist("design", "in_progress", "in_progress") * 2))
    add(row("second-execution-advanced-is-not-stuck", "stuck", "sc2",
            ("fr8-single-execution",), wf(at("review", "in_progress")),
            run("review"),
            args=hist("review", "in_progress", "in_progress")
            + hist("review", "in_progress", "completed")))
    add(row("first-execution-advanced-is-not-stuck", "stuck", "sc2",
            ("fr8-single-execution",), wf(at("review", "in_progress")),
            run("review"),
            args=hist("review", "pending", "in_progress")
            + hist("review", "in_progress", "in_progress")))

    # --- Implement failed: failed_kind (TS-6, TS-7) -------------------------
    def impl(failed_kind, batch=None):
        return wf(at("implement", "failed"), failed_kind=failed_kind,
                  batch=batch)

    add(row("failed-decision-interactive", "implement-failed", "failed-kind",
            ("fr6-decision",), impl("decision"), stop3("implement")))
    add(row("failed-decision-batch", "implement-failed", "failed-kind",
            ("fr6-decision",), impl("decision"), stop3("implement"),
            args=BATCH))
    add(row("failed-kind-absent-interactive", "implement-failed", "failed-kind",
            ("fr6-absent", "edge-2-failed-without-failed-kind"),
            impl(NO_FIELD), stop3("implement")))
    add(row("failed-kind-absent-batch", "implement-failed", "failed-kind",
            ("fr6-absent", "edge-2-failed-without-failed-kind"),
            impl(NO_FIELD), stop3("implement"), args=BATCH))
    add(row("failed-kind-null", "implement-failed", "failed-kind",
            ("fr6-absent",), impl("null"), stop3("implement"), args=BATCH))
    add(row("failed-decision-with-the-abort-stop-point", "implement-failed",
            "precedence", ("fr6-decision", "fr6-abort-stop-point"),
            impl("decision"), SECOND_FAILURE, args=ABORT))
    add(row("failed-kind-absent-with-the-abort-stop-point", "implement-failed",
            "precedence", ("fr6-absent", "fr6-abort-stop-point",
                           "edge-2-failed-without-failed-kind"),
            impl(NO_FIELD), SECOND_FAILURE, args=ABORT))
    add(row("control-character-or-plan-path-check-has-no-abort-stop-point",
            "implement-failed", "precedence",
            ("fr6-decision", "edge-4-control-character-or-plan-path"),
            impl("decision"), stop3("implement"), args=BATCH))
    add(row("same-cause-write-rejection-abort-is-implement-second-failure",
            "implement-failed", "precedence",
            ("fr6-abort-stop-point", "edge-5-same-cause-write-rejection"),
            impl("decision"), SECOND_FAILURE, args=BATCH + ABORT))
    add(row("abort-stop-point-wins-over-stuck", "implement-failed",
            "precedence", ("fr10-abort-stop-point-before-stuck",),
            impl("decision"), SECOND_FAILURE,
            args=ABORT + hist("implement", "failed", "failed") * 2))
    add(row("stop-condition-3-wins-over-stuck-for-failed-implement",
            "implement-failed", "sc3",
            ("fr10-stop-condition-3-before-stuck",), impl("decision"),
            stop3("implement"),
            args=hist("implement", "failed", "failed") * 2))
    add(row("failed-infra-interactive", "implement-failed", "failed-kind",
            ("fr6-infra-interactive",), impl("infra"), stop3("implement")))
    add(row("failed-infra-interactive-with-the-abort-stop-point",
            "implement-failed", "precedence",
            ("fr6-infra-interactive", "fr6-abort-stop-point"), impl("infra"),
            SECOND_FAILURE, args=ABORT))
    add(row("infra-batch-without-a-batch-block", "implement-failed",
            "failed-kind",
            ("fr6-infra-batch-below-cap", "fr6-unset-defaults",
             "edge-1-no-batch-block"),
            impl("infra"), resume(1), args=BATCH))
    add(row("infra-batch-with-an-empty-batch-block", "implement-failed",
            "failed-kind",
            ("fr6-infra-batch-below-cap", "fr6-unset-defaults",
             "edge-1-no-batch-block"),
            impl("infra", batch_yaml()), resume(1), args=BATCH))
    add(row("infra-batch-without-infra-resume", "implement-failed",
            "failed-kind",
            ("fr6-infra-batch-below-cap", "fr6-unset-defaults",
             "edge-1-no-batch-block"),
            impl("infra", batch_yaml(verify_rework(rounds=1))), resume(1),
            args=BATCH))
    add(row("infra-batch-with-an-empty-infra-resume", "implement-failed",
            "failed-kind", ("fr6-infra-batch-below-cap", "fr6-unset-defaults"),
            impl("infra", batch_yaml(infra_resume())), resume(1), args=BATCH))
    add(row("infra-batch-with-null-members-reads-them-as-unset",
            "implement-failed", "failed-kind",
            ("fr6-infra-batch-below-cap", "fr6-unset-defaults"),
            impl("infra",
                 batch_yaml(raw="batch:\n  infra_resume:\n    rounds:\n    cap:\n")),
            resume(1), args=BATCH))
    add(row("infra-batch-rounds-0-cap-2", "implement-failed", "failed-kind",
            ("fr6-infra-batch-below-cap",),
            impl("infra", batch_yaml(infra_resume(0, 2))), resume(1),
            args=BATCH))
    add(row("infra-batch-rounds-1-cap-2", "implement-failed", "failed-kind",
            ("fr6-infra-batch-below-cap",),
            impl("infra", batch_yaml(infra_resume(1, 2))), resume(2),
            args=BATCH))
    add(row("infra-batch-rounds-2-cap-2-later-run-reads-the-failed",
            "implement-failed", "precedence",
            ("fr6-infra-batch-at-cap", "edge-3-second-failure-abort"),
            impl("infra", batch_yaml(infra_resume(2, 2))), stop3("implement"),
            args=BATCH))
    add(row("infra-batch-rounds-3-cap-2", "implement-failed", "failed-kind",
            ("fr6-infra-batch-at-cap",),
            impl("infra", batch_yaml(infra_resume(3, 2))), stop3("implement"),
            args=BATCH))
    add(row("infra-batch-rounds-only-2-reads-the-cap-as-2", "implement-failed",
            "failed-kind", ("fr6-infra-batch-at-cap", "fr6-unset-defaults"),
            impl("infra", batch_yaml(infra_resume(rounds=2))),
            stop3("implement"), args=BATCH))
    add(row("infra-batch-rounds-only-1-reads-the-cap-as-2", "implement-failed",
            "failed-kind",
            ("fr6-infra-batch-below-cap", "fr6-unset-defaults"),
            impl("infra", batch_yaml(infra_resume(rounds=1))), resume(2),
            args=BATCH))
    add(row("infra-batch-cap-only-0-reads-the-rounds-as-0", "implement-failed",
            "failed-kind", ("fr6-infra-batch-at-cap", "fr6-unset-defaults"),
            impl("infra", batch_yaml(infra_resume(cap=0))), stop3("implement"),
            args=BATCH))
    add(row("infra-batch-cap-only-5-reads-the-rounds-as-0", "implement-failed",
            "failed-kind",
            ("fr6-infra-batch-below-cap", "fr6-unset-defaults"),
            impl("infra", batch_yaml(infra_resume(cap=5))), resume(1),
            args=BATCH))
    add(row("infra-batch-rounds-2-cap-5", "implement-failed", "failed-kind",
            ("fr6-infra-batch-below-cap",),
            impl("infra", batch_yaml(infra_resume(2, 5))), resume(3),
            args=BATCH))
    add(row("infra-batch-below-cap-resumes-despite-the-abort-stop-point",
            "implement-failed", "precedence",
            ("fr6-infra-batch-below-cap", "fr6-abort-stop-point",
             "edge-3-second-failure-abort"),
            impl("infra", batch_yaml(infra_resume(0, 2))), resume(1),
            args=BATCH + ABORT))
    add(row("infra-batch-at-cap-with-the-abort-stop-point",
            "implement-failed", "precedence",
            ("fr6-infra-batch-at-cap", "fr6-abort-stop-point",
             "edge-3-second-failure-abort"),
            impl("infra", batch_yaml(infra_resume(2, 2))), SECOND_FAILURE,
            args=BATCH + ABORT))
    add(row("decision-batch-does-not-read-a-malformed-batch-block",
            "implement-failed", "failed-kind", ("fr6-decision",),
            impl("decision", batch_yaml(raw="batch: oops\n")),
            stop3("implement"), args=BATCH))
    add(row("infra-interactive-does-not-read-a-malformed-batch-block",
            "implement-failed", "failed-kind", ("fr6-infra-interactive",),
            impl("infra", batch_yaml(raw="batch: oops\n")),
            stop3("implement")))
    add(row("unknown-failed-kind-on-a-completed-implement-is-not-read",
            "implement-failed", "failed-kind", (),
            wf(done, failed_kind="zz-unknown-kind"), ALL_DONE))

    # --- Verify failed: the batch cap exception (TS-8) ---------------------
    def ver(batch=None, retro="pending", status="failed"):
        return wf(at("verify", status, override={"retrospect": retro}),
                  batch=batch)

    def vb(rounds=None, counts=None):
        return batch_yaml(verify_rework(rounds, counts))

    add(row("verify-failed-interactive-at-the-cap-values", "verify-failed",
            "verify-cap", ("fr7-interactive",), ver(vb(3, "{a: 2}")),
            stop3("verify")))
    add(row("verify-failed-batch-without-a-batch-block", "verify-failed",
            "verify-cap", ("fr7-below-caps",), ver(), stop3("verify"),
            args=BATCH))
    add(row("verify-failed-batch-with-an-empty-verify-rework", "verify-failed",
            "verify-cap", ("fr7-below-caps",), ver(vb()), stop3("verify"),
            args=BATCH))
    add(row("verify-failed-batch-below-both-caps", "verify-failed",
            "verify-cap", ("fr7-below-caps",), ver(vb(1, "{a: 1}")),
            stop3("verify"), args=BATCH))
    add(row("verify-failed-batch-just-below-both-caps", "verify-failed",
            "verify-cap", ("fr7-below-caps",), ver(vb(2, "{a: 1, b: 1}")),
            stop3("verify"), args=BATCH))
    add(row("verify-failed-batch-lineage-cap-reached", "verify-failed",
            "verify-cap", ("fr7-lineage-cap", "fr7-next-step-run"),
            ver(vb(1, "{a: 2}")), run("retrospect"), args=BATCH))
    add(row("verify-failed-batch-lineage-cap-reached-by-the-second-id",
            "verify-failed", "verify-cap",
            ("fr7-lineage-cap", "fr7-next-step-run"),
            ver(vb(1, "{a: 1, b: 2}")), run("retrospect"), args=BATCH))
    add(row("verify-failed-batch-above-the-lineage-cap", "verify-failed",
            "verify-cap", ("fr7-lineage-cap", "fr7-next-step-run"),
            ver(vb(1, "{a: 3}")), run("retrospect"), args=BATCH))
    add(row("verify-failed-batch-lineage-cap-without-rounds", "verify-failed",
            "verify-cap", ("fr7-lineage-cap", "fr7-next-step-run"),
            ver(vb(counts="{a: 2}")), run("retrospect"), args=BATCH))
    add(row("verify-failed-batch-hard-cap-reached", "verify-failed",
            "verify-cap", ("fr7-hard-cap", "fr7-next-step-run"),
            ver(vb(3, "{}")), run("retrospect"), args=BATCH))
    add(row("verify-failed-batch-above-the-hard-cap", "verify-failed",
            "verify-cap", ("fr7-hard-cap", "fr7-next-step-run"),
            ver(vb(4, "{a: 1}")), run("retrospect"), args=BATCH))
    add(row("verify-failed-batch-hard-cap-without-counts", "verify-failed",
            "verify-cap", ("fr7-hard-cap", "fr7-next-step-run"),
            ver(vb(rounds=3)), run("retrospect"), args=BATCH))
    add(row("verify-failed-batch-cap-retrospect-in-progress", "verify-failed",
            "verify-cap", ("fr7-hard-cap", "fr7-next-step-run"),
            ver(vb(3, "{}"), retro="in_progress"), run("retrospect"),
            args=BATCH))
    add(row("verify-failed-batch-cap-retrospect-completed", "verify-failed",
            "verify-cap",
            ("fr7-no-step-remaining", "edge-7-retrospect-completed"),
            ver(vb(3, "{}"), retro="completed"), CAP_DONE, args=BATCH))
    add(row("verify-failed-batch-cap-retrospect-skipped", "verify-failed",
            "verify-cap", ("fr7-no-step-remaining",),
            ver(vb(1, "{a: 2}"), retro="skipped"), CAP_DONE, args=BATCH))
    add(row("verify-failed-batch-cap-retrospect-failed", "verify-failed",
            "verify-cap", ("fr7-other-failed",),
            ver(vb(3, "{}"), retro="failed"), stop3("retrospect"),
            args=BATCH))
    add(row("verify-failed-batch-cap-retrospect-needs-update", "verify-failed",
            "verify-cap", ("fr5-other-needs-update",),
            ver(vb(3, "{}"), retro="needs_update"), stop3("retrospect"),
            args=BATCH))
    add(row("verify-failed-batch-cap-retrospect-stuck", "verify-failed",
            "verify-cap", ("fr8-stuck",), ver(vb(3, "{}")),
            stuck("retrospect"),
            args=BATCH + hist("retrospect", "pending", "pending") * 2))
    add(row("verify-failed-batch-cap-history-names-verify-not-retrospect",
            "verify-failed", "verify-cap",
            ("fr8-different-steps", "fr7-next-step-run"),
            ver(vb(3, "{}")), run("retrospect"),
            args=BATCH + hist("verify", "failed", "failed") * 2))
    add(row("verify-failed-batch-cap-ignores-the-abort-flag", "verify-failed",
            "verify-cap", ("fr7-hard-cap", "fr7-next-step-run"),
            ver(vb(3, "{}")), run("retrospect"), args=BATCH + ABORT))
    add(row("verify-failed-batch-below-cap-ignores-the-abort-flag",
            "verify-failed", "verify-cap", ("fr7-below-caps",),
            ver(vb(1, "{a: 1}")), stop3("verify"), args=BATCH + ABORT))
    add(row("verify-failed-interactive-does-not-read-a-malformed-verify-rework",
            "verify-failed", "verify-cap", ("fr7-interactive",),
            ver(batch_yaml(raw="batch:\n  verify_rework: oops\n")),
            stop3("verify")))
    add(row("verify-needs-update-batch-at-the-cap-values", "verify-failed",
            "verify-cap", ("fr5-other-needs-update",),
            ver(vb(3, "{a: 2}"), status="needs_update"), stop3("verify"),
            args=BATCH))
    add(row("review-failed-batch-at-the-cap-values", "verify-failed",
            "verify-cap", ("fr7-other-failed",),
            wf(at("review", "failed"), batch=vb(3, "{a: 2}")), stop3("review"),
            args=BATCH))

    # --- Stop condition 7: the --once boundary (TS-10) ---------------------
    boundaries = (
        ("step-completed", "design", wf(at("create-plan", "pending")),
         "fr9-step-completed"),
        ("retrospect-completed", "retrospect", wf(done),
         "fr9-retrospect-completed"),
        ("verify-rework", "verify", wf(at("implement", "pending")),
         "fr9-verify-rework"),
        ("auto-reentry", "implement", wf(at("create-plan", "needs_update")),
         "fr9-auto-reentry"),
    )
    for kind, step, text, tag in boundaries:
        add(row("once-boundary-%s" % kind, "once", "sc7", (tag,), text,
                boundary(step), args=ONCE + last_commit(kind, step)))
        add(row("once-boundary-%s-precedes-stop-condition-3" % kind, "once",
                "sc7", ("fr10-boundary-before-stop-condition-3",),
                wf(at("review", "failed")), boundary(step),
                args=ONCE + last_commit(kind, step)))
        add(row("last-commit-%s-without-once-is-ignored" % kind, "once", "sc7",
                ("fr9-no-once",), wf(at("create-plan", "pending")),
                run("create-plan"), args=last_commit(kind, step)))
    add(row("once-boundary-with-an-unparseable-workflow", "once", "sc7",
            ("fr10-boundary-before-yaml",), "workflow: [\n",
            boundary("design"),
            args=ONCE + last_commit("step-completed", "design")))
    add(row("once-boundary-with-an-absent-workflow-file", "once", "sc7",
            ("fr10-boundary-before-yaml",), None, boundary("design"),
            args=ONCE + last_commit("step-completed", "design")))
    add(row("all-arguments-accepted", "once", "sc7", ("fr9-step-completed",),
            wf(at("create-plan", "pending")), boundary("design"),
            args=BATCH + ONCE
            + hist("design", "in_progress", "in_progress")
            + hist("design", "in_progress", "completed")
            + last_commit("step-completed", "design") + ABORT))
    add(row("once-without-last-commit-is-no-boundary", "once", "sc7",
            ("fr9-once-no-last-commit",), wf(at("create-plan", "pending")),
            run("create-plan"), args=ONCE))
    add(row("once-right-after-an-automatic-resume-is-no-boundary", "once",
            "sc7", ("fr9-once-no-last-commit",),
            wf(at("implement", "pending")), run("implement"), args=ONCE))
    add(row("once-with-an-automatic-resume-is-no-boundary", "once", "sc7",
            ("fr9-once-no-last-commit",), impl("infra"), resume(1),
            args=ONCE + BATCH))
    add(row("once-with-a-failed-step-and-no-last-commit-still-stops", "once",
            "sc7", ("fr9-once-no-last-commit",), wf(at("review", "failed")),
            stop3("review"), args=ONCE))
    add(row("once-cap-reached-verify-to-retrospect-is-no-boundary", "once",
            "sc7", ("fr9-once-no-last-commit", "edge-6-cap-reached-to-retrospect"),
            ver(vb(3, "{}")), run("retrospect"), args=ONCE + BATCH))
    add(row("once-next-invocation-after-retrospect-completed", "once", "sc7",
            ("edge-7-retrospect-completed",), wf(done), ALL_DONE, args=ONCE))
    add(row("once-next-invocation-after-retrospect-completed-cap-reached-run",
            "once", "sc7", ("edge-7-retrospect-completed",),
            ver(vb(3, "{}"), retro="completed"), CAP_DONE, args=ONCE + BATCH))

    # --- Undecidable input: non-zero exit (A9, TM-2, TM-3) -----------------
    ok = wf(at("create-spec", "pending"))

    def bad(name, workflow, field, *, offender=None, rework=None, args=(),
            raw=False):
        add(row(name, "undecidable", "undecidable", ("a9-undecidable",),
                workflow, NONZERO, rework=rework, args=args,
                offender=offender, field=field, raw=raw))

    bad("workflow-file-absent", None, "--workflow")
    bad("workflow-path-is-a-directory", DIRECTORY, "--workflow")
    bad("workflow-empty-file", "", "workflow")
    bad("workflow-top-level-list", "- a\n- b\n", "workflow")
    bad("workflow-top-level-scalar", "hello\n", "workflow")
    bad("workflow-key-missing", "feature: demo\n", "workflow")
    bad("workflow-key-is-a-mapping", "workflow:\n  id: create-spec\n", "workflow")
    bad("workflow-key-null", "workflow:\n", "workflow")
    bad("workflow-empty-list", "workflow: []\n", "workflow")
    bad("workflow-entry-not-a-mapping", "workflow:\n- create-spec\n", "workflow")
    bad("workflow-entry-without-id", "workflow:\n- status: pending\n",
        "workflow[].id")
    bad("workflow-entry-without-status", "workflow:\n- id: create-spec\n",
        "workflow[].status")
    bad("unknown-step-id",
        ok.replace("- id: review", "- id: zz-unknown-step"),
        "workflow[].id", offender="zz-unknown-step")
    bad("step-id-of-the-wrong-type", ok.replace("- id: review", "- id: 3"),
        "workflow[].id")
    bad("unknown-status-on-a-later-step",
        wf(at("create-spec", "pending", override={"retrospect": "zz-unknown-status"})),
        "workflow[].status", offender="zz-unknown-status")
    bad("status-in-the-wrong-case",
        wf(at("create-spec", "Pending")), "workflow[].status",
        offender="Pending")
    bad("status-null", wf(at("create-spec", "")), "workflow[].status")
    bad("unknown-failed-kind", impl("zz-unknown-kind"),
        "workflow[].failed_kind", offender="zz-unknown-kind")
    bad("failed-kind-in-the-wrong-case", impl("Infra"),
        "workflow[].failed_kind", offender="Infra")
    bad("failed-kind-of-the-wrong-type", impl("[infra]"),
        "workflow[].failed_kind")
    bad("batch-block-of-the-wrong-type",
        impl("infra", batch_yaml(raw="batch: zz-oops\n")), "batch",
        offender="zz-oops", args=BATCH)
    bad("infra-resume-of-the-wrong-type",
        impl("infra", batch_yaml(raw="batch:\n  infra_resume: zz-oops\n")),
        "batch.infra_resume", offender="zz-oops", args=BATCH)
    bad("infra-rounds-of-the-wrong-type",
        impl("infra", batch_yaml(infra_resume(rounds="zz-oops"))),
        "batch.infra_resume.rounds", offender="zz-oops", args=BATCH)
    bad("infra-rounds-boolean",
        impl("infra", batch_yaml(infra_resume(rounds="true"))),
        "batch.infra_resume.rounds", args=BATCH)
    bad("infra-rounds-fraction",
        impl("infra", batch_yaml(infra_resume(rounds="1.5"))),
        "batch.infra_resume.rounds", args=BATCH)
    bad("infra-cap-of-the-wrong-type",
        impl("infra", batch_yaml(infra_resume(rounds=0, cap="zz-oops"))),
        "batch.infra_resume.cap", offender="zz-oops", args=BATCH)
    bad("verify-rework-of-the-wrong-type",
        ver(batch_yaml(raw="batch:\n  verify_rework: zz-oops\n")),
        "batch.verify_rework", offender="zz-oops", args=BATCH)
    bad("verify-rounds-of-the-wrong-type", ver(vb("zz-oops", None)),
        "batch.verify_rework.rounds", offender="zz-oops", args=BATCH)
    bad("verify-counts-of-the-wrong-type", ver(vb(0, "[1, 2]")),
        "batch.verify_rework.failed_id_counts", args=BATCH)
    bad("verify-count-value-of-the-wrong-type", ver(vb(0, "{a: zz-oops}")),
        "batch.verify_rework.failed_id_counts", offender="zz-oops", args=BATCH)
    bad("verify-count-value-boolean", ver(vb(0, "{a: true}")),
        "batch.verify_rework.failed_id_counts", args=BATCH)
    bad("rework-unparseable-when-needed", needs_spec, "rework.yaml",
        rework="a: [\n")
    bad("rework-top-level-list", needs_spec, "rework.yaml", rework="- a\n")
    bad("rework-empty-file", needs_spec, "rework.yaml", rework="")
    bad("rework-invalid-utf8", needs_spec, "rework.yaml",
        rework=b"spec_change: \x80\n")
    bad("rework-spec-change-of-the-wrong-type", needs_spec, "spec_change",
        rework="spec_change: zz-oops\n", offender="zz-oops")
    bad("rework-consumed-of-the-wrong-type", needs_spec, "spec_change.consumed",
        rework=spec_change_record("zz-oops"), offender="zz-oops")
    bad("rework-consumed-number", needs_spec, "spec_change.consumed",
        rework=spec_change_record("1"))
    bad("rework-consumed-null", needs_spec, "spec_change.consumed",
        rework=spec_change_record("null"))
    bad("history-unknown-step", ok, "--history", offender="zz-unknown-step",
        args=hist("zz-unknown-step", "pending", "completed"))
    bad("history-unknown-before-status", ok, "--history",
        offender="zz-unknown-status",
        args=hist("implement", "zz-unknown-status", "completed"))
    bad("history-unknown-after-status", ok, "--history",
        offender="zz-unknown-status",
        args=hist("implement", "pending", "zz-unknown-status"))
    bad("history-with-too-few-values", ok, "--history",
        args=("--history", "implement", "pending"))
    bad("history-third-occurrence", ok, "--history",
        args=hist("implement", "pending", "pending") * 3)
    bad("last-commit-unknown-kind", ok, "--last-commit",
        offender="zz-unknown-kind", args=last_commit("zz-unknown-kind", "design"))
    bad("last-commit-unknown-step", ok, "--last-commit",
        offender="zz-unknown-step",
        args=last_commit("step-completed", "zz-unknown-step"))
    bad("last-commit-twice", ok, "--last-commit",
        args=last_commit("step-completed", "design") * 2)
    bad("last-commit-without-its-step", ok, "--last-commit",
        args=("--last-commit", "step-completed"))
    bad("abort-stop-point-outside-its-vocabulary", ok, "--abort-stop-point",
        offender="stop-condition-3",
        args=("--abort-stop-point", "stop-condition-3"))
    bad("abort-stop-point-twice", ok, "--abort-stop-point", args=ABORT * 2)
    bad("abort-stop-point-without-its-value", ok, "--abort-stop-point",
        args=("--abort-stop-point",))
    bad("unknown-option", ok, None, offender="zz-unknown-option",
        args=("--zz-unknown-option",))
    bad("unknown-positional-argument", ok, None, offender="zz-positional",
        args=("zz-positional",))
    bad("abbreviated-option-is-rejected", ok, None, args=("--bat",))
    bad("workflow-argument-missing", ok, "--workflow",
        args=("--phase-state-dir", "{D}"), raw=True)
    bad("phase-state-dir-argument-missing", ok, "--phase-state-dir",
        args=("--workflow", "{W}"), raw=True)
    bad("workflow-argument-given-twice", ok, "--workflow",
        args=("--workflow", "{W}", "--workflow", "{W}",
              "--phase-state-dir", "{D}"), raw=True)
    bad("no-arguments", ok, None, args=(), raw=True)
    bad("bad-history-is-rejected-before-the-once-boundary", ok, "--history",
        offender="zz-unknown-step",
        args=ONCE + last_commit("step-completed", "design")
        + hist("zz-unknown-step", "pending", "completed"))

    return rows


ROWS = build_rows()


def _bytes(value):
    return value if isinstance(value, bytes) else value.encode("utf-8")


def snapshot(root):
    """Names, bytes and modification times of everything below `root`."""
    entries = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            path = os.path.join(dirpath, name)
            content = None
            if os.path.isfile(path) and not os.path.islink(path):
                content = Path(path).read_bytes()
            entries[os.path.relpath(path, root)] = (
                content, os.lstat(path).st_mtime_ns)
    return entries


def run_script(workflow, rework, args, raw=False):
    """Run the script once against a fresh fixture directory."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        workflow_path = root / "workflow.yaml"
        state_dir = root / "phase-state"
        if workflow is DIRECTORY:
            workflow_path.mkdir()
        elif workflow is not None:
            workflow_path.write_bytes(_bytes(workflow))
        state_dir.mkdir()
        if rework is not None:
            (state_dir / "rework.yaml").write_bytes(_bytes(rework))
        tokens = [
            token.replace("{W}", str(workflow_path)).replace("{D}", str(state_dir))
            for token in args
        ]
        if not raw:
            tokens = ["--workflow", str(workflow_path),
                      "--phase-state-dir", str(state_dir)] + tokens
        before = snapshot(root)
        completed = subprocess.run(
            [sys.executable, "-B", str(SCRIPT)] + tokens,
            cwd=root, capture_output=True, text=True, timeout=60,
        )
        after = snapshot(root)
        canary = (root / CANARY).exists()
        return Outcome(completed.returncode, completed.stdout,
                       completed.stderr, str(root), before == after, canary)


_OUTCOMES = {}


def run_row(case_row):
    if case_row.name not in _OUTCOMES:
        _OUTCOMES[case_row.name] = run_script(
            case_row.workflow, case_row.rework, case_row.args, case_row.raw)
    return _OUTCOMES[case_row.name]


def parse_result(stdout):
    return json.loads(stdout)


def check_row(case, case_row):
    outcome = run_row(case_row)
    where = "row %s args %r stderr %r" % (
        case_row.name, case_row.args, outcome.stderr)
    if case_row.expect == NONZERO:
        case.assertNotEqual(outcome.code, 0, where)
        case.assertEqual(outcome.stdout, "", where)
        case.assertEqual(len(outcome.stderr.splitlines()), 1, where)
        if case_row.field:
            case.assertIn(case_row.field, outcome.stderr, where)
        if case_row.offender:
            case.assertNotIn(case_row.offender, outcome.stderr, where)
        case.assertNotIn(outcome.fixture, outcome.stderr, where)
        case.assertNotIn(os.path.basename(outcome.fixture), outcome.stderr, where)
        return
    case.assertEqual(outcome.code, 0, where)
    case.assertEqual(outcome.stderr, "", where)
    case.assertEqual(parse_result(outcome.stdout), case_row.expect, where)
    if case_row.offender:
        case.assertNotIn(case_row.offender, outcome.stdout, where)


def rows_in(*groups):
    return [case_row for case_row in ROWS if case_row.group in groups]


def uncovered_tags(rows, required):
    covered = {tag for case_row in rows for tag in case_row.tags}
    return [tag for tag in required if tag not in covered]


def rows_without_known_source(rows):
    known = set(SOURCES.values())
    return [case_row.name for case_row in rows if case_row.source not in known]


def imported_modules(source):
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


def non_standard_imports(source, allowed=()):
    return sorted(
        name for name in imported_modules(source)
        if name not in sys.stdlib_module_names and name not in allowed)


class RowGroupTestCase(unittest.TestCase):
    def check_groups(self, *groups):
        rows = rows_in(*groups)
        self.assertTrue(rows, "no row in groups %r" % (groups,))
        for case_row in rows:
            with self.subTest(row=case_row.name):
                check_row(self, case_row)


class TestCaseTableShape(unittest.TestCase):
    """AC-1: a row for every branch and every SPEC.md Edge Case row, each
    naming its base_commit source."""

    def test_row_names_are_unique(self):
        names = [case_row.name for case_row in ROWS]
        self.assertTrue(names)
        self.assertEqual(len(names), len(set(names)))

    def test_every_row_names_a_base_source(self):
        self.assertEqual(rows_without_known_source(ROWS), [])

    def test_every_group_has_rows(self):
        groups = {
            "completion", "yaml", "object-tags", "spec-change", "create-plan",
            "other-steps", "run-step", "stuck", "implement-failed",
            "verify-failed", "once", "undecidable",
        }
        self.assertEqual({case_row.group for case_row in ROWS}, groups)

    def test_every_required_branch_has_a_row(self):
        self.assertEqual(uncovered_tags(ROWS, REQUIRED_BRANCHES), [])

    def test_every_spec_edge_case_has_a_row(self):
        self.assertEqual(uncovered_tags(ROWS, SPEC_EDGE_CASES), [])

    def test_a_missing_branch_is_reported(self):
        forged = [
            row("forged", "once", "sc7", ("fr9-step-completed",), "", res("run_step")),
        ]
        self.assertEqual(
            uncovered_tags(forged, ("fr9-step-completed", "fr9-auto-reentry")),
            ["fr9-auto-reentry"])

    def test_a_row_without_a_known_source_is_reported(self):
        forged = [
            row("forged", "once", "sc7", (), "", res("run_step"))._replace(source=""),
            row("kept", "once", "sc7", (), "", res("run_step")),
        ]
        self.assertEqual(rows_without_known_source(forged), ["forged"])


class TestCliContract(unittest.TestCase):
    """AC-2: one JSON object with the five members, read-only."""

    def success_outcomes(self):
        pairs = [(case_row, run_row(case_row)) for case_row in ROWS
                 if case_row.expect != NONZERO]
        self.assertTrue(pairs)
        return pairs

    def test_every_success_prints_one_object_with_exactly_the_five_members(self):
        for case_row, outcome in self.success_outcomes():
            with self.subTest(row=case_row.name):
                self.assertEqual(outcome.code, 0)
                self.assertTrue(outcome.stdout.endswith("\n"))
                self.assertEqual(len(outcome.stdout.splitlines()), 1)
                parsed = json.loads(outcome.stdout)
                self.assertIsInstance(parsed, dict)
                self.assertEqual(list(parsed), list(MEMBERS))

    def test_action_is_one_of_the_four_values(self):
        for case_row, outcome in self.success_outcomes():
            with self.subTest(row=case_row.name):
                self.assertIn(parse_result(outcome.stdout)["action"], ACTIONS)

    def test_write_set_is_empty_except_for_auto_resume(self):
        for case_row, outcome in self.success_outcomes():
            with self.subTest(row=case_row.name):
                parsed = parse_result(outcome.stdout)
                if parsed["action"] != "auto_resume":
                    self.assertEqual(parsed["write_set"], [])

    def test_auto_resume_carries_the_three_entries_in_order(self):
        seen = 0
        for case_row, outcome in self.success_outcomes():
            parsed = parse_result(outcome.stdout)
            if parsed["action"] != "auto_resume":
                continue
            seen += 1
            with self.subTest(row=case_row.name):
                self.assertEqual(
                    [entry["key"] for entry in parsed["write_set"]],
                    list(WRITE_SET_KEYS))
                for entry in parsed["write_set"]:
                    self.assertEqual(list(entry), ["key", "value"])
        self.assertGreater(seen, 0)

    def test_stop_point_and_reason_code_are_null_for_run_step_and_auto_resume(self):
        checked = 0
        for case_row, outcome in self.success_outcomes():
            parsed = parse_result(outcome.stdout)
            if parsed["action"] not in ("run_step", "auto_resume"):
                continue
            checked += 1
            with self.subTest(row=case_row.name):
                self.assertIsNone(parsed["stop_point"])
                self.assertIsNone(parsed["reason_code"])
        self.assertGreater(checked, 0)

    def test_every_success_has_an_empty_stderr(self):
        for case_row, outcome in self.success_outcomes():
            with self.subTest(row=case_row.name):
                self.assertEqual(outcome.stderr, "")

    def test_every_row_leaves_the_fixture_directory_unchanged(self):
        self.assertTrue(ROWS)
        for case_row in ROWS:
            with self.subTest(row=case_row.name):
                self.assertTrue(run_row(case_row).unchanged)

    def test_the_fr2_arguments_are_accepted_together(self):
        named = [case_row for case_row in ROWS
                 if case_row.name == "all-arguments-accepted"]
        self.assertEqual(len(named), 1)
        check_row(self, named[0])


class TestCompletionAndYamlError(RowGroupTestCase):
    """AC-3: TS-1 and TS-2."""

    def test_completion_and_yaml_error_rows(self):
        self.check_groups("completion", "yaml")


class TestNeedsUpdateRouting(RowGroupTestCase):
    """AC-3: TS-3, TS-4, TS-5 and the selection of the step to run."""

    def test_create_spec_needs_update_rows(self):
        self.check_groups("spec-change")

    def test_create_plan_needs_update_rows(self):
        self.check_groups("create-plan")

    def test_other_step_rows(self):
        self.check_groups("other-steps")

    def test_run_step_rows(self):
        self.check_groups("run-step")


class TestStuckDetection(RowGroupTestCase):
    """AC-3: TS-9."""

    def test_stuck_rows(self):
        self.check_groups("stuck")


class TestImplementFailed(RowGroupTestCase):
    """AC-4: TS-6 and TS-7."""

    def test_implement_failed_rows(self):
        self.check_groups("implement-failed")


class TestVerifyFailed(RowGroupTestCase):
    """AC-4: TS-8."""

    def test_verify_failed_rows(self):
        self.check_groups("verify-failed")


class TestOnceBoundary(RowGroupTestCase):
    """AC-5: TS-10."""

    def test_once_rows(self):
        self.check_groups("once")


class TestObjectConstructionTags(RowGroupTestCase):
    """AC-7, TM-1: language-specific tags are never constructed."""

    def test_tag_rows(self):
        self.check_groups("object-tags")

    def test_no_tagged_object_was_constructed(self):
        rows = rows_in("object-tags")
        self.assertTrue(rows)
        for case_row in rows:
            with self.subTest(row=case_row.name):
                self.assertFalse(run_row(case_row).canary)


class TestUndecidableInput(RowGroupTestCase):
    """AC-7, TM-2 and TM-3: non-zero exit, empty stdout, one stderr line that
    names the field and never the offending value or a path."""

    def test_undecidable_rows(self):
        self.check_groups("undecidable")

    def test_every_undecidable_row_expects_a_non_zero_exit(self):
        for case_row in rows_in("undecidable"):
            with self.subTest(row=case_row.name):
                self.assertEqual(case_row.expect, NONZERO)


class TestOutputVocabulary(unittest.TestCase):
    """AC-7, TM-2: every stdout value of every row belongs to a closed
    vocabulary, an integer or null; an undecidable row prints nothing."""

    def test_every_stdout_value_is_in_a_closed_vocabulary(self):
        checked = 0
        for case_row in ROWS:
            outcome = run_row(case_row)
            if case_row.expect == NONZERO:
                continue
            checked += 1
            with self.subTest(row=case_row.name):
                parsed = parse_result(outcome.stdout)
                self.assertIn(parsed["action"], ACTIONS)
                self.assertTrue(
                    parsed["step"] is None or parsed["step"] in STEP_IDS)
                self.assertTrue(
                    parsed["stop_point"] is None
                    or parsed["stop_point"] in STOP_POINT_VOCABULARY)
                self.assertTrue(
                    parsed["reason_code"] is None
                    or parsed["reason_code"] in REASON_CODE_VOCABULARY)
                for entry in parsed["write_set"]:
                    self.assertIn(entry["key"], WRITE_SET_KEYS)
                    value = entry["value"]
                    self.assertTrue(
                        value is None or value == "pending"
                        or (isinstance(value, int) and not isinstance(value, bool)))
        self.assertGreater(checked, 0)

    def test_every_undecidable_outcome_exits_non_zero_with_empty_stdout(self):
        checked = 0
        for case_row in ROWS:
            if case_row.expect != NONZERO:
                continue
            checked += 1
            with self.subTest(row=case_row.name):
                outcome = run_row(case_row)
                self.assertNotEqual(outcome.code, 0)
                self.assertEqual(outcome.stdout, "")
        self.assertGreater(checked, 0)


class TestNoValueEcho(unittest.TestCase):
    """AC-7, TM-3: no output carries an offending value, a fixture path or a
    path under the home directory."""

    def test_no_stderr_line_carries_the_offending_value_or_a_path(self):
        checked = 0
        for case_row in ROWS:
            if case_row.expect != NONZERO:
                continue
            outcome = run_row(case_row)
            checked += 1
            with self.subTest(row=case_row.name):
                if case_row.offender:
                    self.assertNotIn(case_row.offender, outcome.stderr)
                self.assertNotIn(outcome.fixture, outcome.stderr)
                self.assertNotIn(os.path.basename(outcome.fixture), outcome.stderr)
        self.assertGreater(checked, 0)

    def test_no_output_carries_the_home_directory(self):
        home = str(Path.home())
        self.assertGreater(len(home), 1)
        for case_row in ROWS:
            outcome = run_row(case_row)
            with self.subTest(row=case_row.name):
                self.assertNotIn(home, outcome.stdout)
                self.assertNotIn(home, outcome.stderr)

    def test_rows_that_carry_an_offending_value_exist(self):
        # Non-vacuity of the check above: rows that carry an offending value
        # exist, and the value is never part of the field name the stderr
        # line is required to carry.
        rows = [case_row for case_row in ROWS
                if case_row.expect == NONZERO and case_row.offender]
        self.assertGreater(len(rows), 5)
        for case_row in rows:
            with self.subTest(row=case_row.name):
                self.assertNotIn(case_row.offender, case_row.field or "")


class TestStandardLibraryOnly(unittest.TestCase):
    """AC-8: the script imports the standard library and PyYAML only, and
    nothing that runs a command or reaches the network; both test modules
    import the standard library only."""

    FORBIDDEN_IN_SCRIPT = ("subprocess", "socket", "urllib", "http", "shutil")

    def test_the_script_imports_only_the_standard_library_and_yaml(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("yaml", imported_modules(source))
        self.assertEqual(non_standard_imports(source, allowed=("yaml",)), [])

    def test_the_script_runs_no_command_and_opens_no_connection(self):
        imported = imported_modules(SCRIPT.read_text(encoding="utf-8"))
        self.assertEqual(
            sorted(imported & set(self.FORBIDDEN_IN_SCRIPT)), [])

    def test_both_test_modules_import_only_the_standard_library(self):
        for path in (Path(__file__), COVERAGE_MODULE):
            with self.subTest(module=path.name):
                source = path.read_text(encoding="utf-8")
                self.assertTrue(imported_modules(source))
                self.assertEqual(non_standard_imports(source), [])

    def test_the_inspection_flags_a_non_standard_import(self):
        forged = "import json\nimport yaml\nfrom requests import get\n"
        self.assertEqual(non_standard_imports(forged), ["requests", "yaml"])
        self.assertEqual(non_standard_imports(forged, allowed=("yaml",)),
                         ["requests"])


if __name__ == "__main__":
    unittest.main()
