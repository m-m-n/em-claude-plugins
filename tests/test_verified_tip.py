"""Tests of em-workflow/scripts/verified-tip.py and of the chain of
verify-record.py, verified-tip.py and next-action.py
(step-c-verified-tip-check task0001: FR3, FR4, FR5, NFR2; TS-6 to TS-8, TS-11,
TM-1).

Every test builds its own git repository in a temporary directory, with its own
identity configuration, and runs the scripts as child processes. The state of
this repository is never used. The module imports the standard library only.
"""

import json
import os
import re
import shutil
import site
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "em-workflow" / "scripts"
SCRIPT = SCRIPTS / "verified-tip.py"
NEXT_ACTION = SCRIPTS / "next-action.py"
VERIFY_RECORD = SCRIPTS / "verify-record.py"

FEATURE = "demo"
BRANCH = "em-workflow/demo/integration"
DOCS = "feature-docs/demo"
WORKFLOW = DOCS + "/workflow.yaml"
STEP_IDS = (
    "create-spec", "design", "create-plan", "implement", "review", "verify",
    "retrospect",
)
NO_FIELD = object()
ERROR_LINE = re.compile(r"[a-z]+(?:-[a-z]+)*(?:: [A-Za-z_.\-]+)?\n")
USER_BASE = site.getuserbase()


def workflow_text(verified=NO_FIELD, verify="completed", retrospect="completed"):
    lines = ["schema_version: 1", "feature: demo", "workflow:"]
    for step in STEP_IDS:
        status = {"verify": verify, "retrospect": retrospect}.get(step, "completed")
        lines.append("- id: %s" % step)
        lines.append("  status: %s" % status)
        if step == "verify" and verified is not NO_FIELD:
            lines.append("  verified_commit: %s" % verified)
    return "\n".join(lines) + "\n"


def snapshot(root):
    """Names, bytes and modification times of everything below ROOT."""
    entries = {}
    for directory, dirs, files in os.walk(root):
        for name in dirs + files:
            path = os.path.join(directory, name)
            content = None
            if os.path.isfile(path) and not os.path.islink(path):
                content = Path(path).read_bytes()
            entries[os.path.relpath(path, root)] = (
                content, os.lstat(path).st_mtime_ns)
    return entries


class RepositoryCase(unittest.TestCase):
    """A repository with a base branch `main`, the integration branch checked
    out, one source file and the feature document directory."""

    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp(prefix="verified-tip-")))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.env = {
            key: value for key, value in os.environ.items()
            if not key.startswith("GIT_")
            and key not in ("PYTHONPATH", "PYTHONHOME")
        }
        self.env.update(
            HOME=str(self.tmp), PYTHONUSERBASE=USER_BASE,
            GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.commit({"src/app.txt": "one\n", "README.md": "readme\n"}, "base")
        self.git("checkout", "-q", "-b", BRANCH)
        self.verified = self.commit({DOCS + "/SPEC.md": "spec\n"}, "plan")

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args], check=True,
            capture_output=True, text=True, env=self.env,
        ).stdout.strip()

    def commit(self, files, message):
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def record(self, verified=NO_FIELD, **statuses):
        """Commit a workflow.yaml whose verify entry records VERIFIED (the
        verified commit of the fixture by default)."""
        if verified is NO_FIELD:
            verified = self.verified
        return self.commit(
            {WORKFLOW: workflow_text(verified, **statuses)}, "record")

    def run_script(self, script, *args, env=None):
        return subprocess.run(
            [sys.executable, "-B", str(script), *args], capture_output=True,
            text=True, cwd=self.tmp, env=env or self.env, timeout=120)

    def check(self, feature=FEATURE, root=None, env=None):
        return self.run_script(
            SCRIPT, "--project-root", str(root or self.repo),
            "--feature", feature, env=env)

    def result(self, proc=None):
        proc = proc or self.check()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        self.assertEqual(len(proc.stdout.splitlines()), 1)
        payload = json.loads(proc.stdout)
        self.assertEqual(list(payload), ["verified_tip", "verified_commit", "tip"])
        return payload

    def verdict(self):
        return self.result()["verified_tip"]

    def assert_failure(self, proc, code):
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")
        self.assertIsNotNone(ERROR_LINE.fullmatch(proc.stderr), repr(proc.stderr))
        self.assertEqual(proc.stderr.split(":")[0].strip(), code, proc.stderr)
        self.assertNotIn(str(self.tmp), proc.stderr)

    def logging_git(self, fail_on=None):
        """(environment, log path) with a `git` first on PATH that logs its
        arguments and standard input, then runs the real git; it exits 128 for
        the subcommand FAIL_ON."""
        real = shutil.which("git")
        directory = self.tmp / "bin"
        directory.mkdir()
        log = self.tmp / "git.log"
        wrapper = directory / "git"
        wrapper.write_text(
            "#!%s\n"
            "import json, subprocess, sys\n"
            "args = sys.argv[1:]\n"
            "data = sys.stdin.buffer.read()\n"
            "with open(%r, 'a') as handle:\n"
            "    handle.write(json.dumps([args, data.decode('latin-1')]) + '\\n')\n"
            "if %r in args:\n"
            "    sys.exit(128)\n"
            "sys.exit(subprocess.run([%r, *args], input=data).returncode)\n"
            % (sys.executable, str(log), fail_on or "\0none", real),
            encoding="utf-8")
        wrapper.chmod(0o755)
        env = dict(self.env)
        env["PATH"] = str(directory) + os.pathsep + env["PATH"]
        return env, log


class TestUnchanged(RepositoryCase):
    """AC-4 (TS-6): only the feature's own documents differ."""

    def test_ac4_the_recorded_commit_is_the_tip_of_the_record(self):
        tip = self.record()
        self.assertEqual(self.result(), {
            "verified_tip": "unchanged", "verified_commit": self.verified,
            "tip": tip})

    def test_ac4_commits_below_the_feature_directory_only(self):
        self.record()
        self.commit({DOCS + "/retrospect.yaml": "a: 1\n",
                     DOCS + "/reviews/round1.yaml": "b: 2\n"}, "retrospect")
        self.assertEqual(self.verdict(), "unchanged")

    def test_ac4_a_linked_worktree_as_project_root(self):
        self.record()
        linked = self.tmp / "linked"
        self.git("worktree", "add", "-q", "--detach", str(linked))
        self.assertEqual(
            self.result(self.check(root=linked))["verified_tip"], "unchanged")


class TestMoved(RepositoryCase):
    """AC-4 (TS-6, TS-7): every other completed case is `moved`."""

    def test_ac4_a_direct_commit_to_a_source_file(self):
        self.record()
        self.commit({"src/app.txt": "two\n"}, "fix")
        self.assertEqual(self.verdict(), "moved")

    def test_ac4_a_merge_of_the_base_branch(self):
        self.record()
        self.git("checkout", "-q", "main")
        self.commit({"src/other.txt": "base\n"}, "base moves")
        self.git("checkout", "-q", BRANCH)
        self.git("merge", "-q", "--no-ff", "-m", "merge base", "main")
        self.assertEqual(self.verdict(), "moved")

    def test_ac4_another_features_documents(self):
        for other in ("feature-docs/other/SPEC.md", "feature-docs/demo-2/SPEC.md",
                      "feature-docs/dem/SPEC.md", "feature-docs/demo.md",
                      "test-docs/demo/task0001.tests.yaml"):
            with self.subTest(path=other):
                self.verified = self.git("rev-parse", "HEAD")
                self.record()
                self.commit({other: "x\n"}, "other")
                self.assertEqual(self.verdict(), "moved")

    def test_ac4_a_deletion(self):
        self.record()
        self.git("rm", "-q", "README.md")
        self.git("commit", "-q", "-m", "delete")
        self.assertEqual(self.verdict(), "moved")

    def test_ac4_a_rename_into_the_feature_directory(self):
        self.record()
        self.git("mv", "README.md", DOCS + "/README.md")
        self.git("commit", "-q", "-m", "rename")
        self.assertEqual(self.verdict(), "moved")

    def test_ac4_a_missing_or_null_record(self):
        for label, verified in (("missing", None), ("null", "null")):
            with self.subTest(case=label):
                text = workflow_text(
                    NO_FIELD if verified is None else verified)
                self.commit({WORKFLOW: text}, label)
                payload = self.result()
                self.assertEqual(payload["verified_tip"], "moved")
                self.assertIsNone(payload["verified_commit"])

    def test_ac4_a_nonexistent_commit(self):
        for verified in ("0" * 39 + "1", "a" * 64):
            with self.subTest(verified=verified):
                self.record("'%s'" % verified)
                payload = self.result()
                self.assertEqual(payload["verified_tip"], "moved")
                self.assertEqual(payload["verified_commit"], verified)

    def test_ac4_an_object_that_is_no_commit(self):
        tree = self.git("rev-parse", "HEAD^{tree}")
        self.git("tag", "-a", "-m", "t", "annotated", self.verified)
        for verified in (tree, self.git("rev-parse", "annotated")):
            with self.subTest(verified=verified):
                self.record(verified)
                self.assertEqual(self.verdict(), "moved")


class TestBoundaries(RepositoryCase):
    """AC-5 (TS-7, TS-8, TM-1): refused input never reaches git."""

    def test_ac5_a_bad_feature_name_is_refused_before_git_runs(self):
        env, log = self.logging_git()
        for name in ("-x", "--output=x", "A", "a/b", "..", "", "a\n"):
            with self.subTest(name=name):
                self.assert_failure(
                    self.check(feature=name, env=env), "invalid-feature")
        self.assertFalse(log.exists())

    def test_ac5_a_malformed_recorded_commit_never_reaches_git(self):
        values = (
            "--output=pwned", "HEAD", "main", "0123abc", "A" * 40, "a" * 41,
            "12", "[a]",
        )
        env, log = self.logging_git()
        for value in values:
            with self.subTest(value=value):
                self.record(value if value == "[a]" or value == "12"
                            else "'%s'" % value)
                if log.exists():
                    log.unlink()
                payload = self.result(self.check(env=env))
                self.assertEqual(payload["verified_tip"], "moved")
                self.assertIsNone(payload["verified_commit"])
                for line in log.read_text().splitlines():
                    args, data = json.loads(line)
                    self.assertNotIn(value, args)
                    self.assertNotIn(value, data.splitlines())
        self.assertFalse((self.repo / "pwned").exists())

    def test_ac5_the_repository_is_left_unchanged(self):
        self.record()
        self.commit({"src/app.txt": "two\n"}, "fix")
        # A stale stat entry that a refreshing command would rewrite.
        os.utime(self.repo / "README.md", (0, 0))
        before = snapshot(self.repo)
        self.assertEqual(self.verdict(), "moved")
        self.assertEqual(snapshot(self.repo), before)

    def test_ac5_the_environment_does_not_redirect_git(self):
        self.record()
        other = self.tmp / "other"
        subprocess.run(["git", "init", "-q", str(other)], check=True, env=self.env)
        env = dict(self.env)
        env.update(
            GIT_DIR=str(other / ".git"), GIT_WORK_TREE=str(other),
            GIT_COMMON_DIR=str(other / ".git"),
            GIT_OBJECT_DIRECTORY=str(other / ".git" / "objects"),
            GIT_INDEX_FILE=str(other / "index"))
        self.assertEqual(
            self.result(self.check(env=env))["verified_tip"], "unchanged")


class TestFailures(RepositoryCase):
    """AC-4 (TS-7): a fixed code and an empty stdout."""

    def test_ac4_a_missing_branch(self):
        self.record()
        self.assert_failure(self.check(feature="nosuch"), "branch-missing")

    def test_ac4_a_tag_named_like_the_branch_is_no_branch(self):
        self.record()
        self.git("tag", "refs/heads/em-workflow/nosuch/integration")
        self.assert_failure(self.check(feature="nosuch"), "branch-missing")

    def test_ac4_a_directory_outside_any_repository(self):
        self.assert_failure(self.check(root=self.tmp), "git-failed")

    def test_ac4_a_missing_workflow_file(self):
        self.assert_failure(self.check(), "workflow-missing")

    def test_ac4_a_workflow_file_of_another_structure(self):
        verify = "- id: verify\n  status: completed\n"
        for label, text in (
            ("unparseable", "workflow: [\n"),
            ("scalar", "hello\n"),
            ("no-list", "workflow: {}\n"),
            ("no-verify", "workflow:\n- id: implement\n  status: completed\n"),
            ("two-verify", "workflow:\n" + verify + verify),
            ("merge-key", "a: &a {b: 1}\nc: {<<: *a}\nworkflow:\n" + verify),
        ):
            with self.subTest(case=label):
                self.commit({WORKFLOW: text}, label)
                self.assert_failure(self.check(), "workflow-invalid")

    def test_ac4_a_verify_step_that_is_not_completed(self):
        for status in ("pending", "in_progress", "failed", "skipped"):
            with self.subTest(status=status):
                self.record(verify=status)
                self.assert_failure(self.check(), "verify-not-completed")

    def test_ac4_a_git_command_that_fails(self):
        self.record()
        env, _log = self.logging_git(fail_on="diff-tree")
        self.assert_failure(self.check(env=env), "git-failed")

    def test_ac4_argument_errors(self):
        root = str(self.repo)
        for args in (
            [], ["--feature", FEATURE], ["--project-root", root],
            ["--project-root", root, "--feature", FEATURE, "--feature", FEATURE],
            ["--project-root", root, "--feature"],
            ["--project-root", root, "--feature", FEATURE, "secret-value"],
            ["--project", root, "--feature", FEATURE],
        ):
            with self.subTest(args=args):
                proc = self.run_script(SCRIPT, *args)
                self.assert_failure(proc, "usage")
                self.assertNotIn("secret-value", proc.stderr)


class TestScriptChain(RepositoryCase):
    """AC-7 (TS-11): the three scripts together."""

    def next_action(self, verified_tip):
        proc = self.run_script(
            NEXT_ACTION, "--workflow", str(self.repo / WORKFLOW),
            "--phase-state-dir", str(self.repo / DOCS / "phase-state"),
            "--verified-tip", verified_tip)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def verify_and_complete(self):
        """Record a pass at the present tip, then commit the completion."""
        tip = self.git("rev-parse", "HEAD")
        items = self.tmp / "items.json"
        items.write_text('{"passed_ids": ["TS-1"], "failed_items": []}')
        proc = self.run_script(
            VERIFY_RECORD, "--workflow", str(self.repo / WORKFLOW),
            "--result", "pass", "--items", str(items), "--mode", "interactive",
            "--verified-commit", tip)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        text = (self.repo / WORKFLOW).read_text()
        for step in ("verify", "retrospect"):
            text = text.replace(
                "- id: %s\n  status: pending" % step,
                "- id: %s\n  status: completed" % step)
        self.commit({WORKFLOW: text}, "complete")
        return tip

    def test_ac7_a_moved_base_branch_is_verified_again(self):
        self.commit({WORKFLOW: workflow_text(
            verify="pending", retrospect="pending")}, "record")
        self.verify_and_complete()
        self.assertEqual(self.verdict(), "unchanged")
        self.assertEqual(self.next_action("unchanged")["action"], "step_c")

        self.git("checkout", "-q", "main")
        self.commit({"src/other.txt": "base\n"}, "base moves")
        self.git("checkout", "-q", BRANCH)
        self.git("merge", "-q", "--no-ff", "-m", "merge base", "main")
        self.assertEqual(self.verdict(), "moved")
        decision = self.next_action("moved")
        self.assertEqual(decision["action"], "reverify")

        text = (self.repo / WORKFLOW).read_text()
        for entry in decision["write_set"]:
            _, step, key = entry["key"].split(".")
            value = "null" if entry["value"] is None else entry["value"]
            text, count = re.subn(
                r"(- id: %s\n(?:  .*\n)*?  %s: ).*" % (step, key),
                r"\g<1>%s" % value, text)
            self.assertEqual(count, 1)
        self.commit({WORKFLOW: text}, "reverify")
        self.assertEqual(self.next_action("moved")["step"], "verify")

        tip = self.verify_and_complete()
        payload = self.result()
        self.assertEqual(payload["verified_tip"], "unchanged")
        self.assertEqual(payload["verified_commit"], tip)
        self.assertEqual(self.next_action("unchanged")["action"], "step_c")


if __name__ == "__main__":
    unittest.main()
