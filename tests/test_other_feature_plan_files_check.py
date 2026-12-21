"""Tests of the Files path-set check of an amended task plan of another feature
in em-workflow/scripts/validate-worker-output.py
(cross-feature-plan-edit, task0001; FR2, FR3, NFR2, NFR5; IMPLEMENTATION.md C2,
C6, C7).

What is pinned here (TS-4 of the feature's verification plan):

- AC-1: an amended plan whose Files path set differs from its content at
  dispatch (a path added, removed or replaced under either Files heading) gets
  exactly one `other-feature-doc-fix` error naming the path and carrying the
  marker `Files path set`; through the command line the exit status is 1.
- AC-2: a change to any other text, or a path moved between the two Files
  lists, passes; a bullet with a second backtick span or without its only one
  is rejected.
- AC-3: a current file that is a symlink (last component or directory
  component), not a regular file or missing, and a path that is absent or not
  a regular blob at the base commit, are rejected.
- AC-4: unusable base inputs, an oversized side, non-UTF-8 content and a git
  failure give the same error and never raise (exit status 1, never 2);
  garbage fix items add no `Files path set` error.
- AC-5: the check does not apply to other documents, the own feature's plan,
  other workers or other statuses.
- AC-6: the whole-file pin of the validator carries a refresh comment naming
  this task and equals the sha256 of the validator.

The fixtures follow IMPLEMENTATION.md C7: a real temporary git repository
holds the at-dispatch plan in its commit, and the working tree is then
overwritten to make the amendment. In this task's worktree the scope
predicate still rejects `tasks/` paths, so a full result also carries
`other-feature-doc-scope` errors; every assertion is made on the errors that
carry the marker, never on the whole error list.

Standard library only; git runs as a child process.
"""

import copy
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "validate-worker-output.py"
GATE_VOCAB_TEST_PATH = REPO_ROOT / "tests" / "test_gate_option_vocabulary.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("validate_worker_output", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


VWO = _load_module()

FIX = "other-feature-doc-fix"
MARKER = "Files path set"
OWN = "self"
PLAN = "feature-docs/other/tasks/task0001.md"
DIGEST = "sha256:" + "0" * 64

# Text that only the plan documents carry; no message may quote any of it.
PLAN_PROSE_MARKERS = (
    "src/old_module.py",
    "src/new_module.py",
    "src/added_module.py",
    "src/replacement_module.py",
    "ORIGINAL-DESCRIPTION-TEXT",
    "ORIGINAL-DESIGN-TEXT",
    "ORIGINAL-CRITERION-TEXT",
    "AMENDED-DESIGN-TEXT",
)


# ---------------------------------------------------------------------------
# Plan documents
# ---------------------------------------------------------------------------

def plan(
    create=("src/new_module.py",),
    modify=("src/old_module.py",),
    design="ORIGINAL-DESIGN-TEXT",
    criteria="- [ ] AC-1 ORIGINAL-CRITERION-TEXT",
    description="ORIGINAL-DESCRIPTION-TEXT",
    create_bullets=None,
    modify_bullets=None,
):
    """A task plan of the template's shape. `create_bullets` and
    `modify_bullets` replace the generated bullet lines when given."""
    if create_bullets is None:
        create_bullets = [f"- `{p}` \u2014 {description}" for p in create]
    if modify_bullets is None:
        modify_bullets = [f"- `{p}` \u2014 {description}" for p in modify]
    lines = ["# Task Plan: task0001 \u2014 demo", "", "## Scope", "", "### Files to Create"]
    lines += create_bullets
    lines += ["", "### Files to Modify"]
    lines += modify_bullets
    lines += ["", "## Design", "", design, "", "## Acceptance Criteria (MANDATORY)", "", criteria, ""]
    return "\n".join(lines)


BASE_PLAN = plan()


# ---------------------------------------------------------------------------
# A throwaway git repository
# ---------------------------------------------------------------------------

def _git_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    for who in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{who}_NAME"] = "fixture"
        env[f"GIT_{who}_EMAIL"] = "fixture@example.invalid"
    return env


def run_git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, env=_git_env()
    ).stdout


class Symlink:
    """A fixture entry that is a symbolic link to `target`."""

    def __init__(self, target):
        self.target = str(target)


class Repo:
    """A git repository whose only commit holds `files` ({relative path: str,
    bytes or Symlink}). Later `write` / `remove` calls edit the working tree
    only, which makes the amendment."""

    def __init__(self, test, files):
        tmp = tempfile.TemporaryDirectory()
        test.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()
        run_git(self.root, "init", "-q")
        for rel, content in files.items():
            self.write(rel, content)
        run_git(self.root, "add", "-A")
        run_git(self.root, "commit", "-q", "-m", "base")
        self.commit = run_git(self.root, "rev-parse", "HEAD").decode("ascii").strip()

    def path(self, rel):
        return self.root / rel

    def write(self, rel, content):
        target = self.path(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, Symlink):
            try:
                os.symlink(content.target, target)
            except (OSError, NotImplementedError) as exc:
                raise unittest.SkipTest(f"this platform cannot create symlinks: {exc}")
        elif isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")

    def remove(self, rel):
        target = self.path(rel)
        if target.is_symlink() or target.is_file():
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target)


# ---------------------------------------------------------------------------
# Results, envelopes and the check under test
# ---------------------------------------------------------------------------

def amend_target(path):
    return {"path": path, "action": "amend_other_feature", "expect_digest": DIGEST}


def make_envelope(targets=(), phase="create-plan", feature=OWN):
    envelope = {
        "schema_version": 1,
        "request_id": "req-1",
        "phase": phase,
        "input_revision": {"input_digest": "sha256:x"},
        "write_policy": {"targets": [copy.deepcopy(t) for t in targets]},
        "allowed_write_roots": [],
    }
    if feature is not None:
        envelope["feature"] = feature
    return envelope


def make_result(payload, written=(), patch=None, worker="implementation-planner", status="completed"):
    return {
        "schema_version": 1,
        "worker": worker,
        "request_id": "req-1",
        "status": status,
        "input_revision": {"input_digest": "sha256:x"},
        "mode_echo": None,
        "payload": payload,
        "workflow_patch": patch,
        "written_artifacts": [copy.deepcopy(w) for w in written],
        "question_packet": None,
        "blocking_reason": None,
    }


def fix_item(path, change="amended the plan", reason="the plan relies on it"):
    return {"path": path, "change": change, "reason": reason}


def stage2_result(fixes, written=(), **kw):
    return make_result({"task_index": {}, "other_feature_doc_fixes": fixes}, written=written,
                       patch={"operation": "x"}, **kw)


def check_plan(path=PLAN, repo=None, own=OWN, **kw):
    """Validates a stage-2 result declaring a fix of `path`; the base inputs
    come from `repo` unless given in `kw` (target_repo, base_commit)."""
    result = stage2_result([fix_item(path)], written=[path])
    envelope = make_envelope([amend_target(path)], feature=own)
    inputs = {}
    if repo is not None:
        inputs = {"target_repo": str(repo.root), "base_commit": repo.commit}
    inputs.update(kw)
    return VWO.validate_worker_result(result, "implementation-planner", envelope=envelope, **inputs)


def marker_errors(errors):
    """The errors this check owns: those whose message carries the marker."""
    return [e for e in errors if MARKER in e.get("message", "")]


class CheckTestCase(unittest.TestCase):
    def make_repo(self, files):
        return Repo(self, files)

    def assert_rejected(self, errors, path=PLAN, reason=None):
        """Exactly one marker error: `other-feature-doc-fix`, naming `path`,
        quoting none of the plan documents' text."""
        found = marker_errors(errors)
        self.assertEqual(len(found), 1, errors)
        error = found[0]
        self.assertEqual(error["code"], FIX)
        self.assertIn(path, error["message"])
        for text in PLAN_PROSE_MARKERS:
            self.assertNotIn(text, error["message"])
        if reason is not None:
            self.assertIn(reason, error["message"])
        return error

    def assert_accepted(self, errors):
        self.assertEqual(marker_errors(errors), [], errors)


# ---------------------------------------------------------------------------
# AC-1: the Files path set differs
# ---------------------------------------------------------------------------

class TestAmendedFilesPathSetDiffers(CheckTestCase):
    VARIANTS = {
        "a path added under Files to Create": plan(create=("src/new_module.py", "src/added_module.py")),
        "a path added under Files to Modify": plan(modify=("src/old_module.py", "src/added_module.py")),
        "a path removed under Files to Create": plan(create=()),
        "a path removed under Files to Modify": plan(modify=()),
        "a path replaced under Files to Create": plan(create=("src/replacement_module.py",)),
        "a path replaced under Files to Modify": plan(modify=("src/replacement_module.py",)),
        "every path replaced": plan(create=("src/added_module.py",), modify=("src/replacement_module.py",)),
    }

    def test_each_amendment_of_the_path_set_gets_exactly_one_error_naming_the_path(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        for name, amended in self.VARIANTS.items():
            with self.subTest(amendment=name):
                repo.write(PLAN, amended)
                self.assert_rejected(check_plan(repo=repo), reason="differs")

    def test_the_unamended_plan_is_not_reported(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        self.assert_accepted(check_plan(repo=repo))

    def test_the_error_is_one_per_failing_path(self):
        other = "feature-docs/another/tasks/task0002.md"
        repo = self.make_repo({PLAN: BASE_PLAN, other: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        repo.write(other, plan(modify=("src/replacement_module.py",)))
        result = stage2_result([fix_item(PLAN), fix_item(other)], written=[PLAN, other])
        envelope = make_envelope([amend_target(PLAN), amend_target(other)])
        errors = VWO.validate_worker_result(
            result, "implementation-planner", envelope=envelope,
            target_repo=str(repo.root), base_commit=repo.commit,
        )
        found = marker_errors(errors)
        self.assertEqual(len(found), 2, errors)
        self.assertEqual(sum(PLAN in e["message"] for e in found), 1)
        self.assertEqual(sum(other in e["message"] for e in found), 1)

    def test_a_path_declared_twice_is_reported_once(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        result = stage2_result([fix_item(PLAN), fix_item(PLAN)], written=[PLAN])
        errors = VWO.validate_worker_result(
            result, "implementation-planner", envelope=make_envelope([amend_target(PLAN)]),
            target_repo=str(repo.root), base_commit=repo.commit,
        )
        self.assertEqual(len(marker_errors(errors)), 1, errors)

    def test_an_item_with_only_a_path_is_still_checked(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        result = stage2_result([{"path": PLAN}], written=[PLAN])
        errors = VWO.validate_worker_result(
            result, "implementation-planner", envelope=make_envelope([amend_target(PLAN)]),
            target_repo=str(repo.root), base_commit=repo.commit,
        )
        self.assert_rejected(errors)

    def test_the_check_runs_with_the_dry_run_flag_too(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        errors = check_plan(repo=repo, dry_run=True)
        self.assert_rejected(errors)

    def test_each_declared_spelling_of_the_path_is_read_by_its_normalized_segments(self):
        spellings = (
            "./feature-docs/other/tasks/task0001.md",
            "feature-docs//other/tasks/task0001.md",
            "feature-docs\\other\\tasks\\task0001.md",
            "feature-docs/other/tasks/task0001.md/",
        )
        repo = self.make_repo({PLAN: BASE_PLAN})
        for spelling in spellings:
            with self.subTest(spelling=spelling, amended=False):
                self.assert_accepted(check_plan(path=spelling, repo=repo))
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        for spelling in spellings:
            with self.subTest(spelling=spelling, amended=True):
                self.assert_rejected(check_plan(path=spelling, repo=repo), path=spelling)


# ---------------------------------------------------------------------------
# AC-2: what does not change the path set
# ---------------------------------------------------------------------------

class TestFilesPathSetUnchanged(CheckTestCase):
    PASSING = {
        "the acceptance criteria changed": plan(criteria="- [ ] AC-1 changed\n- [ ] AC-2 added"),
        "the design text changed": plan(design="AMENDED-DESIGN-TEXT\n\nwith a second paragraph"),
        "a bullet description changed (no backticks)": plan(description="a new description"),
        "a path moved from Create to Modify": plan(create=(), modify=("src/old_module.py", "src/new_module.py")),
        "a path moved from Modify to Create": plan(create=("src/new_module.py", "src/old_module.py"), modify=()),
        "the paths swapped lists": plan(create=("src/old_module.py",), modify=("src/new_module.py",)),
        "an HTML comment with backticks added under Files": plan(
            modify_bullets=["- `src/old_module.py` \u2014 ORIGINAL-DESCRIPTION-TEXT", "<!-- `src/hidden.py` -->"]
        ),
    }

    def test_amendments_that_keep_the_path_set_are_not_reported(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        for name, amended in self.PASSING.items():
            with self.subTest(amendment=name):
                repo.write(PLAN, amended)
                self.assert_accepted(check_plan(repo=repo))

    def test_reordering_the_bullets_is_not_reported(self):
        repo = self.make_repo({PLAN: plan(create=("src/new_module.py", "src/other.py"))})
        repo.write(PLAN, plan(create=("src/other.py", "src/new_module.py")))
        self.assert_accepted(check_plan(repo=repo))

    def test_a_second_backtick_span_in_a_bullet_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(
            PLAN,
            plan(modify_bullets=["- `src/old_module.py` \u2014 uses the `helper` too"]),
        )
        self.assert_rejected(check_plan(repo=repo))

    def test_removing_the_only_backtick_span_of_a_bullet_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(modify_bullets=["- src/old_module.py \u2014 no backticks any more"]))
        self.assert_rejected(check_plan(repo=repo))

    def test_a_new_bullet_error_with_the_same_path_set_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(
            PLAN,
            plan(modify_bullets=[
                "- `src/old_module.py` \u2014 ORIGINAL-DESCRIPTION-TEXT",
                "- a bullet without any path",
            ]),
        )
        self.assert_rejected(check_plan(repo=repo), reason="bullet")

    def test_a_bullet_error_that_the_plan_already_had_is_not_reported(self):
        flawed = plan(modify_bullets=[
            "- `src/old_module.py` \u2014 ORIGINAL-DESCRIPTION-TEXT",
            "- a bullet without any path",
        ])
        repo = self.make_repo({PLAN: flawed})
        self.assert_accepted(check_plan(repo=repo))
        repo.write(PLAN, flawed.replace("ORIGINAL-DESIGN-TEXT", "AMENDED-DESIGN-TEXT"))
        self.assert_accepted(check_plan(repo=repo))

    def test_fixing_a_bullet_error_that_the_plan_had_changes_the_set(self):
        flawed = plan(modify_bullets=[
            "- `src/old_module.py` \u2014 ORIGINAL-DESCRIPTION-TEXT",
            "- a bullet without any path",
        ])
        repo = self.make_repo({PLAN: flawed})
        repo.write(
            PLAN,
            plan(modify_bullets=[
                "- `src/old_module.py` \u2014 ORIGINAL-DESCRIPTION-TEXT",
                "- `src/added_module.py` \u2014 now it has a path",
            ]),
        )
        self.assert_rejected(check_plan(repo=repo))


# ---------------------------------------------------------------------------
# AC-3: a side that cannot be used
# ---------------------------------------------------------------------------

class TestUnusableSides(CheckTestCase):
    def test_a_current_file_that_is_a_symlink_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write("elsewhere/plan.md", BASE_PLAN)  # identical Files path set
        repo.remove(PLAN)
        repo.write(PLAN, Symlink(repo.path("elsewhere/plan.md")))
        self.assert_rejected(check_plan(repo=repo), reason="current")

    def test_a_symlink_at_a_directory_component_is_rejected_even_with_an_identical_target(self):
        for component in ("feature-docs/other/tasks", "feature-docs/other", "feature-docs"):
            with self.subTest(component=component):
                repo = self.make_repo({PLAN: BASE_PLAN})
                real = repo.path("elsewhere") / "real"
                real.parent.mkdir(parents=True)
                shutil.copytree(repo.path(component), real, symlinks=True)
                repo.remove(component)
                repo.write(component, Symlink(real))
                self.assert_rejected(check_plan(repo=repo), reason="current")

    def test_a_current_path_that_is_a_directory_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.remove(PLAN)
        repo.path(PLAN).mkdir()
        self.assert_rejected(check_plan(repo=repo), reason="current")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "this platform has no named pipes")
    def test_a_current_path_that_is_a_named_pipe_is_rejected_without_blocking(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.remove(PLAN)
        os.mkfifo(repo.path(PLAN))
        self.assert_rejected(check_plan(repo=repo), reason="current")

    def test_a_missing_current_file_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.remove(PLAN)
        self.assert_rejected(check_plan(repo=repo), reason="current")

    def test_a_missing_directory_of_the_current_file_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.remove("feature-docs/other")
        self.assert_rejected(check_plan(repo=repo), reason="current")

    def test_a_path_absent_at_the_base_commit_is_rejected(self):
        repo = self.make_repo({"README.md": "base\n"})
        repo.write(PLAN, BASE_PLAN)
        self.assert_rejected(check_plan(repo=repo), reason="dispatch")

    def test_a_path_whose_directory_is_absent_at_the_base_commit_is_rejected(self):
        repo = self.make_repo({"feature-docs/other/SPEC.md": "spec\n"})
        repo.write(PLAN, BASE_PLAN)
        self.assert_rejected(check_plan(repo=repo), reason="dispatch")

    def test_a_symlink_at_the_base_commit_is_rejected(self):
        repo = self.make_repo({PLAN: Symlink("real.md"), "feature-docs/other/tasks/real.md": BASE_PLAN})
        repo.remove(PLAN)
        repo.write(PLAN, BASE_PLAN)
        self.assert_rejected(check_plan(repo=repo), reason="dispatch")

    def test_a_directory_at_the_base_commit_is_rejected(self):
        repo = self.make_repo({PLAN + "/inner.md": BASE_PLAN})
        repo.remove(PLAN)
        repo.write(PLAN, BASE_PLAN)
        self.assert_rejected(check_plan(repo=repo), reason="dispatch")

    def test_a_symlink_at_a_directory_component_at_the_base_commit_is_rejected(self):
        repo = self.make_repo({
            "feature-docs/real/tasks/task0001.md": BASE_PLAN,
            "feature-docs/other": Symlink("real"),
        })
        repo.remove("feature-docs/other")
        repo.write(PLAN, BASE_PLAN)
        self.assert_rejected(check_plan(repo=repo), reason="dispatch")


# ---------------------------------------------------------------------------
# AC-4: failing closed, never raising
# ---------------------------------------------------------------------------

def _padded(text, size):
    """`text` followed by padding so that its UTF-8 size is exactly `size`."""
    padding = size - len(text.encode("utf-8"))
    assert padding >= 0
    return text + "x" * padding


class TestBaseInputs(CheckTestCase):
    def cases(self, repo):
        tree = run_git(repo.root, "rev-parse", "HEAD^{tree}").decode("ascii").strip()
        blob = run_git(repo.root, "rev-parse", f"HEAD:{PLAN}").decode("ascii").strip()
        a_file = repo.path(PLAN)
        return {
            "no target repo": {"target_repo": None, "base_commit": repo.commit},
            "an empty target repo": {"target_repo": "", "base_commit": repo.commit},
            "a target repo that does not exist": {
                "target_repo": str(repo.path("missing")), "base_commit": repo.commit},
            "a target repo that is a file": {"target_repo": str(a_file), "base_commit": repo.commit},
            "no base commit": {"target_repo": str(repo.root), "base_commit": None},
            "an empty base commit": {"target_repo": str(repo.root), "base_commit": ""},
            "an uppercase base commit": {"target_repo": str(repo.root), "base_commit": repo.commit.upper()},
            "an abbreviated base commit": {"target_repo": str(repo.root), "base_commit": repo.commit[:12]},
            "a branch name": {"target_repo": str(repo.root), "base_commit": "HEAD"},
            "a revision expression": {"target_repo": str(repo.root), "base_commit": repo.commit + "~0"},
            "an option": {"target_repo": str(repo.root), "base_commit": "--all"},
            "a base commit that does not resolve": {"target_repo": str(repo.root), "base_commit": "0" * 40},
            "a tree id": {"target_repo": str(repo.root), "base_commit": tree},
            "a blob id": {"target_repo": str(repo.root), "base_commit": blob},
            "a non-string base commit": {"target_repo": str(repo.root), "base_commit": 5},
        }

    def test_unusable_base_inputs_give_the_error_and_do_not_raise(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        for name, inputs in self.cases(repo).items():
            with self.subTest(inputs=name):
                self.assert_rejected(check_plan(**inputs), reason="--base-commit")

    def test_unusable_base_inputs_name_both_inputs_in_the_reason(self):
        error = self.assert_rejected(check_plan(target_repo=None, base_commit=None))
        self.assertIn("--target-repo", error["message"])
        self.assertIn("--base-commit", error["message"])

    def test_a_repository_that_is_not_a_git_repository_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assert_rejected(check_plan(target_repo=tmp, base_commit="1" * 40), reason="--base-commit")

    def test_usable_base_inputs_are_not_reported(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        self.assert_accepted(check_plan(repo=repo))


class TestReadFailures(CheckTestCase):
    def test_an_oversized_current_file_is_rejected(self):
        limit = VWO.MAX_PLAN_READ_BYTES
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, _padded(BASE_PLAN, limit + 1))
        self.assert_rejected(check_plan(repo=repo), reason="too large")

    def test_an_oversized_at_dispatch_file_is_rejected(self):
        limit = VWO.MAX_PLAN_READ_BYTES
        repo = self.make_repo({PLAN: _padded(BASE_PLAN, limit + 1)})
        repo.write(PLAN, BASE_PLAN)
        self.assert_rejected(check_plan(repo=repo), reason="too large")

    def test_files_of_exactly_the_limit_are_read(self):
        limit = VWO.MAX_PLAN_READ_BYTES
        repo = self.make_repo({PLAN: _padded(BASE_PLAN, limit)})
        self.assert_accepted(check_plan(repo=repo))
        repo.write(PLAN, _padded(plan(create=("src/added_module.py",)), limit))
        self.assert_rejected(check_plan(repo=repo), reason="differs")

    def test_the_limit_is_the_existing_task_plan_read_limit(self):
        self.assertEqual(VWO.MAX_PLAN_READ_BYTES, 1_000_000)

    def test_a_current_file_that_is_not_utf8_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, BASE_PLAN.encode("utf-8") + b"\n\xff\xfe\n")
        self.assert_rejected(check_plan(repo=repo), reason="UTF-8")

    def test_an_at_dispatch_file_that_is_not_utf8_is_rejected(self):
        repo = self.make_repo({PLAN: BASE_PLAN.encode("utf-8") + b"\n\xff\xfe\n"})
        repo.write(PLAN, BASE_PLAN)
        self.assert_rejected(check_plan(repo=repo), reason="UTF-8")

    def test_a_git_that_cannot_be_run_is_reported(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        with tempfile.TemporaryDirectory() as empty:
            with mock.patch.dict(os.environ, {"PATH": empty}):
                self.assert_rejected(check_plan(repo=repo))

    def test_an_object_git_cannot_read_is_reported(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        blob = run_git(repo.root, "rev-parse", f"HEAD:{PLAN}").decode("ascii").strip()
        loose = repo.root / ".git" / "objects" / blob[:2] / blob[2:]
        self.assertTrue(loose.is_file())
        loose.chmod(0o644)
        loose.unlink()
        self.assert_rejected(check_plan(repo=repo), reason="git")


GARBAGE_ITEMS = (
    None,
    5,
    1.5,
    True,
    "text",
    PLAN,
    [],
    ["a"],
    [PLAN],
    {},
    {"change": "only a change"},
    {"path": None},
    {"path": 5},
    {"path": ""},
    {"path": ["feature-docs/other/tasks/task0001.md"]},
    {"path": {"a": 1}},
    {"path": "feature-docs/other/tasks/task0001.md\x00"},
    {"path": "/feature-docs/other/tasks/task0001.md"},
    {"path": "feature-docs/other/tasks/../tasks/task0001.md"},
)


class TestGarbageFixItems(CheckTestCase):
    def run_with(self, fixes, repo):
        result = make_result({"task_index": {}, "other_feature_doc_fixes": fixes}, patch={"operation": "x"})
        inputs = {} if repo is None else {"target_repo": str(repo.root), "base_commit": repo.commit}
        return VWO.validate_worker_result(
            result, "implementation-planner", envelope=make_envelope([amend_target(PLAN)]), **inputs
        )

    def test_garbage_items_raise_nothing_and_add_no_marker_error(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        for item in GARBAGE_ITEMS:
            for usable in (repo, None):
                with self.subTest(item=item, base_inputs=usable is not None):
                    self.assert_accepted(self.run_with([item], usable))

    def test_a_non_list_value_raises_nothing_and_adds_no_marker_error(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        for value in (None, 5, "text", PLAN, {"path": PLAN}, True, 1.5):
            with self.subTest(value=value):
                self.assert_accepted(self.run_with(value, repo))

    def test_a_garbage_item_does_not_hide_a_real_amendment(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        errors = self.run_with([None, 5, {"path": None}, fix_item(PLAN), "text"], repo)
        self.assert_rejected(errors)


# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

class TestCommandLine(CheckTestCase):
    def run_validator(self, result, envelope, *, target_repo=None, base_commit=None, extra=(), env=None):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "input.json").write_text(json.dumps(result), encoding="utf-8")
            (tmp / "envelope.json").write_text(json.dumps(envelope), encoding="utf-8")
            args = [
                sys.executable, "-B", str(SCRIPT_PATH), "--kind", "worker-result",
                "--worker", "implementation-planner", "--input", str(tmp / "input.json"),
                "--input-envelope", str(tmp / "envelope.json"),
            ]
            if target_repo is not None:
                args += ["--target-repo", str(target_repo)]
            if base_commit is not None:
                args += ["--base-commit", str(base_commit)]
            args += list(extra)
            return subprocess.run(args, capture_output=True, text=True, env=env)

    def stage2(self):
        return stage2_result([fix_item(PLAN)], written=[PLAN]), make_envelope([amend_target(PLAN)])

    def assert_cli_rejected(self, completed):
        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        document = json.loads(completed.stdout)
        return self.assert_rejected(document["errors"])

    def test_an_amended_path_set_exits_1_with_the_error_document(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        result, envelope = self.stage2()
        completed = self.run_validator(result, envelope, target_repo=repo.root, base_commit=repo.commit)
        self.assert_cli_rejected(completed)

    def test_the_dry_run_flag_does_not_change_the_check(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(create=("src/added_module.py",)))
        result, envelope = self.stage2()
        completed = self.run_validator(
            result, envelope, target_repo=repo.root, base_commit=repo.commit, extra=["--dry-run-apply"]
        )
        self.assert_cli_rejected(completed)

    def test_an_unchanged_path_set_adds_no_marker_error(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, plan(design="AMENDED-DESIGN-TEXT"))
        result, envelope = self.stage2()
        completed = self.run_validator(result, envelope, target_repo=repo.root, base_commit=repo.commit)
        self.assertNotIn(MARKER, completed.stdout)
        self.assertNotEqual(completed.returncode, 2, completed.stderr)

    def test_unusable_base_inputs_exit_1_never_2(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        result, envelope = self.stage2()
        cases = {
            "no base inputs": {},
            "no target repo": {"base_commit": repo.commit},
            "no base commit": {"target_repo": repo.root},
            "target repo is not a directory": {"target_repo": repo.path("missing"), "base_commit": repo.commit},
            "an abbreviated commit": {"target_repo": repo.root, "base_commit": repo.commit[:10]},
            "an uppercase commit": {"target_repo": repo.root, "base_commit": repo.commit.upper()},
            "a commit that does not resolve": {"target_repo": repo.root, "base_commit": "0" * 40},
        }
        for name, inputs in cases.items():
            with self.subTest(inputs=name):
                self.assert_cli_rejected(self.run_validator(result, envelope, **inputs))

    def test_a_current_symlink_exits_1_never_2(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write("elsewhere/plan.md", BASE_PLAN)
        repo.remove(PLAN)
        repo.write(PLAN, Symlink(repo.path("elsewhere/plan.md")))
        result, envelope = self.stage2()
        self.assert_cli_rejected(
            self.run_validator(result, envelope, target_repo=repo.root, base_commit=repo.commit)
        )

    def test_an_oversized_side_exits_1_never_2(self):
        limit = VWO.MAX_PLAN_READ_BYTES
        repo = self.make_repo({PLAN: BASE_PLAN})
        repo.write(PLAN, _padded(BASE_PLAN, limit + 1))
        result, envelope = self.stage2()
        self.assert_cli_rejected(
            self.run_validator(result, envelope, target_repo=repo.root, base_commit=repo.commit)
        )

    def test_a_non_utf8_side_exits_1_never_2(self):
        repo = self.make_repo({PLAN: BASE_PLAN.encode("utf-8") + b"\xff"})
        repo.write(PLAN, BASE_PLAN)
        result, envelope = self.stage2()
        self.assert_cli_rejected(
            self.run_validator(result, envelope, target_repo=repo.root, base_commit=repo.commit)
        )

    def test_a_git_that_cannot_be_run_exits_1_never_2(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        result, envelope = self.stage2()
        with tempfile.TemporaryDirectory() as empty:
            env = dict(os.environ, PATH=empty)
            completed = self.run_validator(
                result, envelope, target_repo=repo.root, base_commit=repo.commit, env=env
            )
        self.assert_cli_rejected(completed)

    def test_garbage_items_exit_without_the_marker_and_never_2(self):
        repo = self.make_repo({PLAN: BASE_PLAN})
        envelope = make_envelope([amend_target(PLAN)])
        for fixes in ([None, 5, {"path": None}, "text"], "text", 5, {"path": PLAN}):
            with self.subTest(fixes=fixes):
                result = make_result(
                    {"task_index": {}, "other_feature_doc_fixes": fixes}, patch={"operation": "x"}
                )
                completed = self.run_validator(
                    result, envelope, target_repo=repo.root, base_commit=repo.commit
                )
                self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
                self.assertNotIn(MARKER, completed.stdout)


# ---------------------------------------------------------------------------
# AC-5: what the check leaves alone
# ---------------------------------------------------------------------------

class TestOutOfScope(CheckTestCase):
    """Every case supplies base inputs under which the declared document
    differs from its content at dispatch (or is gone), so a check that wrongly
    applied would report it."""

    def differing_repo(self, path):
        repo = self.make_repo({path: BASE_PLAN})
        repo.write(path, plan(create=("src/added_module.py",)))
        return repo

    def test_other_documents_of_another_feature_are_not_checked(self):
        paths = (
            "feature-docs/other/SPEC.md",
            "feature-docs/other/tasks/sub/task0001.md",
            "feature-docs/other/tasks/task0001.txt",
            "feature-docs/other/tasks/task0001.MD",
            "feature-docs/other/tasks/task0001",
            "feature-docs/other/design/mockups/screen.md",
            "feature-docs/other/phase-state/create-plan.md",
            "feature-docs/tasks/task0001.md",
            "docs/other/tasks/task0001.md",
            "Feature-docs/other/tasks/task0001.md",
            "feature-docs/other/Tasks/task0001.md",
            "x/feature-docs/other/tasks/task0001.md",
        )
        for path in paths:
            with self.subTest(path=path):
                repo = self.differing_repo(path)
                self.assert_accepted(check_plan(path=path, repo=repo))

    def test_the_own_features_plan_is_not_checked(self):
        path = "feature-docs/self/tasks/task0001.md"
        repo = self.differing_repo(path)
        self.assert_accepted(check_plan(path=path, repo=repo, own="self"))

    def test_the_own_feature_may_come_from_the_workflow(self):
        path = "feature-docs/self/tasks/task0001.md"
        repo = self.differing_repo(path)
        result = stage2_result([fix_item(path)], written=[path])
        errors = VWO.validate_worker_result(
            result, "implementation-planner", envelope=make_envelope([amend_target(path)], feature=None),
            workflow={"feature": "self"}, target_repo=str(repo.root), base_commit=repo.commit,
        )
        self.assert_accepted(errors)

    def test_without_an_own_feature_every_other_plan_shape_is_checked(self):
        path = "feature-docs/self/tasks/task0001.md"
        repo = self.differing_repo(path)
        for own in (None, "", 5):
            with self.subTest(own=own):
                result = stage2_result([fix_item(path)], written=[path])
                envelope = make_envelope([amend_target(path)], feature=None)
                if own is not None:
                    envelope["feature"] = own
                errors = VWO.validate_worker_result(
                    result, "implementation-planner", envelope=envelope,
                    target_repo=str(repo.root), base_commit=repo.commit,
                )
                self.assert_rejected(errors, path=path)

    def test_results_of_other_workers_are_not_checked(self):
        repo = self.differing_repo(PLAN)
        for worker in ("requirements-analyst", "spec-writer", "rework-planner", "designer"):
            with self.subTest(worker=worker):
                result = stage2_result([fix_item(PLAN)], written=[PLAN], worker=worker)
                errors = VWO.validate_worker_result(
                    result, worker, envelope=make_envelope([amend_target(PLAN)]),
                    target_repo=str(repo.root), base_commit=repo.commit,
                )
                self.assert_accepted(errors)

    def test_results_with_another_status_are_not_checked(self):
        repo = self.differing_repo(PLAN)
        for status in ("needs_user_input", "blocked", "invalid_input", "stale_input", "failed"):
            with self.subTest(status=status):
                result = stage2_result([fix_item(PLAN)], written=[PLAN], status=status)
                errors = VWO.validate_worker_result(
                    result, "implementation-planner", envelope=make_envelope([amend_target(PLAN)]),
                    target_repo=str(repo.root), base_commit=repo.commit,
                )
                self.assert_accepted(errors)

    def test_a_stage_one_request_result_is_not_checked(self):
        repo = self.differing_repo(PLAN)
        payload = {
            "other_feature_doc_requests": [{"path": PLAN, "reason": "needed"}],
            "other_feature_doc_fixes": [fix_item(PLAN)],
        }
        errors = VWO.validate_worker_result(
            make_result(payload), "implementation-planner", envelope=make_envelope(),
            target_repo=str(repo.root), base_commit=repo.commit,
        )
        self.assert_accepted(errors)

    def test_a_result_without_fixes_is_not_checked(self):
        repo = self.differing_repo(PLAN)
        result = make_result({"task_index": {}}, patch={"operation": "x"})
        errors = VWO.validate_worker_result(
            result, "implementation-planner", envelope=make_envelope(),
            target_repo=str(repo.root), base_commit=repo.commit,
        )
        self.assert_accepted(errors)

    def test_base_inputs_are_not_needed_when_no_plan_is_declared(self):
        for path in ("feature-docs/other/SPEC.md", "feature-docs/self/tasks/task0001.md"):
            with self.subTest(path=path):
                self.assert_accepted(check_plan(path=path))


# ---------------------------------------------------------------------------
# AC-6: the whole-file pin of the validator
# ---------------------------------------------------------------------------

class TestValidatorBytePin(unittest.TestCase):
    PIN_RE = re.compile(r"^( *)VALIDATE_WORKER_OUTPUT_SHA256 = \(\s*\"([0-9a-f]{64})\"\s*\)", re.MULTILINE)

    def pin_and_comment(self):
        text = GATE_VOCAB_TEST_PATH.read_text(encoding="utf-8")
        match = self.PIN_RE.search(text)
        self.assertIsNotNone(match, "the pin assignment is missing")
        before = text[: match.start()].split("\n")
        block = []
        for line in reversed(before[:-1] if before and before[-1] == "" else before):
            if line.strip().startswith("#"):
                block.append(line)
            else:
                break
        return match.group(2), "\n".join(reversed(block))

    def test_the_pin_equals_the_sha256_of_the_validator(self):
        pin, _comment = self.pin_and_comment()
        self.assertEqual(pin, hashlib.sha256(SCRIPT_PATH.read_bytes()).hexdigest())

    def test_the_pin_is_preceded_by_a_refresh_comment_naming_this_task(self):
        _pin, comment = self.pin_and_comment()
        self.assertIn("Refreshed again by cross-feature-plan-edit/task0001", comment)

    def test_the_existing_refresh_comments_are_kept(self):
        _pin, comment = self.pin_and_comment()
        for name in (
            "plan-feature-docs-route/task0004",
            "plan-feature-docs-route/task0005",
            "plan-feature-docs-route/task0006",
            "scenario-id-canonical-form/task0001",
            "workflow-transition-script/task0001",
        ):
            with self.subTest(refresh=name):
                self.assertIn(f"Refreshed again by {name}", comment)


if __name__ == "__main__":
    unittest.main()
