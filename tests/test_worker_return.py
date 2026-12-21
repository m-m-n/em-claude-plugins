"""Integration tests of em-workflow/scripts/worker-return.py.

Covers AC-1 to AC-7 of feature-docs/worker-scope-verify-script/tasks/task0002.md
(FR4, FR5, FR6, NFR1, NFR3, NFR4; TS-12 to TS-15; TM-1, TM-4, TM-5, TM-6), in
the classes named TestAC<n>...: the CLI and the input document (AC-1), the
verdicts that stop the run (AC-2), the validator step (AC-3), layer 5 (AC-4),
the return-time recheck (AC-5), the records of an accepted return (AC-6) and
the absence of any trace in the worktree (AC-7).

The script runs as a child process, `python3 worker-return.py INPUT`, and is
never imported. Each test builds a sandbox: a temporary git repository (fixed
identity through the environment, no dependency on the user's git
configuration), a scripts directory holding a copy of worker-return.py beside
its four siblings, and a documents directory outside the repository. A sibling
is either a stand-in that records the arguments it received and answers with
the output and exit code the test chooses, or a link to the real script. The
stand-in compare can also change the worktree after the script has called it,
which is how the return-time recheck is exercised without a real compare.

TestRealPair runs the real scope-verify.py beside worker-return.py; it is
skipped, with its reason, only when scope-verify.py is absent from the tree
under test or its source does not carry the markers of the members that
worker-return.py reads (`rollback`, `binding_changed`).
"""

import ast
import copy
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
SCRIPT = SCRIPTS_DIR / "worker-return.py"
REAL_SCOPE_VERIFY = SCRIPTS_DIR / "scope-verify.py"
# The real-pair test classes run only when the real scope-verify.py source
# spells every member that worker-return.py reads as a double-quoted literal.
REAL_PAIR_MARKERS = (b'"rollback"', b'"binding_changed"')
REAL_PAIR_READY = REAL_SCOPE_VERIFY.is_file() and all(
    marker in REAL_SCOPE_VERIFY.read_bytes() for marker in REAL_PAIR_MARKERS
)
VALIDATOR = SCRIPTS_DIR / "validate-worker-output.py"
PHASE_STATE_SCRIPT = SCRIPTS_DIR / "phase-state.py"
VALID_PHASE_STATE = (
    REPO_ROOT
    / "em-workflow"
    / "references"
    / "fixtures"
    / "phase-state"
    / "initialized"
    / "valid-initialized"
    / "input.json"
)

SIBLINGS = (
    "scope-verify.py",
    "self-write-digest.py",
    "validate-worker-output.py",
    "artifact-digest.py",
)
RESULT_KEYS = [
    "verdict",
    "stale_reasons",
    "violations",
    "rollback",
    "self_write_set",
    "validator_failure",
    "artifact_validation_failure",
    "phase_state_write",
]

SPEC ="feature-docs/example/SPEC.md"
IMPL = "feature-docs/example/IMPLEMENTATION.md"
NEW = "feature-docs/example/NEW.md"
GONE = "feature-docs/example/GONE.md"
REQUEST_ID = "create-plan-run-0001"

DIGEST_SPEC = "sha256:" + "1" * 64
DIGEST_IMPL_BEFORE = "sha256:" + "2" * 64
DIGEST_IMPL_AFTER = "sha256:" + "3" * 64
DIGEST_NEW = "sha256:" + "8" * 64
OUTPUT_DIGEST = "sha256:" + "7" * 64
SNAPSHOT_DIGEST = "sha256:" + "6" * 64


# ---------------------------------------------------------------------------
# Independent re-statements of the contracts the script must meet
# ---------------------------------------------------------------------------


def normalized_digest(value):
    """Rule R1's normalization procedure, restated here on purpose."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def git_blob_id(data):
    """The git blob id (sha1 object format) of the bytes."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def file_digest(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest_source(impl_digest, with_new=False):
    inputs = {IMPL: impl_digest, SPEC: DIGEST_SPEC}
    if with_new:
        inputs[NEW] = DIGEST_NEW
    return {
        "worker": "implementation-planner",
        "mode": "interactive",
        "workflow_blob": "8f17c04",
        "digest_inputs": dict(sorted(inputs.items())),
        "value_inputs": {"task_description": None},
        "answers_digest": "sha256:" + "4" * 64,
        "write_policy_digest": "sha256:" + "5" * 64,
    }


def observed_entry(repo, relative, kind="modified"):
    """The change-set entry the observed entry state defines for a path."""
    path = Path(repo) / relative
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        info = None
    if info is not None and stat.S_ISLNK(info.st_mode):
        return {
            "path": relative,
            "kind": kind,
            "blob_id": git_blob_id(os.fsencode(os.readlink(path))),
            "mode": "120000",
            "file_type": "symlink",
        }
    if info is not None and stat.S_ISREG(info.st_mode):
        return {
            "path": relative,
            "kind": kind,
            "blob_id": git_blob_id(path.read_bytes()),
            "mode": "100755" if info.st_mode & 0o100 else "100644",
            "file_type": "file",
        }
    return {"path": relative, "kind": kind, "blob_id": None, "mode": None, "file_type": "absent"}


def tree_state(root):
    """Everything below root, `.git` included: type, permission bits,
    modification time, and content (or link text). The index file bytes and
    every ref are part of it."""
    state = {}
    for directory, subdirectories, files in os.walk(root):
        for name in subdirectories + files:
            full = os.path.join(directory, name)
            relative = os.path.relpath(full, root)
            info = os.lstat(full)
            if stat.S_ISLNK(info.st_mode):
                content = ("link", os.readlink(full))
            elif stat.S_ISDIR(info.st_mode):
                content = ("dir",)
            else:
                content = ("file", hashlib.sha256(Path(full).read_bytes()).hexdigest())
            state[relative] = (stat.S_IMODE(info.st_mode), info.st_mtime_ns, content)
    return state


# ---------------------------------------------------------------------------
# Stand-in siblings
# ---------------------------------------------------------------------------

STUB_TEXT = '''\
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = os.path.basename(os.path.abspath(__file__))
with open(os.path.join(HERE, NAME + ".cfg.json"), encoding="utf-8") as handle:
    CFG = json.load(handle)


def operand(argument):
    if argument.startswith("--") and "=" in argument:
        return argument.split("=", 1)[1]
    return argument


files = {}
parent_modes = {}
for argument in sys.argv[1:]:
    candidate = operand(argument)
    if candidate and os.path.isfile(candidate) and os.path.getsize(candidate) < 1000000:
        with open(candidate, encoding="utf-8", errors="replace") as handle:
            files[argument] = handle.read()
        parent = os.path.dirname(os.path.abspath(candidate))
        parent_modes[argument] = os.stat(parent).st_mode & 0o777
record = {
    "script": NAME,
    "argv": sys.argv[1:],
    "cwd": os.getcwd(),
    "executable": sys.executable,
    "dont_write_bytecode": sys.flags.dont_write_bytecode,
    "files": files,
    "parent_modes": parent_modes,
}
with open(os.path.join(HERE, "calls.jsonl"), "a", encoding="utf-8") as handle:
    handle.write(json.dumps(record) + "\\n")

for step in CFG.get("after", []):
    op = step["op"]
    if op == "write":
        with open(step["path"], "w", encoding="utf-8") as handle:
            handle.write(step["text"])
    elif op == "chmod":
        os.chmod(step["path"], step["mode"])
    elif op == "remove":
        os.remove(step["path"])
    elif op == "symlink":
        if os.path.lexists(step["path"]):
            os.remove(step["path"])
        os.symlink(step["target"], step["path"])
    else:
        raise SystemExit("unknown op " + op)

sys.stdout.write(CFG.get("stdout", ""))
sys.stderr.write(CFG.get("stderr", ""))
sys.exit(CFG.get("exit", 0))
'''


class Sandbox:
    """One test's world: repository, scripts directory, documents directory."""

    def __init__(self, case, docs_name="docs"):
        case.assertTrue(
            SCRIPT.is_file(),
            "the script under test does not exist: em-workflow/scripts/worker-return.py",
        )
        self.case = case
        holder = tempfile.TemporaryDirectory()
        case.addCleanup(holder.cleanup)
        self.root = Path(os.path.realpath(holder.name))
        self.repo = self.root / "repo"
        self.scripts = self.root / "scripts"
        self.docs = self.root / docs_name
        self.tmpbase = self.root / "tmpbase"
        for directory in (self.repo, self.scripts, self.docs, self.tmpbase):
            directory.mkdir()
        (self.scripts / "worker-return.py").write_bytes(SCRIPT.read_bytes())

        self.git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.git_env.update(
            {
                "HOME": str(self.root),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_AUTHOR_NAME": "Test",
                "GIT_AUTHOR_EMAIL": "test@example.invalid",
                "GIT_COMMITTER_NAME": "Test",
                "GIT_COMMITTER_EMAIL": "test@example.invalid",
                "GIT_TERMINAL_PROMPT": "0",
            }
        )
        self.git("init", "-q", "-b", "main")
        self.write(SPEC, "spec\n")
        self.write(IMPL, "plan v0\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")

        self.compare()
        self.self_write()
        self.stub("validate-worker-output.py")
        self.stub("artifact-digest.py", stdout="[]\n")
        self.post_return([])
        self.write_json(
            self.docs / "snapshot.json",
            {"snapshot": {"head": "0" * 40}, "snapshot_digest": SNAPSHOT_DIGEST},
        )
        self.document = {
            "worktree": str(self.repo),
            "snapshot": str(self.docs / "snapshot.json"),
            "written_artifacts_document": str(self.docs / "post-return.json"),
            "dispatch_digest_source": digest_source(DIGEST_IMPL_BEFORE),
            "current_digest_source": digest_source(DIGEST_IMPL_AFTER),
            "input_digest": normalized_digest(digest_source(DIGEST_IMPL_BEFORE)),
            "write_policy": {"targets": [{"path": IMPL, "action": "replace_own"}]},
            "allowed_write_roots": ["feature-docs/example/"],
            "validator_args": None,
            "worker_run": {
                "request_id": REQUEST_ID,
                "status": "completed",
                "input_digest": normalized_digest(digest_source(DIGEST_IMPL_BEFORE)),
                "output_digest": OUTPUT_DIGEST,
            },
        }

    # -- repository ---------------------------------------------------------

    def git(self, *args):
        completed = subprocess.run(
            ["git", *args],
            cwd=self.repo,
            env=self.git_env,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.case.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        return completed.stdout

    def write(self, relative, text):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    # -- siblings -----------------------------------------------------------

    def _remove(self, name):
        path = self.scripts / name
        if path.is_symlink() or path.exists():
            path.unlink()

    def stub(self, name, **config):
        self._remove(name)
        (self.scripts / name).write_text(STUB_TEXT, encoding="utf-8")
        (self.scripts / (name + ".cfg.json")).write_text(json.dumps(config), encoding="utf-8")

    def real(self, name):
        self._remove(name)
        (self.scripts / name).symlink_to(SCRIPTS_DIR / name)

    def compare(
        self,
        violations=(),
        head_moved=False,
        change_set=(),
        exit_code=None,
        rollback=(),
        binding_changed=False,
        **config,
    ):
        violations = list(violations)
        output = {
            "ok": not violations,
            "head_moved": head_moved,
            "binding_changed": binding_changed,
            "violations": violations,
            "change_set": list(change_set),
            "rollback": list(rollback),
        }
        if exit_code is None:
            exit_code = 1 if violations else 0
        settings = {"stdout": json.dumps(output) + "\n", "exit": exit_code}
        settings.update(config)
        self.stub("scope-verify.py", **settings)

    def self_write(self, self_write_set=(), source=None, exit_code=0, **config):
        if source is None:
            source = digest_source(DIGEST_IMPL_BEFORE)
        settings = {
            "stdout": json.dumps({"self_write_set": list(self_write_set), "digest_source": source}) + "\n",
            "exit": exit_code,
        }
        settings.update(config)
        self.stub("self-write-digest.py", **settings)

    def calls(self):
        log = self.scripts / "calls.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

    def calls_of(self, name):
        return [call for call in self.calls() if call["script"] == name]

    def call_names(self):
        return [call["script"] for call in self.calls()]

    # -- documents ----------------------------------------------------------

    def write_json(self, path, value):
        Path(path).write_text(json.dumps(value), encoding="utf-8")

    def post_return(self, written, **extra):
        self.write_json(
            self.docs / "post-return.json",
            {"snapshot_digest": SNAPSHOT_DIGEST, "written_artifacts": written, **extra},
        )

    # -- running ------------------------------------------------------------

    def environment(self, **extra):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
        env["TMPDIR"] = str(self.tmpbase)
        env.update(extra)
        return env

    def run(self, arguments=None, raw=None, env=None, script=None):
        """Run the script. By default the input document is `self.document`,
        written to the documents directory."""
        if arguments is None:
            path = self.docs / "input.json"
            if raw is not None:
                path.write_bytes(raw)
            else:
                path.write_text(json.dumps(self.document), encoding="utf-8")
            arguments = [str(path)]
        return subprocess.run(
            [sys.executable, str(script or self.scripts / "worker-return.py"), *arguments],
            cwd=self.root,
            env=env if env is not None else self.environment(),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )

    def result(self, completed):
        self.case.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.case.assertTrue(completed.stdout.endswith("\n"))
        self.case.assertEqual(completed.stdout.count("\n"), 1, "one line of output")
        value = json.loads(completed.stdout)
        self.case.assertEqual(list(value), RESULT_KEYS)
        return value

    def run_ok(self, **kwargs):
        return self.result(self.run(**kwargs))

    def assert_exit_2(self, completed):
        self.case.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
        self.case.assertEqual(completed.stdout, "")
        self.case.assertNotEqual(completed.stderr.strip(), "")

    def assert_private_directory_gone(self):
        self.case.assertEqual(sorted(os.listdir(self.tmpbase)), [])


class SandboxCase(unittest.TestCase):
    def sandbox(self, **kwargs):
        return Sandbox(self, **kwargs)


# ---------------------------------------------------------------------------
# AC-1: the CLI and the input document
# ---------------------------------------------------------------------------


class TestAC1CliAndInputDocument(SandboxCase):
    BAD_MEMBERS = (
        ("worktree", 5),
        ("worktree", ""),
        ("worktree", None),
        ("snapshot", None),
        ("snapshot", ""),
        ("written_artifacts_document", 5),
        ("written_artifacts_document", ""),
        ("dispatch_digest_source", []),
        ("dispatch_digest_source", "x"),
        ("current_digest_source", "x"),
        ("current_digest_source", None),
        ("input_digest", 5),
        ("input_digest", None),
        ("write_policy", []),
        ("write_policy", None),
        ("allowed_write_roots", "feature-docs"),
        ("allowed_write_roots", [1]),
        ("allowed_write_roots", None),
        ("validator_args", []),
        ("validator_args", "x"),
        ("worker_run", []),
        ("worker_run", None),
    )

    def test_ac1_one_valid_argument_prints_one_object_with_the_seven_members(self):
        sb = self.sandbox()
        completed = sb.run()
        value = sb.result(completed)
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(value["violations"], [])
        self.assertEqual(value["self_write_set"], [])
        self.assertIsNone(value["validator_failure"])
        self.assertIsNone(value["artifact_validation_failure"])
        sb.assert_private_directory_gone()

    def test_ac1_output_is_utf8_with_non_ascii_unescaped(self):
        sb = self.sandbox()
        sb.document["worker_run"]["note"] = "日本語"
        completed = sb.run()
        self.assertIn("日本語", completed.stdout)
        self.assertEqual(sb.result(completed)["phase_state_write"][-1]["entry"]["note"], "日本語")

    def test_ac1_a_wrong_argument_count_exits_2_with_a_reason_on_stderr(self):
        sb = self.sandbox()
        for arguments in ([], ["a.json", "b.json"], ["a.json", "b.json", "c.json"]):
            with self.subTest(arguments=arguments):
                sb.assert_exit_2(sb.run(arguments=arguments))
        self.assertEqual(sb.calls(), [])

    def test_ac1_an_unreadable_document_exits_2(self):
        sb = self.sandbox()
        sb.assert_exit_2(sb.run(arguments=[str(sb.docs / "absent.json")]))
        sb.assert_exit_2(sb.run(arguments=[str(sb.docs)]))
        self.assertEqual(sb.calls(), [])

    def test_ac1_a_malformed_document_exits_2(self):
        sb = self.sandbox()
        cases = {
            "not json": b"not json",
            "empty": b"",
            "array": b"[]",
            "string": b'"x"',
            "not utf-8": b"\xff\xfe{}",
            "nan constant": b'{"worktree": NaN}',
        }
        for label, raw in cases.items():
            with self.subTest(label):
                sb.assert_exit_2(sb.run(raw=raw))
        self.assertEqual(sb.calls(), [])

    def test_ac1_a_document_beginning_with_a_dash_is_a_file_name(self):
        sb = self.sandbox()
        path = sb.root / "-input.json"
        path.write_text(json.dumps(sb.document), encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(sb.scripts / "worker-return.py"), "-input.json"],
            cwd=sb.root,
            env=sb.environment(),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(sb.result(completed)["verdict"], "ok")

    def test_ac1_a_missing_member_exits_2(self):
        sb = self.sandbox()
        original = copy.deepcopy(sb.document)
        for member in original:
            with self.subTest(member):
                sb.document = copy.deepcopy(original)
                del sb.document[member]
                sb.assert_exit_2(sb.run())
        self.assertEqual(sb.calls(), [])

    def test_ac1_an_unknown_member_exits_2(self):
        sb = self.sandbox()
        sb.document["extra"] = 1
        sb.assert_exit_2(sb.run())
        self.assertEqual(sb.calls(), [])

    def test_ac1_a_member_of_the_wrong_type_exits_2(self):
        sb = self.sandbox()
        original = copy.deepcopy(sb.document)
        for member, bad in self.BAD_MEMBERS:
            with self.subTest(member=member, bad=bad):
                sb.document = copy.deepcopy(original)
                sb.document[member] = bad
                sb.assert_exit_2(sb.run())
        self.assertEqual(sb.calls(), [])

    def test_ac1_a_worktree_that_is_not_a_directory_exits_2(self):
        sb = self.sandbox()
        sb.document["worktree"] = str(sb.root / "no-such-directory")
        sb.assert_exit_2(sb.run())
        self.assertEqual(sb.calls(), [])

    def test_ac1_the_worker_run_needs_a_non_empty_request_id(self):
        sb = self.sandbox()
        for label, run in (
            ("missing", {"status": "completed"}),
            ("empty", {"request_id": "", "status": "completed"}),
            ("integer", {"request_id": 7, "status": "completed"}),
            ("null", {"request_id": None, "status": "completed"}),
        ):
            with self.subTest(label):
                sb.document["worker_run"] = run
                sb.assert_exit_2(sb.run())
        self.assertEqual(sb.calls(), [])

    def test_ac1_an_unknown_validator_option_exits_2(self):
        sb = self.sandbox()
        for label, args in (
            ("unknown", {"bogus": "x"}),
            ("dashes", {"--kind": "x"}),
            ("upper case", {"Kind": "x"}),
            ("empty name", {"": "x"}),
            ("abbreviation", {"dry-run": True}),
            ("one known one unknown", {"kind": "phase-state", "bogus": "x"}),
        ):
            with self.subTest(label):
                sb.document["validator_args"] = args
                sb.assert_exit_2(sb.run())
        self.assertEqual(sb.calls(), [])

    def test_ac1_digest_source_among_the_validator_options_exits_2(self):
        sb = self.sandbox()
        sb.document["validator_args"] = {"kind": "phase-state", "digest-source": "/x/y.json"}
        sb.assert_exit_2(sb.run())
        self.assertEqual(sb.calls(), [])

    def test_ac1_a_validator_option_value_of_the_wrong_type_exits_2(self):
        sb = self.sandbox()
        for label, args in (
            ("integer", {"kind": 5}),
            ("null", {"kind": None}),
            ("list", {"kind": ["a"]}),
            ("flag as string", {"dry-run-apply": "true"}),
            ("flag false", {"dry-run-apply": False}),
            ("true on a valued option", {"kind": True}),
        ):
            with self.subTest(label):
                sb.document["validator_args"] = args
                sb.assert_exit_2(sb.run())
        self.assertEqual(sb.calls(), [])

    def test_ac1_every_long_option_of_the_validator_but_digest_source_is_accepted(self):
        text = VALIDATOR.read_text(encoding="utf-8")
        names = re.findall(r'parser\.add_argument\("--([a-z][a-z-]*)"', text)
        self.assertIn("kind", names)
        self.assertIn("digest-source", names)
        names = [name for name in names if name != "digest-source"]
        sb = self.sandbox()
        for name in names:
            with self.subTest(name):
                sb.document["validator_args"] = {name: True if name == "dry-run-apply" else "x"}
                self.assertEqual(sb.run_ok()["verdict"], "ok")

    def test_ac1_every_subprocess_is_started_from_an_argument_list_without_a_shell(self):
        self.assertTrue(SCRIPT.is_file(), "em-workflow/scripts/worker-return.py does not exist")
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        started = 0
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            function = node.func
            name = None
            if isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name):
                name = f"{function.value.id}.{function.attr}"
            if name in {"os.system", "os.popen"} or (name or "").startswith(("os.exec", "os.spawn")):
                self.fail(f"{name} starts a command through the shell or replaces the process")
            if name in {
                "subprocess.run",
                "subprocess.Popen",
                "subprocess.call",
                "subprocess.check_call",
                "subprocess.check_output",
                "subprocess.getoutput",
                "subprocess.getstatusoutput",
            }:
                started += 1
                self.assertNotIn(name, {"subprocess.getoutput", "subprocess.getstatusoutput"})
                for keyword in node.keywords:
                    if keyword.arg == "shell":
                        self.assertIsInstance(keyword.value, ast.Constant)
                        self.assertFalse(keyword.value.value, "shell=True")
                self.assertTrue(node.args or any(k.arg == "args" for k in node.keywords))
                first = node.args[0] if node.args else None
                self.assertNotIsInstance(first, ast.Constant, "a command given as one string")
                self.assertNotIsInstance(first, ast.JoinedStr, "a command given as one string")
        self.assertGreater(started, 0, "the script starts no subprocess at all")

    def test_ac1_paths_with_shell_metacharacters_are_passed_verbatim(self):
        sb = self.sandbox(docs_name="d o c s;touch PWNED;'q\"$(touch PWNED2)`touch PWNED3`")
        sb.compare()
        self.assertEqual(sb.result(sb.run())["verdict"], "ok")
        (call,) = sb.calls_of("scope-verify.py")
        self.assertEqual(
            call["argv"],
            [
                "compare",
                "--snapshot",
                str(sb.docs / "snapshot.json"),
                "--written-artifacts",
                str(sb.docs / "post-return.json"),
            ],
        )
        for marker in ("PWNED", "PWNED2", "PWNED3"):
            self.assertEqual(list(sb.root.rglob(marker)), [], marker)

    def test_ac1_the_docstring_owns_the_vocabularies(self):
        self.assertTrue(SCRIPT.is_file(), "em-workflow/scripts/worker-return.py does not exist")
        docstring = ast.get_docstring(ast.parse(SCRIPT.read_text(encoding="utf-8"))) or ""
        for token in (
            "ok",
            "stale",
            "scope_violation",
            "binding_changed",
            "head_moved",
            "self_write_digest_failed",
            "input_digest_mismatch",
            "validator_stale_input_digest",
            "recheck_mismatch",
            "recheck_cannot_run",
            "unsafe_path",
            "validator_args",
            "phase_state_write",
            "artifact_validation_failure",
            "validator_failure",
            "self_write_set",
            "stale_reasons",
            "violations",
            "worker_run",
            "request_id",
            "Exit codes",
        ):
            with self.subTest(token):
                self.assertIn(token, docstring)


# ---------------------------------------------------------------------------
# AC-2: the verdicts that stop the run
# ---------------------------------------------------------------------------


class TestAC2VerdictsThatStopTheRun(SandboxCase):
    def test_ac2_compare_is_called_with_the_snapshot_and_the_post_return_document(self):
        sb = self.sandbox()
        sb.run_ok()
        (call,) = sb.calls_of("scope-verify.py")
        self.assertEqual(
            call["argv"],
            [
                "compare",
                "--snapshot",
                str(sb.docs / "snapshot.json"),
                "--written-artifacts",
                str(sb.docs / "post-return.json"),
            ],
        )
        self.assertEqual(call["executable"], sys.executable)
        self.assertEqual(call["dont_write_bytecode"], 1)

    def test_ac2_violations_without_head_movement_give_scope_violation(self):
        sb = self.sandbox()
        violations = [{"path": SPEC, "reason": "undeclared", "removal": "tracked"}]
        sb.compare(violations=violations, change_set=[observed_entry(sb.repo, SPEC)])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "scope_violation")
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(value["violations"], violations)
        self.assertIsNone(value["self_write_set"])
        self.assertIsNone(value["phase_state_write"])
        self.assertEqual(sb.call_names(), ["scope-verify.py"])

    def test_ac2_head_movement_gives_stale_and_keeps_the_violations(self):
        sb = self.sandbox()
        violations = [
            {"path": SPEC, "reason": "undeclared", "removal": "tracked"},
            {"path": NEW, "reason": "outside-roots", "removal": "untracked"},
        ]
        sb.compare(violations=violations, head_moved=True)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["head_moved"])
        self.assertEqual(value["violations"], violations)
        self.assertIsNone(value["self_write_set"])
        self.assertIsNone(value["phase_state_write"])
        self.assertEqual(sb.call_names(), ["scope-verify.py"])

    def test_ac2_head_movement_without_violations_is_stale_with_an_empty_list(self):
        sb = self.sandbox()
        sb.compare(head_moved=True)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["head_moved"])
        self.assertEqual(value["violations"], [])
        self.assertEqual(sb.call_names(), ["scope-verify.py"])

    def test_ac2_a_self_write_digest_exit_2_gives_stale(self):
        sb = self.sandbox()
        sb.self_write(exit_code=2, stderr="refused")
        sb.document["validator_args"] = {"kind": "phase-state"}
        sb.post_return([IMPL])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["self_write_digest_failed"])
        self.assertIsNone(value["self_write_set"])
        self.assertIsNone(value["phase_state_write"])
        self.assertEqual(sb.call_names(), ["scope-verify.py", "self-write-digest.py"])

    def test_ac2_any_self_write_digest_exit_but_0_gives_stale(self):
        sb = self.sandbox()
        sb.self_write(exit_code=1)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["self_write_digest_failed"])

    def test_ac2_an_input_digest_mismatch_gives_stale(self):
        sb = self.sandbox()
        sb.document["input_digest"] = "sha256:" + "9" * 64
        sb.document["validator_args"] = {"kind": "phase-state"}
        sb.post_return([IMPL])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["input_digest_mismatch"])
        self.assertEqual(value["self_write_set"], [])
        self.assertIsNone(value["phase_state_write"])
        self.assertEqual(sb.call_names(), ["scope-verify.py", "self-write-digest.py"])

    def test_ac2_the_digest_compared_is_the_normalized_digest_of_the_substituted_source(self):
        sb = self.sandbox()
        # Key order and whitespace of the sibling's output do not matter.
        source = digest_source(DIGEST_IMPL_BEFORE)
        reordered = {key: source[key] for key in reversed(list(source))}
        sb.self_write(source=reordered)
        self.assertEqual(sb.run_ok()["verdict"], "ok")

    def test_ac2_a_substituted_source_that_differs_by_one_value_is_stale(self):
        sb = self.sandbox()
        changed = digest_source(DIGEST_IMPL_BEFORE)
        changed["workflow_blob"] = "0123abc"
        sb.self_write(source=changed)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["input_digest_mismatch"])

    def test_ac2_compare_exit_2_makes_the_script_exit_2(self):
        sb = self.sandbox()
        sb.compare(exit_code=2, stdout="", stderr="snapshot digest mismatch")
        sb.assert_exit_2(sb.run())
        self.assertEqual(sb.call_names(), ["scope-verify.py"])
        sb.assert_private_directory_gone()

    def test_ac2_an_unclassified_compare_result_exits_2(self):
        sb = self.sandbox()
        cases = {
            "exit 3": {"exit_code": 3},
            "not json": {"exit_code": 0, "stdout": "ok\n"},
            "not an object": {"exit_code": 0, "stdout": "[]\n"},
            "violations but exit 0": {"exit_code": 0, "stdout": json.dumps(
                {"ok": False, "head_moved": False, "binding_changed": False, "violations": [{"path": SPEC}], "change_set": [], "rollback": []}) + "\n"},
            "no violations but exit 1": {"exit_code": 1, "stdout": json.dumps(
                {"ok": True, "head_moved": False, "binding_changed": False, "violations": [], "change_set": [], "rollback": []}) + "\n"},
            "head_moved missing": {"exit_code": 0, "stdout": json.dumps(
                {"ok": True, "binding_changed": False, "violations": [], "change_set": [], "rollback": []}) + "\n"},
        }
        for label, config in cases.items():
            with self.subTest(label):
                sb.stub("scope-verify.py", **{"exit": config["exit_code"], "stdout": config.get("stdout", "")})
                sb.assert_exit_2(sb.run())
        sb.assert_private_directory_gone()

    def test_ac2_a_self_write_digest_result_that_cannot_be_read_exits_2(self):
        sb = self.sandbox()
        for label, stdout in (
            ("not json", "ok\n"),
            ("missing member", json.dumps({"self_write_set": []}) + "\n"),
            ("set not a list", json.dumps({"self_write_set": "x", "digest_source": {}}) + "\n"),
            ("source not an object", json.dumps({"self_write_set": [], "digest_source": []}) + "\n"),
        ):
            with self.subTest(label):
                sb.stub("self-write-digest.py", stdout=stdout)
                sb.assert_exit_2(sb.run())

    def test_ac2_the_self_write_digest_input_is_built_from_the_change_set_and_the_policy(self):
        sb = self.sandbox()
        change_set = [
            observed_entry(sb.repo, IMPL),
            {"path": NEW, "kind": "created", "blob_id": "a" * 40, "mode": "100644", "file_type": "file"},
        ]
        sb.compare(change_set=change_set)
        sb.document["write_policy"] = {"targets": [{"path": IMPL, "action": "replace_own"}]}
        sb.document["allowed_write_roots"] = ["feature-docs/example/"]
        sb.run_ok()
        (call,) = sb.calls_of("self-write-digest.py")
        self.assertEqual(len(call["argv"]), 1)
        document = json.loads(call["files"][call["argv"][0]])
        self.assertEqual(
            document,
            {
                "operation": "identify_and_substitute",
                "dispatch_digest_source": sb.document["dispatch_digest_source"],
                "current_digest_source": sb.document["current_digest_source"],
                "observed_changes": [
                    {"path": IMPL, "kind": "modified"},
                    {"path": NEW, "kind": "created"},
                ],
                "write_policy": sb.document["write_policy"],
                "allowed_write_roots": ["feature-docs/example/"],
            },
        )
        self.assertEqual(call["executable"], sys.executable)
        # The document lives in the private directory, outside the worktree.
        self.assertEqual(Path(call["argv"][0]).parent.parent, sb.tmpbase)
        self.assertFalse(Path(call["argv"][0]).exists())

    def test_ac2_later_siblings_are_not_run_after_each_stop(self):
        stops = {
            "scope_violation": lambda sb: sb.compare(violations=[{"path": SPEC, "reason": "r", "removal": "none"}]),
            "head_moved": lambda sb: sb.compare(head_moved=True),
            "self_write_digest": lambda sb: sb.self_write(exit_code=2),
            "input_digest": lambda sb: sb.document.update(input_digest="sha256:" + "9" * 64),
        }
        for label, arrange in stops.items():
            with self.subTest(label):
                sb = self.sandbox()
                sb.document["validator_args"] = {"kind": "phase-state"}
                sb.post_return([IMPL])
                arrange(sb)
                value = sb.run_ok()
                self.assertIsNone(value["phase_state_write"])
                self.assertNotIn("validate-worker-output.py", sb.call_names())
                self.assertNotIn("artifact-digest.py", sb.call_names())


# ---------------------------------------------------------------------------
# AC-3: the validator step
# ---------------------------------------------------------------------------


class TestAC3ValidatorStep(SandboxCase):
    def errors(self, *codes):
        return json.dumps(
            {
                "kind": "worker-result",
                "worker": "implementation-planner",
                "errors": [{"code": code, "message": f"{code} message"} for code in codes],
            },
            indent=2,
            sort_keys=True,
        ) + "\n"

    def test_ac3_null_validator_args_run_no_validator(self):
        sb = self.sandbox()
        sb.document["validator_args"] = None
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNone(value["validator_failure"])
        self.assertNotIn("validate-worker-output.py", sb.call_names())

    def test_ac3_the_validator_receives_every_entry_and_the_substituted_digest_source(self):
        sb = self.sandbox()
        substituted = digest_source(DIGEST_IMPL_BEFORE)
        sb.self_write(source=substituted)
        sb.document["validator_args"] = {
            "kind": "worker-result",
            "worker": "implementation-planner",
            "input": "/somewhere/worker-output.json",
            "feature-dir": "feature-docs/example",
            "dry-run-apply": True,
        }
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNone(value["validator_failure"])
        (call,) = sb.calls_of("validate-worker-output.py")
        argv = call["argv"]
        for expected in (
            "--kind=worker-result",
            "--worker=implementation-planner",
            "--input=/somewhere/worker-output.json",
            "--feature-dir=feature-docs/example",
            "--dry-run-apply",
        ):
            self.assertIn(expected, argv)
        digest_arguments = [a for a in argv if a.startswith("--digest-source")]
        self.assertEqual(len(digest_arguments), 1)
        self.assertEqual(len(argv), 6)
        path = digest_arguments[0].split("=", 1)[1]
        self.assertTrue(digest_arguments[0].startswith("--digest-source="))
        self.assertEqual(json.loads(call["files"][digest_arguments[0]]), substituted)
        # The file lives in the private directory and is gone afterwards.
        self.assertEqual(Path(path).parent.parent, sb.tmpbase)
        self.assertFalse(Path(path).exists())
        self.assertEqual(call["cwd"], str(sb.repo))
        self.assertEqual(call["executable"], sys.executable)
        self.assertEqual(call["dont_write_bytecode"], 1)

    def test_ac3_the_digest_source_file_holds_the_substituted_source_not_the_current_one(self):
        sb = self.sandbox()
        sb.document["validator_args"] = {"kind": "phase-state"}
        sb.run_ok()
        (call,) = sb.calls_of("validate-worker-output.py")
        (argument,) = [a for a in call["argv"] if a.startswith("--digest-source=")]
        written = json.loads(call["files"][argument])
        self.assertEqual(written, digest_source(DIGEST_IMPL_BEFORE))
        self.assertNotEqual(written, sb.document["current_digest_source"])

    def test_ac3_a_value_beginning_with_a_dash_stays_a_value(self):
        sb = self.sandbox()
        sb.document["validator_args"] = {"input": "-odd.json"}
        sb.run_ok()
        (call,) = sb.calls_of("validate-worker-output.py")
        self.assertIn("--input=-odd.json", call["argv"])

    def test_ac3_an_empty_option_object_still_runs_the_validator(self):
        sb = self.sandbox()
        sb.document["validator_args"] = {}
        sb.run_ok()
        (call,) = sb.calls_of("validate-worker-output.py")
        self.assertEqual(len(call["argv"]), 1)
        self.assertTrue(call["argv"][0].startswith("--digest-source="))

    def test_ac3_non_stale_errors_leave_the_verdict_ok_and_fill_validator_failure(self):
        sb = self.sandbox()
        sb.stub("validate-worker-output.py", exit=1, stdout=self.errors("syntax", "stale-workflow-blob"))
        sb.document["validator_args"] = {"kind": "worker-result"}
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(
            value["validator_failure"],
            {
                "exit_code": 1,
                "errors": [
                    {"code": "syntax", "message": "syntax message"},
                    {"code": "stale-workflow-blob", "message": "stale-workflow-blob message"},
                ],
            },
        )
        self.assertIsNone(value["phase_state_write"])

    def test_ac3_a_validator_exit_2_leaves_the_verdict_ok_and_fills_validator_failure(self):
        sb = self.sandbox()
        sb.stub("validate-worker-output.py", exit=2, stderr="execution error: PyYAML is required")
        sb.document["validator_args"] = {"kind": "worker-result"}
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["validator_failure"], {"exit_code": 2, "errors": []})
        self.assertIsNone(value["phase_state_write"])

    def test_ac3_the_later_steps_still_run_after_a_validator_failure(self):
        sb = self.sandbox()
        sb.stub("validate-worker-output.py", exit=1, stdout=self.errors("syntax"))
        sb.document["validator_args"] = {"kind": "worker-result"}
        sb.post_return([IMPL])
        sb.stub("artifact-digest.py", stdout=json.dumps([{"path": IMPL, "sha256": file_digest(sb.repo / IMPL)}]) + "\n")
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(
            sb.call_names(),
            ["scope-verify.py", "self-write-digest.py", "validate-worker-output.py", "artifact-digest.py"],
        )
        self.assertIsNone(value["artifact_validation_failure"])

    def test_ac3_a_stale_input_digest_error_gives_stale(self):
        sb = self.sandbox()
        sb.stub(
            "validate-worker-output.py",
            exit=1,
            stdout=self.errors("syntax", "stale-input-digest"),
        )
        sb.document["validator_args"] = {"kind": "worker-result"}
        sb.post_return([IMPL])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["validator_stale_input_digest"])
        self.assertIsNone(value["validator_failure"])
        self.assertIsNone(value["phase_state_write"])
        self.assertNotIn("artifact-digest.py", sb.call_names())

    def test_ac3_a_validator_result_that_cannot_be_read_exits_2(self):
        sb = self.sandbox()
        sb.document["validator_args"] = {"kind": "worker-result"}
        for label, config in (
            ("exit 1 without json", {"exit": 1, "stdout": "boom\n"}),
            ("exit 1 without errors", {"exit": 1, "stdout": json.dumps({"kind": "x"}) + "\n"}),
            ("exit 1 errors not a list", {"exit": 1, "stdout": json.dumps({"errors": "x"}) + "\n"}),
            ("exit 1 empty errors", {"exit": 1, "stdout": json.dumps({"errors": []}) + "\n"}),
            ("exit 3", {"exit": 3}),
        ):
            with self.subTest(label):
                sb.stub("validate-worker-output.py", **config)
                sb.assert_exit_2(sb.run())

    def test_ac3_the_real_validator_accepting_a_document_leaves_no_failure(self):
        sb = self.sandbox()
        sb.real("validate-worker-output.py")
        sb.document["validator_args"] = {
            "kind": "phase-state",
            "worker": "implementation-planner",
            "input": str(VALID_PHASE_STATE),
        }
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNone(value["validator_failure"])

    def test_ac3_the_real_validator_rejecting_a_document_fills_validator_failure(self):
        sb = self.sandbox()
        sb.real("validate-worker-output.py")
        bad = sb.docs / "bad-phase-state.json"
        sb.write_json(bad, {"schema_version": 1})
        sb.document["validator_args"] = {
            "kind": "phase-state",
            "worker": "implementation-planner",
            "input": str(bad),
        }
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        failure = value["validator_failure"]
        self.assertEqual(failure["exit_code"], 1)
        self.assertTrue(failure["errors"])
        self.assertTrue(all("code" in error for error in failure["errors"]))
        self.assertIsNone(value["phase_state_write"])

    def test_ac3_the_real_validator_failing_to_run_fills_validator_failure_with_exit_2(self):
        sb = self.sandbox()
        sb.real("validate-worker-output.py")
        sb.document["validator_args"] = {
            "kind": "phase-state",
            "worker": "implementation-planner",
            "input": str(sb.docs / "no-such-input.json"),
        }
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["validator_failure"], {"exit_code": 2, "errors": []})

    def test_ac3_the_real_validator_flags_a_stale_digest_through_dry_run_apply(self):
        # The fixture patch was built against another digest_source than the
        # one this script hands the validator, so the real validator reports
        # `stale-input-digest`; the script turns that into `stale`.
        fixture = REPO_ROOT / "em-workflow" / "references" / "fixtures" / "workflow-patch" / (
            "replace_planning/invalid-stale-input-digest"
        )
        sb = self.sandbox()
        sb.real("validate-worker-output.py")
        sb.document["validator_args"] = {
            "kind": "workflow-patch",
            "worker": "implementation-planner",
            "input": str(fixture / "input.json"),
            "workflow": str(fixture / "workflow.json"),
            "dry-run-apply": True,
        }
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["validator_stale_input_digest"])
        self.assertIsNone(value["validator_failure"])
        self.assertIsNone(value["phase_state_write"])


# ---------------------------------------------------------------------------
# AC-4: layer 5
# ---------------------------------------------------------------------------


class TestAC4LayerFive(SandboxCase):
    def digests(self, *paths):
        """Digest values that no file holds: for results the script rejects."""
        return json.dumps([{"path": p, "sha256": DIGEST_IMPL_AFTER} for p in paths]) + "\n"

    def held_digests(self, sb, *paths):
        """The real digest of each file: a recorded sha256 must equal the
        digest of the bytes that the return-time recheck reads."""
        return json.dumps([{"path": p, "sha256": file_digest(sb.repo / p)} for p in paths]) + "\n"

    def test_ac4_empty_written_artifacts_run_no_calculation(self):
        sb = self.sandbox()
        sb.post_return([])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertNotIn("artifact-digest.py", sb.call_names())

    def test_ac4_the_calculation_runs_once_from_the_worktree_over_every_path_in_order(self):
        sb = self.sandbox()
        sb.write(NEW, "new\n")
        sb.post_return([NEW, IMPL, {"path": SPEC, "sha256": "ignored", "note": "x"}])
        sb.stub("artifact-digest.py", stdout=self.held_digests(sb, NEW, IMPL, SPEC))
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        (call,) = sb.calls_of("artifact-digest.py")
        self.assertEqual(call["argv"], [NEW, IMPL, SPEC])
        self.assertEqual(call["cwd"], str(sb.repo))
        self.assertEqual(call["executable"], sys.executable)
        self.assertEqual(call["dont_write_bytecode"], 1)

    def test_ac4_a_missing_path_fills_the_failure_and_leaves_phase_state_write_null(self):
        sb = self.sandbox()
        sb.real("artifact-digest.py")
        sb.post_return([IMPL, GONE])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": 1, "items": [{"path": GONE, "reason": "missing"}]},
        )
        self.assertIsNone(value["phase_state_write"])

    def test_ac4_a_directory_and_a_symlink_are_not_regular_files(self):
        sb = self.sandbox()
        sb.real("artifact-digest.py")
        (sb.repo / "feature-docs" / "example" / "LINK.md").symlink_to("IMPLEMENTATION.md")
        link = "feature-docs/example/LINK.md"
        directory = "feature-docs/example"
        sb.post_return([directory, IMPL, link])
        value = sb.run_ok()
        self.assertEqual(
            value["artifact_validation_failure"],
            {
                "exit_code": 1,
                "items": [
                    {"path": directory, "reason": "not_a_regular_file"},
                    {"path": link, "reason": "not_a_regular_file"},
                ],
            },
        )
        self.assertIsNone(value["phase_state_write"])

    @unittest.skipIf(os.geteuid() == 0, "root reads a file whatever its permission bits")
    def test_ac4_an_unreadable_file_is_reported_as_unreadable(self):
        sb = self.sandbox()
        sb.real("artifact-digest.py")
        path = sb.write(NEW, "secret\n")
        path.chmod(0)
        self.addCleanup(path.chmod, 0o644)
        sb.post_return([NEW])
        value = sb.run_ok()
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": 1, "items": [{"path": NEW, "reason": "unreadable"}]},
        )
        self.assertIsNone(value["phase_state_write"])

    def test_ac4_an_artifact_digest_exit_2_fills_the_failure_with_the_exit_code_alone(self):
        sb = self.sandbox()
        sb.stub("artifact-digest.py", exit=2, stderr="usage")
        sb.post_return([IMPL])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["artifact_validation_failure"], {"exit_code": 2, "items": []})
        self.assertIsNone(value["phase_state_write"])

    def test_ac4_a_path_the_quoting_rule_keeps_out_of_a_command_is_a_failure_of_its_own(self):
        for label, bad in (
            ("single quote", "feature-docs/example/it's.md"),
            ("line feed", "feature-docs/example/a\nb.md"),
            ("carriage return", "feature-docs/example/a\rb.md"),
            ("NUL", "feature-docs/example/a\u0000b.md"),
        ):
            with self.subTest(label):
                sb = self.sandbox()
                sb.post_return([IMPL, bad])
                sb.stub("artifact-digest.py", stdout=self.held_digests(sb, IMPL))
                value = sb.run_ok()
                self.assertEqual(value["verdict"], "ok")
                self.assertEqual(
                    value["artifact_validation_failure"],
                    {"exit_code": 0, "items": [{"path": bad, "reason": "unsafe_path"}]},
                )
                self.assertIsNone(value["phase_state_write"])
                (call,) = sb.calls_of("artifact-digest.py")
                self.assertEqual(call["argv"], [IMPL])
                for recorded in sb.calls():
                    for argument in recorded["argv"]:
                        self.assertNotIn(bad, argument)

    def test_ac4_an_unsafe_path_in_object_form_is_kept_out_too(self):
        sb = self.sandbox()
        bad = "feature-docs/example/it's.md"
        sb.post_return([{"path": bad, "sha256": "x"}, IMPL])
        sb.stub("artifact-digest.py", stdout=self.held_digests(sb, IMPL))
        value = sb.run_ok()
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": 0, "items": [{"path": bad, "reason": "unsafe_path"}]},
        )
        (call,) = sb.calls_of("artifact-digest.py")
        self.assertEqual(call["argv"], [IMPL])

    def test_ac4_when_every_path_is_unsafe_no_command_runs(self):
        sb = self.sandbox()
        bad = "it's.md"
        sb.post_return([bad])
        value = sb.run_ok()
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": None, "items": [{"path": bad, "reason": "unsafe_path"}]},
        )
        self.assertNotIn("artifact-digest.py", sb.call_names())

    def test_ac4_failures_of_the_calculation_and_of_the_quoting_rule_are_listed_in_path_order(self):
        sb = self.sandbox()
        sb.real("artifact-digest.py")
        bad = "feature-docs/example/it's.md"
        sb.post_return([GONE, bad, IMPL])
        value = sb.run_ok()
        self.assertEqual(
            value["artifact_validation_failure"],
            {
                "exit_code": 1,
                "items": [
                    {"path": GONE, "reason": "missing"},
                    {"path": bad, "reason": "unsafe_path"},
                ],
            },
        )

    def test_ac4_a_result_that_does_not_match_the_arguments_exits_2(self):
        sb = self.sandbox()
        sb.post_return([IMPL, SPEC])
        for label, stdout in (
            ("not json", "oops\n"),
            ("not a list", "{}\n"),
            ("too short", self.digests(IMPL)),
            ("wrong path", self.digests(IMPL, NEW)),
            ("element not an object", json.dumps([1, 2]) + "\n"),
            ("no digest and no error", json.dumps([{"path": IMPL}, {"path": SPEC}]) + "\n"),
        ):
            with self.subTest(label):
                sb.stub("artifact-digest.py", stdout=stdout)
                sb.assert_exit_2(sb.run())

    def test_ac4_a_malformed_written_artifacts_member_exits_2(self):
        sb = self.sandbox()
        for label, value in (
            ("number", [5]),
            ("object without path", [{"sha256": "x"}]),
            ("object with a non-string path", [{"path": 5}]),
            ("null", [None]),
            ("not a list", "feature-docs/example/IMPLEMENTATION.md"),
        ):
            with self.subTest(label):
                sb.post_return(value)
                sb.assert_exit_2(sb.run())

    def test_ac4_an_unreadable_post_return_document_exits_2(self):
        sb = self.sandbox()
        (sb.docs / "post-return.json").write_text("not json", encoding="utf-8")
        sb.assert_exit_2(sb.run())

    def test_ac4_a_failure_of_layer_5_does_not_stop_the_recheck(self):
        sb = self.sandbox()
        sb.write(IMPL, "plan v1\n")
        sb.compare(change_set=[observed_entry(sb.repo, IMPL)])
        sb.self_write([IMPL])
        sb.post_return([IMPL, GONE])
        sb.stub(
            "artifact-digest.py",
            exit=1,
            stdout=json.dumps(
                [
                    {"path": IMPL, "sha256": file_digest(sb.repo / IMPL)},
                    {"path": GONE, "sha256": None, "error": "missing"},
                ]
            )
            + "\n",
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["self_write_set"], [IMPL])
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": 1, "items": [{"path": GONE, "reason": "missing"}]},
        )
        self.assertIsNone(value["phase_state_write"])


# ---------------------------------------------------------------------------
# AC-5: the return-time recheck
# ---------------------------------------------------------------------------


class TestAC5ReturnTimeRecheck(SandboxCase):
    def recheck_sandbox(self, after=()):
        """The worker has written IMPL; compare saw it; the stand-in compare
        then performs `after` (the change in the window)."""
        sb = self.sandbox()
        sb.write(IMPL, "plan v1\n")
        sb.compare(change_set=[observed_entry(sb.repo, IMPL)], after=list(after))
        sb.self_write([IMPL])
        return sb

    def test_ac5_an_unchanged_self_write_path_passes(self):
        sb = self.recheck_sandbox()
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["self_write_set"], [IMPL])
        self.assertEqual(value["stale_reasons"], [])

    def test_ac5_a_new_modification_time_alone_is_not_a_change(self):
        sb = self.recheck_sandbox()
        os.utime(sb.repo / IMPL, (1_000_000_000, 1_000_000_000))
        self.assertEqual(sb.run_ok()["verdict"], "ok")

    def test_ac5_a_content_change_after_compare_gives_stale(self):
        sb = self.recheck_sandbox()
        sb.compare(
            change_set=[observed_entry(sb.repo, IMPL)],
            after=[{"op": "write", "path": str(sb.repo / IMPL), "text": "plan v2\n"}],
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])
        self.assertEqual(value["self_write_set"], [IMPL])
        self.assertIsNone(value["phase_state_write"])

    def test_ac5_a_mode_change_after_compare_gives_stale(self):
        sb = self.recheck_sandbox()
        sb.compare(
            change_set=[observed_entry(sb.repo, IMPL)],
            after=[{"op": "chmod", "path": str(sb.repo / IMPL), "mode": 0o755}],
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])

    def test_ac5_a_mode_recorded_as_executable_is_matched(self):
        sb = self.sandbox()
        path = sb.write(IMPL, "plan v1\n")
        path.chmod(0o755)
        sb.compare(change_set=[observed_entry(sb.repo, IMPL)])
        sb.self_write([IMPL])
        self.assertEqual(observed_entry(sb.repo, IMPL)["mode"], "100755")
        self.assertEqual(sb.run_ok()["verdict"], "ok")

    def test_ac5_a_change_of_file_type_after_compare_gives_stale(self):
        sb = self.recheck_sandbox()
        sb.compare(
            change_set=[observed_entry(sb.repo, IMPL)],
            after=[{"op": "symlink", "path": str(sb.repo / IMPL), "target": "SPEC.md"}],
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])

    def test_ac5_a_removal_after_compare_gives_stale(self):
        sb = self.recheck_sandbox()
        sb.compare(
            change_set=[observed_entry(sb.repo, IMPL)],
            after=[{"op": "remove", "path": str(sb.repo / IMPL)}],
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])

    def test_ac5_a_symlink_is_compared_by_its_link_text_and_never_followed(self):
        sb = self.sandbox()
        (sb.repo / IMPL).unlink()
        (sb.repo / IMPL).symlink_to("SPEC.md")
        entry = observed_entry(sb.repo, IMPL)
        self.assertEqual(entry["file_type"], "symlink")
        self.assertEqual(entry["blob_id"], git_blob_id(b"SPEC.md"))
        sb.compare(change_set=[entry])
        sb.self_write([IMPL])
        self.assertEqual(sb.run_ok()["verdict"], "ok")
        sb.compare(
            change_set=[entry],
            after=[{"op": "symlink", "path": str(sb.repo / IMPL), "target": "OTHER.md"}],
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])

    def test_ac5_a_self_write_path_missing_from_the_change_set_gives_stale(self):
        sb = self.sandbox()
        sb.compare(change_set=[observed_entry(sb.repo, SPEC)])
        sb.self_write([IMPL])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_cannot_run"])
        self.assertEqual(value["self_write_set"], [IMPL])
        self.assertIsNone(value["phase_state_write"])

    @unittest.skipIf(os.geteuid() == 0, "root reads a file whatever its permission bits")
    def test_ac5_an_unreadable_self_write_path_gives_stale(self):
        sb = self.recheck_sandbox()
        path = sb.repo / IMPL
        path.chmod(0)
        self.addCleanup(path.chmod, 0o644)
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_cannot_run"])

    def test_ac5_a_symlink_at_a_parent_segment_is_never_followed(self):
        sb = self.recheck_sandbox()
        elsewhere = sb.repo / "elsewhere"
        (sb.repo / "feature-docs" / "example").rename(elsewhere)
        (sb.repo / "feature-docs" / "example").symlink_to(elsewhere)
        # Followed, the path would read exactly as compare recorded it.
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_cannot_run"])

    def test_ac5_an_empty_self_write_set_passes_without_reading_anything(self):
        sb = self.sandbox()
        sb.compare(change_set=[observed_entry(sb.repo, IMPL)])
        sb.self_write([])
        (sb.repo / IMPL).unlink()
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["self_write_set"], [])

    def test_ac5_the_recheck_follows_the_layer_5_calculation(self):
        sb = self.recheck_sandbox()
        sb.compare(
            change_set=[observed_entry(sb.repo, IMPL)],
            after=[{"op": "write", "path": str(sb.repo / IMPL), "text": "plan v2\n"}],
        )
        sb.post_return([IMPL])
        sb.stub("artifact-digest.py", stdout=json.dumps([{"path": IMPL, "sha256": DIGEST_IMPL_AFTER}]) + "\n")
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(sb.call_names(), ["scope-verify.py", "self-write-digest.py", "artifact-digest.py"])

    def test_ac5_a_recheck_that_goes_stale_leaves_the_failures_found_before_it(self):
        sb = self.recheck_sandbox()
        sb.compare(
            change_set=[observed_entry(sb.repo, IMPL)],
            after=[{"op": "write", "path": str(sb.repo / IMPL), "text": "plan v2\n"}],
        )
        sb.post_return([IMPL, GONE])
        sb.stub(
            "artifact-digest.py",
            exit=1,
            stdout=json.dumps(
                [
                    {"path": IMPL, "sha256": DIGEST_IMPL_AFTER},
                    {"path": GONE, "sha256": None, "error": "missing"},
                ]
            )
            + "\n",
        )
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])
        self.assertEqual(
            value["artifact_validation_failure"],
            {"exit_code": 1, "items": [{"path": GONE, "reason": "missing"}]},
        )
        self.assertIsNone(value["phase_state_write"])

    def test_ac5_a_different_recorded_blob_id_for_the_same_bytes_is_a_mismatch(self):
        sb = self.recheck_sandbox()
        # A different blob id recorded for the same bytes is a mismatch.
        entry = observed_entry(sb.repo, IMPL)
        entry["blob_id"] = "0" * 40
        sb.compare(change_set=[entry])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["recheck_mismatch"])


# ---------------------------------------------------------------------------
# AC-6: the records of an accepted return
# ---------------------------------------------------------------------------


class TestAC6AcceptedReturn(SandboxCase):
    def accepted_sandbox(self, written=None):
        """IMPL modified and NEW created by the worker; the real
        self-write-digest and artifact-digest run."""
        sb = self.sandbox()
        sb.write(IMPL, "plan v1\n")
        sb.write(NEW, "new document\n")
        sb.compare(
            change_set=[
                observed_entry(sb.repo, IMPL, "modified"),
                observed_entry(sb.repo, NEW, "created"),
            ]
        )
        sb.real("self-write-digest.py")
        sb.real("artifact-digest.py")
        sb.document["current_digest_source"] = digest_source(DIGEST_IMPL_AFTER, with_new=True)
        sb.post_return([NEW, IMPL] if written is None else written)
        return sb

    def test_ac6_artifact_records_follow_written_artifacts_then_the_worker_run_record(self):
        sb = self.accepted_sandbox()
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(value["self_write_set"], [IMPL, NEW])
        self.assertIsNone(value["validator_failure"])
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertEqual(
            value["phase_state_write"],
            [
                {
                    "kind": "artifact",
                    "entry": {
                        "path": NEW,
                        "sha256": file_digest(sb.repo / NEW),
                        "produced_by": REQUEST_ID,
                    },
                },
                {
                    "kind": "artifact",
                    "entry": {
                        "path": IMPL,
                        "sha256": file_digest(sb.repo / IMPL),
                        "produced_by": REQUEST_ID,
                    },
                },
                {
                    "kind": "worker_run",
                    "entry": {**sb.document["worker_run"], "self_write_set": [IMPL, NEW]},
                },
            ],
        )

    def test_ac6_the_sha256_is_the_calculation_result_never_a_value_the_worker_wrote(self):
        sb = self.accepted_sandbox(
            written=[{"path": NEW, "sha256": "sha256:" + "f" * 64}, {"path": IMPL, "sha256": "sha256:" + "e" * 64}]
        )
        value = sb.run_ok()
        digests = [r["entry"]["sha256"] for r in value["phase_state_write"] if r["kind"] == "artifact"]
        self.assertEqual(digests, [file_digest(sb.repo / NEW), file_digest(sb.repo / IMPL)])

    def test_ac6_empty_written_artifacts_hold_only_the_worker_run_record(self):
        sb = self.accepted_sandbox(written=[])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(
            value["phase_state_write"],
            [
                {
                    "kind": "worker_run",
                    "entry": {**sb.document["worker_run"], "self_write_set": [IMPL, NEW]},
                }
            ],
        )

    def test_ac6_an_empty_self_write_set_is_recorded_as_an_empty_list(self):
        sb = self.sandbox()
        value = sb.run_ok()
        self.assertEqual(
            value["phase_state_write"],
            [{"kind": "worker_run", "entry": {**sb.document["worker_run"], "self_write_set": []}}],
        )

    def test_ac6_the_returned_status_of_the_worker_run_is_carried_unchanged(self):
        sb = self.accepted_sandbox(written=[])
        for status in ("completed", "needs_user_input", "blocked", "failed"):
            with self.subTest(status):
                sb.document["worker_run"]["status"] = status
                value = sb.run_ok()
                self.assertEqual(value["phase_state_write"][-1]["entry"]["status"], status)

    def test_ac6_a_self_write_set_already_in_the_worker_run_is_replaced(self):
        sb = self.accepted_sandbox(written=[])
        sb.document["worker_run"]["self_write_set"] = ["stale/entry.md"]
        value = sb.run_ok()
        self.assertEqual(value["phase_state_write"][-1]["entry"]["self_write_set"], [IMPL, NEW])

    def test_ac6_the_input_document_is_not_changed_by_the_run(self):
        sb = self.accepted_sandbox()
        sb.run_ok()
        self.assertEqual(
            json.loads((sb.docs / "input.json").read_text(encoding="utf-8")), sb.document
        )

    def test_ac6_a_failure_field_or_a_stop_leaves_phase_state_write_null(self):
        sb = self.accepted_sandbox()
        sb.post_return([NEW, GONE])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNotNone(value["artifact_validation_failure"])
        self.assertIsNone(value["phase_state_write"])

    def test_ac6_every_record_is_accepted_by_phase_state_upsert(self):
        sb = self.accepted_sandbox()
        value = sb.run_ok()
        state_root = sb.root / "state-root"
        state_dir = state_root / "feature-docs" / "example" / "phase-state"
        state_dir.mkdir(parents=True)
        state_file = state_dir / "create-plan.yaml"
        state = json.loads(VALID_PHASE_STATE.read_text(encoding="utf-8"))
        state["worker_runs"] = [
            {
                "request_id": REQUEST_ID,
                "status": "dispatched",
                "input_digest": sb.document["input_digest"],
                "output_digest": None,
            }
        ]
        state["active_request_id"] = REQUEST_ID
        state["status"] = "dispatching"
        state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        for number, record in enumerate(value["phase_state_write"]):
            with self.subTest(record=number, kind=record["kind"]):
                record_file = sb.docs / f"record-{number}.json"
                sb.write_json(record_file, record)
                completed = subprocess.run(
                    [
                        sys.executable,
                        str(PHASE_STATE_SCRIPT),
                        "upsert",
                        "--file",
                        str(state_file),
                        "--record",
                        str(record_file),
                    ],
                    cwd=sb.root,
                    env=sb.environment(),
                    capture_output=True,
                    text=True,
                    stdin=subprocess.DEVNULL,
                )
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                self.assertEqual(json.loads(completed.stdout), {"result": "written"})
        # The records are idempotent: applying them again changes nothing.
        for number in range(len(value["phase_state_write"])):
            completed = subprocess.run(
                [
                    sys.executable,
                    str(PHASE_STATE_SCRIPT),
                    "upsert",
                    "--file",
                    str(state_file),
                    "--record",
                    str(sb.docs / f"record-{number}.json"),
                ],
                cwd=sb.root,
                env=sb.environment(),
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
            )
            self.assertEqual(json.loads(completed.stdout), {"result": "noop"})

    def test_ac6_the_record_for_empty_written_artifacts_is_accepted_by_phase_state_upsert(self):
        sb = self.accepted_sandbox(written=[])
        value = sb.run_ok()
        state_dir = sb.root / "state-root" / "feature-docs" / "example" / "phase-state"
        state_dir.mkdir(parents=True)
        state_file = state_dir / "create-plan.yaml"
        state = json.loads(VALID_PHASE_STATE.read_text(encoding="utf-8"))
        state["worker_runs"] = [
            {
                "request_id": REQUEST_ID,
                "status": "dispatched",
                "input_digest": sb.document["input_digest"],
                "output_digest": None,
            }
        ]
        state["active_request_id"] = REQUEST_ID
        state["status"] = "dispatching"
        state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        (record,) = value["phase_state_write"]
        record_file = sb.docs / "record.json"
        sb.write_json(record_file, record)
        completed = subprocess.run(
            [sys.executable, str(PHASE_STATE_SCRIPT), "upsert", "--file", str(state_file), "--record", str(record_file)],
            cwd=sb.root,
            env=sb.environment(),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(json.loads(completed.stdout), {"result": "written"})


# ---------------------------------------------------------------------------
# AC-7: no trace in the worktree
# ---------------------------------------------------------------------------


class TestAC7NoTrace(SandboxCase):
    def prepare(self, sb):
        """A worktree as it stands after a worker returned: a modified
        tracked file, a new untracked file, and an index whose stat data is
        stale (so that a refreshing `git status` would rewrite it)."""
        sb.write(IMPL, "plan v1\n")
        sb.write(NEW, "new document\n")
        os.utime(sb.repo / SPEC, (1_000_000_000, 1_000_000_000))
        sb.compare(
            change_set=[
                observed_entry(sb.repo, IMPL, "modified"),
                observed_entry(sb.repo, NEW, "created"),
            ]
        )
        sb.real("self-write-digest.py")
        sb.real("artifact-digest.py")
        sb.document["current_digest_source"] = digest_source(DIGEST_IMPL_AFTER, with_new=True)
        sb.post_return([NEW, IMPL])

    def assert_untouched(self, sb, arrange, expect_exit_2=False, env=None):
        self.prepare(sb)
        arrange(sb)
        before = tree_state(sb.repo)
        index_before = (sb.repo / ".git" / "index").read_bytes()
        completed = sb.run(env=env)
        if expect_exit_2:
            sb.assert_exit_2(completed)
        else:
            sb.result(completed)
        self.assertEqual(tree_state(sb.repo), before)
        self.assertEqual((sb.repo / ".git" / "index").read_bytes(), index_before)
        sb.assert_private_directory_gone()
        return completed

    def test_ac7_an_accepted_return_leaves_the_worktree_the_index_and_the_refs_unchanged(self):
        sb = self.sandbox()
        completed = self.assert_untouched(sb, lambda sb: None)
        value = json.loads(completed.stdout)
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(value["self_write_set"], [IMPL, NEW])
        self.assertEqual(len(value["phase_state_write"]), 3)

    def test_ac7_every_other_outcome_leaves_no_trace_either(self):
        def failing_validator(sb):
            sb.stub(
                "validate-worker-output.py",
                exit=1,
                stdout=json.dumps({"errors": [{"code": "syntax", "message": "m"}]}),
            )
            sb.document["validator_args"] = {"kind": "worker-result"}

        def artifact_failure(sb):
            sb.post_return([NEW, GONE])

        outcomes = {
            "scope_violation": lambda sb: sb.compare(
                violations=[{"path": SPEC, "reason": "r", "removal": "tracked"}]
            ),
            "head_moved": lambda sb: sb.compare(head_moved=True),
            "self-write-digest exit 2": lambda sb: sb.self_write(exit_code=2),
            "input_digest mismatch": lambda sb: sb.document.update(input_digest="sha256:" + "9" * 64),
            "validator failure": failing_validator,
            "artifact failure": artifact_failure,
        }
        for label, arrange in outcomes.items():
            with self.subTest(label):
                self.assert_untouched(self.sandbox(), arrange)

    def test_ac7_the_exit_2_outcomes_leave_no_trace(self):
        def compare_exit_2(sb):
            sb.compare(exit_code=2, stdout="")

        def garbage_self_write(sb):
            sb.stub("self-write-digest.py", stdout="garbage\n")

        def bad_post_return(sb):
            (sb.docs / "post-return.json").write_text("not json", encoding="utf-8")

        def missing_sibling(sb):
            (sb.scripts / "artifact-digest.py").unlink()

        for label, arrange in {
            "compare exit 2": compare_exit_2,
            "unreadable self-write-digest result": garbage_self_write,
            "unreadable post-return document": bad_post_return,
            "missing sibling": missing_sibling,
        }.items():
            with self.subTest(label):
                self.assert_untouched(self.sandbox(), arrange, expect_exit_2=True)

    def test_ac7_a_recheck_stop_leaves_no_private_directory(self):
        sb = self.sandbox()
        sb.write(IMPL, "plan v1\n")
        sb.compare(
            change_set=[observed_entry(sb.repo, IMPL)],
            after=[{"op": "write", "path": str(sb.repo / IMPL), "text": "plan v2\n"}],
        )
        sb.self_write([IMPL])
        self.assertEqual(sb.run_ok()["verdict"], "stale")
        sb.assert_private_directory_gone()

    def test_ac7_invalid_input_and_usage_errors_leave_no_trace(self):
        sb = self.sandbox()
        before = tree_state(sb.repo)
        sb.assert_exit_2(sb.run(arguments=[]))
        sb.assert_exit_2(sb.run(raw=b"not json"))
        self.assertEqual(tree_state(sb.repo), before)
        sb.assert_private_directory_gone()

    def test_ac7_a_temporary_directory_inside_the_worktree_is_refused_before_anything_is_written(self):
        sb = self.sandbox()
        before = tree_state(sb.repo)
        completed = sb.run(env=sb.environment(TMPDIR=str(sb.repo)))
        sb.assert_exit_2(completed)
        self.assertEqual(tree_state(sb.repo), before)
        self.assertEqual(sb.calls(), [])
        inner = sb.repo / "feature-docs"
        completed = sb.run(env=sb.environment(TMPDIR=str(inner)))
        sb.assert_exit_2(completed)
        self.assertEqual(tree_state(sb.repo), before)

    def test_ac7_the_private_directory_is_closed_to_other_users(self):
        sb = self.sandbox()
        sb.run_ok()
        (call,) = sb.calls_of("self-write-digest.py")
        self.assertEqual(call["parent_modes"][call["argv"][0]], 0o700)

    def test_ac7_the_scripts_directory_gains_no_bytecode(self):
        sb = self.sandbox()
        sb.real("validate-worker-output.py")
        sb.real("self-write-digest.py")
        sb.real("artifact-digest.py")
        sb.document["validator_args"] = {
            "kind": "phase-state",
            "worker": "implementation-planner",
            "input": str(VALID_PHASE_STATE),
        }
        sb.post_return([IMPL])
        before = sorted(str(p) for p in SCRIPTS_DIR.rglob("*") if "__pycache__" in p.parts)
        sb.run_ok()
        after = sorted(str(p) for p in SCRIPTS_DIR.rglob("*") if "__pycache__" in p.parts)
        self.assertEqual(after, before)
        self.assertEqual(list(sb.scripts.rglob("__pycache__")), [])


# ---------------------------------------------------------------------------
# The real scope-verify.py beside worker-return.py
# ---------------------------------------------------------------------------


@unittest.skipUnless(
    REAL_PAIR_READY,
    "em-workflow/scripts/scope-verify.py is absent from this tree (task0001 is not integrated) "
    "or does not report `rollback` (task0015 is not integrated) or `binding_changed` "
    "(git-binding-change-stop task0001 is not integrated) yet; "
    "the real pair runs in the integrated tree",
)
class TestRealPair(SandboxCase):
    def pair(self, before_snapshot=None):
        """A repository, the real snapshot, a permitted write and the input
        document for the real worker-return.py in its own directory.
        `before_snapshot(sb)` runs after the sandbox exists and before the
        snapshot is taken."""
        sb = self.sandbox()
        if before_snapshot is not None:
            before_snapshot(sb)
        policy = {
            "targets": [{"path": IMPL, "action": "replace_own"}],
            "allowed_write_roots": ["feature-docs/example"],
        }
        sb.write_json(sb.docs / "write-policy.json", policy)
        completed = subprocess.run(
            [
                sys.executable,
                str(REAL_SCOPE_VERIFY),
                "snapshot",
                "--worktree",
                str(sb.repo),
                "--write-policy",
                str(sb.docs / "write-policy.json"),
            ],
            cwd=sb.root,
            env=sb.environment(),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        snapshot = json.loads(completed.stdout)
        (sb.docs / "snapshot.json").write_text(completed.stdout, encoding="utf-8")
        sb.snapshot_digest = snapshot["snapshot_digest"]
        sb.document["write_policy"] = {"targets": policy["targets"]}
        sb.document["allowed_write_roots"] = policy["allowed_write_roots"]
        sb.document["current_digest_source"] = digest_source(DIGEST_IMPL_AFTER, with_new=True)
        return sb

    def post_return(self, sb, written, digest=None):
        sb.write_json(
            sb.docs / "post-return.json",
            {"snapshot_digest": digest or sb.snapshot_digest, "written_artifacts": written},
        )

    def run_in_place(self, sb):
        return sb.run(script=SCRIPT)

    def scripts_listing(self):
        return sorted(str(p) for p in SCRIPTS_DIR.rglob("*"))

    def test_real_pair_a_permitted_write_is_accepted_with_its_records(self):
        sb = self.pair()
        sb.write(IMPL, "plan v1\n")
        sb.write(NEW, "new document\n")
        self.post_return(sb, [NEW, IMPL])
        listing = self.scripts_listing()
        value = sb.result(self.run_in_place(sb))
        self.assertEqual(value["verdict"], "ok", value)
        self.assertEqual(value["violations"], [])
        self.assertEqual(value["self_write_set"], [IMPL, NEW])
        self.assertIsNone(value["validator_failure"])
        self.assertIsNone(value["artifact_validation_failure"])
        self.assertEqual(
            [record["kind"] for record in value["phase_state_write"]],
            ["artifact", "artifact", "worker_run"],
        )
        self.assertEqual(self.scripts_listing(), listing)

    def test_real_pair_crlf_bytes_under_text_auto_are_accepted(self):
        def commit_text_auto(sb):
            sb.write(".gitattributes", "* text=auto\n")
            sb.git("add", "-A")
            sb.git("commit", "-q", "-m", "attributes")

        sb = self.pair(before_snapshot=commit_text_auto)
        path = sb.repo / IMPL
        path.write_bytes(b"plan v1\r\n")
        sb.write(NEW, "new document\n")
        self.post_return(sb, [NEW, IMPL])
        value = sb.result(self.run_in_place(sb))
        self.assertEqual(value["verdict"], "ok", value)
        self.assertEqual(value["stale_reasons"], [])
        self.assertEqual(value["self_write_set"], [IMPL, NEW])
        self.assertTrue(value["phase_state_write"])

    def test_real_pair_a_write_outside_the_policy_is_a_scope_violation(self):
        sb = self.pair()
        sb.write(SPEC, "spec changed\n")
        self.post_return(sb, [SPEC])
        value = sb.result(self.run_in_place(sb))
        self.assertEqual(value["verdict"], "scope_violation")
        self.assertEqual([v["path"] for v in value["violations"]], [SPEC])
        self.assertIsNone(value["phase_state_write"])

    def test_real_pair_a_commit_during_the_window_is_stale(self):
        sb = self.pair()
        sb.write(IMPL, "plan v1\n")
        self.post_return(sb, [IMPL])
        sb.git("add", "-A")
        sb.git("commit", "-q", "-m", "moved")
        value = sb.result(self.run_in_place(sb))
        self.assertEqual(value["verdict"], "stale")
        self.assertEqual(value["stale_reasons"], ["head_moved"])

    def test_real_pair_a_snapshot_document_whose_digest_does_not_match_exits_2(self):
        sb = self.pair()
        sb.write(IMPL, "plan v1\n")
        self.post_return(sb, [IMPL], digest="sha256:" + "0" * 64)
        before = tree_state(sb.repo)
        sb.assert_exit_2(self.run_in_place(sb))
        self.assertEqual(tree_state(sb.repo), before)
        sb.assert_private_directory_gone()

    def test_real_pair_a_rewritten_snapshot_document_exits_2(self):
        sb = self.pair()
        sb.write(IMPL, "plan v1\n")
        self.post_return(sb, [IMPL])
        snapshot = json.loads((sb.docs / "snapshot.json").read_text(encoding="utf-8"))
        snapshot["snapshot"]["allowed_write_roots"] = ["."]
        sb.write_json(sb.docs / "snapshot.json", snapshot)
        sb.assert_exit_2(self.run_in_place(sb))


if __name__ == "__main__":
    unittest.main()
