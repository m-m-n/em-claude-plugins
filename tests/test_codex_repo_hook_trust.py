"""Tests for codex-repo-hook-trust task0001, as narrowed by retire-muse-spark
task0004 (feature-docs/retire-muse-spark/tasks/task0004.md).

Codex 0.160.0 loads the working directory's `.codex/` hook definitions only
when the user-level Codex configuration marks the project trusted
(feature-docs/codex-repo-hook-trust/HOOK-TRUST-FINDINGS.md). The only wrapper
route that read that configuration was the em-workflow wrapper's
`--litellm MODEL` route, and that route is gone: `--litellm` is an unknown
flag and every launch carries `--ignore-user-config` and `--ignore-rules`.
What these tests pin is the remaining half of the contract -- no launch reads
the user's Codex home, so no trust entry of the user's reaches Codex:

- Every launch of both wrappers, in both modes, hands Codex the caller's own
  CODEX_HOME untouched (no launch-dedicated home), carries
  `--ignore-user-config` and `--ignore-rules`, and names no profile.
- `--litellm` is refused by the em-workflow wrapper before anything is
  created or launched, even when the user has a profile and a trusting
  config.

Every case runs the wrapper as a separate process against a stub `codex`
first on PATH, with HOME, CODEX_HOME and TMPDIR pointing at temporary
directories; real Codex is never reached and the user's real Codex home is
never read or written. Standard library only.
"""

import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
REVIEW_SCRIPTS_DIR = REPO_ROOT / "em-review" / "scripts"
WRAPPER_NAME = "run_codex_exec.sh"

MODEL = "test-model-xyz"
MODES = ("readonly", "readwrite")

# A fake user profile. The wrapper must leave it alone: it is never copied,
# read into a launch, or changed.
PROFILE_TEXT = (
    'model = "test-profile-model"\n'
    'model_provider = "test-provider"\n'
    "\n"
    "[model_providers.test-provider]\n"
    'name = "Test provider"\n'
    'base_url = "http://127.0.0.1:9/v1"\n'
)

# The stub codex records what it can see at launch time: argv, the few
# environment variables that matter, and the working directory.
CODEX_STUB_SOURCE = """#!/usr/bin/env python3
import json
import os
import sys

record = {
    "argv": sys.argv[1:],
    "env": {
        "HOME": os.environ.get("HOME"),
        "CODEX_HOME": os.environ.get("CODEX_HOME"),
        "TMPDIR": os.environ.get("TMPDIR"),
    },
    "cwd": os.getcwd(),
}
with open(os.environ["CODEX_STUB_LOG"], "a", encoding="utf-8") as fh:
    fh.write(json.dumps(record) + "\\n")
print("STUB_ANSWER: ok")
sys.exit(0)
"""


def _write_executable(path, source):
    path.write_text(source, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _toml_key(path):
    """The path as a TOML basic-string key, the way a config file spells it."""
    out = []
    for ch in str(path):
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ord(ch) < 32 or ord(ch) == 127:
            out.append("\\u%04X" % ord(ch))
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def _ancestors_inclusive(path):
    """`path` and every directory above it, nearest first."""
    path = Path(path)
    return [path, *path.parents]


def _snapshot(directory):
    return {
        str(p.relative_to(directory)): p.read_bytes() if p.is_file() else None
        for p in sorted(Path(directory).rglob("*"))
    }


class Launch:
    """Everything one wrapper run through the stub produced."""

    def __init__(self, proc, records, work, user_home, home, tmp, workdir,
                 user_home_unchanged, leftover_tmp, home_entries):
        self.proc = proc
        self.records = records
        self.work = work
        self.user_home = user_home
        self.home = home
        self.tmp = tmp
        self.workdir = workdir
        self.user_home_unchanged = user_home_unchanged
        self.leftover_tmp = leftover_tmp
        self.home_entries = home_entries

    @property
    def record(self):
        assert len(self.records) == 1, f"expected one stub invocation, got {len(self.records)}"
        return self.records[0]


def run_stub_launch(wrapper, wrapper_args, *, mode, user_config=None):
    """Runs a wrapper once with a stub `codex` first on PATH. HOME, CODEX_HOME
    (the user's Codex home) and TMPDIR are fresh temporary directories, and
    the user's Codex home carries a fake profile. `user_config` is a callable
    taking the working directory and returning the user's config.toml text
    (None: no config.toml). The working directory is passed with `-C`."""
    with tempfile.TemporaryDirectory() as work_s:
        work = Path(work_s).resolve()
        stub_dir = work / "stub-bin"
        stub_dir.mkdir()
        _write_executable(stub_dir / "codex", CODEX_STUB_SOURCE)
        log_path = work / "stub.log"
        home = work / "home"
        home.mkdir()
        user_home = work / "user-codex-home"
        user_home.mkdir()
        tmp = work / "tmp"
        tmp.mkdir()
        workdir = work / "repo"
        workdir.mkdir()
        if user_config is not None:
            (user_home / "config.toml").write_text(user_config(workdir), encoding="utf-8")
        (user_home / "profile.config.toml").write_text(PROFILE_TEXT, encoding="utf-8")
        before = _snapshot(user_home)

        env = dict(os.environ)
        env["PATH"] = f"{stub_dir}{os.pathsep}{env.get('PATH', '')}"
        env["HOME"] = str(home)
        env["CODEX_HOME"] = str(user_home)
        env["TMPDIR"] = str(tmp)
        env["CODEX_STUB_LOG"] = str(log_path)
        env.pop("CODEX_OTLP_ENDPOINT", None)
        env.pop("XDG_CACHE_HOME", None)

        resolved = shutil.which("codex", path=env["PATH"])
        assert resolved == str(stub_dir / "codex"), "the stub codex is not first on PATH"

        proc = subprocess.run(
            ["bash", str(wrapper), mode, *wrapper_args, "-C", str(workdir), "do the thing"],
            env=env,
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=60,
        )
        records = []
        if log_path.is_file():
            records = [
                json.loads(line)
                for line in log_path.read_text("utf-8").splitlines()
                if line.strip()
            ]
        return Launch(
            proc, records, work, user_home, home, tmp, workdir,
            user_home_unchanged=_snapshot(user_home) == before,
            leftover_tmp=sorted(p.name for p in tmp.iterdir()),
            home_entries=sorted(p.name for p in home.iterdir()),
        )


def _trusting_config(workdir):
    """A user config that trusts the working directory and every directory
    above it, plus an unrelated setting."""
    entries = "".join(
        f"[projects.{_toml_key(d)}]\ntrust_level = \"trusted\"\n\n"
        for d in _ancestors_inclusive(workdir)
    )
    return 'model = "user-pinned-model"\n\n' + entries


WORKFLOW_WRAPPER = WORKFLOW_SCRIPTS_DIR / WRAPPER_NAME
REVIEW_WRAPPER = REVIEW_SCRIPTS_DIR / WRAPPER_NAME


class TestRoutesNotObservedExecutingKeepTheirLaunch(unittest.TestCase):
    """No launch reads the user's Codex home: the user's own CODEX_HOME is
    handed over unchanged, and the launch carries the isolation flags. Both
    wrappers have only this route since the `--litellm` route was retired."""

    WRAPPERS = (
        ("workflow", WORKFLOW_WRAPPER),
        ("review", REVIEW_WRAPPER),
    )
    ROUTES = (
        ("no extra flags", []),
        ("model", ["-m", MODEL]),
        ("effort", ["--effort", "high"]),
    )

    def test_codex_home_and_isolation_flags_are_exactly_as_before(self):
        for label, wrapper in self.WRAPPERS:
            for route, route_args in self.ROUTES:
                for mode in MODES:
                    with self.subTest(wrapper=label, route=route, mode=mode):
                        launch = run_stub_launch(
                            wrapper, route_args, mode=mode, user_config=_trusting_config
                        )
                        self.assertEqual(launch.proc.returncode, 0, launch.proc.stderr)
                        record = launch.record
                        self.assertEqual(Path(record["env"]["CODEX_HOME"]), launch.user_home)
                        self.assertIn("--ignore-user-config", record["argv"])
                        self.assertIn("--ignore-rules", record["argv"])
                        self.assertNotIn("-p", record["argv"])
                        self.assertTrue(launch.user_home_unchanged)

    def test_no_launch_home_is_created(self):
        for label, wrapper in self.WRAPPERS:
            for mode in MODES:
                with self.subTest(wrapper=label, mode=mode):
                    launch = run_stub_launch(
                        wrapper, [], mode=mode, user_config=_trusting_config
                    )
                    self.assertEqual(launch.proc.returncode, 0, launch.proc.stderr)
                    self.assertEqual(launch.leftover_tmp, [])
                    self.assertEqual(launch.home_entries, [])


class TestLitellmIsRefusedBeforeAnythingIsCreated(unittest.TestCase):
    """`--litellm` is an unknown flag: the launch stops at argument parsing,
    even when the user has a profile and a config that trusts the working
    directory."""

    def test_no_launch_no_home_and_the_users_home_is_untouched(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                launch = run_stub_launch(
                    WORKFLOW_WRAPPER, ["--litellm", MODEL], mode=mode,
                    user_config=_trusting_config,
                )
                self.assertEqual(launch.proc.returncode, 1)
                self.assertEqual(launch.proc.stderr, "ERROR: Unknown flag '--litellm'\n")
                self.assertEqual(launch.records, [])
                self.assertEqual(launch.leftover_tmp, [])
                self.assertEqual(launch.home_entries, [])
                self.assertTrue(launch.user_home_unchanged)


if __name__ == "__main__":
    unittest.main()
