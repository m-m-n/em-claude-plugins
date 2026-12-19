"""Tests of the record kind `other_feature_doc_fix` and of its records in the
recording write of a worker return.

Covers AC-1 to AC-5 of feature-docs/worker-scope-verify-script/tasks/task0017.md
(FR4, FR7, NFR4; TS-14, TS-24, TS-30), in the classes named TestAC<n>...:

- AC-1: `phase-state.py upsert` and `upsert-many` store the kind in a
  create-plan file as an `other_feature_doc_fixes` entry, answer `noop` for a
  restatement and `protocol_error` (file bytes unchanged) in any other phase's
  file.
- AC-2: `worker-return.py` puts one record per declared fix into
  `phase_state_write`, after the artifact records and before the `worker_run`
  record, in declared order.
- AC-3: a declared fix that is not an object with string `path`, `change` and
  `reason` is an input error (exit 2, nothing on stdout).
- AC-4: the `phase_state_write` of such a return, passed unchanged to one
  `upsert-many` call, stores the artifacts, the fixes and the run; again it is
  `noop`.
- AC-5: `references/phase-state.md` and create-plan section 8 say so.

Both scripts run as child processes and are never imported. The helpers of
tests/test_worker_return.py (the sandbox, the stand-in siblings and the
restated contracts) are reused; no test of that module is repeated here. Every
phase-state file lives at `{root}/feature-docs/{feature}/phase-state/{name}.yaml`
and is written as JSON text (which the script's YAML load reads unchanged).
The documents are read and never changed.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_worker_return import (  # noqa: E402
    DIGEST_IMPL_AFTER,
    GONE,
    IMPL,
    NEW,
    REQUEST_ID,
    SCRIPTS_DIR,
    VALID_PHASE_STATE,
    SandboxCase,
    digest_source,
    file_digest,
    observed_entry,
    tree_state,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
PHASE_STATE = SCRIPTS_DIR / "phase-state.py"
PHASE_STATE_DOC = PLUGIN_ROOT / "references" / "phase-state.md"
CREATE_PLAN_DOC = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"

NOOP = "noop"
WRITTEN = "written"
PROTOCOL_ERROR = "protocol_error"

FIX_ONE = "feature-docs/other-feature/SPEC.md"
FIX_TWO = "feature-docs/other-feature/IMPLEMENTATION.md"
FIELDS = ("path", "change", "reason", "produced_by")

# Reads a YAML file as JSON in a child interpreter: the script writes its
# result with PyYAML, and this module imports the standard library only.
LOAD_STATE_SNIPPET = (
    "import json, sys, yaml\n"
    "with open(sys.argv[1], encoding='utf-8') as handle:\n"
    "    print(json.dumps(yaml.safe_load(handle)))\n"
)


def fix_entry(path=FIX_ONE, change="Reworded section 2.", reason="The terms differ.", produced_by=REQUEST_ID):
    return {"path": path, "change": change, "reason": reason, "produced_by": produced_by}


def fix_record(**over):
    return {"kind": "other_feature_doc_fix", "entry": fix_entry(**over)}


def declared_fix(path=FIX_ONE, change="Reworded section 2.", reason="The terms differ."):
    """A fix as the planner's result declares it (`payload.other_feature_doc_fixes`)."""
    return {"path": path, "change": change, "reason": reason}


# ---------------------------------------------------------------------------
# phase-state.py
# ---------------------------------------------------------------------------


class StateCase(unittest.TestCase):
    """One phase-state file in a temporary tree, and the two commands."""

    COMMANDS = ("upsert", "upsert-many")

    def setUp(self):
        self.assertTrue(
            PHASE_STATE.is_file(),
            "the script under test does not exist: em-workflow/scripts/phase-state.py",
        )
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(os.path.realpath(holder.name))
        self.state_dir = self.tmp / "feature-docs" / "example" / "phase-state"
        self.state_dir.mkdir(parents=True)
        self.state_file = self.state_dir / "create-plan.yaml"
        self.document_file = self.tmp / "document.json"

    # -- the file -----------------------------------------------------------

    def base(self, phase="create-plan"):
        document = json.loads(VALID_PHASE_STATE.read_text(encoding="utf-8"))
        document["phase"] = phase
        return document

    def dispatched(self, phase="create-plan"):
        document = self.base(phase)
        document["status"] = "dispatching"
        document["active_request_id"] = REQUEST_ID
        document["worker_runs"] = [
            {
                "request_id": REQUEST_ID,
                "status": "dispatched",
                "input_digest": "sha256:" + "a" * 64,
                "output_digest": None,
            }
        ]
        return document

    def write_state(self, document, name=None):
        if name is not None:
            self.state_file = self.state_dir / name
        self.state_file.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    def state_bytes(self):
        return self.state_file.read_bytes()

    def load_state(self):
        completed = subprocess.run(
            [sys.executable, "-B", "-c", LOAD_STATE_SNIPPET, str(self.state_file)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    # -- the commands -------------------------------------------------------

    def run_command(self, command, records):
        """The result word of `command` for the list of records. `upsert`
        takes the records one at a time and answers with the strongest result
        (`protocol_error`, then `written`, then `noop`)."""
        if command == "upsert-many":
            return self.run_one("upsert-many", {"records": list(records)})
        results = [self.run_one("upsert", record) for record in records]
        for word in (PROTOCOL_ERROR, WRITTEN, NOOP):
            if word in results:
                return word
        raise AssertionError("no record")

    def run_one(self, command, document):
        self.document_file.write_text(json.dumps(document), encoding="utf-8")
        option = "--records" if command == "upsert-many" else "--record"
        completed = subprocess.run(
            [sys.executable, "-B", str(PHASE_STATE), command, "--file", str(self.state_file), option, str(self.document_file)],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        value = json.loads(completed.stdout)
        self.assertEqual(list(value), ["result"])
        return value["result"]


# ---------------------------------------------------------------------------
# AC-1: the record kind
# ---------------------------------------------------------------------------


class TestAC1RecordKind(StateCase):
    def test_ac1_a_fix_record_is_stored_as_an_other_feature_doc_fixes_entry(self):
        for command in self.COMMANDS:
            with self.subTest(command=command):
                self.write_state(self.base())
                self.assertEqual(self.run_command(command, [fix_record()]), WRITTEN)
                self.assertEqual(self.load_state()["other_feature_doc_fixes"], [fix_entry()])

    def test_ac1_restating_the_record_returns_noop_and_leaves_the_bytes(self):
        for command in self.COMMANDS:
            with self.subTest(command=command):
                self.write_state(self.base())
                self.assertEqual(self.run_command(command, [fix_record()]), WRITTEN)
                before = self.state_bytes()
                self.assertEqual(self.run_command(command, [fix_record()]), NOOP)
                self.assertEqual(self.state_bytes(), before)

    def test_ac1_an_entry_differing_in_one_member_is_appended_and_nothing_is_rewritten(self):
        variants = (
            {"path": FIX_TWO},
            {"change": "Another change."},
            {"reason": "Another reason."},
            {"produced_by": "create-plan-run-0002"},
        )
        for command in self.COMMANDS:
            for over in variants:
                with self.subTest(command=command, differs=sorted(over)):
                    self.write_state(self.base())
                    self.assertEqual(self.run_command(command, [fix_record()]), WRITTEN)
                    self.assertEqual(self.run_command(command, [fix_record(**over)]), WRITTEN)
                    self.assertEqual(
                        self.load_state()["other_feature_doc_fixes"],
                        [fix_entry(), fix_entry(**over)],
                    )

    def test_ac1_an_existing_list_keeps_its_entries_and_order(self):
        for command in self.COMMANDS:
            with self.subTest(command=command):
                document = self.base()
                document["other_feature_doc_fixes"] = [fix_entry(FIX_TWO, produced_by="create-plan-run-0000")]
                self.write_state(document)
                self.assertEqual(self.run_command(command, [fix_record()]), WRITTEN)
                self.assertEqual(
                    self.load_state()["other_feature_doc_fixes"],
                    [fix_entry(FIX_TWO, produced_by="create-plan-run-0000"), fix_entry()],
                )

    def test_ac1_a_restated_entry_among_stored_ones_is_noop(self):
        for command in self.COMMANDS:
            with self.subTest(command=command):
                document = self.base()
                document["other_feature_doc_fixes"] = [fix_entry(FIX_TWO), fix_entry()]
                self.write_state(document)
                before = self.state_bytes()
                self.assertEqual(self.run_command(command, [fix_record()]), NOOP)
                self.assertEqual(self.state_bytes(), before)

    def test_ac1_a_file_of_another_phase_answers_protocol_error_with_the_bytes_unchanged(self):
        for phase in ("create-spec", "design", "review", "verify", "rework"):
            for command in self.COMMANDS:
                with self.subTest(phase=phase, command=command):
                    # The control: the same record is stored in a create-plan
                    # file, so the refusal below is the phase's, not the kind's.
                    self.write_state(self.base("create-plan"), name="control.yaml")
                    self.assertEqual(self.run_command(command, [fix_record()]), WRITTEN)

                    self.write_state(self.base(phase), name=phase + ".yaml")
                    before = self.state_bytes()
                    self.assertEqual(self.run_command(command, [fix_record()]), PROTOCOL_ERROR)
                    self.assertEqual(self.state_bytes(), before)

    def test_ac1_one_fix_record_in_a_file_of_another_phase_stores_no_record_of_its_list(self):
        records = [
            {"kind": "artifact", "entry": {"path": IMPL, "sha256": "sha256:" + "b" * 64, "produced_by": REQUEST_ID}},
            fix_record(),
        ]
        # The control: the list is stored whole in a create-plan file.
        self.write_state(self.dispatched("create-plan"), name="control.yaml")
        self.assertEqual(self.run_command("upsert-many", records), WRITTEN)

        self.write_state(self.dispatched("design"), name="design.yaml")
        before = self.state_bytes()
        self.assertEqual(self.run_command("upsert-many", records), PROTOCOL_ERROR)
        self.assertEqual(self.state_bytes(), before)

    def test_ac1_a_record_of_a_deviating_shape_is_protocol_error_and_the_bytes_stay(self):
        def without(member):
            record = fix_record()
            del record["entry"][member]
            return record

        def with_entry(**over):
            record = fix_record()
            record["entry"].update(over)
            return record

        shapes = [
            ("a key", {**fix_record(), "key": FIX_ONE}),
            ("an index", {**fix_record(), "index": 0}),
            ("an entry that is not a mapping", {"kind": "other_feature_doc_fix", "entry": [fix_entry()]}),
            ("no entry", {"kind": "other_feature_doc_fix"}),
            ("a fifth member", with_entry(note="x")),
            ("an empty path", with_entry(path="")),
            ("an empty change", with_entry(change="")),
            ("an empty reason", with_entry(reason="")),
            ("an empty produced_by", with_entry(produced_by="")),
            ("a non-string path", with_entry(path=5)),
            ("a non-string change", with_entry(change=None)),
            ("a non-string reason", with_entry(reason=["x"])),
            ("a non-string produced_by", with_entry(produced_by=1)),
            ("a path with a parent segment", with_entry(path="../other/SPEC.md")),
            ("an absolute path", with_entry(path="/etc/passwd")),
        ] + [("no " + member, without(member)) for member in FIELDS]
        for command in self.COMMANDS:
            for label, record in shapes:
                with self.subTest(command=command, shape=label):
                    self.write_state(self.base())
                    self.assertEqual(self.run_command(command, [fix_record(path=FIX_TWO)]), WRITTEN)
                    before = self.state_bytes()
                    self.assertEqual(self.run_command(command, [record]), PROTOCOL_ERROR)
                    self.assertEqual(self.state_bytes(), before)

    def test_ac1_a_stored_list_that_is_not_a_list_is_protocol_error(self):
        for command in self.COMMANDS:
            with self.subTest(command=command):
                # The control: the record is stored beside a stored list.
                document = self.base()
                document["other_feature_doc_fixes"] = []
                self.write_state(document, name="control.yaml")
                self.assertEqual(self.run_command(command, [fix_record()]), WRITTEN)

                document["other_feature_doc_fixes"] = {"path": FIX_ONE}
                self.write_state(document, name="create-plan.yaml")
                before = self.state_bytes()
                self.assertEqual(self.run_command(command, [fix_record()]), PROTOCOL_ERROR)
                self.assertEqual(self.state_bytes(), before)


# ---------------------------------------------------------------------------
# worker-return.py
# ---------------------------------------------------------------------------


class AcceptedReturnCase(SandboxCase):
    def accepted_sandbox(self, written=None, fixes=None, with_fixes_member=True):
        """IMPL modified and NEW created by the worker; the real
        self-write-digest and artifact-digest run. `fixes` is the post-return
        document's `other_feature_doc_fixes`."""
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
        self.set_post_return(sb, [NEW, IMPL] if written is None else written, fixes, with_fixes_member)
        return sb

    def set_post_return(self, sb, written, fixes, with_fixes_member=True):
        extra = {"other_feature_doc_fixes": fixes} if with_fixes_member else {}
        sb.post_return(written, **extra)

    def kinds(self, value):
        return [record["kind"] for record in value["phase_state_write"]]


# ---------------------------------------------------------------------------
# AC-2: the records of the declared fixes
# ---------------------------------------------------------------------------


class TestAC2FixRecords(AcceptedReturnCase):
    def test_ac2_two_declared_fixes_give_two_records_between_the_artifacts_and_the_run(self):
        sb = self.accepted_sandbox(fixes=[declared_fix(FIX_ONE), declared_fix(FIX_TWO, "Added a row.", "A row was missing.")])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertEqual(
            value["phase_state_write"],
            [
                {
                    "kind": "artifact",
                    "entry": {"path": NEW, "sha256": file_digest(sb.repo / NEW), "produced_by": REQUEST_ID},
                },
                {
                    "kind": "artifact",
                    "entry": {"path": IMPL, "sha256": file_digest(sb.repo / IMPL), "produced_by": REQUEST_ID},
                },
                {
                    "kind": "other_feature_doc_fix",
                    "entry": {
                        "path": FIX_ONE,
                        "change": "Reworded section 2.",
                        "reason": "The terms differ.",
                        "produced_by": REQUEST_ID,
                    },
                },
                {
                    "kind": "other_feature_doc_fix",
                    "entry": {
                        "path": FIX_TWO,
                        "change": "Added a row.",
                        "reason": "A row was missing.",
                        "produced_by": REQUEST_ID,
                    },
                },
                {
                    "kind": "worker_run",
                    "entry": {**sb.document["worker_run"], "self_write_set": [IMPL, NEW]},
                },
            ],
        )

    def test_ac2_the_records_follow_the_declared_order_not_the_path_order(self):
        sb = self.accepted_sandbox(fixes=[declared_fix(FIX_TWO), declared_fix(FIX_ONE)])
        value = sb.run_ok()
        fixes = [r["entry"]["path"] for r in value["phase_state_write"] if r["kind"] == "other_feature_doc_fix"]
        self.assertEqual(fixes, [FIX_TWO, FIX_ONE])

    def test_ac2_produced_by_is_the_request_id_of_the_run(self):
        sb = self.accepted_sandbox(fixes=[declared_fix()])
        sb.document["worker_run"]["request_id"] = "create-plan-run-0007"
        value = sb.run_ok()
        records = [r for r in value["phase_state_write"] if r["kind"] != "worker_run"]
        self.assertEqual(self.kinds(value), ["artifact", "artifact", "other_feature_doc_fix", "worker_run"])
        for record in records:
            self.assertEqual(record["entry"]["produced_by"], "create-plan-run-0007")
        self.assertEqual(value["phase_state_write"][-1]["entry"]["request_id"], "create-plan-run-0007")

    def test_ac2_a_fix_record_holds_exactly_the_four_members(self):
        fix = {**declared_fix(), "note": "not stored"}
        sb = self.accepted_sandbox(fixes=[fix])
        value = sb.run_ok()
        (record,) = [r for r in value["phase_state_write"] if r["kind"] == "other_feature_doc_fix"]
        self.assertEqual(list(record), ["kind", "entry"])
        self.assertEqual(sorted(record["entry"]), sorted(FIELDS))

    def test_ac2_with_no_declared_fix_no_fix_record_is_present(self):
        for label, kwargs in (
            ("absent member", {"with_fixes_member": False}),
            ("empty list", {"fixes": []}),
            ("null", {"fixes": None}),
        ):
            with self.subTest(label):
                sb = self.accepted_sandbox(**kwargs)
                value = sb.run_ok()
                self.assertEqual(self.kinds(value), ["artifact", "artifact", "worker_run"])

    def test_ac2_empty_written_artifacts_with_a_fix_hold_the_fix_then_the_run(self):
        sb = self.accepted_sandbox(written=[], fixes=[declared_fix()])
        value = sb.run_ok()
        self.assertEqual(self.kinds(value), ["other_feature_doc_fix", "worker_run"])

    def test_ac2_no_fix_and_no_artifact_holds_only_the_run(self):
        sb = self.accepted_sandbox(written=[], fixes=[])
        value = sb.run_ok()
        self.assertEqual(self.kinds(value), ["worker_run"])

    def test_ac2_a_failed_result_has_no_records_whatever_it_declares(self):
        sb = self.accepted_sandbox(written=[NEW, GONE], fixes=[declared_fix()])
        value = sb.run_ok()
        self.assertIsNotNone(value["artifact_validation_failure"])
        self.assertIsNone(value["phase_state_write"])

    def test_ac2_each_record_is_accepted_by_phase_state_upsert(self):
        sb = self.accepted_sandbox(fixes=[declared_fix(FIX_ONE), declared_fix(FIX_TWO)])
        value = sb.run_ok()
        self.assertEqual(self.kinds(value).count("other_feature_doc_fix"), 2)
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
        for number, record in enumerate(value["phase_state_write"]):
            with self.subTest(record=number, kind=record["kind"]):
                record_file = sb.docs / f"record-{number}.json"
                sb.write_json(record_file, record)
                completed = subprocess.run(
                    [sys.executable, "-B", str(PHASE_STATE), "upsert", "--file", str(state_file), "--record", str(record_file)],
                    cwd=sb.root,
                    env=sb.environment(),
                    capture_output=True,
                    text=True,
                    stdin=subprocess.DEVNULL,
                )
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                self.assertEqual(json.loads(completed.stdout), {"result": "written"})


# ---------------------------------------------------------------------------
# AC-3: a declared fix of the wrong shape
# ---------------------------------------------------------------------------


class TestAC3MalformedFix(AcceptedReturnCase):
    BAD_FIXES = (
        ("a string", "feature-docs/other-feature/SPEC.md"),
        ("a number", 5),
        ("null", None),
        ("a list", [FIX_ONE, "c", "r"]),
        ("no path", {"change": "c", "reason": "r"}),
        ("no change", {"path": FIX_ONE, "reason": "r"}),
        ("no reason", {"path": FIX_ONE, "change": "c"}),
        ("a non-string path", {"path": 5, "change": "c", "reason": "r"}),
        ("a non-string change", {"path": FIX_ONE, "change": None, "reason": "r"}),
        ("a non-string reason", {"path": FIX_ONE, "change": "c", "reason": ["r"]}),
    )

    def test_ac3_a_declared_fix_of_the_wrong_shape_exits_2_with_nothing_on_stdout(self):
        for label, bad in self.BAD_FIXES:
            for position in (0, 1):
                with self.subTest(fix=label, position=position):
                    fixes = [declared_fix(FIX_ONE), declared_fix(FIX_TWO)]
                    fixes[position] = bad
                    sb = self.accepted_sandbox(fixes=fixes)
                    sb.assert_exit_2(sb.run())
                    sb.assert_private_directory_gone()

    def test_ac3_a_fixes_member_that_is_not_a_list_exits_2(self):
        for label, bad in (("a string", "x"), ("a mapping", declared_fix()), ("a number", 3)):
            with self.subTest(label):
                sb = self.accepted_sandbox(fixes=bad)
                sb.assert_exit_2(sb.run())

    def test_ac3_the_shape_the_planner_declares_is_the_control(self):
        sb = self.accepted_sandbox(fixes=[declared_fix(FIX_ONE), declared_fix(FIX_TWO)])
        value = sb.run_ok()
        self.assertEqual(value["verdict"], "ok")
        self.assertIsNotNone(value["phase_state_write"])

    def test_ac3_a_run_that_stores_nothing_is_not_failed_by_the_fixes(self):
        # `phase_state_write` is null for a failure field: the orchestrator
        # handles the result like any failed planner result, as before.
        sb = self.accepted_sandbox(written=[NEW, GONE], fixes=[5])
        value = sb.run_ok()
        self.assertIsNotNone(value["artifact_validation_failure"])
        self.assertIsNone(value["phase_state_write"])


# ---------------------------------------------------------------------------
# AC-4: one upsert-many call stores the whole recording write
# ---------------------------------------------------------------------------


class TestAC4OneUpsertManyCall(AcceptedReturnCase):
    def prepared_state(self, sb):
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
        return state_file

    def upsert_many(self, sb, state_file, records):
        records_file = sb.docs / "records.json"
        sb.write_json(records_file, {"records": records})
        completed = subprocess.run(
            [sys.executable, "-B", str(PHASE_STATE), "upsert-many", "--file", str(state_file), "--records", str(records_file)],
            cwd=sb.root,
            env=sb.environment(),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        return json.loads(completed.stdout)

    def load_state(self, sb, state_file):
        completed = subprocess.run(
            [sys.executable, "-B", "-c", LOAD_STATE_SNIPPET, str(state_file)],
            cwd=sb.root,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_ac4_the_phase_state_write_is_written_by_one_call_then_noop(self):
        fixes = [declared_fix(FIX_ONE), declared_fix(FIX_TWO, "Added a row.", "A row was missing.")]
        sb = self.accepted_sandbox(fixes=fixes)
        value = sb.run_ok()
        state_file = self.prepared_state(sb)

        self.assertEqual(self.upsert_many(sb, state_file, value["phase_state_write"]), {"result": "written"})
        stored = self.load_state(sb, state_file)
        self.assertEqual(
            stored["artifacts"],
            [
                {"path": NEW, "sha256": file_digest(sb.repo / NEW), "produced_by": REQUEST_ID},
                {"path": IMPL, "sha256": file_digest(sb.repo / IMPL), "produced_by": REQUEST_ID},
            ],
        )
        self.assertEqual(
            stored["other_feature_doc_fixes"],
            [
                {"path": FIX_ONE, "change": "Reworded section 2.", "reason": "The terms differ.", "produced_by": REQUEST_ID},
                {"path": FIX_TWO, "change": "Added a row.", "reason": "A row was missing.", "produced_by": REQUEST_ID},
            ],
        )
        (run,) = stored["worker_runs"]
        self.assertEqual(run["request_id"], REQUEST_ID)
        self.assertEqual(run["status"], "completed")
        self.assertEqual(run["self_write_set"], [IMPL, NEW])

        before = state_file.read_bytes()
        self.assertEqual(self.upsert_many(sb, state_file, value["phase_state_write"]), {"result": "noop"})
        self.assertEqual(state_file.read_bytes(), before)

    def test_ac4_a_return_without_fixes_is_stored_as_before(self):
        sb = self.accepted_sandbox(fixes=[])
        value = sb.run_ok()
        state_file = self.prepared_state(sb)
        self.assertEqual(self.upsert_many(sb, state_file, value["phase_state_write"]), {"result": "written"})
        self.assertNotIn("other_feature_doc_fixes", self.load_state(sb, state_file))

    def test_ac4_the_same_write_in_a_file_of_another_phase_is_protocol_error_and_stores_nothing(self):
        sb = self.accepted_sandbox(fixes=[declared_fix()])
        value = sb.run_ok()
        state_file = self.prepared_state(sb)
        state = json.loads(state_file.read_text(encoding="utf-8"))
        state["phase"] = "design"
        state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        before = state_file.read_bytes()
        self.assertEqual(self.upsert_many(sb, state_file, value["phase_state_write"]), {"result": "protocol_error"})
        self.assertEqual(state_file.read_bytes(), before)

    def test_ac4_neither_script_leaves_a_trace_in_the_worktree(self):
        sb = self.accepted_sandbox(fixes=[declared_fix()])
        before = tree_state(sb.repo)
        value = sb.run_ok()
        self.assertEqual(tree_state(sb.repo), before)
        state_file = self.prepared_state(sb)
        self.upsert_many(sb, state_file, value["phase_state_write"])
        self.assertEqual(tree_state(sb.repo), before)


# ---------------------------------------------------------------------------
# AC-5: the documents
# ---------------------------------------------------------------------------


def _flat(text):
    """Whitespace-normalize: any run of whitespace becomes one space."""
    return " ".join(text.split())


def _holds_all(text, needles, what):
    flat = _flat(text)
    for needle in needles:
        if _flat(needle) not in flat:
            raise AssertionError("%s lacks: %s" % (what, needle))


def _paragraphs(text):
    return [p for p in text.split("\n\n") if p.strip()]


def _paragraph_starting(text, start):
    found = [p for p in _paragraphs(text) if _flat(p).startswith(_flat(start))]
    if len(found) != 1:
        raise AssertionError("expected one paragraph starting %r, found %d" % (start, len(found)))
    return found[0]


def _region(text, start, end):
    """The paragraphs from the one starting `start` up to, not including, the
    one starting `end`."""
    first = _paragraph_starting(text, start)
    last = _paragraph_starting(text, end)
    return text[text.index(first) : text.index(last)]


def _section_8(text):
    start = text.index("\n## 8. Validation\n")
    end = text.index("\n## 9. ", start)
    return text[start:end]


RECORD_DOCUMENT_START = "`{record_file}` is a JSON document that the orchestrator writes with the Write"
RECORD_DOCUMENT_END = 'The script prints `{"result": "<result>"}` and exits 0.'
KIND_LIST = (
    "`kind` (`packet`, `answer`, `worker_run`, `artifact`, `other_feature_doc_fix`, "
    "`patch` or `classification`)"
)
KIND_NEEDLES = (
    KIND_LIST,
    "An `other_feature_doc_fix` record carries no `key` and no `index`",
    "its `entry` holds exactly `path`, `change`, `reason` and `produced_by`, each a non-empty string",
    "is allowed only in a file whose `phase` is `create-plan`",
    "in a file of any other phase the record answers `protocol_error`",
    "appends the entry to `other_feature_doc_fixes`",
    "equal in all four members to a stored entry is a `noop`",
)
ROW_START = "| `other_feature_doc_fixes` |"
ROW_NEEDLES = (
    "that write's one `upsert-many` call stores one `other_feature_doc_fix` record per declared fix",
    "`references/phases/create-plan-phase.md`, section 8",
    "`references/phases/create-plan-phase.md`, section 12",
)
FIXES_START = "**Other-feature document fixes.**"
FIXES_NEEDLES = (
    "the fixes are `other_feature_doc_fix` records of `phase_state_write`, stored by the one `upsert-many` call",
    "That is the same write that records layer 5 and `self_write_set`",
    "`references/phase-state.md` defines the record",
)


def _table_row(text, start):
    found = [line for line in text.split("\n") if line.startswith(start)]
    if len(found) != 1:
        raise AssertionError("expected one table row starting %r, found %d" % (start, len(found)))
    return found[0]


class TestAC5Documents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase_state = PHASE_STATE_DOC.read_text(encoding="utf-8")
        cls.create_plan = CREATE_PLAN_DOC.read_text(encoding="utf-8")

    def kind_paragraph(self, text=None):
        return _region(self.phase_state if text is None else text, RECORD_DOCUMENT_START, RECORD_DOCUMENT_END)

    def check_kind(self, paragraph):
        _holds_all(paragraph, KIND_NEEDLES, "the record document paragraphs of phase-state.md")

    def check_row(self, row):
        _holds_all(row, ROW_NEEDLES, "the other_feature_doc_fixes row of phase-state.md")

    def fixes_paragraph(self, section=None):
        return _paragraph_starting(_section_8(self.create_plan) if section is None else section, FIXES_START)

    def check_fixes(self, paragraph):
        _holds_all(paragraph, FIXES_NEEDLES, "section 8's fixes paragraph")

    def test_ac5_phase_state_lists_the_kind_with_its_shape_and_its_create_plan_only_rule(self):
        self.check_kind(self.kind_paragraph())

    def test_ac5_phase_state_names_the_upsert_many_call_as_the_writer_of_the_list(self):
        self.check_row(_table_row(self.phase_state, ROW_START))

    def test_ac5_section_8_states_the_fixes_are_records_of_the_one_upsert_many_call(self):
        self.check_fixes(self.fixes_paragraph())

    def test_ac5_the_record_kind_is_listed_once_beside_the_other_kinds_in_phase_state(self):
        self.assertEqual(_flat(self.phase_state).count(_flat(KIND_LIST)), 1)

    # -- negative proofs ----------------------------------------------------

    def forged_without(self, text, needle):
        flat = _flat(text)
        self.assertIn(_flat(needle), flat)
        return flat.replace(_flat(needle), "")

    def test_the_matchers_reject_each_missing_needle(self):
        cases = (
            (self.kind_paragraph(), KIND_NEEDLES, self.check_kind),
            (_table_row(self.phase_state, ROW_START), ROW_NEEDLES, self.check_row),
            (self.fixes_paragraph(), FIXES_NEEDLES, self.check_fixes),
        )
        for text, needles, check in cases:
            for needle in needles:
                with self.subTest(needle=needle):
                    forged = self.forged_without(text, needle)
                    with self.assertRaises(AssertionError):
                        check(forged)


if __name__ == "__main__":
    unittest.main()
