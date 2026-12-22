"""Integration and end-to-end tests of the docs-only chain of
cross-feature-plan-edit (task0003; FR1, FR2, FR5, FR6, FR7, NFR1, NFR3, TM-4,
TM-7): a feature whose only change amends another feature's
`tasks/task0001.md`.

- AC-2 (FR2, TS-3): TestRequestGrantFixAndRecord -- the stage-1 request result,
  the stage-2 envelope with its `amend_other_feature` target and
  `expect_digest`, and the stage-2 fix declaration each validate; phase-state.py
  appends the `other_feature_doc_fix` record; scope-verify accepts the observed
  `modified` change of the granted path.
- AC-6 (FR7, FR2, NFR3, TS-7, TM-4): TestDocsOnlyChain -- the chain of
  create-plan-phase.md (section 9 validation, the fix record, the workflow.yaml
  update with an empty `tasks` mapping), implement-entry, Step I.1, Step I.3
  and next-action to review and verify, with the real scripts, no hand edit and
  no question; the amended path is in the declared change set and in the review
  `changed_files` that review-shards.py accepts.

The scripts run as child processes against one throwaway project in a
temporary directory: a repository with the integration worktree of the
feature on the branch `em-workflow/{feature}/integration` and a committed
other feature. Every child has a bounded run time, git's global and system
configuration is isolated from the user's, and nothing is left outside the
temporary directory. Documents the orchestrator writes outside the worktree
(write policy, snapshot, post-return document, validator inputs) live in a
scratch directory of the same temporary directory.

The `workflow.yaml` the orchestrator applies after create-plan is written by
the test in the form the workflow-transition tests use (block style, `tasks:
{}` for the empty mapping), because applying a patch is the orchestrator's own
Write; the chain adds no other hand edit. Convention C7 of the feature's
IMPLEMENTATION.md holds: the stage-2 validation is given the repository
holding the plan's content at dispatch and the integration tip as the base
commit, and the plan's Files path set is unchanged.

Standard-library imports only.
"""

import ast
import hashlib
import json
import os
import site
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN = REPO_ROOT / "em-workflow"
SCRIPTS = PLUGIN / "scripts"
REFERENCES = PLUGIN / "references"
THIS_FILE = Path(__file__).resolve()

VALIDATOR = SCRIPTS / "validate-worker-output.py"
ARTIFACT_DIGEST = SCRIPTS / "artifact-digest.py"
PHASE_STATE = SCRIPTS / "phase-state.py"
SCOPE_VERIFY = SCRIPTS / "scope-verify.py"
IMPLEMENT_ENTRY = SCRIPTS / "implement-entry.py"
TRANSITION = SCRIPTS / "workflow-transition.py"
NEXT_ACTION = SCRIPTS / "next-action.py"
REVIEW_SHARDS = SCRIPTS / "review-shards.py"
COMMIT_DOCS = SCRIPTS / "commit-docs.sh"

FEATURE = "docs-only-amend"
BRANCH = "em-workflow/%s/integration" % FEATURE
OWN_DOCS = "feature-docs/%s" % FEATURE
PLAN = "feature-docs/other/tasks/task0001.md"
RUN_ID = "create-plan-run-0001"
INPUT_DIGEST = "sha256:" + "a" * 64
BLOB = "8f17c04"
TIMEOUT = 120

PLAN_AT_DISPATCH = """# Task Plan: task0001 - a task of the other feature

## Files

### Files to Modify
- `src/other.py` - the code

## Acceptance Criteria (MANDATORY)

- [ ] AC-1: the old criterion.
"""

PLAN_AMENDED = PLAN_AT_DISPATCH.replace("the old criterion.", "the amended criterion.")

IMPLEMENTATION_MD = """# Implementation Plan: docs-only-amend

## Overview
The only change is the amendment of the acceptance criteria of another
feature's task plan.
"""

VERIFICATION_MD = """# Verification: docs-only-amend

## Scenarios

| ID | Scenario | Expected | Type |
|----|----------|----------|------|
| TS-1 | The amended plan is reviewed | The amended criterion is read | Integration |
"""

LOAD_YAML_SNIPPET = (
    "import json, sys, yaml\n"
    "with open(sys.argv[1], encoding='utf-8') as handle:\n"
    "    print(json.dumps(yaml.safe_load(handle)))\n"
)


def normalized_digest(value):
    """The R1 normalization the validator compares digests with."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def workflow_text(create_plan="pending", create_plan_commit=None, implement=None,
                  review="pending", base_commit="0" * 40):
    """The workflow.yaml of the docs-only feature in the orchestrator's block
    style, with the empty `tasks` mapping. `implement` is an ordered list of
    (key, raw value) pairs after the step id; `review` is the status of the
    review step and of the top-level review summary."""
    implement = implement or [("status", "pending"), ("base_commit", base_commit)]
    lines = [
        "schema_version: 1",
        "feature: %s" % FEATURE,
        "created: '2026-01-01'",
        "base_branch: main",
        "project:",
        "  license: none",
        "requirements:",
        "  FR1:",
        "    title: Amend the other feature's plan",
        "    status: ok",
        "    tasks: []",
        "    tests: []",
        "workflow:",
        "- id: create-spec",
        "  artifacts:",
        "  - SPEC.md",
        "  status: completed",
        "  completed_at_commit: " + "a" * 40,
        "- id: create-plan",
        "  artifacts:",
        "  - IMPLEMENTATION.md",
        "  - VERIFICATION.md",
        "  status: %s" % create_plan,
    ]
    if create_plan_commit is not None:
        lines.append("  completed_at_commit: %s" % create_plan_commit)
    lines.append("- id: implement")
    lines.extend("  %s: %s" % pair for pair in implement)
    lines.extend([
        "- id: review",
        "  status: %s" % review,
        "- id: verify",
        "  status: pending",
        "  result: null",
        "  round: 0",
        "  passed_ids: []",
        "  failed_items: []",
        "tasks: {}",
        "review:",
        "  status: %s" % review,
        "  rounds_completed: %d" % (1 if review == "completed" else 0),
    ])
    return "\n".join(lines) + "\n"


class Chain:
    """One throwaway project and the stages of the chain, each stage run with
    the real scripts. Not a TestCase."""

    def __init__(self, directory):
        self.tmp = Path(os.path.realpath(directory))
        self.home = self.tmp / "home"
        self.scratch = self.tmp / "scratch"
        self.root = self.tmp / "project"
        self.wt = self.root / ".claude" / "worktrees" / "em-workflow" / FEATURE / "integration"
        self.feature_dir = self.wt / "feature-docs" / FEATURE
        self.workflow_path = self.feature_dir / "workflow.yaml"
        self.phase_state_path = self.feature_dir / "phase-state" / "create-plan.yaml"
        for directory in (self.home, self.scratch):
            directory.mkdir()
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "PYTHONUSERBASE": site.getuserbase(),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUTF8": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        }
        self.build_project()

    # -- running ---------------------------------------------------------

    def run(self, argv, cwd=None):
        return subprocess.run(
            [str(part) for part in argv],
            cwd=str(cwd or self.tmp),
            env=self.env,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=TIMEOUT,
        )

    def git(self, *args, cwd=None):
        completed = self.run(["git", *args], cwd=cwd or self.wt)
        if completed.returncode != 0:
            raise AssertionError("git %s failed: %s" % (" ".join(args), completed.stderr))
        return completed.stdout.strip()

    def script(self, path, *args, cwd=None):
        return self.run([sys.executable, "-B", path, *args], cwd=cwd)

    def write(self, path, text):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text, encoding="utf-8")

    def write_json(self, name, value):
        path = self.scratch / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def load_yaml(self, path):
        """A YAML file read as JSON by a child interpreter (the tests import
        the standard library only)."""
        completed = self.run([sys.executable, "-B", "-c", LOAD_YAML_SNIPPET, str(path)])
        assert completed.returncode == 0, completed.stderr
        return json.loads(completed.stdout)

    def tip(self):
        return self.git("rev-parse", "refs/heads/" + BRANCH)

    # -- the fixture -----------------------------------------------------

    def build_project(self):
        self.root.mkdir()
        self.git("init", "-q", "-b", "main", cwd=self.root)
        self.write(self.root / "README.md", "project\n")
        self.write(self.root / "feature-docs" / "other" / "SPEC.md", "# Spec of the other feature\n")
        self.write(self.root / PLAN, PLAN_AT_DISPATCH)
        self.git("add", "-A", cwd=self.root)
        self.git("commit", "-q", "-m", "main: the other feature", cwd=self.root)
        # The integration branch is created here; implement.base_commit is the
        # HEAD at its creation (references/workflow-schema.md), so the review
        # diff from it holds the amended plan that create-plan commits later.
        # Step I.1 keeps a base_commit that is set. (A null base_commit would
        # be set to the tip after the create-plan commits; this chain does not
        # cover that entry.)
        self.base_commit = self.git("rev-parse", "HEAD", cwd=self.root)
        self.git("branch", BRANCH, cwd=self.root)
        self.wt.parent.mkdir(parents=True)
        self.git("worktree", "add", "-q", str(self.wt), BRANCH, cwd=self.root)
        self.write(self.workflow_path, workflow_text(base_commit=self.base_commit))
        self.write(self.feature_dir / "SPEC.md", "# Spec of the docs-only feature\n")
        self.write(
            self.phase_state_path,
            json.dumps({
                "schema_version": 1,
                "feature": FEATURE,
                "phase": "create-plan",
                "status": "dispatching",
                "generation": 1,
                "active_request_id": RUN_ID,
                "worker_runs": [{
                    "request_id": RUN_ID,
                    "status": "dispatched",
                    "input_digest": INPUT_DIGEST,
                    "output_digest": None,
                }],
            }, indent=2) + "\n",
        )
        self.git("add", "feature-docs")
        self.git("commit", "-q", "-m", "docs: create-spec")

    def commit_docs(self, message):
        """The orchestrator's doc commit: commit-docs.sh inside the worktree."""
        completed = self.run([COMMIT_DOCS, self.wt, message], cwd=self.wt)
        assert completed.returncode == 0, completed.stderr
        assert "COMMITTED:" in completed.stdout, completed.stdout
        return self.tip()

    # -- stage 1 and the grant -------------------------------------------

    def envelope(self, targets=()):
        return {
            "schema_version": 1,
            "request_id": RUN_ID,
            "phase": "create-plan",
            "feature": FEATURE,
            "input_revision": {"input_digest": INPUT_DIGEST, "workflow_blob": BLOB},
            "write_policy": {"targets": list(targets)},
            "allowed_write_roots": [OWN_DOCS],
        }

    def request_result(self):
        return {
            "schema_version": 1,
            "worker": "implementation-planner",
            "request_id": RUN_ID,
            "status": "completed",
            "input_revision": {"input_digest": INPUT_DIGEST, "workflow_blob": BLOB},
            "mode_echo": None,
            "payload": {"other_feature_doc_requests": [
                {"path": PLAN, "reason": "the acceptance criteria need a rewording"},
            ]},
            "workflow_patch": None,
            "written_artifacts": [],
            "question_packet": None,
            "blocking_reason": None,
        }

    def validate(self, result, envelope, *extra):
        argv = [
            VALIDATOR, "--kind", "worker-result", "--worker", "implementation-planner",
            "--input", self.write_json("result.json", result),
            "--input-envelope", self.write_json("envelope.json", envelope),
            *extra,
        ]
        return self.script(*argv)

    def plan_digest(self):
        completed = self.script(ARTIFACT_DIGEST, PLAN, cwd=self.wt)
        assert completed.returncode == 0, completed.stderr
        return json.loads(completed.stdout)[0]["sha256"]

    def grant_target(self):
        return {"path": PLAN, "action": "amend_other_feature", "expect_digest": self.plan_digest()}

    # -- the planner's edits and scope verification ----------------------

    def snapshot(self, target):
        policy = self.write_json("write-policy.json", {
            "targets": [target],
            "allowed_write_roots": [OWN_DOCS],
        })
        completed = self.script(SCOPE_VERIFY, "snapshot", "--worktree", self.wt, "--write-policy", policy)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        document = json.loads(completed.stdout)
        self.snapshot_path = self.write_json("snapshot.json", document)
        self.snapshot_digest = document["snapshot_digest"]

    def planner_edits(self):
        """What the implementation-planner writes at stage 2: the amended plan
        (acceptance criteria only) and the feature's own plan documents."""
        self.write(self.wt / PLAN, PLAN_AMENDED)
        self.write(self.feature_dir / "IMPLEMENTATION.md", IMPLEMENTATION_MD)
        self.write(self.feature_dir / "VERIFICATION.md", VERIFICATION_MD)

    def compare(self, written):
        document = self.write_json("post-return.json", {
            "snapshot_digest": self.snapshot_digest,
            "written_artifacts": list(written),
            "other_feature_doc_fixes": [{"path": PLAN}],
        })
        return self.script(SCOPE_VERIFY, "compare", "--snapshot", self.snapshot_path, "--written-artifacts", document)

    # -- stage 2 ---------------------------------------------------------

    def fix(self):
        return {"path": PLAN, "change": "reworded the acceptance criterion", "reason": "the plan relied on the old wording"}

    def zero_task_patch(self, digest_source):
        return {
            "schema_version": 1,
            "patch_id": "create-plan-p0001",
            "base_input_digest": normalized_digest(digest_source),
            "base_workflow_blob": digest_source["workflow_blob"],
            "operation": "replace_planning",
            "preserve": [],
            "requirements_patch": None,
            "step_patches": [],
            "tasks_patch": {"mode": "replace_all", "entries": {}},
        }

    def stage2_result(self, digest_source, written):
        return {
            "schema_version": 1,
            "worker": "implementation-planner",
            "request_id": RUN_ID,
            "status": "completed",
            "input_revision": {"input_digest": INPUT_DIGEST, "workflow_blob": BLOB},
            "mode_echo": None,
            "payload": {"task_index": {}, "other_feature_doc_fixes": [self.fix()]},
            "workflow_patch": self.zero_task_patch(digest_source),
            "written_artifacts": written,
            "question_packet": None,
            "blocking_reason": None,
        }

    def written_artifacts(self):
        paths = [PLAN, OWN_DOCS + "/IMPLEMENTATION.md", OWN_DOCS + "/VERIFICATION.md"]
        completed = self.script(ARTIFACT_DIGEST, *paths, cwd=self.wt)
        assert completed.returncode == 0, completed.stderr
        return [{"path": item["path"], "sha256": item["sha256"]} for item in json.loads(completed.stdout)]

    def canonical_validation(self, target, written):
        """create-plan-phase.md section 9's canonical invocation, the
        `--digest-source` file included."""
        digest_source = {
            "answers_digest": "sha256:" + "2" * 64,
            "digest_inputs": {OWN_DOCS + "/SPEC.md": "sha256:" + "1" * 64},
            "mode": "interactive",
            "value_inputs": {"task_description": None},
            "worker": "implementation-planner",
            "workflow_blob": BLOB,
            "write_policy_digest": "sha256:" + "3" * 64,
        }
        result = self.stage2_result(digest_source, written)
        return self.validate(
            result,
            self.envelope([target]),
            "--workflow", self.workflow_path,
            "--registries", REFERENCES,
            "--feature-dir", self.feature_dir,
            "--phase-state", self.phase_state_path,
            "--digest-source", self.write_json("digest-source.json", digest_source),
            "--target-repo", self.wt,
            "--base-commit", self.tip(),
            "--dry-run-apply",
        )

    def record_fix(self):
        records = self.write_json("records.json", {"records": [{
            "kind": "other_feature_doc_fix",
            "entry": dict(self.fix(), produced_by=RUN_ID),
        }]})
        completed = self.script(PHASE_STATE, "upsert-many", "--file", self.phase_state_path, "--records", records)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        return json.loads(completed.stdout)

    # -- the implement phase ---------------------------------------------

    def apply_create_plan_completion(self, artifacts_commit):
        """The orchestrator's workflow.yaml update after create-plan: the step
        completed and the empty tasks mapping the zero-task patch leaves."""
        self.write(self.workflow_path, workflow_text(
            create_plan="completed", create_plan_commit=artifacts_commit, base_commit=self.base_commit))
        return self.commit_docs("docs(%s): complete create-plan" % FEATURE)

    def entry(self):
        completed = self.script(IMPLEMENT_ENTRY, "--feature", FEATURE, "--project-root", self.root)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        return json.loads(completed.stdout)

    def transition(self, op):
        completed = self.script(TRANSITION, "--op", op, "--feature", FEATURE, "--project-root", self.root)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        return json.loads(completed.stdout)

    def record_review_completed(self):
        """The review phase's record: the review step and the top-level review
        summary completed after one round."""
        text = self.workflow_path.read_text(encoding="utf-8")
        step_before = "- id: review\n  status: pending\n"
        summary_before = "review:\n  status: pending\n  rounds_completed: 0\n"
        assert step_before in text and summary_before in text
        text = text.replace(step_before, "- id: review\n  status: completed\n")
        text = text.replace(summary_before, "review:\n  status: completed\n  rounds_completed: 1\n")
        self.write(self.workflow_path, text)
        return self.commit_docs("docs(%s): review completed" % FEATURE)

    def next_action(self):
        completed = self.script(
            NEXT_ACTION, "--workflow", self.workflow_path, "--phase-state-dir", self.feature_dir / "phase-state", "--batch")
        assert completed.returncode == 0, completed.stdout + completed.stderr
        return json.loads(completed.stdout)

    # -- derived sets ----------------------------------------------------

    def declared_change_set(self):
        """create-plan-phase.md section 12: the union of the registered tasks'
        `files` (none here), the default entries and every `path` of the
        `other_feature_doc_fixes` record of phase-state/create-plan.yaml."""
        workflow = self.load_yaml(self.workflow_path)
        declared = set()
        for task in (workflow.get("tasks") or {}).values():
            declared.update(task.get("files") or [])
        declared.update(["%s/**" % OWN_DOCS, "test-docs/%s/**" % FEATURE])
        recorded = self.load_yaml(self.phase_state_path).get("other_feature_doc_fixes") or []
        declared.update(item["path"] for item in recorded)
        return declared

    def review_target(self, base_commit):
        """review-phase.md Phase R0, develop-driven: the changed and deleted
        paths between `base_commit` and HEAD (NUL-separated, no rename
        detection), without the own feature's feature-docs."""
        def listing(*options):
            out = self.git("diff", "--name-only", "-z", "--no-renames", *options, base_commit, "HEAD")
            return [name for name in out.split("\0") if name]

        deleted = listing("--diff-filter=D")
        own = OWN_DOCS + "/"
        changed = [name for name in listing() if name not in deleted and not name.startswith(own)]
        return changed, [name for name in deleted if not name.startswith(own)]

    def review_shards(self, base_commit, changed, deleted):
        document = self.write_json("review-shards-input.json", {
            "project_root": str(self.wt),
            "review_mode": "diff",
            "diff_base": base_commit,
            "changed_files": changed,
            "deleted_files": deleted,
            "perspective_count": 1,
        })
        return self.script(REVIEW_SHARDS, document)


def contained_in(path, declared):
    for entry in declared:
        if entry.endswith("/**"):
            if path.startswith(entry[:-2]):
                return True
        elif path == entry:
            return True
    return False


class ChainCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.chain = Chain(holder.name)

    def assert_run(self, completed, code=0):
        self.assertEqual(completed.returncode, code, completed.stdout + completed.stderr)
        return completed


# ---------------------------------------------------------------------------
# AC-2 (TS-3): request, grant, fix and record for a tasks/ path
# ---------------------------------------------------------------------------

class TestRequestGrantFixAndRecord(ChainCase):
    def test_ac2_the_stage_one_request_result_validates(self):
        chain = self.chain
        self.assert_run(chain.validate(chain.request_result(), chain.envelope(), "--workflow", chain.workflow_path))

    def test_ac2_the_stage_two_envelope_with_its_grant_validates_with_the_digest_of_the_plan(self):
        chain = self.chain
        target = chain.grant_target()
        self.assertRegex(target["expect_digest"], r"^sha256:[0-9a-f]{64}$")
        blocked = {
            "schema_version": 1, "worker": "implementation-planner", "request_id": RUN_ID, "status": "blocked",
            "input_revision": {"input_digest": INPUT_DIGEST, "workflow_blob": BLOB}, "mode_echo": None,
            "payload": {}, "workflow_patch": None, "written_artifacts": [], "question_packet": None,
            "blocking_reason": "nothing to write",
        }
        self.assert_run(chain.validate(blocked, chain.envelope([target])))

    def test_ac2_a_grant_for_the_own_feature_tasks_path_is_rejected(self):
        chain = self.chain
        own = {"path": OWN_DOCS + "/tasks/task0001.md", "action": "amend_other_feature", "expect_digest": INPUT_DIGEST}
        completed = chain.validate(chain.request_result(), chain.envelope([own]))
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        codes = [error["code"] for error in json.loads(completed.stdout)["errors"]]
        self.assertIn("other-feature-doc-scope", codes)

    def test_ac2_the_stage_two_fix_declaration_validates_with_the_base_inputs(self):
        chain = self.chain
        target = chain.grant_target()
        chain.planner_edits()
        written = chain.written_artifacts()
        base_commit = chain.tip()
        result = chain.stage2_result(
            {"workflow_blob": BLOB}, written)
        completed = chain.validate(
            result, chain.envelope([target]),
            "--target-repo", chain.wt, "--base-commit", base_commit)
        self.assert_run(completed)

    def test_ac2_the_fix_record_is_appended_to_the_create_plan_phase_state(self):
        chain = self.chain
        self.assertEqual(chain.record_fix(), {"result": "written"})
        recorded = chain.load_yaml(chain.phase_state_path)["other_feature_doc_fixes"]
        self.assertEqual(recorded, [dict(chain.fix(), produced_by=RUN_ID)])
        self.assertEqual(chain.record_fix(), {"result": "noop"})

    def test_ac2_scope_verification_accepts_the_modified_change_of_the_granted_path(self):
        chain = self.chain
        chain.snapshot(chain.grant_target())
        chain.planner_edits()
        completed = self.assert_run(chain.compare([PLAN, OWN_DOCS + "/IMPLEMENTATION.md", OWN_DOCS + "/VERIFICATION.md"]))
        report = json.loads(completed.stdout)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["violations"], [])
        changes = {entry["path"]: entry["kind"] for entry in report["change_set"]}
        self.assertEqual(changes[PLAN], "modified")

    def test_ac2_scope_verification_refuses_a_change_of_the_plan_that_is_not_declared_as_a_fix(self):
        chain = self.chain
        chain.snapshot(chain.grant_target())
        chain.planner_edits()
        document = chain.write_json("post-return-undeclared.json", {
            "snapshot_digest": chain.snapshot_digest,
            "written_artifacts": [PLAN, OWN_DOCS + "/IMPLEMENTATION.md", OWN_DOCS + "/VERIFICATION.md"],
            "other_feature_doc_fixes": [],
        })
        completed = chain.script(SCOPE_VERIFY, "compare", "--snapshot", chain.snapshot_path, "--written-artifacts", document)
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        reasons = {item["path"]: item["reason"] for item in json.loads(completed.stdout)["violations"]}
        self.assertEqual(reasons.get(PLAN), "not-in-other-feature-doc-fixes")


# ---------------------------------------------------------------------------
# AC-6 (TS-7): the docs-only chain, end to end
# ---------------------------------------------------------------------------

class TestDocsOnlyChain(ChainCase):
    def test_ac6_the_chain_runs_from_stage_two_validation_to_review_and_verify(self):
        chain = self.chain

        # Stage 1 and the grant.
        self.assert_run(chain.validate(chain.request_result(), chain.envelope(), "--workflow", chain.workflow_path))
        target = chain.grant_target()

        # Stage 2: the planner amends the plan; scope verification and the
        # canonical validation (create-plan-phase.md section 9) pass.
        chain.snapshot(target)
        chain.planner_edits()
        written = chain.written_artifacts()
        report = json.loads(self.assert_run(chain.compare([item["path"] for item in written])).stdout)
        self.assertTrue(report["ok"], report)
        self.assert_run(chain.canonical_validation(target, written))

        # The fix record and the artifact commit.
        self.assertEqual(chain.record_fix(), {"result": "written"})
        artifacts_commit = chain.commit_docs("docs(%s): create-plan artifacts" % FEATURE)

        # The workflow.yaml update (create-plan completed, `tasks: {}`) and its commit.
        chain.apply_create_plan_completion(artifacts_commit)
        updated = chain.load_yaml(chain.workflow_path)
        self.assertEqual(updated["tasks"], {})
        self.assertEqual({s["id"]: s["status"] for s in updated["workflow"]}["create-plan"], "completed")

        # implement-entry: the no_tasks route, handled as Step I.0 item 5's skip_to_i3 true.
        entry = chain.entry()
        self.assertEqual((entry["route"], entry["skip_to_i3"]), ("no_tasks", True), entry)

        # Step I.1.
        started = chain.transition("start")
        self.assertTrue(started["committed"], started)
        self.assertIsNone(started["stop_reason"])
        implement = next(s for s in chain.load_yaml(chain.workflow_path)["workflow"] if s["id"] == "implement")
        self.assertEqual(implement["status"], "in_progress")
        self.assertEqual(implement["base_commit"], chain.base_commit)

        # A resumed entry after Step I.1 reaches the same route.
        resumed = chain.entry()
        self.assertEqual((resumed["route"], resumed["skip_to_i3"]), ("no_tasks", True), resumed)

        # Step I.3.
        tip_before_completion = chain.tip()
        completed = chain.transition("complete")
        self.assertTrue(completed["committed"], completed)
        self.assertIsNone(completed["stop_reason"])
        implement = next(s for s in chain.load_yaml(chain.workflow_path)["workflow"] if s["id"] == "implement")
        self.assertEqual(implement["status"], "completed")
        self.assertEqual(implement["completed_at_commit"], tip_before_completion)

        # next-action names review, and verify once review is recorded completed.
        review = chain.next_action()
        self.assertEqual((review["action"], review["step"]), ("run_step", "review"), review)
        chain.record_review_completed()
        verify = chain.next_action()
        self.assertEqual((verify["action"], verify["step"]), ("run_step", "verify"), verify)

        # The amended path is in the declared change set and in the review target.
        declared = chain.declared_change_set()
        self.assertIn(PLAN, declared)
        base_commit = implement["base_commit"]
        observed = [name for name in chain.git("diff", "--name-only", "-z", "--no-renames", base_commit, "HEAD").split("\0") if name]
        self.assertIn(PLAN, observed)
        self.assertEqual([name for name in observed if not contained_in(name, declared)], [])
        changed, deleted = chain.review_target(base_commit)
        self.assertEqual((changed, deleted), ([PLAN], []))
        shards = json.loads(self.assert_run(chain.review_shards(base_commit, changed, deleted)).stdout)
        self.assertEqual([item["path"] for item in shards["files"]], [PLAN])


class TestHygiene(unittest.TestCase):
    def test_ac7_the_module_imports_the_standard_library_only(self):
        tree = ast.parse(THIS_FILE.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                imported.add(node.module.split(".")[0])
        self.assertEqual(sorted(name for name in imported if name not in sys.stdlib_module_names), [])

    def test_ac7_the_module_holds_no_notion_url_or_home_directory_path(self):
        text = THIS_FILE.read_text(encoding="utf-8")
        self.assertNotIn("notion" + ".so", text)
        home = os.path.expanduser("~")
        if home not in ("", "/"):
            self.assertNotIn(home, text)


if __name__ == "__main__":
    unittest.main()
