"""Black-box tests of em-workflow/scripts/phase-state.py `upsert-many`.

Covers AC-1 to AC-4 of feature-docs/worker-scope-verify-script/tasks/task0011.md
(FR4, FR7, NFR5; TS-24): one validated file replacement for a whole list of
records, or none.

- AC-1: artifact records followed by a worker_run record that moves the run
  from `dispatched` to `completed` and adds `self_write_set` are written with
  one file replacement and answer `written`; the same document again answers
  `noop` and leaves the file bytes unchanged.
- AC-2: any record that is a protocol error, or a final candidate that fails
  validation, answers `protocol_error` with the file byte-identical to before.
- AC-3: a records document of the wrong shape answers `protocol_error`;
  unreadable inputs exit 1 and argument errors exit 2, with the file untouched.
- AC-4: `upsert` keeps its behavior; `upsert-many` over a one-record list
  agrees with `upsert` on the result and on the file bytes.

The command runs as a child process, `python3 phase-state.py upsert-many --file
F --records J`, except for the single-replacement count, which loads the script
in-process with bytecode writing off and counts the calls of `os.replace`.
Fixtures are phase-state documents derived from the committed valid fixture
under em-workflow/references/fixtures/phase-state/ without modifying it, written
as JSON text (which the script's YAML load reads unchanged). Every phase-state
file lives at `{root}/feature-docs/{feature}/phase-state/{name}.yaml`.
"""

import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
SCRIPT = SCRIPTS_DIR / "phase-state.py"
FIXTURE_ROOT = REPO_ROOT / "em-workflow" / "references" / "fixtures" / "phase-state"
BASE_FIXTURE = FIXTURE_ROOT / "initialized" / "valid-initialized" / "input.json"

NOOP = "noop"
WRITTEN = "written"
PROTOCOL_ERROR = "protocol_error"
RESULTS = (NOOP, WRITTEN, PROTOCOL_ERROR)

# Text that must never reach stdout or stderr: it is planted in the records
# document or the phase-state file of the runs that check this.
ECHO = "ECHO-MARKER-5c20de"

DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64
DIGEST_C = "sha256:" + "c" * 64
REQUEST_ID = "create-plan-run-0001"
PATH_ONE = "feature-docs/example/IMPLEMENTATION.md"
PATH_TWO = "feature-docs/example/VERIFICATION.md"
WRITTEN_SET = [PATH_ONE, PATH_TWO]

# Reads a YAML file as JSON in a child interpreter: the script writes its
# result with PyYAML, and this module imports the standard library only.
LOAD_STATE_SNIPPET = (
    "import json, sys, yaml\n"
    "with open(sys.argv[1], encoding='utf-8') as handle:\n"
    "    print(json.dumps(yaml.safe_load(handle)))\n"
)


# ---------------------------------------------------------------------------
# Documents and entries
# ---------------------------------------------------------------------------


def base_document():
    return json.loads(BASE_FIXTURE.read_text(encoding="utf-8"))


def run_entry(request_id=REQUEST_ID, status="dispatched", **over):
    entry = {
        "request_id": request_id,
        "status": status,
        "input_digest": DIGEST_A,
        "output_digest": None,
    }
    entry.update(over)
    return entry


def artifact_entry(path=PATH_ONE, produced_by=REQUEST_ID, sha256=DIGEST_A):
    return {"path": path, "sha256": sha256, "produced_by": produced_by}


def patch_entry(patch_id="create-plan-p0001", status="proposed", **over):
    entry = {
        "patch_id": patch_id,
        "status": status,
        "base_input_digest": DIGEST_A,
        "base_workflow_blob": "8f17c04",
    }
    entry.update(over)
    return entry


def classification_entry(**over):
    entry = {
        "classifier": "codex",
        "verdict": "goal_not_met",
        "evidence_ids": ["FR14"],
        "decision": "proceed",
    }
    entry.update(over)
    return entry


def artifact_record(path=PATH_ONE, produced_by=REQUEST_ID, sha256=DIGEST_A):
    return {"kind": "artifact", "entry": artifact_entry(path, produced_by, sha256)}


def run_record(status="completed", **over):
    return {"kind": "worker_run", "entry": run_entry(status=status, **over)}


def recording():
    """The records a worker return stores: one artifact record per written path,
    then the worker_run record that completes the run and adds self_write_set
    (the shape of the `phase_state_write` of worker-return.py)."""
    return [
        artifact_record(PATH_ONE, sha256=DIGEST_A),
        artifact_record(PATH_TWO, sha256=DIGEST_B),
        run_record("completed", self_write_set=list(WRITTEN_SET)),
    ]


def dispatched_document():
    document = base_document()
    document["status"] = "dispatching"
    document["active_request_id"] = REQUEST_ID
    document["worker_runs"].append(run_entry(status="dispatched"))
    return document


def child_environment(**extra):
    env = dict(os.environ)
    # The inherited bytecode setting is cleared: a sibling module loaded
    # without the script turning bytecode off would write a __pycache__.
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    env.update(extra)
    return env


def load_script_module():
    """The script loaded in-process under a private name, bytecode writing off
    for the load only."""
    spec = importlib.util.spec_from_file_location("phase_state_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = saved
    return module


# ---------------------------------------------------------------------------
# Running the command
# ---------------------------------------------------------------------------


class ManyCase(unittest.TestCase):
    def setUp(self):
        # Without this a missing script makes the interpreter itself exit 2
        # with empty stdout, which would satisfy the exit-2 checks vacuously.
        self.assertTrue(
            SCRIPT.is_file(),
            "the script under test does not exist: em-workflow/scripts/phase-state.py")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.state_dir = self.tmp / "feature-docs" / "example" / "phase-state"
        self.state_dir.mkdir(parents=True)
        self.phase_file = self.state_dir / "create-plan.yaml"
        self.records_file = self.tmp / "records.json"
        self.record_file = self.tmp / "record.json"

    # -- files -------------------------------------------------------------

    def write_state(self, document):
        self.phase_file.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    def write_state_text(self, text):
        self.phase_file.write_text(text, encoding="utf-8")

    def write_records(self, records):
        """`records` is a list (wrapped as the records document), a dict (a
        document as it is) or a string (the file text as it is)."""
        if isinstance(records, str):
            text = records
        elif isinstance(records, list):
            text = json.dumps({"records": records})
        else:
            text = json.dumps(records)
        self.records_file.write_text(text, encoding="utf-8")

    # -- running -----------------------------------------------------------

    def command(self, *args, script=SCRIPT, env=None):
        return subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True, text=True, cwd=self.tmp,
            env=env if env is not None else child_environment(),
            stdin=subprocess.DEVNULL,
        )

    def run_many(self, records, script=SCRIPT, env=None):
        self.write_records(records)
        return self.command(
            "upsert-many", "--file", str(self.phase_file), "--records", str(self.records_file),
            script=script, env=env)

    def many(self, records):
        """Run the command, check that it printed exactly one result document
        with exit 0, and return the result word."""
        completed = self.run_many(records)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        document = json.loads(completed.stdout)
        self.assertEqual(list(document), ["result"], completed.stdout)
        self.assertIn(document["result"], RESULTS)
        self.assertEqual(completed.stdout.strip().count("\n"), 0, completed.stdout)
        self.assertNotIn(ECHO, completed.stdout + completed.stderr)
        return document["result"]

    def run_one(self, record):
        self.record_file.write_text(json.dumps(record), encoding="utf-8")
        return self.command(
            "upsert", "--file", str(self.phase_file), "--record", str(self.record_file))

    def expect(self, expected, records, note=""):
        """Run `records` and require the result `expected`. `noop` and
        `protocol_error` leave the file bytes alone; `written` changes them.
        Whatever the result, no stray file is left beside the phase-state."""
        before = self.phase_file.read_bytes()
        result = self.many(records)
        self.assertEqual(result, expected, note)
        if expected == WRITTEN:
            self.assertNotEqual(self.phase_file.read_bytes(), before, note)
        else:
            self.assertEqual(self.phase_file.read_bytes(), before, note)
        self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name], note)

    def load_state(self):
        completed = subprocess.run(
            [sys.executable, "-B", "-c", LOAD_STATE_SNIPPET, str(self.phase_file)],
            capture_output=True, text=True, stdin=subprocess.DEVNULL,
            env=child_environment())
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def assertExit(self, completed, code, note=""):
        self.assertEqual(completed.returncode, code, f"{note}: {completed.stdout}{completed.stderr}")
        self.assertEqual(completed.stdout, "", note)
        self.assertNotIn(ECHO, completed.stderr, note)


# ---------------------------------------------------------------------------
# AC-1: the recording is stored by one call, and again by the same call
# ---------------------------------------------------------------------------


class TestAC1RecordingIsWrittenOnceThenNoop(ManyCase):
    def test_ac1_artifact_records_and_the_completing_run_record_are_written(self):
        self.write_state(dispatched_document())
        self.expect(WRITTEN, recording())
        state = self.load_state()
        self.assertEqual(
            [(a["path"], a["sha256"], a["produced_by"]) for a in state["artifacts"]],
            [(PATH_ONE, DIGEST_A, REQUEST_ID), (PATH_TWO, DIGEST_B, REQUEST_ID)],
        )
        (stored_run,) = state["worker_runs"]
        self.assertEqual(stored_run["status"], "completed")
        self.assertEqual(stored_run["self_write_set"], WRITTEN_SET)

    def test_ac1_the_whole_list_is_one_file_replacement(self):
        self.write_state(dispatched_document())
        module = load_script_module()
        self.write_records(recording())
        with mock.patch("os.replace", wraps=os.replace) as replace:
            result = module.upsert_many(str(self.phase_file), str(self.records_file))
        self.assertEqual(result, WRITTEN)
        self.assertEqual(replace.call_count, 1)

    def test_ac1_the_same_document_again_is_noop_and_the_bytes_do_not_change(self):
        self.write_state(dispatched_document())
        self.expect(WRITTEN, recording())
        written = self.phase_file.read_bytes()
        self.expect(NOOP, recording())
        self.assertEqual(self.phase_file.read_bytes(), written)

    def test_ac1_a_noop_run_replaces_nothing(self):
        self.write_state(dispatched_document())
        self.expect(WRITTEN, recording())
        module = load_script_module()
        self.write_records(recording())
        with mock.patch("os.replace", wraps=os.replace) as replace:
            result = module.upsert_many(str(self.phase_file), str(self.records_file))
        self.assertEqual(result, NOOP)
        self.assertEqual(replace.call_count, 0)

    def test_ac1_a_run_without_written_artifacts_records_only_the_run(self):
        self.write_state(dispatched_document())
        self.expect(WRITTEN, [run_record("completed", self_write_set=[])])
        (stored_run,) = self.load_state()["worker_runs"]
        self.assertEqual((stored_run["status"], stored_run["self_write_set"]), ("completed", []))

    def test_ac1_a_partly_stored_list_writes_the_missing_records(self):
        document = dispatched_document()
        document["artifacts"].append(artifact_entry(PATH_ONE, sha256=DIGEST_A))
        self.write_state(document)
        self.expect(WRITTEN, recording())
        self.assertEqual(len(self.load_state()["artifacts"]), 2)

    def test_ac1_the_records_are_applied_in_list_order(self):
        # classification entry 1 needs entry 0 stored before it, in the same list.
        self.write_state(base_document())
        first = {"kind": "classification", "index": 0, "entry": classification_entry()}
        second = {"kind": "classification", "index": 1,
                  "entry": classification_entry(verdict="not_applicable", evidence_ids=[])}
        self.expect(WRITTEN, [first, second])
        self.assertEqual(len(self.load_state()["classification"]), 2)
        self.write_state(base_document())
        self.expect(PROTOCOL_ERROR, [second, first])

    def test_ac1_the_written_file_is_accepted_by_the_validator(self):
        self.write_state(dispatched_document())
        self.expect(WRITTEN, recording())
        completed = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS_DIR / "validate-worker-output.py"),
             "--kind", "phase-state", "--worker", "implementation-planner",
             "--input", str(self.phase_file)],
            capture_output=True, text=True, stdin=subprocess.DEVNULL, env=child_environment())
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)


# ---------------------------------------------------------------------------
# AC-2: one protocol error stores nothing
# ---------------------------------------------------------------------------


class TestAC2OneBadRecordStoresNothing(ManyCase):
    def test_ac2_a_later_worker_run_record_that_diverges_stores_no_earlier_record(self):
        self.write_state(dispatched_document())
        diverging = run_record("completed", input_digest=DIGEST_B, self_write_set=list(WRITTEN_SET))
        self.expect(PROTOCOL_ERROR, [artifact_record(PATH_ONE), artifact_record(PATH_TWO), diverging])

    def test_ac2_a_status_transition_the_table_does_not_allow_stores_nothing(self):
        for label, stored_status, new_status in (
            ("completed back to dispatched", "completed", "dispatched"),
            ("failed to completed", "failed", "completed"),
            ("discarded_stale to completed", "discarded_stale", "completed"),
            ("completed to failed", "completed", "failed"),
        ):
            with self.subTest(case=label):
                document = base_document()
                document["worker_runs"].append(run_entry(status=stored_status))
                self.write_state(document)
                self.expect(
                    PROTOCOL_ERROR,
                    [artifact_record(PATH_ONE), run_record(new_status)], label)

    def test_ac2_a_duplicate_artifact_identity_with_other_content_stores_nothing(self):
        self.write_state(dispatched_document())
        self.expect(
            PROTOCOL_ERROR,
            [artifact_record(PATH_ONE, sha256=DIGEST_A), artifact_record(PATH_ONE, sha256=DIGEST_B),
             run_record("completed", self_write_set=[PATH_ONE])],
            "the second record contradicts the first of the same list")

    def test_ac2_an_artifact_that_contradicts_a_stored_one_stores_nothing(self):
        document = dispatched_document()
        document["artifacts"].append(artifact_entry(PATH_ONE, sha256=DIGEST_A))
        self.write_state(document)
        self.expect(
            PROTOCOL_ERROR,
            [artifact_record(PATH_TWO, sha256=DIGEST_B), artifact_record(PATH_ONE, sha256=DIGEST_C)])

    def test_ac2_a_second_self_write_set_that_differs_stores_nothing(self):
        document = dispatched_document()
        document["worker_runs"][0]["status"] = "completed"
        document["worker_runs"][0]["self_write_set"] = [PATH_ONE]
        self.write_state(document)
        self.expect(
            PROTOCOL_ERROR,
            [artifact_record(PATH_ONE), run_record("completed", self_write_set=list(WRITTEN_SET))])

    def test_ac2_a_record_of_a_deviating_shape_stores_nothing(self):
        for label, bad in (
            ("an unknown kind", {"kind": "banana", "entry": {}}),
            ("a missing entry", {"kind": "artifact"}),
            ("an extra key", {"kind": "artifact", "entry": artifact_entry(), "extra": 1}),
            ("a worker_run with a key", {"kind": "worker_run", "key": "x", "entry": run_entry()}),
            ("the kind spec_change", {"kind": "spec_change", "entry": {}}),
            ("an element that is not an object", "artifact"),
            ("an element that is null", None),
        ):
            with self.subTest(case=label):
                self.write_state(dispatched_document())
                self.expect(PROTOCOL_ERROR, [artifact_record(PATH_ONE), bad], label)

    def test_ac2_a_final_candidate_the_validator_rejects_stores_nothing(self):
        for label, bad in (
            ("a patch with an unknown status", {"kind": "patch", "entry": patch_entry(status="bogus")}),
            ("a worker_run with an unknown status", run_record("bogus", request_id="create-plan-run-0002")),
            ("a patch id off the pattern", {"kind": "patch", "entry": patch_entry(patch_id="Not A Patch Id")}),
        ):
            with self.subTest(case=label):
                self.write_state(dispatched_document())
                self.expect(PROTOCOL_ERROR, [artifact_record(PATH_ONE), bad], label)

    def test_ac2_a_stored_document_the_validator_rejects_is_never_settled(self):
        for fixture in sorted(FIXTURE_ROOT.glob("*/invalid-*/input.json")):
            with self.subTest(fixture=str(fixture.relative_to(FIXTURE_ROOT))):
                self.write_state_text(fixture.read_text(encoding="utf-8"))
                self.expect(PROTOCOL_ERROR, [{"kind": "patch", "entry": patch_entry(patch_id="create-plan-p0042")}])

    def test_ac2_a_noop_list_over_a_rejected_document_is_protocol_error(self):
        # Every record restates stored content, but the candidate is invalid.
        document = dispatched_document()
        document["patches"].append(patch_entry(status="bogus"))
        self.write_state(document)
        self.expect(PROTOCOL_ERROR, [{"kind": "patch", "entry": patch_entry(status="bogus")}])

    def test_ac2_a_section_of_the_wrong_type_stores_nothing(self):
        document = dispatched_document()
        document["artifacts"] = "not a collection"
        self.write_state(document)
        self.expect(PROTOCOL_ERROR, recording())

    def test_ac2_the_file_bytes_stay_the_same_after_every_bad_list(self):
        self.write_state(dispatched_document())
        before = self.phase_file.read_bytes()
        for records in (
            [artifact_record(PATH_ONE), run_record("completed", input_digest=DIGEST_B)],
            [artifact_record(PATH_ONE), artifact_record(PATH_ONE, sha256=DIGEST_B)],
            [artifact_record(PATH_ONE), {"kind": "banana", "entry": {}}],
        ):
            self.assertEqual(self.many(records), PROTOCOL_ERROR)
            self.assertEqual(self.phase_file.read_bytes(), before)
        self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name])

    def test_ac2_a_protocol_error_replaces_nothing(self):
        self.write_state(dispatched_document())
        module = load_script_module()
        self.write_records([artifact_record(PATH_ONE), artifact_record(PATH_ONE, sha256=DIGEST_B)])
        with mock.patch("os.replace", wraps=os.replace) as replace:
            result = module.upsert_many(str(self.phase_file), str(self.records_file))
        self.assertEqual(result, PROTOCOL_ERROR)
        self.assertEqual(replace.call_count, 0)


# ---------------------------------------------------------------------------
# AC-3: the records document, read failures and argument errors
# ---------------------------------------------------------------------------


class TestAC3RecordsDocument(ManyCase):
    def test_ac3_a_document_of_the_wrong_shape_is_protocol_error(self):
        one = [artifact_record()]
        for label, document in (
            ("a list", one),
            ("a string", "artifact"),
            ("a number", 3),
            ("null", None),
            ("an object without records", {}),
            ("an object with another member only", {"record": artifact_record()}),
            ("an object with records and another member", {"records": one, "note": "x"}),
            ("an empty records list", {"records": []}),
            ("records that is an object", {"records": artifact_record()}),
            ("records that is a string", {"records": "artifact"}),
            ("records that is a number", {"records": 1}),
            ("records that is null", {"records": None}),
        ):
            with self.subTest(case=label):
                self.write_state(dispatched_document())
                # A list or a bare value is written as the document itself.
                text = json.dumps(document)
                self.expect(PROTOCOL_ERROR, text, label)

    def test_ac3_a_single_record_document_is_not_a_records_document(self):
        self.write_state(dispatched_document())
        self.expect(PROTOCOL_ERROR, json.dumps(artifact_record()))

    def test_ac3_a_valid_document_is_the_control(self):
        self.write_state(dispatched_document())
        self.expect(WRITTEN, {"records": [artifact_record()]})

    def test_ac3_a_records_file_that_is_missing_or_not_json_exits_1(self):
        for label, text in (
            ("empty", ""),
            ("not json", "{not json " + ECHO),
            ("trailing text", '{"records": []} ' + ECHO),
            ("a yaml mapping", "records:\n  - kind: artifact\n"),
        ):
            with self.subTest(case=label):
                self.write_state(dispatched_document())
                before = self.phase_file.read_bytes()
                self.assertExit(self.run_many(text), 1, label)
                self.assertEqual(self.phase_file.read_bytes(), before)
        with self.subTest(case="missing file"):
            self.write_state(dispatched_document())
            before = self.phase_file.read_bytes()
            completed = self.command(
                "upsert-many", "--file", str(self.phase_file), "--records", str(self.tmp / "absent.json"))
            self.assertExit(completed, 1, "missing records file")
            self.assertEqual(self.phase_file.read_bytes(), before)
        with self.subTest(case="a directory"):
            completed = self.command(
                "upsert-many", "--file", str(self.phase_file), "--records", str(self.tmp))
            self.assertExit(completed, 1, "directory records file")

    def test_ac3_a_phase_state_file_that_cannot_be_read_exits_1(self):
        for label, text in (
            ("empty", ""),
            ("not yaml", "key: [unclosed " + ECHO + "\n"),
            ("a list", "- 1\n- 2\n"),
        ):
            with self.subTest(case=label):
                self.write_state_text(text)
                before = self.phase_file.read_bytes()
                self.assertExit(self.run_many([artifact_record()]), 1, label)
                self.assertEqual(self.phase_file.read_bytes(), before)
        with self.subTest(case="missing file"):
            self.phase_file.unlink()
            self.assertExit(self.run_many([artifact_record()]), 1, "missing phase-state")
            self.assertEqual(os.listdir(self.state_dir), [])

    def test_ac3_a_language_object_tag_exits_1_and_constructs_nothing(self):
        marker = self.tmp / "constructed.marker"
        text = ("schema_version: 1\nfeature: example\nhook: !!python/object/apply:os.system "
                f'["touch {marker}"]  # {ECHO}\n')
        self.write_state_text(text)
        before = self.phase_file.read_bytes()
        self.assertExit(self.run_many([artifact_record()]), 1)
        self.assertFalse(marker.exists(), "an object of the tag was constructed")
        self.assertEqual(self.phase_file.read_bytes(), before)

    def test_ac3_a_phase_state_path_off_the_shape_exits_1(self):
        off_shape = self.tmp / "create-plan.yaml"
        off_shape.write_text(json.dumps(dispatched_document()), encoding="utf-8")
        self.write_records([artifact_record()])
        completed = self.command(
            "upsert-many", "--file", str(off_shape), "--records", str(self.records_file))
        self.assertExit(completed, 1)

    def test_ac3_a_symbolic_link_in_the_phase_state_path_exits_1(self):
        self.write_state(dispatched_document())
        link = self.tmp / "linked-feature-docs"
        link.symlink_to(self.tmp / "feature-docs", target_is_directory=True)
        self.write_records([artifact_record()])
        completed = self.command(
            "upsert-many", "--file", str(link / "example" / "phase-state" / "create-plan.yaml"),
            "--records", str(self.records_file))
        # The link is not under {root}: the chain from the trusted root is
        # feature-docs, which here is the link itself.
        self.assertExit(completed, 1)

    def test_ac3_the_full_command_line_is_the_control(self):
        self.write_state(dispatched_document())
        self.write_records([artifact_record()])
        completed = self.command(
            "upsert-many", "--file", str(self.phase_file), "--records", str(self.records_file))
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(json.loads(completed.stdout), {"result": WRITTEN})

    def test_ac3_an_argument_error_exits_2_with_empty_stdout_and_the_file_untouched(self):
        file_arg, records_arg = str(self.phase_file), str(self.records_file)
        cases = (
            ("no arguments", []),
            ("no subcommand value", ["upsert-many"]),
            ("an abbreviated subcommand", ["upsert-man", "--file", file_arg, "--records", records_arg]),
            ("a missing --file", ["upsert-many", "--records", records_arg]),
            ("a missing --records", ["upsert-many", "--file", file_arg]),
            ("the upsert option --record", ["upsert-many", "--file", file_arg, "--record", records_arg]),
            ("an abbreviated --file", ["upsert-many", "--fil", file_arg, "--records", records_arg]),
            ("an abbreviated --records", ["upsert-many", "--file", file_arg, "--rec", records_arg]),
            ("a short option", ["upsert-many", "-f", file_arg, "--records", records_arg]),
            ("an unknown option", ["upsert-many", "--file", file_arg, "--records", records_arg, "--force"]),
            ("an extra positional argument",
             ["upsert-many", "--file", file_arg, "--records", records_arg, "extra"]),
            ("a missing value", ["upsert-many", "--file", "--records", records_arg]),
        )
        for label, args in cases:
            with self.subTest(case=label):
                self.write_state(dispatched_document())
                self.write_records([artifact_record()])
                before = self.phase_file.read_bytes()
                completed = self.command(*args)
                self.assertExit(completed, 2, label)
                self.assertEqual(self.phase_file.read_bytes(), before, label)
                self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name], label)

    def test_ac3_no_document_or_file_text_appears_on_stdout_or_stderr(self):
        document = dispatched_document()
        document["last_error"] = ECHO
        self.write_state(document)
        planted = {"kind": "patch", "entry": patch_entry(note=ECHO)}
        outcomes = [
            self.run_many([planted]),                                          # written
            self.run_many([planted]),                                          # noop
            self.run_many([planted, {"kind": "patch", "entry": patch_entry(note=ECHO + "-other")}]),
            self.run_many("{ " + ECHO),                                         # exit 1
        ]
        for completed, expected in zip(outcomes[:3], (WRITTEN, NOOP, PROTOCOL_ERROR)):
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertEqual(json.loads(completed.stdout), {"result": expected})
            self.assertNotIn(ECHO, completed.stdout + completed.stderr)
        self.assertExit(outcomes[3], 1)


# ---------------------------------------------------------------------------
# AC-4: upsert is unchanged, and upsert-many applies the same rules
# ---------------------------------------------------------------------------


def state_with(artifacts=(), runs=(), patches=()):
    """A factory of a stored phase-state document holding the given entries."""

    def factory():
        document = base_document()
        document["artifacts"].extend(artifacts)
        document["worker_runs"].extend(runs)
        document["patches"].extend(patches)
        return document

    return factory


# (label, factory of the stored document, single record): one record against
# one stored state, covering written, noop and protocol_error for the kinds a
# recording write uses and for the shape and validator rejections.
PARITY = (
    ("a new artifact", state_with(), artifact_record()),
    ("a stored artifact restated", state_with(artifacts=[artifact_entry()]), artifact_record()),
    ("a stored artifact with another sha256",
     state_with(artifacts=[artifact_entry()]), artifact_record(sha256=DIGEST_B)),
    ("a new worker_run", state_with(), run_record("dispatched")),
    ("a run completing", state_with(runs=[run_entry()]), run_record("completed")),
    ("a run completing with self_write_set",
     state_with(runs=[run_entry()]), run_record("completed", self_write_set=[PATH_ONE])),
    ("a run back to dispatched after completing",
     state_with(runs=[run_entry(status="completed")]), run_record("dispatched")),
    ("a run with another input_digest",
     state_with(runs=[run_entry()]), run_record("dispatched", input_digest=DIGEST_B)),
    ("a run output_digest added on completion",
     state_with(runs=[run_entry()]), run_record("completed", output_digest=DIGEST_C)),
    ("a run output_digest added without a status change",
     state_with(runs=[run_entry()]), run_record("dispatched", output_digest=DIGEST_C)),
    ("a new patch", state_with(), {"kind": "patch", "entry": patch_entry()}),
    ("a patch with another status",
     state_with(patches=[patch_entry()]), {"kind": "patch", "entry": patch_entry(status="applied")}),
    ("a patch the validator rejects",
     state_with(), {"kind": "patch", "entry": patch_entry(status="bogus")}),
    ("a classification",
     state_with(), {"kind": "classification", "index": 0, "entry": classification_entry()}),
    ("a classification past the end",
     state_with(), {"kind": "classification", "index": 3, "entry": classification_entry()}),
    ("a record of an unknown kind", state_with(), {"kind": "banana", "entry": {}}),
)


class TestAC4UpsertIsUnchangedAndManyAgreesWithIt(ManyCase):
    def test_ac4_a_one_record_list_agrees_with_upsert_on_the_result_and_the_bytes(self):
        for label, factory, record in PARITY:
            with self.subTest(case=label):
                self.write_state(factory())
                single = self.run_one(record)
                self.assertEqual(single.returncode, 0, single.stdout + single.stderr)
                single_bytes = self.phase_file.read_bytes()
                self.write_state(factory())
                many = self.run_many([record])
                self.assertEqual(many.returncode, 0, many.stdout + many.stderr)
                self.assertEqual(json.loads(many.stdout), json.loads(single.stdout), label)
                self.assertEqual(self.phase_file.read_bytes(), single_bytes, label)

    def test_ac4_the_parity_table_covers_all_three_results(self):
        seen = set()
        for _label, factory, record in PARITY:
            self.write_state(factory())
            seen.add(json.loads(self.run_one(record).stdout)["result"])
        self.assertEqual(seen, set(RESULTS))

    def test_ac4_upsert_still_takes_record_and_refuses_records(self):
        self.write_state(base_document())
        self.write_records([artifact_record()])
        before = self.phase_file.read_bytes()
        refused = self.command(
            "upsert", "--file", str(self.phase_file), "--records", str(self.records_file))
        self.assertExit(refused, 2)
        self.assertEqual(self.phase_file.read_bytes(), before)
        accepted = self.run_one(artifact_record())
        self.assertEqual(json.loads(accepted.stdout), {"result": WRITTEN})

    def test_ac4_upsert_still_refuses_a_records_document_as_its_record(self):
        # The records document is not a record: upsert answers protocol_error.
        self.write_state(base_document())
        before = self.phase_file.read_bytes()
        completed = self.run_one({"records": [artifact_record()]})
        self.assertEqual(json.loads(completed.stdout), {"result": PROTOCOL_ERROR})
        self.assertEqual(self.phase_file.read_bytes(), before)

    def test_ac4_two_upserts_and_one_upsert_many_end_in_the_same_state(self):
        # The same records stored one by one and stored by one call leave the
        # same document.
        records = recording()
        self.write_state(dispatched_document())
        for record in records:
            completed = self.run_one(record)
            self.assertEqual(json.loads(completed.stdout), {"result": WRITTEN})
        one_by_one = self.load_state()
        self.write_state(dispatched_document())
        self.assertEqual(self.many(records), WRITTEN)
        self.assertEqual(self.load_state(), one_by_one)


class TestNoSideEffects(ManyCase):
    def test_no_git_command_runs(self):
        shim_dir = self.tmp / "shim"
        shim_dir.mkdir()
        log = self.tmp / "git-calls.log"
        shim = shim_dir / "git"
        shim.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\nexit 1\n', encoding="utf-8")
        shim.chmod(0o755)
        env = child_environment(PATH=str(shim_dir) + os.pathsep + os.environ.get("PATH", ""))
        self.write_state(dispatched_document())
        for _ in range(2):
            self.assertEqual(self.run_many(recording(), env=env).returncode, 0)
        self.assertFalse(log.exists(), "git was invoked")


if __name__ == "__main__":
    unittest.main()
