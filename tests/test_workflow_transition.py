"""Tests for em-workflow/scripts/workflow-transition.py (task0002 of
workflow-transition-script): arguments, the fixed sequence, the bounded exit-4
retry, the stops and the result document.

The script is driven as a child process against throwaway git repositories in
a temporary directory. Each scenario builds:

- a project repository with the branch `em-workflow/feat/integration`;
- the integration worktree of that branch at
  `.claude/worktrees/em-workflow/feat/integration`;
- a journal beside it;
- a workflow.yaml in the form the orchestrator writes it (PyYAML block style,
  indentless lists);
- a temporary copy of the plugin pieces (the script, queue-state.py,
  commit-docs.sh and hooks/queue_state_core.py). The script locates its
  siblings from its own location, so a stub can replace commit-docs.sh or
  queue-state.py in the copy without any test hook in the production file.

The commit-docs.sh stub makes exit 4 deterministic: before it delegates to the
real copy it advances the branch ref with an empty commit (what a concurrent
merge-task.sh does), so the real script's tip check fails. No busy loop and no
parallel load is used.

A `git` wrapper first on PATH logs every git command of the script and of
commit-docs.sh. The stub brackets its own run with STUB-START / STUB-END, so a
git command after the last STUB-END is a git command the script ran after its
last commit attempt.

Coverage (task0002 acceptance criteria):

- AC-1 (TS-14, TS-20, TM-4, TM-8): TestArgumentValidation.
- AC-2 (TS-2, TS-15, TM-5): TestSequenceAndSuccess.
- AC-3 (TS-3, TS-4, TM-5): TestExit4Retry.
- AC-4 (TS-4, TS-5): TestStopsLeaveStateAlone.
- AC-6 (TS-16): TestQueueStateAndGitFailures.
- AC-7 (TM-3): TestOutputDiscipline.
- AC-8 (NFR2): TestOutputDiscipline.test_script_imports_standard_library_only.

Coverage (task0007 acceptance criteria, rework round 1):

- AC-1 (TS-34, FR4): TestNoChangeAttempts (the start and retry cases; the
  per-op and wake cases are in tests/test_workflow_transition_ops.py).
- AC-2 (TS-35, FR1, FR2): TestRelativeProjectRoot.
- AC-3 (TS-36, NFR2): TestLinkFreePaths (the phase-state case is in
  tests/test_workflow_transition_ops.py, which builds wake inputs).
- AC-4 (TS-37, FR3, FR6): in tests/test_workflow_transition_ops.py.

The per-op write sets and the byte-preservation tests are in
tests/test_workflow_transition_ops.py, which reuses the fixture helpers of this
module (a same-directory sibling). Standard library only.
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_SRC = REPO_ROOT / "em-workflow"
SCRIPT_SRC = PLUGIN_SRC / "scripts" / "workflow-transition.py"

FEATURE = "feat"
BRANCH = "em-workflow/feat/integration"
WORKFLOW_REL = "feature-docs/feat/workflow.yaml"
AUDIT_REL = "feature-docs/feat/phase-state/batch-audit.yaml"
REAL_GIT = shutil.which("git")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
RESULT_KEYS = ["committed", "commit", "retried", "stop_reason"]


# --- fixture builders --------------------------------------------------------


def ev(task, event, **fields):
    """One journal line."""
    record = {"task": task, "event": event}
    record.update(fields)
    return json.dumps(record)


def render_task(
    tid,
    status="pending",
    branch="null",
    notes="null",
    notes_block=None,
    files=("src/x.py",),
    record=None,
    extra_lines=(),
):
    """One `tasks.{tid}` entry in the orchestrator's block style. `files` is a
    sequence of raw item texts, "[]" for an empty flow list, or None to leave
    the key out; `notes_block` is a list of body lines of a `notes: |-` block
    scalar and wins over `notes`; `record` is the raw text of the record key."""
    out = ["  %s:" % tid, "    title: Task %s" % tid, "    plan: tasks/%s.md" % tid]
    if files == "[]":
        out.append("    files: []")
    elif files is not None:
        out.append("    files:")
        out.extend("    - %s" % item for item in files)
    out.extend(["    skills:", "    - backend-impl", "    status: %s" % status])
    if branch is not None:
        out.append("    branch: %s" % branch)
    if notes_block is not None:
        out.append("    notes: |-")
        out.extend(notes_block)
    elif notes is not None:
        out.append("    notes: %s" % notes)
    out.extend(extra_lines)
    if record is not None:
        out.append("    routeback_failed_journal_line: %s" % record)
    return "\n".join(out) + "\n"


def render_workflow(tasks, implement=None, create_plan="completed"):
    """A workflow.yaml: `implement` is an ordered dict of the implement step's
    keys after `id` (raw value texts); `tasks` is a list of render_task()
    strings."""
    implement = {"status": "pending"} if implement is None else implement
    head = [
        "schema_version: 1",
        "feature: feat",
        "created: '2026-01-01'",
        "base_branch: main",
        "goal: 'line one",
        "",
        "  line two'",
        "project:",
        "  license: none",
        "workflow:",
        "- id: create-spec",
        "  artifacts:",
        "  - REQUIREMENTS.md",
        "  status: completed",
        "  completed_at_commit: " + "a" * 40,
        "- id: create-plan",
        "  artifacts:",
        "  - IMPLEMENTATION.md",
        "  status: %s" % create_plan,
        "  completed_at_commit: " + "b" * 40,
        "- id: implement",
    ]
    head.extend("  %s: %s" % (key, value) for key, value in implement.items())
    head.extend(
        [
            "- id: review",
            "  status: pending",
            "- id: verify",
            "  status: pending",
            "  result: null",
            "  passed_ids: []",
            "tasks:",
        ]
    )
    tail = ["review:", "  status: pending", "  rounds_completed: 0"]
    return "\n".join(head) + "\n" + "".join(tasks) + "\n".join(tail) + "\n"


def default_workflow(implement=None):
    return render_workflow(
        [render_task("task0001"), render_task("task0002"), render_task("task0003")],
        implement=implement,
    )


def merged_workflow(implement=None):
    """A workflow.yaml whose every registered task is `merged`: the only form the
    complete op admits (TM-5)."""
    return render_workflow(
        [render_task(tid, status="merged") for tid in ("task0001", "task0002", "task0003")],
        implement=implement,
    )


def routeback_fixture(extra_task=None):
    """(workflow text, journal lines) of an admissible route back: task0001 and
    task0002 failed with a journal `failed` event (lines 2 and 4), task0003
    failed with no journal event, task0004 pending."""
    tasks = [
        render_task("task0001", status="failed", branch="em-workflow/feat/task0001"),
        render_task("task0002", status="failed", branch="em-workflow/feat/task0002"),
        render_task("task0003", status="failed"),
        render_task("task0004"),
    ]
    if extra_task is not None:
        tasks.append(extra_task)
    journal = [
        ev("task0001", "launched"),
        ev("task0001", "failed", reason="crashed"),
        ev("task0002", "launched"),
        ev("task0002", "failed", reason="orphaned"),
    ]
    workflow = render_workflow(
        tasks, implement={"status": "in_progress", "base_commit": "c" * 40}
    )
    return workflow, journal


COMMIT_DOCS_STUB = r'''#!/usr/bin/env python3
import json, os, subprocess, sys

if os.environ.get("COMMIT_DOCS_STUB_ACTIVE"):
    sys.stderr.write("the stub was called from itself\n")
    sys.exit(99)
here = os.path.dirname(os.path.abspath(__file__))
calls = os.environ["CALLS_FILE"]
log = os.environ["GIT_LOG"]
plan = json.load(open(os.environ["STUB_PLAN"]))
n = len(open(calls).read().splitlines()) if os.path.exists(calls) else 0
with open(calls, "a") as fh:
    fh.write("\t".join(sys.argv[1:]) + "\n")
step = plan[n] if n < len(plan) else {}
with open(log, "a") as fh:
    fh.write("STUB-START\n")
git = os.environ["REAL_GIT"]
wt = sys.argv[1]


def run_git(*args):
    return subprocess.run(
        [git, "-C", wt, *args], capture_output=True, text=True, check=True
    ).stdout.strip()


if step.get("advance"):
    branch = os.environ["BRANCH"]
    tip = run_git("rev-parse", "refs/heads/" + branch)
    tree = run_git("rev-parse", tip + "^{tree}")
    new = run_git("commit-tree", tree, "-p", tip, "-m", "concurrent merge")
    run_git("update-ref", "refs/heads/" + branch, new, tip)
if step.get("write_files"):
    # A concurrent merge that also changed files: the branch ref advances with
    # a commit holding the given contents (rel path -> text), built through a
    # scratch index so the integration worktree and its index stay untouched.
    branch = os.environ["BRANCH"]
    tip = run_git("rev-parse", "refs/heads/" + branch)
    scratch_index = os.environ["STUB_PLAN"] + ".index"
    scratch_env = dict(os.environ, GIT_INDEX_FILE=scratch_index)

    def run_scratch(*args, data=None):
        return subprocess.run(
            [git, "-C", wt, *args],
            capture_output=True,
            check=True,
            env=scratch_env,
            input=data,
        ).stdout.decode().strip()

    run_scratch("read-tree", tip)
    for rel, text in step["write_files"].items():
        blob = run_scratch("hash-object", "-w", "--stdin", data=text.encode("utf-8"))
        run_scratch("update-index", "--add", "--cacheinfo", "100644," + blob + "," + rel)
    tree = run_scratch("write-tree")
    new = run_git("commit-tree", tree, "-p", tip, "-m", "concurrent rewrite")
    run_git("update-ref", "refs/heads/" + branch, new, tip)
    os.remove(scratch_index)
if step.get("commit_worktree"):
    # A concurrent writer that commits exactly what the script just wrote.
    run_git("add", "-A", "--", "feature-docs")
    run_git("commit", "-q", "-m", "concurrent same write")
for rel, text in step.get("append", {}).items():
    # Someone else changes a file after the script wrote it.
    with open(os.path.join(wt, rel), "a") as fh:
        fh.write(text)
for line in step.get("journal_append", []):
    with open(os.environ["JOURNAL"], "a") as fh:
        fh.write(line + "\n")
if "exit" in step:
    sys.stdout.write(step.get("stdout", ""))
    code = step["exit"]
else:
    p = subprocess.run(
        [os.path.join(here, "commit-docs.real.sh"), *sys.argv[1:]],
        capture_output=True,
        text=True,
        env=dict(os.environ, COMMIT_DOCS_STUB_ACTIVE="1"),
    )
    sys.stdout.write(p.stdout)
    sys.stderr.write(p.stderr)
    code = p.returncode
with open(log, "a") as fh:
    fh.write("STUB-END\n")
sys.exit(code)
'''

GIT_WRAPPER = """#!/bin/sh
printf '%s\\n' "$*" >> "$GIT_LOG"
if [ -n "$GIT_FAIL_SUBCOMMAND" ]; then
  for a in "$@"; do
    if [ "$a" = "$GIT_FAIL_SUBCOMMAND" ]; then exit 128; fi
  done
fi
exec "$REAL_GIT" "$@"
"""

QUEUE_STATE_EXIT_1 = "import sys\nsys.exit(1)\n"
QUEUE_STATE_GARBAGE = "print('this is not json')\n"


class Env:
    """One throwaway project: repository, integration worktree, journal,
    plugin copy and the logging wrappers. Not a TestCase."""

    def __init__(self, tmp, workflow_text, journal=()):
        self.tmp = Path(tmp)
        self.root = self.tmp / "project"
        self.wt = self.root / ".claude" / "worktrees" / "em-workflow" / FEATURE / "integration"
        self.journal_path = self.wt.parent / "journal.jsonl"
        self.plugin = self.tmp / "plugin"
        self.script = self.plugin / "scripts" / "workflow-transition.py"
        self.inputs = self.tmp / "inputs"
        self.bin = self.tmp / "bin"
        self.git_log = self.tmp / "git.log"
        self.calls_file = self.tmp / "commit-docs.calls"
        self.plan_file = self.tmp / "stub-plan.json"
        home = self.tmp / "git-home"
        home.mkdir()
        self.inputs.mkdir()
        self.bin.mkdir()
        self.env = dict(os.environ)
        self.env.pop("PYTHONDONTWRITEBYTECODE", None)
        for name in (
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_COMMON_DIR",
            "GIT_PREFIX",
            "GIT_NAMESPACE",
            "GIT_CEILING_DIRECTORIES",
            "GIT_CONFIG",
            "GIT_CONFIG_PARAMETERS",
            "GIT_CONFIG_COUNT",
        ):
            self.env.pop(name, None)
        self.env.update(
            {
                "HOME": str(home),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_AUTHOR_NAME": "Test",
                "GIT_AUTHOR_EMAIL": "test@example.invalid",
                "GIT_COMMITTER_NAME": "Test",
                "GIT_COMMITTER_EMAIL": "test@example.invalid",
                "GIT_TERMINAL_PROMPT": "0",
                "REAL_GIT": REAL_GIT,
                "GIT_LOG": str(self.git_log),
                "CALLS_FILE": str(self.calls_file),
                "STUB_PLAN": str(self.plan_file),
                "BRANCH": BRANCH,
                "JOURNAL": str(self.journal_path),
                "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
            }
        )
        self._build_plugin()
        self._build_repo(workflow_text, journal)

    # -- construction ------------------------------------------------------

    def _build_plugin(self):
        (self.plugin / "scripts").mkdir(parents=True)
        (self.plugin / "hooks").mkdir()
        shutil.copy2(SCRIPT_SRC, self.script)
        for name in ("queue-state.py", "commit-docs.sh"):
            shutil.copy2(PLUGIN_SRC / "scripts" / name, self.plugin / "scripts" / name)
        shutil.copy2(
            PLUGIN_SRC / "hooks" / "queue_state_core.py",
            self.plugin / "hooks" / "queue_state_core.py",
        )
        wrapper = self.bin / "git"
        wrapper.write_text(GIT_WRAPPER)
        wrapper.chmod(0o755)

    def _build_repo(self, workflow_text, journal):
        self.root.mkdir()
        self.git(self.root, "init", "-q", "-b", "main")
        (self.root / "README.md").write_text("project\n")
        self.git(self.root, "add", "README.md")
        self.git(self.root, "commit", "-q", "-m", "initial")
        self.git(self.root, "branch", BRANCH)
        self.wt.parent.mkdir(parents=True)
        self.git(self.root, "worktree", "add", "-q", str(self.wt), BRANCH)
        self.write_wt(WORKFLOW_REL, workflow_text)
        self.git(self.wt, "add", "feature-docs")
        self.git(self.wt, "commit", "-q", "-m", "docs: workflow")
        self.set_journal(journal)

    # -- git and files -----------------------------------------------------

    def git(self, cwd, *args, check=True):
        p = subprocess.run(
            [REAL_GIT, "-C", str(cwd), *args],
            capture_output=True,
            text=True,
            env=self.env,
        )
        if check and p.returncode != 0:
            raise RuntimeError("git %s failed: %s" % (" ".join(args), p.stderr))
        return p.stdout.strip()

    def tip(self):
        return self.git(self.root, "rev-parse", "refs/heads/" + BRANCH)

    def show(self, rel, ref=BRANCH):
        return self.git(self.root, "show", "%s:%s" % (ref, rel)).replace("\r", "") + "\n"

    def show_bytes(self, rel, ref=BRANCH):
        p = subprocess.run(
            [REAL_GIT, "-C", str(self.root), "show", "%s:%s" % (ref, rel)],
            capture_output=True,
            env=self.env,
        )
        return p.stdout

    def read_wt(self, rel=WORKFLOW_REL):
        return (self.wt / rel).read_bytes().decode("utf-8")

    def write_wt(self, rel, text):
        path = self.wt / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def wt_exists(self, rel):
        return (self.wt / rel).exists()

    def status(self):
        return self.git(self.wt, "status", "--porcelain", "--untracked-files=all")

    def commits_since(self, base):
        return int(self.git(self.root, "rev-list", "--count", "%s..%s" % (base, BRANCH)))

    def in_branch(self, rel, ref=BRANCH):
        """True when `rel` is a path of the tree at `ref`."""
        p = subprocess.run(
            [REAL_GIT, "-C", str(self.root), "cat-file", "-e", "%s:%s" % (ref, rel)],
            capture_output=True,
            env=self.env,
        )
        return p.returncode == 0

    def is_ancestor(self, older, newer):
        p = subprocess.run(
            [REAL_GIT, "-C", str(self.root), "merge-base", "--is-ancestor", older, newer],
            capture_output=True,
            env=self.env,
        )
        return p.returncode == 0

    def subject(self, rev):
        return self.git(self.root, "log", "-1", "--format=%s", rev)

    def parent(self, rev):
        return self.git(self.root, "rev-parse", rev + "^")

    def changed_files(self, rev):
        out = self.git(self.root, "show", "--name-only", "--format=", rev)
        return sorted(out.splitlines())

    def commit_wt(self, message="docs: more"):
        self.git(self.wt, "add", "feature-docs")
        self.git(self.wt, "commit", "-q", "-m", message)

    def set_journal(self, lines):
        text = "".join(line + "\n" for line in lines)
        self.journal_path.write_text(text)

    def advance_branch(self, files):
        """Advance the branch ref with a commit holding `files` (rel -> text)
        while the integration worktree stays on the old tree: what a
        concurrent merge-task.sh does."""
        scratch = self.tmp / "advance"
        self.git(self.root, "worktree", "add", "-q", "--detach", str(scratch), BRANCH)
        for rel, text in files.items():
            path = scratch / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
            self.git(scratch, "add", rel)
        self.git(scratch, "commit", "-q", "-m", "concurrent")
        new = self.git(scratch, "rev-parse", "HEAD")
        self.git(self.root, "worktree", "remove", "--force", str(scratch))
        old = self.tip()
        self.git(self.root, "update-ref", "refs/heads/" + BRANCH, new, old)
        return new

    # -- stubs -------------------------------------------------------------

    def install_commit_docs_stub(self, plan=()):
        scripts = self.plugin / "scripts"
        real = scripts / "commit-docs.real.sh"
        # The real copy is made once. A second install must not copy the stub
        # over it: the stub delegates to it, so a stub copy would call itself.
        if not real.exists():
            shutil.copy2(scripts / "commit-docs.sh", real)
        stub = scripts / "commit-docs.sh"
        stub.write_text(COMMIT_DOCS_STUB)
        stub.chmod(0o755)
        self.plan_file.write_text(json.dumps(list(plan)))

    def replace_queue_state(self, source):
        (self.plugin / "scripts" / "queue-state.py").write_text(source)

    def calls(self):
        if not self.calls_file.exists():
            return []
        return [line.split("\t") for line in self.calls_file.read_text().splitlines()]

    def git_log_lines(self):
        if not self.git_log.exists():
            return []
        return self.git_log.read_text().splitlines()

    # -- running -----------------------------------------------------------

    def base(self, op, *extra):
        return ["--op", op, "--feature", FEATURE, "--project-root", str(self.root), *extra]

    def write_input(self, content, name="input.json"):
        path = self.inputs / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        elif isinstance(content, str):
            path.write_text(content, encoding="utf-8")
        else:
            path.write_text(json.dumps(content), encoding="utf-8")
        return str(path)

    def run(self, *args, extra_env=None, cwd=None):
        env = dict(self.env)
        env.update(extra_env or {})
        return subprocess.run(
            [sys.executable, str(self.script), *args],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(cwd or self.tmp),
            timeout=300,
        )


class Base(unittest.TestCase):
    def make_env(self, workflow=None, journal=()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        text = default_workflow() if workflow is None else workflow
        return Env(tmp.name, text, journal)

    def run_doc(self, env, op, *extra, extra_env=None):
        """Run an op that must print a result document (exit 0)."""
        p = env.run(*env.base(op, *extra), extra_env=extra_env)
        self.assertEqual(p.returncode, 0, "stderr: %r" % p.stderr)
        doc = json.loads(p.stdout)
        self.assertEqual(list(doc), RESULT_KEYS)
        return doc

    def assert_stop(self, doc, reason, retried=False):
        self.assertEqual(
            doc,
            {"committed": False, "commit": None, "retried": retried, "stop_reason": reason},
        )

    def log_split(self, env):
        """(lines before the first STUB-START, all lines)."""
        lines = env.git_log_lines()
        head = []
        for line in lines:
            if line == "STUB-START":
                break
            head.append(line)
        return head, lines


# --- AC-1 ---------------------------------------------------------------------


class TestArgumentValidation(Base):
    """AC-1: every violation exits 2 with empty stdout, before any git
    command, and leaves the branch ref and the worktree alone."""

    def cases(self, env):
        root = str(env.root)
        wake_input = env.write_input({"tasks": {}, "audit_records": []}, "wake.json")
        rb_input = env.write_input({"tasks": {}}, "rb.json")
        inside = env.wt / "inside.json"
        inside.write_text("{}")
        link = env.tmp / "link.json"
        link.symlink_to(inside)

        def head(op, *extra):
            return ["--op", op, "--feature", "feat", "--project-root", root, *extra]

        launch = ["--tasks", "task0001", "task0002", "--selection-extent", "3", "--set-aside-failed"]
        return [
            ("abbreviated option", ["--op", "start", "--feat", "feat", "--project-root", root]),
            ("abbreviated project-root", ["--op", "start", "--feature", "feat", "--project", root]),
            ("unknown option", head("start") + ["--bogus", "x"]),
            ("positional argument", head("start") + ["extra"]),
            ("unknown op", head("frobnicate")),
            ("missing op", ["--feature", "feat", "--project-root", root]),
            ("missing feature", ["--op", "start", "--project-root", root]),
            ("missing project-root", ["--op", "start", "--feature", "feat"]),
            ("feature upper case", ["--op", "start", "--feature", "Feat", "--project-root", root]),
            ("feature leading dash", ["--op", "start", "--feature=-feat", "--project-root", root]),
            ("feature with slash", ["--op", "start", "--feature", "a/b", "--project-root", root]),
            ("feature with dots", ["--op", "start", "--feature", "../x", "--project-root", root]),
            ("feature with space", ["--op", "start", "--feature", "a b", "--project-root", root]),
            ("feature with newline", ["--op", "start", "--feature", "feat\n", "--project-root", root]),
            ("feature empty", ["--op", "start", "--feature", "", "--project-root", root]),
            ("task id upper case", head("launch", "--tasks", "Task0001", "--selection-extent", "0", "--set-aside-failed")),
            ("task id without digits", head("launch", "--tasks", "task", "--selection-extent", "0", "--set-aside-failed")),
            ("task id with path", head("launch", "--tasks", "task0001/../x", "--selection-extent", "0", "--set-aside-failed")),
            ("task id trailing newline", head("launch", "--tasks", "task0001\n", "--selection-extent", "0", "--set-aside-failed")),
            ("task id non-ascii digit", head("launch", "--tasks", "task١", "--selection-extent", "0", "--set-aside-failed")),
            ("set-aside id off shape", head("launch", "--tasks", "task0001", "--selection-extent", "0", "--set-aside-failed", "t1")),
            ("on-exit4 stop on start", head("start", "--on-exit4", "stop")),
            ("on-exit4 stop on launch", head("launch", *launch, "--on-exit4", "stop")),
            ("on-exit4 stop on wake", head("wake", "--input", wake_input, "--on-exit4", "stop")),
            ("on-exit4 stop on gate-rejected", head("gate-rejected", "--on-exit4", "stop")),
            ("on-exit4 stop on abort", head("abort", "--on-exit4", "stop")),
            ("on-exit4 stop on complete", head("complete", "--on-exit4", "stop")),
            ("on-exit4 unknown value", head("start", "--on-exit4", "later")),
            ("routeback without on-exit4", head("routeback", "--input", rb_input)),
            ("routeback with on-exit4 retry", head("routeback", "--input", rb_input, "--on-exit4", "retry")),
            ("failed-kind on start", head("start", "--failed-kind", "infra")),
            ("failed-kind on complete", head("complete", "--failed-kind", "decision")),
            ("failed-kind on gate-rejected", head("gate-rejected", "--failed-kind", "decision")),
            ("failed-kind outside vocabulary", head("abort", "--failed-kind", "other")),
            ("failed-kind without value", head("abort", "--failed-kind")),
            ("launch without tasks", head("launch", "--selection-extent", "0", "--set-aside-failed")),
            ("launch with empty tasks", head("launch", "--tasks", "--selection-extent", "0", "--set-aside-failed")),
            ("launch without selection-extent", head("launch", "--tasks", "task0001", "--set-aside-failed")),
            ("launch without set-aside-failed", head("launch", "--tasks", "task0001", "--selection-extent", "0")),
            ("selection-extent negative", head("launch", "--tasks", "task0001", "--selection-extent=-1", "--set-aside-failed")),
            ("selection-extent text", head("launch", "--tasks", "task0001", "--selection-extent", "abc", "--set-aside-failed")),
            ("selection-extent decimal", head("launch", "--tasks", "task0001", "--selection-extent", "1.5", "--set-aside-failed")),
            ("selection-extent signed", head("launch", "--tasks", "task0001", "--selection-extent", "+1", "--set-aside-failed")),
            ("set-aside-failed outside tasks", head("launch", "--tasks", "task0001", "--selection-extent", "0", "--set-aside-failed", "task0002")),
            ("tasks on start", head("start", "--tasks", "task0001")),
            ("selection-extent on abort", head("abort", "--selection-extent", "0")),
            ("set-aside-failed on complete", head("complete", "--set-aside-failed")),
            ("tasks on wake", head("wake", "--input", wake_input, "--tasks", "task0001")),
            ("wake without input", head("wake")),
            ("routeback without input", head("routeback", "--on-exit4", "stop")),
            ("input on start", head("start", "--input", wake_input)),
            ("input on launch", head("launch", *launch, "--input", wake_input)),
            ("input on abort", head("abort", "--input", wake_input)),
            ("input on complete", head("complete", "--input", wake_input)),
            ("input on gate-rejected", head("gate-rejected", "--input", wake_input)),
            ("wake input inside worktree", head("wake", "--input", str(inside))),
            ("routeback input inside worktree", head("routeback", "--on-exit4", "stop", "--input", str(inside))),
            ("input symlink into worktree", head("wake", "--input", str(link))),
            ("input dotdot into worktree", head("wake", "--input", str(env.wt / ".." / "integration" / "inside.json"))),
            # --retried and --retry-round (TS-32, TM-4)
            ("retried without retry-round", head("launch", *launch, "--retried", "task0001")),
            ("retry-round without retried", head("launch", *launch, "--retry-round", "1")),
            ("retried outside tasks", head("launch", *launch, "--retried", "task0003", "--retry-round", "1")),
            ("retried partly outside tasks", head("launch", *launch, "--retried", "task0001", "task0003", "--retry-round", "1")),
            ("retried id off shape", head("launch", *launch, "--retried", "t1", "--retry-round", "1")),
            ("retried id upper case", head("launch", *launch, "--retried", "Task0001", "--retry-round", "1")),
            ("retried empty", head("launch", *launch, "--retried", "--retry-round", "1")),
            ("retried without value last", head("launch", *launch, "--retry-round", "1", "--retried")),
            ("retry-round negative", head("launch", *launch, "--retried", "task0001", "--retry-round=-1")),
            ("retry-round text", head("launch", *launch, "--retried", "task0001", "--retry-round", "abc")),
            ("retry-round decimal", head("launch", *launch, "--retried", "task0001", "--retry-round", "1.5")),
            ("retry-round signed", head("launch", *launch, "--retried", "task0001", "--retry-round", "+1")),
            ("retry-round empty", head("launch", *launch, "--retried", "task0001", "--retry-round", "")),
            ("retry-round non-ascii digit", head("launch", *launch, "--retried", "task0001", "--retry-round", "١")),
            ("retry-round trailing newline", head("launch", *launch, "--retried", "task0001", "--retry-round", "1\n")),
            ("retry-round without value", head("launch", *launch, "--retried", "task0001", "--retry-round")),
            ("abbreviated retry-round", head("launch", *launch, "--retried", "task0001", "--retry-r", "1")),
            ("retried on start", head("start", "--retried", "task0001", "--retry-round", "1")),
            ("retried on wake", head("wake", "--input", wake_input, "--retried", "task0001", "--retry-round", "1")),
            ("retried on routeback", head("routeback", "--on-exit4", "stop", "--input", rb_input, "--retried", "task0001", "--retry-round", "1")),
            ("retried on gate-rejected", head("gate-rejected", "--retried", "task0001", "--retry-round", "1")),
            ("retried on abort", head("abort", "--retried", "task0001", "--retry-round", "1")),
            ("retried on complete", head("complete", "--retried", "task0001", "--retry-round", "1")),
            ("retried alone on start", head("start", "--retried", "task0001")),
            ("retry-round alone on start", head("start", "--retry-round", "1")),
            ("retry-round alone on wake", head("wake", "--input", wake_input, "--retry-round", "1")),
            ("retry-round alone on routeback", head("routeback", "--on-exit4", "stop", "--input", rb_input, "--retry-round", "1")),
            ("retry-round alone on abort", head("abort", "--retry-round", "1")),
            ("retry-round alone on complete", head("complete", "--retry-round", "1")),
            ("retry-round alone on gate-rejected", head("gate-rejected", "--retry-round", "1")),
        ]

    def test_every_violation_exits_2_with_empty_stdout_and_runs_no_git(self):
        env = self.make_env()
        cases = self.cases(env)
        tip = env.tip()
        status = env.status()
        self.assertGreater(len(cases), 50)
        for label, argv in cases:
            with self.subTest(label):
                if env.git_log.exists():
                    env.git_log.unlink()
                p = env.run(*argv)
                self.assertEqual(p.returncode, 2, "stdout=%r stderr=%r" % (p.stdout, p.stderr))
                self.assertEqual(p.stdout, "")
                # The exit 2 comes from the script's own validation, not from
                # the interpreter failing to start.
                self.assertTrue(p.stderr.startswith("workflow-transition:"), p.stderr)
                self.assertEqual(env.git_log_lines(), [])
                self.assertEqual(env.tip(), tip)
                self.assertEqual(env.status(), status)

    def test_input_inside_worktree_by_relative_path_exits_2(self):
        env = self.make_env()
        (env.wt / "rel.json").write_text("{}")
        p = env.run(*env.base("wake", "--input", "rel.json"), cwd=env.wt)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout, "")
        self.assertTrue(p.stderr.startswith("workflow-transition:"), p.stderr)
        self.assertEqual(env.git_log_lines(), [])

    def test_valid_retry_arguments_are_accepted(self):
        """--retried and --retry-round together on launch, with --retried a
        subset of --tasks and the round a non-negative decimal integer."""
        env = self.make_env()
        launch = ["--tasks", "task0001", "task0002", "--selection-extent", "0", "--set-aside-failed"]
        for retried, round_ in (
            (["task0001"], "0"),
            (["task0002", "task0001"], "7"),
            (["task0001", "task0001"], "12"),
            (["task0001", "task0002"], "007"),
        ):
            with self.subTest(retried=retried, round=round_):
                p = env.run(*env.base("launch", *launch, "--retried", *retried, "--retry-round", round_))
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(
                    json.loads(p.stdout),
                    {"committed": False, "commit": None, "retried": False, "stop_reason": None},
                )

    def test_valid_arguments_are_not_rejected(self):
        env = self.make_env()
        doc = self.run_doc(env, "start")
        self.assertTrue(doc["committed"])
        for extra in ([], ["--on-exit4", "retry"]):
            env2 = self.make_env(merged_workflow())
            doc = self.run_doc(env2, "complete", *extra)
            self.assertTrue(doc["committed"])


# --- AC-2 ---------------------------------------------------------------------


class TestSequenceAndSuccess(Base):
    """AC-2: capture from the branch ref before the refresh to the branch
    name, commit with the captured tip, never rewind the branch."""

    def test_start_success_result_and_commit(self):
        env = self.make_env()
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assertEqual(
            doc,
            {"committed": True, "commit": env.tip(), "retried": False, "stop_reason": None},
        )
        self.assertRegex(doc["commit"], SHA_RE)
        self.assertEqual(env.parent(doc["commit"]), tip0)
        self.assertEqual(env.subject(doc["commit"]), "docs(feat): implement phase start")
        self.assertEqual(env.status(), "")
        calls = env.calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0], [str(env.wt), "docs(feat): implement phase start", tip0])

    def test_stdout_is_exactly_one_document_with_four_keys(self):
        env = self.make_env()
        p = env.run(*env.base("start"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(p.stdout.endswith("\n"))
        self.assertEqual(p.stdout.count("\n"), 1)
        doc = json.loads(p.stdout)
        self.assertEqual(list(doc), RESULT_KEYS)

    def test_every_simple_op_captures_before_refresh_and_commits_with_the_tip(self):
        ops = [
            ("start", []),
            ("gate-rejected", []),
            ("abort", []),
            ("abort", ["--failed-kind", "infra"]),
            ("complete", []),
        ]
        for op, extra in ops:
            with self.subTest(op=op, extra=extra):
                env = self.make_env(merged_workflow() if op == "complete" else None)
                env.install_commit_docs_stub()
                tip0 = env.tip()
                doc = self.run_doc(env, op, *extra)
                self.assertTrue(doc["committed"])
                head, lines = self.log_split(env)
                capture = [i for i, l in enumerate(head)
                           if "rev-parse" in l.split() and "--verify" in l.split()]
                checks = [i for i, l in enumerate(head)
                          if "--show-toplevel" in l.split() or "symbolic-ref" in l.split()]
                reset = [i for i, l in enumerate(head) if "reset" in l.split()]
                self.assertEqual(len(capture), 1, head)
                self.assertEqual(len(checks), 2, head)
                self.assertEqual(len(reset), 1, head)
                self.assertLess(capture[0], reset[0])
                self.assertLess(max(checks), reset[0])
                cap_tokens = head[capture[0]].split()
                self.assertTrue(
                    any(BRANCH in t for t in cap_tokens), "capture reads the branch ref"
                )
                self.assertNotIn("HEAD", cap_tokens)
                reset_tokens = head[reset[0]].split()
                self.assertIn("--hard", reset_tokens)
                self.assertIn("refs/heads/" + BRANCH, reset_tokens)
                self.assertNotIn(BRANCH, reset_tokens)
                self.assertFalse(
                    any(SHA_RE.match(t) for t in reset_tokens),
                    "the refresh targets the branch name, never a SHA",
                )
                self.assertEqual(env.calls()[0][2], tip0)
                self.assertEqual(env.calls()[0][0], str(env.wt))

    def test_commit_after_concurrent_advance_keeps_the_concurrent_commit(self):
        env = self.make_env()
        env.install_commit_docs_stub([{"advance": True}])
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        calls = env.calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][2], tip0)
        advanced = calls[1][2]
        self.assertNotEqual(advanced, tip0)
        self.assertEqual(env.parent(advanced), tip0)
        self.assertEqual(doc["commit"], env.tip())
        self.assertEqual(env.parent(doc["commit"]), advanced)
        self.assertTrue(env.is_ancestor(advanced, BRANCH))
        self.assertTrue(env.is_ancestor(tip0, advanced))

    def test_commit_docs_noop_is_not_a_commit(self):
        env = self.make_env(default_workflow(implement={"status": "in_progress", "base_commit": "d" * 40}))
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assertEqual(
            doc, {"committed": False, "commit": None, "retried": False, "stop_reason": None}
        )
        self.assertEqual(env.tip(), tip0)


# --- AC-3 ---------------------------------------------------------------------


class TestExit4Retry(Base):
    """AC-3: one retry after exit 4, then second_exit4."""

    def test_one_exit4_retries_with_a_recaptured_tip(self):
        env = self.make_env()
        env.install_commit_docs_stub([{"advance": True}])
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        calls = env.calls()
        self.assertEqual(len(calls), 2)
        advanced = calls[1][2]
        self.assertNotEqual(advanced, calls[0][2])
        self.assertEqual(doc, {"committed": True, "commit": env.tip(), "retried": True, "stop_reason": None})
        self.assertEqual(env.parent(doc["commit"]), advanced)
        # The retry re-captured, refreshed and re-derived: the commit holds
        # the start write built on the re-captured tip.
        expected = default_workflow(
            implement={"status": "in_progress", "base_commit": advanced}
        )
        self.assertEqual(env.show(WORKFLOW_REL), expected)
        head, lines = self.log_split(env)
        self.assertEqual(sum(1 for l in lines if "reset" in l.split()), 2)

    def test_second_exit4_on_abort_leaves_the_terminal_write_uncommitted(self):
        env = self.make_env(default_workflow(implement={"status": "in_progress", "base_commit": "c" * 40}))
        env.install_commit_docs_stub([{"advance": True}, {"advance": True}])
        tip0 = env.tip()
        doc = self.run_doc(env, "abort", "--failed-kind", "infra")
        self.assert_stop(doc, "second_exit4", retried=True)
        calls = env.calls()
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0][2], calls[1][2])
        advanced2 = env.tip()
        advanced1 = env.parent(advanced2)
        self.assertEqual(calls[1][2], advanced1)
        self.assertEqual(env.parent(advanced1), tip0)
        # The re-applied write, with its failed_kind, is present and
        # uncommitted; the branch does not contain it.
        self.assertEqual(
            env.read_wt(),
            default_workflow(implement={"status": "failed", "base_commit": "c" * 40, "failed_kind": "infra"}),
        )
        self.assertEqual(env.status(), "M feature-docs/feat/workflow.yaml")
        self.assertEqual(
            env.show(WORKFLOW_REL),
            default_workflow(implement={"status": "in_progress", "base_commit": "c" * 40}),
        )
        # No reset after the second attempt's refresh: nothing ran after the
        # last commit attempt, and the branch kept both advances.
        head, lines = self.log_split(env)
        self.assertEqual(lines[-1], "STUB-END")
        self.assertEqual(sum(1 for l in lines if "reset" in l.split()), 2)

    def test_second_exit4_on_start_leaves_that_ops_write_uncommitted(self):
        env = self.make_env()
        env.install_commit_docs_stub([{"advance": True}, {"advance": True}])
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "second_exit4", retried=True)
        calls = env.calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(
            env.read_wt(),
            default_workflow(implement={"status": "in_progress", "base_commit": calls[1][2]}),
        )
        self.assertEqual(env.status(), "M feature-docs/feat/workflow.yaml")
        self.assertEqual(env.show(WORKFLOW_REL), default_workflow())
        self.assertTrue(env.is_ancestor(tip0, BRANCH))
        self.assertEqual(env.commits_since(tip0), 2)
        head, lines = self.log_split(env)
        self.assertEqual(lines[-1], "STUB-END")
        self.assertEqual(sum(1 for l in lines if "reset" in l.split()), 2)

    def test_complete_records_the_tip_of_the_attempt_that_wrote_it(self):
        flow = merged_workflow(implement={"status": "in_progress", "base_commit": "c" * 40})
        # First attempt succeeds.
        env = self.make_env(flow)
        env.install_commit_docs_stub()
        doc = self.run_doc(env, "complete")
        self.assertTrue(doc["committed"])
        calls = env.calls()
        self.assertEqual(
            env.show(WORKFLOW_REL),
            merged_workflow(
                implement={"status": "completed", "base_commit": "c" * 40, "completed_at_commit": calls[0][2]}
            ),
        )
        # Retry: the value is the retry's third argument, not the first's.
        env = self.make_env(flow)
        env.install_commit_docs_stub([{"advance": True}])
        doc = self.run_doc(env, "complete")
        self.assertTrue(doc["retried"])
        calls = env.calls()
        self.assertNotEqual(calls[0][2], calls[1][2])
        self.assertEqual(
            env.show(WORKFLOW_REL),
            merged_workflow(
                implement={"status": "completed", "base_commit": "c" * 40, "completed_at_commit": calls[1][2]}
            ),
        )


# --- AC-4 ---------------------------------------------------------------------


class TestStopsLeaveStateAlone(Base):
    """AC-4 and the commit_failed rows of the stop vocabulary."""

    def routeback_env(self, plan):
        workflow, journal = routeback_fixture()
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub(plan)
        notes = env.write_input({"tasks": {}})
        return env, notes

    def test_routeback_stop_mode_any_nonzero_commit_exit_is_unexpected(self):
        for code in (1, 2, 3, 4):
            with self.subTest(code=code):
                env, notes = self.routeback_env([{"exit": code}])
                tip0 = env.tip()
                doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", notes)
                self.assert_stop(doc, "unexpected_commit_exit")
                self.assertEqual(len(env.calls()), 1)
                self.assertEqual(env.tip(), tip0)
                head, lines = self.log_split(env)
                self.assertEqual(lines[-1], "STUB-END")
                self.assertEqual(sum(1 for l in lines if "reset" in l.split()), 1)
                # The write is left uncommitted in the worktree.
                self.assertEqual(env.status(), "M feature-docs/feat/workflow.yaml")
                self.assertIn("status: needs_update", env.read_wt())

    def test_routeback_stop_mode_real_exit4_is_not_retried(self):
        env, notes = self.routeback_env([{"advance": True}])
        doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", notes)
        self.assert_stop(doc, "unexpected_commit_exit")
        self.assertEqual(len(env.calls()), 1)
        head, lines = self.log_split(env)
        self.assertEqual(lines[-1], "STUB-END")
        self.assertEqual(sum(1 for l in lines if "reset" in l.split()), 1)

    def test_routeback_stop_mode_success_commits_once(self):
        env, notes = self.routeback_env([])
        doc = self.run_doc(env, "routeback", "--on-exit4", "stop", "--input", notes)
        self.assertEqual(doc, {"committed": True, "commit": env.tip(), "retried": False, "stop_reason": None})
        self.assertEqual(env.subject(doc["commit"]), "docs(feat): implement route back to planning")

    def test_retry_mode_commit_exit_1_2_3_is_commit_failed_without_retry(self):
        for code in (1, 2, 3):
            with self.subTest(code=code):
                env = self.make_env()
                env.install_commit_docs_stub([{"exit": code}])
                tip0 = env.tip()
                doc = self.run_doc(env, "start")
                self.assert_stop(doc, "commit_failed")
                self.assertEqual(len(env.calls()), 1)
                self.assertEqual(env.tip(), tip0)
                head, lines = self.log_split(env)
                self.assertEqual(lines[-1], "STUB-END")
                self.assertEqual(env.status(), "M feature-docs/feat/workflow.yaml")

    def test_exit_zero_without_a_recognizable_line_is_commit_failed(self):
        env = self.make_env()
        env.install_commit_docs_stub([{"exit": 0, "stdout": "all fine\n"}])
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "commit_failed")
        self.assertEqual(len(env.calls()), 1)

    def test_a_malformed_commit_line_is_commit_failed(self):
        env = self.make_env()
        env.install_commit_docs_stub([{"exit": 0, "stdout": "COMMITTED: not-a-sha\n"}])
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "commit_failed")


# --- AC-6 (queue_state_failed) and git_failed -----------------------------------


class TestQueueStateAndGitFailures(Base):
    def assert_nothing_written(self, env, tip0):
        self.assertEqual(env.status(), "")
        self.assertEqual(env.tip(), tip0)
        self.assertEqual(env.calls(), [])

    def test_queue_state_exit_1_stops_with_nothing_written(self):
        env = self.make_env()
        env.install_commit_docs_stub()
        env.replace_queue_state(QUEUE_STATE_EXIT_1)
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "queue_state_failed")
        self.assert_nothing_written(env, tip0)

    def test_unparseable_queue_state_output_stops(self):
        env = self.make_env()
        env.install_commit_docs_stub()
        env.replace_queue_state(QUEUE_STATE_GARBAGE)
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "queue_state_failed")
        self.assert_nothing_written(env, tip0)

    def test_unreadable_journal_stops_with_queue_state_failed(self):
        env = self.make_env()
        env.install_commit_docs_stub()
        env.journal_path.unlink()
        env.journal_path.mkdir()
        tip0 = env.tip()
        for op, extra in (("start", []), ("abort", []), ("complete", [])):
            with self.subTest(op=op):
                doc = self.run_doc(env, op, *extra)
                self.assert_stop(doc, "queue_state_failed")
                self.assert_nothing_written(env, tip0)

    def test_queue_state_failure_on_the_retry_attempt_keeps_retried_true(self):
        env = self.make_env()
        env.install_commit_docs_stub([{"advance": True}])
        # queue-state.py is replaced by a wrapper that runs the real script
        # the first time and fails from the second run on.
        scripts = env.plugin / "scripts"
        shutil.copy2(scripts / "queue-state.py", scripts / "queue-state.real.py")
        env.replace_queue_state(
            "import os, sys, subprocess\n"
            "marker = os.environ['GIT_LOG'] + '.qs'\n"
            "if os.path.exists(marker):\n"
            "    sys.exit(1)\n"
            "open(marker, 'w').close()\n"
            "real = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'queue-state.real.py')\n"
            "sys.exit(subprocess.call([sys.executable, real] + sys.argv[1:]))\n"
        )
        doc = self.run_doc(env, "start")
        self.assert_stop(doc, "queue_state_failed", retried=True)
        self.assertEqual(len(env.calls()), 1)

    def test_capture_failure_is_git_failed_and_nothing_runs_after_it(self):
        env = self.make_env()
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "start", extra_env={"GIT_FAIL_SUBCOMMAND": "rev-parse"})
        self.assert_stop(doc, "git_failed")
        self.assert_nothing_written(env, tip0)
        self.assertEqual(sum(1 for l in env.git_log_lines() if "reset" in l.split()), 0)

    def test_refresh_failure_is_git_failed(self):
        env = self.make_env()
        env.install_commit_docs_stub()
        tip0 = env.tip()
        doc = self.run_doc(env, "start", extra_env={"GIT_FAIL_SUBCOMMAND": "reset"})
        self.assert_stop(doc, "git_failed")
        self.assert_nothing_written(env, tip0)


# --- AC-7 / AC-8 (output discipline and constraints) -----------------------------


class TestOutputDiscipline(Base):
    def test_no_bytecode_is_written_under_the_plugin_tree(self):
        env = self.make_env()
        doc = self.run_doc(env, "start")
        self.assertTrue(doc["committed"])
        found = [p for p in env.plugin.rglob("__pycache__")]
        self.assertEqual(found, [])

    def test_stderr_is_fixed_text_on_a_stop(self):
        env = self.make_env()
        env.replace_queue_state(QUEUE_STATE_EXIT_1)
        p = env.run(*env.base("start"))
        self.assertEqual(p.returncode, 0)
        self.assertTrue(p.stderr.startswith("workflow-transition:"), p.stderr)
        self.assertNotIn(str(env.tmp), p.stdout)

    def test_script_imports_standard_library_only(self):
        tree = ast.parse(SCRIPT_SRC.read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                names.add((node.module or "").split(".")[0])
        stdlib = set(sys.stdlib_module_names) | set(sys.builtin_module_names)
        self.assertTrue(names)
        self.assertEqual(names - stdlib, set())

    def test_script_does_not_import_yaml(self):
        text = SCRIPT_SRC.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"(?m)^\s*(import|from)\s+yaml\b")


# --- task0007 AC-1 (TS-34): an attempt that changes nothing commits nothing -----------


class TestNoChangeAttempts(Base):
    """AC-1 (FR4): an attempt whose edits leave workflow.yaml byte-identical
    and that writes no audit record writes nothing, does not run
    commit-docs.sh, and ends with committed false, commit null and
    stop_reason null."""

    DRAFT_REL = "feature-docs/feat/draft.md"

    def test_start_on_a_started_phase_commits_nothing(self):
        env = self.make_env(
            default_workflow(implement={"status": "in_progress", "base_commit": "c" * 40})
        )
        env.install_commit_docs_stub()
        env.write_wt(self.DRAFT_REL, "an unrelated draft\n")
        tip0 = env.tip()
        doc = self.run_doc(env, "start")
        self.assertEqual(
            doc, {"committed": False, "commit": None, "retried": False, "stop_reason": None}
        )
        self.assertEqual(env.calls(), [])
        self.assertEqual(env.tip(), tip0)
        self.assertEqual(env.status(), "?? " + self.DRAFT_REL)
        self.assertFalse(env.in_branch(self.DRAFT_REL))

    def test_a_retry_attempt_that_changes_nothing_ends_without_a_commit(self):
        flow = default_workflow(implement={"status": "in_progress", "base_commit": "c" * 40})
        env = self.make_env(flow)
        # The first commit attempt reports exit 4 after a concurrent writer
        # committed exactly the write the script made. The retry re-derives
        # the same write on top of it and finds nothing left to change.
        env.install_commit_docs_stub([{"commit_worktree": True, "exit": 4}])
        tip0 = env.tip()
        doc = self.run_doc(env, "gate-rejected")
        self.assertEqual(
            doc, {"committed": False, "commit": None, "retried": True, "stop_reason": None}
        )
        self.assertEqual(len(env.calls()), 1)
        self.assertEqual(env.commits_since(tip0), 1)
        self.assertEqual(
            env.show(WORKFLOW_REL),
            default_workflow(
                implement={
                    "status": "failed",
                    "base_commit": "c" * 40,
                    "failed_kind": "decision",
                }
            ),
        )


# --- task0007 AC-2 (TS-35): a relative project root ----------------------------------


class TestRelativeProjectRoot(Base):
    """AC-2 (FR1, FR2): `--project-root .` run from the project root behaves
    like the absolute path, and commit-docs.sh receives the absolute
    integration worktree path."""

    def scenarios(self):
        launch_tasks = [render_task("task0001")]
        complete_workflow = merged_workflow(
            implement={"status": "in_progress", "base_commit": "c" * 40}
        )
        return [
            ("start", default_workflow(), [], []),
            (
                "launch",
                render_workflow(launch_tasks),
                [ev("task0001", "launched")],
                ["--tasks", "task0001", "--selection-extent", "0", "--set-aside-failed"],
            ),
            ("complete", complete_workflow, [], []),
        ]

    def run_with_root(self, workflow, journal, op, extra, root_argument):
        env = self.make_env(workflow, journal)
        env.install_commit_docs_stub()
        argv = ["--op", op, "--feature", FEATURE, "--project-root", root_argument(env), *extra]
        p = env.run(*argv, cwd=env.root)
        self.assertEqual(p.returncode, 0, "stderr: %r" % p.stderr)
        doc = json.loads(p.stdout)
        self.assertEqual(list(doc), RESULT_KEYS)
        return env, doc

    def test_a_dot_root_gives_the_result_of_the_absolute_root(self):
        for op, workflow, journal, extra in self.scenarios():
            with self.subTest(op=op):
                env_abs, doc_abs = self.run_with_root(workflow, journal, op, extra, lambda e: str(e.root))
                env_rel, doc_rel = self.run_with_root(workflow, journal, op, extra, lambda e: ".")
                for env, doc in ((env_abs, doc_abs), (env_rel, doc_rel)):
                    self.assertEqual(
                        doc,
                        {"committed": True, "commit": env.tip(), "retried": False, "stop_reason": None},
                    )
                self.assertEqual(env_rel.subject(doc_rel["commit"]), env_abs.subject(doc_abs["commit"]))
                self.assertEqual(
                    env_rel.changed_files(doc_rel["commit"]), env_abs.changed_files(doc_abs["commit"])
                )

    def test_commit_docs_receives_the_absolute_integration_worktree_path(self):
        for op, workflow, journal, extra in self.scenarios():
            with self.subTest(op=op):
                env, doc = self.run_with_root(workflow, journal, op, extra, lambda e: ".")
                calls = env.calls()
                self.assertEqual(len(calls), 1, calls)
                self.assertTrue(os.path.isabs(calls[0][0]), calls[0][0])
                self.assertEqual(os.path.realpath(calls[0][0]), os.path.realpath(str(env.wt)))


# --- task0007 AC-3 (TS-36): no symbolic link between the worktree and the files -------


def snapshot(path):
    """{relative path: bytes} of every file at or below `path`; a link below
    `path` is not followed."""
    path = str(path)
    if os.path.isfile(path):
        return {"": Path(path).read_bytes()}
    out = {}
    for dirpath, _, filenames in os.walk(path):
        for name in filenames:
            full = os.path.join(dirpath, name)
            out[os.path.relpath(full, path)] = Path(full).read_bytes()
    return out


class TestLinkFreePaths(Base):
    """AC-3 (NFR2): a symbolic link at feature-docs, feature-docs/{feature} or
    workflow.yaml of the integration worktree stops the op with write_failed;
    the link target's bytes and the branch stay as they were. The link is
    committed, so the refresh at the start of the attempt keeps it."""

    COMPONENTS = ("feature-docs", "feature-docs/feat", "workflow.yaml")

    def linked_env(self, component):
        env = self.make_env()
        env.install_commit_docs_stub()
        outside = env.tmp / "outside"
        docs = env.wt / "feature-docs"
        if component == "feature-docs":
            shutil.move(str(docs), str(outside))
            docs.symlink_to(outside)
        elif component == "feature-docs/feat":
            shutil.move(str(docs / "feat"), str(outside))
            (docs / "feat").symlink_to(outside)
        else:
            outside.mkdir()
            shutil.move(str(docs / "feat" / "workflow.yaml"), str(outside / "workflow.yaml"))
            (docs / "feat" / "workflow.yaml").symlink_to(outside / "workflow.yaml")
        env.git(env.wt, "add", "-A", "feature-docs")
        env.git(env.wt, "commit", "-q", "-m", "docs: link")
        return env, outside

    def test_a_link_component_stops_the_op_with_write_failed(self):
        for component in self.COMPONENTS:
            for op in ("start", "gate-rejected"):
                with self.subTest(component=component, op=op):
                    env, outside = self.linked_env(component)
                    tip0 = env.tip()
                    before = snapshot(outside)
                    self.assertTrue(before)
                    doc = self.run_doc(env, op)
                    self.assert_stop(doc, "write_failed")
                    self.assertEqual(snapshot(outside), before)
                    self.assertEqual(env.tip(), tip0)
                    self.assertEqual(env.calls(), [])
                    self.assertEqual(env.status(), "")


if __name__ == "__main__":
    unittest.main()
