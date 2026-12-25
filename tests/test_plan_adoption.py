"""Tests of em-workflow/scripts/plan-adoption.py.

Covers AC-1 to AC-7 of
feature-docs/interrupted-planner-plan-repair/tasks/task0001.md (TS-1 to TS-12
and TS-15). Every test builds a real git repository in a temporary directory,
with the user's and the system's git configuration kept out, and runs the
script as a child process. Every run of the script is compared with a snapshot
of the repository taken before it (the script is read-only).
"""

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
SCRIPT = SCRIPTS_DIR / "plan-adoption.py"
ARTIFACT_DIGEST = SCRIPTS_DIR / "artifact-digest.py"
PHASE_STATE_SCRIPT = SCRIPTS_DIR / "phase-state.py"

FEATURE = "example"
DOCS = "feature-docs/" + FEATURE
STATE = DOCS + "/phase-state/create-plan.yaml"
SPEC = DOCS + "/SPEC.md"
IMPL = DOCS + "/IMPLEMENTATION.md"
VERIF = DOCS + "/VERIFICATION.md"
THREAT = DOCS + "/THREAT-MODEL.md"
TASK1 = DOCS + "/tasks/task0001.md"
TASK2 = DOCS + "/tasks/task0002.md"
PLANS = [IMPL, THREAT, VERIF, TASK1, TASK2]

RUN1 = "create-plan-run-0001"
RUN2 = "create-plan-run-0002"

VIOLATING_PLAN = (
    "# Plan\n\n## Scope\n\n### Files to Create\n\n"
    "- `a.py` and `b.py` -- two backquoted parts in one bullet\n"
)

NON_TARGETS = [
    DOCS + "/TASK.md",
    DOCS + "/REQUIREMENTS.md",
    DOCS + "/NOTES.md",
    DOCS + "/tasks/sub/task0001.md",
    DOCS + "/tasks/notes.md",
    DOCS + "/tasks/task0001.md.bak",
    DOCS + "/tasks/task.md",
    DOCS + "/sub/IMPLEMENTATION.md",
    "feature-docs/other/IMPLEMENTATION.md",
    "feature-docs/other/tasks/task0001.md",
    "IMPLEMENTATION.md",
]


def clean_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def sha256_of(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def run_record(request_id, status, inputs):
    """A worker_runs entry; `inputs=None` leaves dispatch_digest_inputs out."""
    entry = {"request_id": request_id, "status": status, "input_digest": sha256_of(b"input")}
    if inputs is not None:
        entry["dispatch_digest_inputs"] = inputs
    return entry


class Repo:
    """One temporary git repository holding the feature's SPEC.md."""

    def __init__(self, case):
        temporary = tempfile.TemporaryDirectory()
        case.addCleanup(temporary.cleanup)
        self.base = Path(os.path.realpath(temporary.name))
        self.root = self.base / "work"
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")
        self.write(SPEC, "# SPEC\n")
        self.spec_digest = sha256_of(b"# SPEC\n")
        self.commit("spec", SPEC)

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args],
            env=clean_env(), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout

    def write(self, path, text):
        full = self.root / path
        full.parent.mkdir(parents=True, exist_ok=True)
        data = text if isinstance(text, bytes) else text.encode("utf-8")
        full.write_bytes(data)

    def digest(self, path):
        return sha256_of((self.root / path).read_bytes())

    def commit(self, message, *paths):
        self.git("add", "--", *paths)
        self.git("commit", "-q", "-m", message)

    def inputs(self, *paths):
        """A dispatch_digest_inputs map: SPEC plus the current `paths`."""
        result = {SPEC: self.spec_digest}
        for path in paths:
            result[path] = self.digest(path)
        return result

    def state(self, runs, artifacts=None, **overrides):
        document = {
            "schema_version": 1,
            "feature": FEATURE,
            "phase": "create-plan",
            "status": "dispatching",
            "generation": 1,
            "active_request_id": runs[-1]["request_id"] if runs else None,
            "worker_runs": runs,
            "artifacts": artifacts or [],
        }
        document.update(overrides)
        self.write(STATE, json.dumps(document, indent=2) + "\n")

    def snapshot(self):
        """Refs, index bytes, status and every file outside the git directory."""
        refs = self.git("for-each-ref") + self.git("symbolic-ref", "HEAD")
        index = (self.root / ".git" / "index").read_bytes()
        status = self.git(
            "--no-optional-locks", "status", "--porcelain=v1", "-z", "--untracked-files=all"
        )
        files = {}
        for directory, names, file_names in os.walk(self.base):
            if ".git" in names:
                names.remove(".git")
            for name in names + file_names:
                full = os.path.join(directory, name)
                info = os.lstat(full)
                if stat.S_ISLNK(info.st_mode):
                    content = ("link", os.readlink(full))
                elif stat.S_ISREG(info.st_mode):
                    try:
                        with open(full, "rb") as handle:
                            content = ("file", handle.read())
                    except PermissionError:
                        content = ("unreadable",)
                else:
                    content = ("dir",)
                files[full] = (info.st_mode, content)
        return refs, index, status, files


class AdoptionCase(unittest.TestCase):
    def run_raw(self, arguments, cwd):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *arguments],
            cwd=str(cwd), env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

    def run_script(self, repo, worktree=None, feature=FEATURE):
        """Run the script and check that it changed nothing."""
        repo.git("status")  # settle the index before the "before" snapshot
        before = repo.snapshot()
        completed = self.run_raw(
            ["--worktree", str(worktree or repo.root), "--feature", feature], repo.base
        )
        self.assertEqual(before, repo.snapshot(), "the script changed the repository")
        return completed

    def judge(self, repo):
        completed = self.run_script(repo)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout.decode("utf-8"))
        self.assertEqual(list(result), ["recognized", "blocking"])
        if result["blocking"]:
            self.assertEqual(result["recognized"], [])
        return result

    def assertFailure(self, completed):
        self.assertEqual(completed.returncode, 2, completed.stderr)
        self.assertEqual(completed.stdout, b"")
        lines = completed.stderr.decode("utf-8").splitlines()
        self.assertEqual(len(lines), 1, lines)
        self.assertTrue(lines[0].startswith("plan-adoption.py: "), lines[0])

    def assertRecognized(self, repo, paths, request_id=RUN1):
        expected = [
            {"path": path, "sha256": repo.digest(path), "request_id": request_id}
            for path in sorted(paths)
        ]
        self.assertEqual(self.judge(repo), {"recognized": expected, "blocking": []})

    def assertNothing(self, repo):
        self.assertEqual(self.judge(repo), {"recognized": [], "blocking": []})

    # ----------------------------------------------------------- fixtures ----

    def untracked_state(self, status="dispatched", inputs="default", plans=PLANS):
        repo = Repo(self)
        repo.state([run_record(RUN1, status, repo.inputs() if inputs == "default" else inputs)])
        repo.commit("dispatch", STATE)
        for path in plans:
            repo.write(path, VIOLATING_PLAN)
        return repo

    def carried_over(
        self,
        interrupted_status="failed",
        interrupted_inputs=True,
        later_run=True,
        later_digest=None,
        later_inputs=True,
        artifacts=False,
        state_in_adding_commit=True,
        plans=(IMPL, TASK1),
    ):
        """The plan committed with the interrupted run's status change, then
        (by default) one `blocked` run that holds the current digest."""
        repo = Repo(self)
        first_inputs = repo.inputs() if interrupted_inputs else None
        repo.state([run_record(RUN1, "dispatched", first_inputs)])
        repo.commit("dispatch", STATE)
        for path in plans:
            repo.write(path, VIOLATING_PLAN)
        interrupted = run_record(RUN1, interrupted_status, first_inputs)
        records = [{"path": p, "sha256": repo.digest(p), "produced_by": RUN1} for p in plans]
        records = records if artifacts else []
        # `active_request_id` makes the phase-state differ from the dispatch
        # commit even when the run's status stays as it was.
        repo.state([interrupted], records, active_request_id=None)
        if state_in_adding_commit:
            repo.commit("carry over", STATE, *plans)
        else:
            repo.commit("plan alone", *plans)
            repo.commit("state alone", STATE)
        if later_run:
            inputs = repo.inputs(*plans)
            if later_digest is not None:
                inputs.update({p: later_digest for p in plans})
            later = run_record(RUN2, "blocked", inputs if later_inputs else None)
            repo.state([interrupted, later], records)
            repo.commit("blocked", STATE)
        return repo


class TestAC1UntrackedPlans(AdoptionCase):
    def test_ac1_every_untracked_plan_of_a_dispatched_run_is_recognized(self):
        repo = self.untracked_state()
        self.assertRecognized(repo, PLANS)

    def test_ac1_the_interrupted_run_is_the_last_one(self):
        repo = Repo(self)
        repo.state([
            run_record(RUN1, "failed", repo.inputs()),
            run_record(RUN2, "dispatched", repo.inputs()),
        ])
        repo.commit("dispatch", STATE)
        repo.write(IMPL, VIOLATING_PLAN)
        self.assertRecognized(repo, [IMPL], RUN2)

    def test_ac1_a_missing_condition_leaves_the_file_unrecognized(self):
        cases = {
            "last run failed": {"status": "failed"},
            "last run blocked": {"status": "blocked"},
            "last run completed": {"status": "completed"},
            "no dispatch_digest_inputs": {"inputs": None},
            "path among the inputs": {"inputs": {IMPL: sha256_of(b"old")}},
        }
        for name, arguments in cases.items():
            with self.subTest(name):
                repo = self.untracked_state(plans=[IMPL], **arguments)
                # The untracked file is still a change that blocks.
                self.assertEqual(self.judge(repo), {"recognized": [], "blocking": [IMPL]})

    def test_ac1_no_run_at_all_recognizes_nothing(self):
        repo = Repo(self)
        repo.state([])
        repo.commit("state", STATE)
        repo.write(IMPL, VIOLATING_PLAN)
        self.assertEqual(self.judge(repo), {"recognized": [], "blocking": [IMPL]})


class TestAC2CarriedOverPlans(AdoptionCase):
    def test_ac2_a_plan_followed_by_a_blocked_run_is_recognized(self):
        self.assertRecognized(self.carried_over(), [IMPL, TASK1])

    def test_ac2_a_plan_with_no_following_run_is_recognized(self):
        self.assertRecognized(self.carried_over(later_run=False), [IMPL, TASK1])

    def test_ac2_an_interrupted_run_still_dispatched_is_recognized(self):
        repo = self.carried_over(interrupted_status="dispatched", later_run=False)
        self.assertRecognized(repo, [IMPL, TASK1])

    def test_ac2_removing_one_condition_leaves_the_plan_unrecognized(self):
        cases = {
            "interrupted run completed": {"interrupted_status": "completed"},
            "interrupted run blocked": {"interrupted_status": "blocked"},
            "later run holds another digest": {"later_digest": sha256_of(b"other")},
            "later run has no dispatch_digest_inputs": {"later_inputs": False},
            "interrupted run has no dispatch_digest_inputs": {"interrupted_inputs": False},
            "artifacts has a record": {"artifacts": True},
            "adding commit does not change phase-state": {"state_in_adding_commit": False},
        }
        for name, arguments in cases.items():
            with self.subTest(name):
                self.assertNothing(self.carried_over(**arguments))

    def test_ac2_no_run_that_lacks_the_path_leaves_it_unrecognized(self):
        repo = Repo(self)
        repo.write(IMPL, VIOLATING_PLAN)
        repo.state([run_record(RUN1, "failed", repo.inputs(IMPL))])
        repo.commit("plan and state", STATE, IMPL)
        self.assertNothing(repo)

    def test_ac2_a_plan_corrected_in_a_later_commit_is_not_recognized(self):
        repo = self.carried_over(later_run=False, plans=(IMPL,))
        repo.write(IMPL, "# corrected by a person\n")
        repo.commit("correct", IMPL)
        repo.state([
            run_record(RUN1, "failed", repo.inputs()),
            run_record(RUN2, "blocked", repo.inputs(IMPL)),
        ])
        repo.commit("blocked", STATE)
        self.assertNothing(repo)

    def test_ac2_the_latest_adding_commit_is_the_one_judged(self):
        repo = self.carried_over(later_run=False, plans=(IMPL,))
        repo.git("rm", "-q", "--", IMPL)
        repo.git("commit", "-q", "-m", "remove")
        repo.write(IMPL, VIOLATING_PLAN)
        repo.commit("added again by a person", IMPL)
        self.assertNothing(repo)

    def test_ac2_an_add_on_a_merged_branch_is_found(self):
        repo = Repo(self)
        repo.state([run_record(RUN1, "dispatched", repo.inputs())])
        repo.commit("dispatch", STATE)
        repo.git("checkout", "-q", "-b", "side")
        repo.write(IMPL, VIOLATING_PLAN)
        repo.state([run_record(RUN1, "failed", repo.inputs())])
        repo.commit("carry over", STATE, IMPL)
        repo.git("checkout", "-q", "main")
        repo.write("other.txt", "x\n")
        repo.commit("other", "other.txt")
        repo.git("merge", "-q", "--no-ff", "-m", "merge", "side")
        self.assertRecognized(repo, [IMPL])


class TestAC3TargetPaths(AdoptionCase):
    def test_ac3_untracked_files_outside_the_target_paths_are_not_recognized(self):
        repo = self.untracked_state(plans=NON_TARGETS)
        self.assertEqual(
            self.judge(repo), {"recognized": [], "blocking": sorted(NON_TARGETS)}
        )

    def test_ac3_tracked_files_outside_the_target_paths_are_not_recognized(self):
        repo = self.carried_over(plans=[IMPL, *NON_TARGETS])
        self.assertRecognized(repo, [IMPL])

    def test_ac3_an_untracked_symlink_at_a_target_path_is_blocking(self):
        repo = self.untracked_state(plans=[])
        (repo.base / "outside.md").write_text("outside\n")
        os.symlink(repo.base / "outside.md", repo.root / IMPL)
        self.assertEqual(self.judge(repo), {"recognized": [], "blocking": [IMPL]})

    def test_ac3_an_untracked_symlinked_tasks_directory_is_not_recognized(self):
        repo = self.untracked_state(plans=[])
        (repo.base / "outside").mkdir()
        (repo.base / "outside" / "task0001.md").write_text("outside\n")
        os.symlink(repo.base / "outside", repo.root / DOCS / "tasks")
        self.assertEqual(
            self.judge(repo), {"recognized": [], "blocking": [DOCS + "/tasks"]}
        )

    def test_ac3_a_committed_symlink_at_a_target_path_is_not_recognized(self):
        repo = Repo(self)
        repo.state([run_record(RUN1, "failed", repo.inputs())])
        os.symlink("SPEC.md", repo.root / IMPL)
        repo.commit("link and state", STATE, IMPL)
        self.assertNothing(repo)

    def test_ac3_a_tracked_plan_behind_a_symlinked_tasks_directory_is_not_recognized(self):
        repo = self.carried_over(plans=(TASK1,))
        shutil.move(str(repo.root / DOCS / "tasks"), str(repo.base / "moved"))
        os.symlink(repo.base / "moved", repo.root / DOCS / "tasks")
        result = self.judge(repo)
        self.assertEqual(result["recognized"], [])
        self.assertIn(DOCS + "/tasks", result["blocking"])


class TestAC4BlockingPaths(AdoptionCase):
    def test_ac4_an_unrelated_untracked_file_blocks_the_adoption(self):
        repo = self.untracked_state()
        repo.write("unrelated.txt", "x\n")
        self.assertEqual(self.judge(repo), {"recognized": [], "blocking": ["unrelated.txt"]})

    def test_ac4_uncommitted_and_staged_changes_block_the_adoption(self):
        repo = self.untracked_state()
        repo.write(SPEC, "# changed\n")
        repo.write("staged.txt", "x\n")
        repo.git("add", "--", "staged.txt")
        self.assertEqual(
            self.judge(repo), {"recognized": [], "blocking": sorted([SPEC, "staged.txt"])}
        )

    def test_ac4_a_staged_plan_is_blocking(self):
        repo = self.untracked_state(plans=[IMPL])
        repo.git("add", "--", IMPL)
        self.assertEqual(self.judge(repo), {"recognized": [], "blocking": [IMPL]})

    def test_ac4_an_uncommitted_change_of_a_carried_over_plan_is_blocking(self):
        repo = self.carried_over()
        repo.write(IMPL, "# edited\n")
        self.assertEqual(self.judge(repo), {"recognized": [], "blocking": [IMPL]})

    def test_ac4_ignored_files_are_not_blocking(self):
        repo = self.untracked_state(plans=[IMPL])
        repo.write(".git/info/exclude", "*.log\n")
        repo.write("build.log", "x\n")
        self.assertRecognized(repo, [IMPL])

    def test_ac4_only_the_file_the_planner_wrote_is_recognized(self):
        repo = self.carried_over(plans=(IMPL,), later_run=False)
        repo.write(VERIF, "# added by a person\n")
        repo.commit("person", VERIF)
        self.assertRecognized(repo, [IMPL])


class TestAC5FileNamesAsData(AdoptionCase):
    def test_ac5_shell_special_names_are_returned_unchanged(self):
        repo = self.untracked_state(plans=[])
        names = [
            "-rf",
            "a b 'c' \"d\".md",
            "line\nbreak.md",
            "; $(touch PWNED) `touch PWNED2` &.md",
            ":(glob)*",
            DOCS + "/tasks/$(touch PWNED3).md",
        ]
        for name in names:
            repo.write(name, "x\n")
        self.assertEqual(self.judge(repo), {"recognized": [], "blocking": sorted(names)})
        self.assertEqual([p for p in repo.base.rglob("*") if p.name.startswith("PWNED")], [])

    def test_ac5_a_name_that_is_not_utf8_is_listed_in_escaped_form(self):
        repo = self.untracked_state(plans=[])
        with open(os.path.join(os.fsencode(str(repo.root)), b"bad\xff.md"), "wb") as handle:
            handle.write(b"x\n")
        completed = self.run_raw(
            ["--worktree", str(repo.root), "--feature", FEATURE], repo.base
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout.decode("utf-8")),
            {"recognized": [], "blocking": ["bad\\xff.md"]},
        )


class TestAC6ReadOnlyAndFailures(AdoptionCase):
    def test_ac6_a_broken_or_foreign_phase_state_is_a_failure(self):
        run = run_record(RUN1, "dispatched", {})
        cases = {
            "not YAML": "a: [\n",
            "not a mapping": "- a\n",
            "repeated key": "phase: create-plan\nphase: create-plan\nfeature: example\n",
            "language tag": "!!python/object/apply:os.getcwd []\n",
        }
        documents = {
            "wrong phase": {"phase": "create-spec"},
            "wrong feature": {"feature": "other"},
            "worker_runs not a list": {"worker_runs": {}},
            "run not a mapping": {"worker_runs": ["x"]},
            "run without request_id": {"worker_runs": [{"status": "failed"}]},
            "run with unknown status": {"worker_runs": [{**run, "status": "lost"}]},
            "inputs not a mapping": {"worker_runs": [{**run, "dispatch_digest_inputs": []}]},
            "input digest not a string": {
                "worker_runs": [{**run, "dispatch_digest_inputs": {SPEC: 1}}]
            },
            "self_write_set not a list": {"worker_runs": [{**run, "self_write_set": "x"}]},
            "duplicate request_id": {"worker_runs": [run, run]},
            "artifacts not a list": {"artifacts": {}},
            "artifact without path": {"artifacts": [{"sha256": "s", "produced_by": "r"}]},
        }
        repo = self.untracked_state(plans=[IMPL])
        valid = json.loads((repo.root / STATE).read_text())
        for name, override in documents.items():
            cases[name] = json.dumps({**valid, **override})
        for name, text in cases.items():
            with self.subTest(name):
                repo.write(STATE, text)
                self.assertFailure(self.run_script(repo))

    def test_ac6_a_missing_or_symlinked_phase_state_is_a_failure(self):
        repo = Repo(self)
        with self.subTest("missing"):
            self.assertFailure(self.run_script(repo))
        repo.state([])
        outside = repo.base / "state.yaml"
        shutil.move(str(repo.root / STATE), str(outside))
        os.symlink(outside, repo.root / STATE)
        with self.subTest("symlinked file"):
            self.assertFailure(self.run_script(repo))
        os.unlink(repo.root / STATE)
        directory = repo.root / DOCS / "phase-state"
        os.rmdir(directory)
        (repo.base / "states").mkdir()
        shutil.move(str(outside), str(repo.base / "states" / "create-plan.yaml"))
        os.symlink(repo.base / "states", directory)
        with self.subTest("symlinked directory"):
            self.assertFailure(self.run_script(repo))

    def test_ac6_a_wrong_worktree_feature_or_argument_is_a_failure(self):
        repo = self.untracked_state(plans=[IMPL])
        plain = repo.base / "plain"
        plain.mkdir()
        good = ["--worktree", str(repo.root), "--feature", FEATURE]
        cases = {
            "not a git worktree": ["--worktree", str(plain), "--feature", FEATURE],
            "not the root": ["--worktree", str(repo.root / DOCS), "--feature", FEATURE],
            "no such directory": ["--worktree", str(plain / "x"), "--feature", FEATURE],
            "bad feature name": ["--worktree", str(repo.root), "--feature", "../example"],
            "no feature": ["--worktree", str(repo.root)],
            "no worktree": ["--feature", FEATURE],
            "unknown option": [*good, "--verbose"],
            "help": ["--help"],
            "abbreviated option": ["--work", str(repo.root), "--feature", FEATURE],
        }
        for name, arguments in cases.items():
            with self.subTest(name):
                self.assertFailure(self.run_raw(arguments, repo.base))

    def test_ac6_a_git_failure_is_a_failure(self):
        repo = self.untracked_state(plans=[IMPL])
        (repo.root / ".git" / "index").write_bytes(b"broken")
        self.assertFailure(self.run_raw(
            ["--worktree", str(repo.root), "--feature", FEATURE], repo.base
        ))

    @unittest.skipIf(os.geteuid() == 0, "the superuser can read every file")
    def test_ac6_an_unreadable_candidate_is_a_failure(self):
        repo = self.untracked_state(plans=[IMPL])
        os.chmod(repo.root / IMPL, 0)
        self.addCleanup(os.chmod, repo.root / IMPL, 0o644)
        self.assertFailure(self.run_script(repo))


class TestAC7DigestAndRecords(AdoptionCase):
    def test_ac7_the_digest_equals_the_one_of_artifact_digest(self):
        repo = self.untracked_state(plans=[IMPL])
        repo.write(IMPL, b"\xef\xbb\xbfplan\r\n\x00")
        completed = subprocess.run(
            [sys.executable, "-B", str(ARTIFACT_DIGEST), IMPL],
            cwd=str(repo.root), env=clean_env(), check=True, stdout=subprocess.PIPE,
        )
        [recognized] = self.judge(repo)["recognized"]
        self.assertEqual(recognized["sha256"], json.loads(completed.stdout)[0]["sha256"])

    def test_ac7_the_adoption_records_are_accepted_by_phase_state(self):
        for name, repo in (
            ("untracked", self.untracked_state()),
            ("carried over, still dispatched",
             self.carried_over(interrupted_status="dispatched", later_run=False)),
        ):
            with self.subTest(name):
                self.apply_records(repo)

    def apply_records(self, repo):
        recognized = self.judge(repo)["recognized"]
        self.assertTrue(recognized)
        judged = json.loads((repo.root / STATE).read_text())
        records = [
            {"kind": "artifact", "entry": {
                "path": item["path"], "sha256": item["sha256"],
                "produced_by": item["request_id"],
            }}
            for item in recognized
        ]
        interrupted = {item["request_id"] for item in recognized}
        records += [
            {"kind": "worker_run", "entry": {**run, "status": "failed"}}
            for run in judged["worker_runs"]
            if run["request_id"] in interrupted and run["status"] == "dispatched"
        ]
        copy_root = Path(tempfile.mkdtemp(dir=repo.base))
        state = copy_root / STATE
        state.parent.mkdir(parents=True)
        shutil.copy(repo.root / STATE, state)
        records_file = copy_root / "records.json"
        records_file.write_text(json.dumps({"records": records}))
        completed = subprocess.run(
            [sys.executable, "-B", str(PHASE_STATE_SCRIPT), "upsert-many",
             "--file", str(state), "--records", str(records_file)],
            env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.assertEqual(json.loads(completed.stdout), {"result": "written"}, completed.stderr)
        # phase-state.py writes block YAML; the child converts it for reading.
        converted = subprocess.run(
            [sys.executable, "-B", "-c",
             "import json, sys, yaml; print(json.dumps(yaml.safe_load(open(sys.argv[1]))))",
             str(state)],
            check=True, stdout=subprocess.PIPE,
        )
        written = json.loads(converted.stdout)
        for item in recognized:
            last = [a for a in written["artifacts"] if a["path"] == item["path"]][-1]
            self.assertEqual(last["sha256"], repo.digest(item["path"]))
        [run] = [r for r in written["worker_runs"] if r["request_id"] in interrupted]
        self.assertEqual(run["status"], "failed")
        self.assertNotIn("self_write_set", run)


if __name__ == "__main__":
    unittest.main()
