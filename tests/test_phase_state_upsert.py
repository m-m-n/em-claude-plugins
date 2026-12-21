"""Black-box tests of em-workflow/scripts/phase-state.py `upsert`.

Covers AC-1 to AC-5 of feature-docs/workflow-transition-script/tasks/task0001.md
(FR7, FR11, NFR3, NFR4, NFR6; TS-1, TS-18; TM-6, TM-7), in the classes named
TestAC<n>...: the idempotency and identity rules per record kind (AC-1), the
worker_runs status transitions (AC-2), the one-time `self_write_set` and the
classification position rule (AC-3), the protocol errors and the pre-write
structural gate (AC-4), and the exit codes, safe load, argument handling and
side-effect freedom (AC-5).

The command runs as a child process, `python3 phase-state.py upsert --file F
--record J`, and is never imported, so this module imports the standard library
only. Fixtures are phase-state documents derived from the committed valid
fixture under em-workflow/references/fixtures/phase-state/ without modifying
it. They are written as JSON text, which the script's YAML load reads
unchanged; because of that, a run that answers `noop` or `protocol_error` is
checked by comparing the file bytes before and after. A run that answers
`written` is checked by behaviour: the same record again answers `noop`, a
diverging one answers `protocol_error`, and the validator CLI accepts the file.

The child process runs with the inherited bytecode setting cleared, so a
`__pycache__` written by a loaded sibling module would show up (AC-5).

The classes named TestTask5AC<n>... cover AC-1 to AC-4 of
feature-docs/workflow-transition-script/tasks/task0005.md (FR7, FR8, FR11;
TS-29, TS-30; TM-6, TM-7): a pre-change `classification` mapping kept as entry 0
with the append after it (AC-1), a phase-state file that repeats a mapping key
(AC-2), the whole-candidate validation that also precedes `noop` (AC-3), and the
link-free `{root}/feature-docs/{feature}/phase-state/{name}.yaml` path with the
write kept inside the checked directory (AC-4). Every fixture lives at that path
shape. A result that rewrites the file is read back through a child interpreter
(`LOAD_STATE_SNIPPET`), so this module still imports the standard library only.
"""

import copy
import dataclasses
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "em-workflow" / "scripts"
SCRIPT = SCRIPTS_DIR / "phase-state.py"
VALIDATOR = SCRIPTS_DIR / "validate-worker-output.py"
FIXTURE_ROOT = REPO_ROOT / "em-workflow" / "references" / "fixtures" / "phase-state"
BASE_FIXTURE = FIXTURE_ROOT / "initialized" / "valid-initialized" / "input.json"

NOOP = "noop"
WRITTEN = "written"
PROTOCOL_ERROR = "protocol_error"
RESULTS = (NOOP, WRITTEN, PROTOCOL_ERROR)

# Text that must never reach stdout or stderr (NFR3): it is planted in the
# record or the phase-state file of the runs that check this.
ECHO = "ECHO-MARKER-7f3a91"

PACKET_ID = "create-plan-q0001"
QUESTION_ID = "requirement.fr4.tbd-resolution"
DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64
DIGEST_C = "sha256:" + "c" * 64
ARTIFACT_PATH = "feature-docs/example/IMPLEMENTATION.md"

RUN_STATUSES = (
    "dispatched",
    "needs_user_input",
    "completed",
    "blocked",
    "invalid_input",
    "stale_input",
    "failed",
    "discarded_stale",
)
# The transition table of references/phase-state.md ("worker_runs[].status
# transitions"): dispatched to any returned status or to discarded_stale, and
# completed to discarded_stale. Nothing leaves discarded_stale.
ALLOWED_TRANSITIONS = frozenset(
    {("dispatched", s) for s in RUN_STATUSES if s != "dispatched"}
    | {("completed", "discarded_stale")}
)


# ---------------------------------------------------------------------------
# Documents and entries
# ---------------------------------------------------------------------------


def base_document():
    return json.loads(BASE_FIXTURE.read_text(encoding="utf-8"))


def packet_entry(status="issued"):
    return {
        "status": status,
        "issued_at": "2026-08-02T15:50:00+09:00",
        "questions": [{"question_id": QUESTION_ID, "status": status}],
    }


def answer_entry(**over):
    entry = {
        "packet_id": PACKET_ID,
        "answered_at": "2026-08-02T16:00:00+09:00",
        "source": "user",
        "answer_mode": "select_or_freeform",
        "selected_option_ids": ["assume"],
        "freeform": "first answer",
        "normalized_answer": "first answer",
    }
    entry.update(over)
    return entry


def run_entry(request_id="create-plan-run-0001", status="dispatched", **over):
    entry = {
        "request_id": request_id,
        "status": status,
        "input_digest": DIGEST_A,
        "output_digest": None,
    }
    entry.update(over)
    return entry


def artifact_entry(path=ARTIFACT_PATH, produced_by="create-plan-run-0001", sha256=DIGEST_A):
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


@dataclasses.dataclass
class Spec:
    """One record kind: its record, its stored form, and its diverging forms."""

    label: str
    kind: str
    entry: dict
    divergences: dict  # label -> a different entry of the same identity
    seed: object  # (document, entry) -> None: store the entry in the document
    ident: dict  # {"key": K} or {"index": N} or {}

    def record(self, entry=None):
        record = {"kind": self.kind}
        record.update(self.ident)
        record["entry"] = copy.deepcopy(self.entry if entry is None else entry)
        return record

    def seeded(self):
        document = base_document()
        self.seed(document, copy.deepcopy(self.entry))
        return document


def _seed_packet(document, entry):
    document["packets"][PACKET_ID] = entry


def _seed_answer(document, entry):
    document["answers"][QUESTION_ID] = entry


def _seed_run(document, entry):
    document["worker_runs"].append(entry)


def _seed_artifact(document, entry):
    document["artifacts"].append(entry)


def _seed_patch(document, entry):
    document["patches"].append(entry)


def _seed_classification(document, entry):
    document["classification"] = [entry]


SPECS = (
    Spec(
        "packet", "packet", packet_entry(),
        {"status changed only": packet_entry(status="answered")},
        _seed_packet, {"key": PACKET_ID},
    ),
    Spec(
        "answer without question_id", "answer", answer_entry(),
        {"re-answered": answer_entry(freeform="second answer", normalized_answer="second answer")},
        _seed_answer, {"key": QUESTION_ID},
    ),
    Spec(
        "answer with question_id", "answer", answer_entry(question_id=QUESTION_ID),
        {"re-answered": answer_entry(question_id=QUESTION_ID, freeform="second answer",
                                     normalized_answer="second answer")},
        _seed_answer, {"key": QUESTION_ID},
    ),
    Spec(
        "worker_run", "worker_run", run_entry(),
        {"input_digest changed": run_entry(input_digest=DIGEST_B)},
        _seed_run, {},
    ),
    Spec(
        "artifact", "artifact", artifact_entry(),
        {"sha256 changed": artifact_entry(sha256=DIGEST_B)},
        _seed_artifact, {},
    ),
    Spec(
        "patch", "patch", patch_entry(),
        {
            "status changed only": patch_entry(status="applied"),
            "base_workflow_blob changed": patch_entry(base_workflow_blob="0123abc"),
        },
        _seed_patch, {},
    ),
    Spec(
        "classification", "classification", classification_entry(),
        {"verdict changed": classification_entry(verdict="not_applicable", evidence_ids=[])},
        _seed_classification, {"index": 0},
    ),
)


# ---------------------------------------------------------------------------
# Running the command
# ---------------------------------------------------------------------------


def child_environment(**extra):
    env = dict(os.environ)
    # The inherited bytecode setting is cleared: a sibling module loaded
    # without the script turning bytecode off would write a __pycache__.
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    env.update(extra)
    return env


# Reads a YAML file as JSON in a child interpreter: the script writes its
# result with PyYAML, and this module imports the standard library only.
LOAD_STATE_SNIPPET = (
    "import json, sys, yaml\n"
    "with open(sys.argv[1], encoding='utf-8') as handle:\n"
    "    print(json.dumps(yaml.safe_load(handle)))\n"
)


def list_tree(root):
    found = []
    for directory, subdirectories, files in os.walk(root):
        for name in subdirectories + files:
            found.append(os.path.relpath(os.path.join(directory, name), root))
    return sorted(found)


class UpsertCase(unittest.TestCase):
    def setUp(self):
        # Without this a missing script makes the interpreter itself exit 2
        # with empty stdout, which would satisfy the exit-2 checks vacuously.
        self.assertTrue(
            SCRIPT.is_file(),
            "the script under test does not exist: em-workflow/scripts/phase-state.py")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        # The trusted root is self.tmp; the phase-state file sits at
        # {root}/feature-docs/{feature}/phase-state/{name}.yaml.
        self.state_dir = self.tmp / "feature-docs" / "example" / "phase-state"
        self.state_dir.mkdir(parents=True)
        self.phase_file = self.state_dir / "create-plan.yaml"
        self.record_file = self.tmp / "record.json"

    # -- files -------------------------------------------------------------

    def write_state(self, document):
        self.phase_file.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    def write_state_text(self, text):
        self.phase_file.write_text(text, encoding="utf-8")

    def write_record(self, record):
        text = record if isinstance(record, str) else json.dumps(record)
        self.record_file.write_text(text, encoding="utf-8")

    # -- running -----------------------------------------------------------

    def command(self, *args, script=SCRIPT, env=None):
        return subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True, text=True, cwd=self.tmp,
            env=env if env is not None else child_environment(),
            stdin=subprocess.DEVNULL,
        )

    def run_upsert(self, record, script=SCRIPT, env=None):
        self.write_record(record)
        return self.command(
            "upsert", "--file", str(self.phase_file), "--record", str(self.record_file),
            script=script, env=env)

    def upsert(self, record, script=SCRIPT, env=None):
        """Run the command, check that it printed exactly one result document
        with exit 0, and return the result word."""
        completed = self.run_upsert(record, script=script, env=env)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        document = json.loads(completed.stdout)
        self.assertEqual(list(document), ["result"], completed.stdout)
        self.assertIn(document["result"], RESULTS)
        self.assertEqual(completed.stdout.strip().count("\n"), 0, completed.stdout)
        self.assertNotIn(ECHO, completed.stdout + completed.stderr)
        return document["result"]

    def expect(self, expected, record, note=""):
        """Run `record` and require the result `expected`. `noop` and
        `protocol_error` leave the file bytes alone; `written` changes them.
        Whatever the result, no stray file is left beside the phase-state."""
        before = self.phase_file.read_bytes()
        result = self.upsert(record)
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

    def assertValidatorAccepts(self, note=""):
        completed = subprocess.run(
            [sys.executable, "-B", str(VALIDATOR), "--kind", "phase-state",
             "--worker", "implementation-planner", "--input", str(self.phase_file)],
            capture_output=True, text=True, stdin=subprocess.DEVNULL,
            env=child_environment())
        self.assertEqual(completed.returncode, 0, f"{note}: {completed.stdout}{completed.stderr}")

    def assertExit1WithNothingChanged(self, completed, note=""):
        self.assertEqual(completed.returncode, 1, f"{note}: {completed.stdout}{completed.stderr}")
        self.assertEqual(completed.stdout, "", note)
        self.assertNotIn(ECHO, completed.stderr, note)


# ---------------------------------------------------------------------------
# AC-1: the idempotency rules for every kind
# ---------------------------------------------------------------------------


class TestAC1EveryKind(UpsertCase):
    def test_a_new_identity_is_written_and_the_same_record_again_is_noop(self):
        for spec in SPECS:
            with self.subTest(kind=spec.label):
                self.write_state(base_document())
                self.expect(WRITTEN, spec.record(), spec.label)
                self.assertValidatorAccepts(spec.label)
                written = self.phase_file.read_bytes()
                self.expect(NOOP, spec.record(), spec.label)
                self.assertEqual(self.phase_file.read_bytes(), written)

    def test_a_written_entry_diverging_afterwards_is_protocol_error(self):
        for spec in SPECS:
            for label, entry in spec.divergences.items():
                with self.subTest(kind=spec.label, divergence=label):
                    self.write_state(base_document())
                    self.expect(WRITTEN, spec.record(), spec.label)
                    self.expect(PROTOCOL_ERROR, spec.record(entry), label)

    def test_restating_an_existing_identity_with_equal_content_is_noop(self):
        for spec in SPECS:
            with self.subTest(kind=spec.label):
                self.write_state(spec.seeded())
                self.expect(NOOP, spec.record(), spec.label)

    def test_restating_an_existing_identity_with_different_content_is_protocol_error(self):
        for spec in SPECS:
            for label, entry in spec.divergences.items():
                with self.subTest(kind=spec.label, divergence=label):
                    self.write_state(spec.seeded())
                    self.expect(PROTOCOL_ERROR, spec.record(entry), label)

    def test_re_answering_a_question_with_different_content_is_protocol_error(self):
        document = base_document()
        document["answers"][QUESTION_ID] = answer_entry()
        self.write_state(document)
        record = {"kind": "answer", "key": QUESTION_ID,
                  "entry": answer_entry(selected_option_ids=["reject"], freeform=None,
                                        answer_mode="single_select")}
        self.expect(PROTOCOL_ERROR, record)

    def test_a_packet_restated_with_a_different_status_is_protocol_error(self):
        document = base_document()
        document["packets"][PACKET_ID] = packet_entry(status="issued")
        self.write_state(document)
        for status in ("answered", "obsolete"):
            with self.subTest(status=status):
                record = {"kind": "packet", "key": PACKET_ID, "entry": packet_entry(status=status)}
                self.expect(PROTOCOL_ERROR, record)

    def test_a_patch_restated_with_a_different_status_is_protocol_error(self):
        document = base_document()
        document["patches"].append(patch_entry(status="proposed"))
        self.write_state(document)
        for status in ("validated", "applied", "rejected"):
            with self.subTest(status=status):
                self.expect(PROTOCOL_ERROR, {"kind": "patch", "entry": patch_entry(status=status)})

    def test_an_artifact_is_identified_by_its_path_and_producer(self):
        document = base_document()
        document["artifacts"].append(artifact_entry())
        self.write_state(document)
        other_producer = {"kind": "artifact", "entry": artifact_entry(produced_by="create-plan-run-0002")}
        other_path = {"kind": "artifact", "entry": artifact_entry(path="feature-docs/example/SPEC.md")}
        self.expect(WRITTEN, other_producer, "same path, other producer")
        self.expect(WRITTEN, other_path, "other path, same producer")
        # Each identity now stands on its own.
        self.expect(NOOP, other_producer)
        self.expect(NOOP, other_path)
        self.expect(NOOP, {"kind": "artifact", "entry": artifact_entry()})
        self.expect(PROTOCOL_ERROR, {"kind": "artifact", "entry": artifact_entry(sha256=DIGEST_B)})
        self.expect(PROTOCOL_ERROR, {"kind": "artifact", "entry": artifact_entry(
            produced_by="create-plan-run-0002", sha256=DIGEST_C)})

    def test_a_new_entry_leaves_the_existing_ones_in_place(self):
        document = base_document()
        document["patches"].append(patch_entry())
        document["worker_runs"].append(run_entry())
        self.write_state(document)
        self.expect(WRITTEN, {"kind": "patch", "entry": patch_entry(patch_id="create-plan-p0002")})
        self.expect(NOOP, {"kind": "patch", "entry": patch_entry()})
        self.expect(NOOP, {"kind": "patch", "entry": patch_entry(patch_id="create-plan-p0002")})
        self.expect(NOOP, {"kind": "worker_run", "entry": run_entry()})
        self.assertValidatorAccepts()

    def test_a_stored_equal_value_of_another_type_is_a_different_value(self):
        # JSON true / 1 and 1 / 1.0 compare equal in Python; a restatement is
        # judged on type as well as value.
        document = base_document()
        document["patches"].append(patch_entry(base_workflow_blob=1))
        self.write_state(document)
        self.expect(PROTOCOL_ERROR, {"kind": "patch", "entry": patch_entry(base_workflow_blob=True)})
        self.expect(PROTOCOL_ERROR, {"kind": "patch", "entry": patch_entry(base_workflow_blob=1.0)})
        self.expect(NOOP, {"kind": "patch", "entry": patch_entry(base_workflow_blob=1)})

    def test_the_file_keeps_its_key_order_and_mode_and_leaves_no_temporary_file(self):
        # Top-level keys in a deliberately unsorted order (the YAML dump
        # default would sort them).
        document = base_document()
        order = ["status", "feature", "phase", "schema_version", "generation",
                 "worker_runs", "packets", "answers", "artifacts", "patches"]
        ordered = {key: document[key] for key in order}
        ordered.update({k: v for k, v in document.items() if k not in ordered})
        self.write_state(ordered)
        os.chmod(self.phase_file, 0o640)
        entry = patch_entry(zeta_note="z", alpha_note="a", mid_note="m")
        self.expect(WRITTEN, {"kind": "patch", "entry": entry})
        text = self.phase_file.read_text(encoding="utf-8")
        top_level = re.findall(r"^([A-Za-z_]+):", text, re.MULTILINE)
        self.assertEqual(top_level, list(ordered))
        self.assertLess(text.index("zeta_note"), text.index("alpha_note"))
        self.assertLess(text.index("alpha_note"), text.index("mid_note"))
        self.assertEqual(stat.S_IMODE(os.stat(self.phase_file).st_mode), 0o640)
        self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name])


# ---------------------------------------------------------------------------
# AC-2: worker_runs status transitions
# ---------------------------------------------------------------------------


class TestAC2WorkerRunTransitions(UpsertCase):
    def seed_run(self, status, **over):
        document = base_document()
        document["worker_runs"].append(run_entry(status=status, **over))
        self.write_state(document)

    def test_every_pair_of_statuses_is_judged_by_the_transition_table(self):
        for old in RUN_STATUSES:
            for new in RUN_STATUSES:
                with self.subTest(old=old, new=new):
                    self.seed_run(old)
                    record = {"kind": "worker_run", "entry": run_entry(status=new)}
                    if old == new:
                        self.expect(NOOP, record)
                    elif (old, new) in ALLOWED_TRANSITIONS:
                        self.expect(WRITTEN, record)
                        self.assertValidatorAccepts(f"{old} -> {new}")
                        self.expect(NOOP, record)
                        # The old status is no longer reachable from the new one.
                        self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(status=old)})
                    else:
                        self.expect(PROTOCOL_ERROR, record)

    def test_nothing_leaves_discarded_stale(self):
        for new in RUN_STATUSES:
            if new == "discarded_stale":
                continue
            with self.subTest(new=new):
                self.seed_run("discarded_stale")
                self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(status=new)})

    def test_completed_to_failed_is_not_in_the_table(self):
        self.seed_run("completed")
        self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(status="failed")})

    def test_a_difference_in_another_field_is_protocol_error_even_on_an_allowed_transition(self):
        for label, over in (
            ("input_digest", {"input_digest": DIGEST_B}),
            ("a new field", {"dispatch_digest_inputs": {"feature-docs/example/SPEC.md": DIGEST_A}}),
        ):
            with self.subTest(field=label):
                self.seed_run("dispatched")
                self.expect(PROTOCOL_ERROR, {"kind": "worker_run",
                                             "entry": run_entry(status="completed", **over)})
                # Without the status change the same difference is an error too.
                self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(**over)})

    def test_output_digest_is_added_once_when_leaving_dispatched_for_a_returned_status(self):
        for new in [s for s in RUN_STATUSES if s not in ("dispatched", "discarded_stale")]:
            with self.subTest(new=new):
                self.seed_run("dispatched")
                record = {"kind": "worker_run",
                          "entry": run_entry(status=new, output_digest=DIGEST_B)}
                self.expect(WRITTEN, record)
                self.expect(NOOP, record)
                # Once stored, the digest never changes or goes away.
                self.expect(PROTOCOL_ERROR, {"kind": "worker_run",
                                             "entry": run_entry(status=new, output_digest=DIGEST_A)})
                self.expect(PROTOCOL_ERROR, {"kind": "worker_run",
                                             "entry": run_entry(status=new, output_digest=None)})

    def test_output_digest_is_not_added_outside_the_return_transition(self):
        cases = (
            ("without a status change", "dispatched", "dispatched"),
            ("dispatched to discarded_stale", "dispatched", "discarded_stale"),
            ("completed to discarded_stale", "completed", "discarded_stale"),
            ("restating completed", "completed", "completed"),
        )
        for label, old, new in cases:
            with self.subTest(case=label):
                self.seed_run(old)
                self.expect(PROTOCOL_ERROR, {"kind": "worker_run",
                                             "entry": run_entry(status=new, output_digest=DIGEST_B)})

    def test_a_field_missing_from_the_record_is_a_difference(self):
        self.seed_run("dispatched", dispatch_digest_inputs={"feature-docs/example/SPEC.md": DIGEST_A})
        self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(status="completed")})
        # The same record with the field restated is the transition.
        self.expect(WRITTEN, {"kind": "worker_run", "entry": run_entry(
            status="completed", dispatch_digest_inputs={"feature-docs/example/SPEC.md": DIGEST_A})})

    def test_a_status_missing_from_the_record_is_protocol_error(self):
        self.seed_run("dispatched")
        entry = run_entry()
        del entry["status"]
        self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": entry})


# ---------------------------------------------------------------------------
# AC-3: self_write_set and classification
# ---------------------------------------------------------------------------


class TestAC3SelfWriteSet(UpsertCase):
    SET_A = ["feature-docs/example/IMPLEMENTATION.md"]
    SET_B = ["feature-docs/example/IMPLEMENTATION.md", "feature-docs/example/VERIFICATION.md"]

    def seed_run(self, status="completed", **over):
        document = base_document()
        document["worker_runs"].append(run_entry(status=status, **over))
        self.write_state(document)

    def test_adding_self_write_set_to_an_entry_that_lacks_it_is_written_once(self):
        self.seed_run()
        record = {"kind": "worker_run", "entry": run_entry(status="completed", self_write_set=self.SET_A)}
        self.expect(WRITTEN, record)
        self.assertValidatorAccepts()
        self.expect(NOOP, record)

    def test_a_different_value_afterwards_is_protocol_error(self):
        self.seed_run()
        self.expect(WRITTEN, {"kind": "worker_run",
                              "entry": run_entry(status="completed", self_write_set=self.SET_A)})
        for label, value in (("another set", self.SET_B), ("an empty set", []), ("null", None)):
            with self.subTest(value=label):
                self.expect(PROTOCOL_ERROR, {"kind": "worker_run",
                                             "entry": run_entry(status="completed", self_write_set=value)})

    def test_the_same_paths_in_another_order_are_a_different_value(self):
        self.seed_run(self_write_set=self.SET_B)
        self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(
            status="completed", self_write_set=list(reversed(self.SET_B)))})

    def test_a_record_without_self_write_set_after_it_was_stored_is_protocol_error(self):
        self.seed_run(self_write_set=self.SET_A)
        self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(status="completed")})

    def test_a_stored_equal_self_write_set_is_noop(self):
        self.seed_run(self_write_set=self.SET_A)
        self.expect(NOOP, {"kind": "worker_run",
                           "entry": run_entry(status="completed", self_write_set=self.SET_A)})

    def test_a_status_transition_and_the_one_time_add_in_one_record_is_written(self):
        self.seed_run(status="dispatched")
        record = {"kind": "worker_run", "entry": run_entry(status="completed", self_write_set=self.SET_A)}
        self.expect(WRITTEN, record)
        self.expect(NOOP, record)

    def test_the_one_time_add_does_not_excuse_a_forbidden_transition(self):
        self.seed_run(status="discarded_stale")
        self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(
            status="completed", self_write_set=self.SET_A)})

    def test_the_one_time_add_does_not_excuse_a_difference_in_another_field(self):
        self.seed_run()
        self.expect(PROTOCOL_ERROR, {"kind": "worker_run", "entry": run_entry(
            status="completed", input_digest=DIGEST_B, self_write_set=self.SET_A)})


class TestAC3Classification(UpsertCase):
    def classification_document(self, count):
        document = base_document()
        if count:
            document["classification"] = [
                classification_entry(evidence_ids=[f"FR{n}"]) for n in range(count)]
        return document

    def record(self, index, **over):
        return {"kind": "classification", "index": index,
                "entry": classification_entry(evidence_ids=[f"FR{index}"], **over)}

    def test_index_equal_to_the_list_length_is_written_when_no_list_exists_yet(self):
        self.write_state(self.classification_document(0))
        self.expect(WRITTEN, self.record(0))
        self.assertValidatorAccepts()
        self.expect(NOOP, self.record(0))

    def test_index_equal_to_the_list_length_is_written(self):
        for length in (1, 2, 3):
            with self.subTest(length=length):
                self.write_state(self.classification_document(length))
                self.expect(WRITTEN, self.record(length))
                self.assertValidatorAccepts()
                self.expect(NOOP, self.record(length))
                # The entries before it stay as they were.
                for earlier in range(length):
                    self.expect(NOOP, self.record(earlier))

    def test_the_same_entry_at_an_existing_index_is_noop(self):
        self.write_state(self.classification_document(3))
        for index in range(3):
            with self.subTest(index=index):
                self.expect(NOOP, self.record(index))

    def test_a_different_entry_at_an_existing_index_is_protocol_error(self):
        self.write_state(self.classification_document(3))
        for index in range(3):
            with self.subTest(index=index):
                self.expect(PROTOCOL_ERROR, self.record(index, decision="stop", reason="r"))
                self.expect(PROTOCOL_ERROR, {"kind": "classification", "index": index,
                                             "entry": classification_entry(evidence_ids=["FR99"])})

    def test_an_index_beyond_the_list_length_is_protocol_error(self):
        for length in (0, 1, 2):
            for beyond in (length + 1, length + 2, 99):
                with self.subTest(length=length, index=beyond):
                    self.write_state(self.classification_document(length))
                    self.expect(PROTOCOL_ERROR, self.record(beyond))


# ---------------------------------------------------------------------------
# AC-4: protocol errors and the pre-write structural gate
# ---------------------------------------------------------------------------


def packet_record():
    return {"kind": "packet", "key": PACKET_ID, "entry": packet_entry()}


def with_changes(record, **changes):
    changed = copy.deepcopy(record)
    changed.update(changes)
    return changed


def without(record, *names):
    changed = copy.deepcopy(record)
    for name in names:
        del changed[name]
    return changed


VALIDATOR_REJECTED = (
    ("a patch with an unknown status",
     {"kind": "patch", "entry": patch_entry(status="bogus")}),
    ("a patch id off the pattern",
     {"kind": "patch", "entry": patch_entry(patch_id="Not A Patch Id")}),
    ("a worker_run with an unknown status",
     {"kind": "worker_run", "entry": run_entry(status="bogus")}),
    ("a packet with an unknown status",
     {"kind": "packet", "key": PACKET_ID, "entry": packet_entry(status="bogus")}),
    ("a packet key off the pattern",
     {"kind": "packet", "key": "Not A Packet Id", "entry": packet_entry()}),
    ("an answer with an unknown answer_mode",
     {"kind": "answer", "key": QUESTION_ID, "entry": answer_entry(answer_mode="not-a-real-mode")}),
    ("an answer with an unknown source",
     {"kind": "answer", "key": QUESTION_ID, "entry": answer_entry(source="not-a-source")}),
    ("a freeform answer without text",
     {"kind": "answer", "key": QUESTION_ID,
      "entry": answer_entry(answer_mode="freeform", selected_option_ids=[], freeform=None)}),
    ("a spec_gap classification without evidence",
     {"kind": "classification", "index": 0,
      "entry": classification_entry(verdict="spec_gap", evidence_ids=[])}),
    ("a classification with an unknown classifier",
     {"kind": "classification", "index": 0, "entry": classification_entry(classifier="nobody")}),
    ("a stop classification without a reason",
     {"kind": "classification", "index": 0, "entry": classification_entry(decision="stop")}),
)

SHAPE_ERRORS = (
    ("an unknown kind", with_changes(packet_record(), kind="banana")),
    ("the kind spec_change",
     {"kind": "spec_change", "entry": {"reason": "r", "origin_kind": "review", "origin_id": "x",
                                       "recorded_at_commit": "a3c91f2", "consumed": False,
                                       "replan_authorized": True}}),
    ("the kind resolved_input_cache",
     {"kind": "resolved_input_cache", "key": "design_system_candidates", "entry": {"paths": []}}),
    ("a missing kind", without(packet_record(), "kind")),
    ("a kind that is a number", with_changes(packet_record(), kind=5)),
    ("a kind that is a list", with_changes(packet_record(), kind=["packet"])),
    ("a kind that is null", with_changes(packet_record(), kind=None)),
    ("a packet without key", without(packet_record(), "key")),
    ("a packet with an empty key", with_changes(packet_record(), key="")),
    ("a packet with a numeric key", with_changes(packet_record(), key=5)),
    ("an answer without key", {"kind": "answer", "entry": answer_entry()}),
    ("a classification without index", {"kind": "classification", "entry": classification_entry()}),
    ("a classification with a negative index",
     {"kind": "classification", "index": -1, "entry": classification_entry()}),
    ("a classification with a boolean index",
     {"kind": "classification", "index": True, "entry": classification_entry()}),
    ("a classification with a string index",
     {"kind": "classification", "index": "0", "entry": classification_entry()}),
    ("a classification with a float index",
     {"kind": "classification", "index": 0.0, "entry": classification_entry()}),
    ("an extra top-level key", with_changes(packet_record(), extra="x")),
    ("a worker_run with a key", {"kind": "worker_run", "key": "x", "entry": run_entry()}),
    ("an artifact with a key", {"kind": "artifact", "key": "x", "entry": artifact_entry()}),
    ("a patch with a key", {"kind": "patch", "key": "x", "entry": patch_entry()}),
    ("a classification with a key",
     {"kind": "classification", "key": "x", "index": 0, "entry": classification_entry()}),
    ("a packet with an index", with_changes(packet_record(), index=0)),
    ("a worker_run with an index", {"kind": "worker_run", "index": 0, "entry": run_entry()}),
    ("a missing entry", without(packet_record(), "entry")),
    ("an entry that is a list", with_changes(packet_record(), entry=[])),
    ("an entry that is a string", with_changes(packet_record(), entry="x")),
    ("an entry that is null", with_changes(packet_record(), entry=None)),
    ("an answer whose question_id differs from the key",
     {"kind": "answer", "key": QUESTION_ID, "entry": answer_entry(question_id="another.question")}),
    ("a worker_run without request_id",
     {"kind": "worker_run", "entry": {k: v for k, v in run_entry().items() if k != "request_id"}}),
    ("a worker_run with a numeric request_id",
     {"kind": "worker_run", "entry": run_entry(request_id=5)}),
    ("a patch without patch_id",
     {"kind": "patch", "entry": {k: v for k, v in patch_entry().items() if k != "patch_id"}}),
    ("an artifact without path",
     {"kind": "artifact", "entry": {k: v for k, v in artifact_entry().items() if k != "path"}}),
    ("an artifact without produced_by",
     {"kind": "artifact", "entry": {k: v for k, v in artifact_entry().items() if k != "produced_by"}}),
)

NOT_A_RECORD_OBJECT = (
    ("a list", "[]"),
    ("a string", '"packet"'),
    ("a number", "3"),
    ("null", "null"),
)


class TestAC4ProtocolErrors(UpsertCase):
    def test_a_candidate_that_validate_phase_state_rejects_is_protocol_error(self):
        for label, record in VALIDATOR_REJECTED:
            with self.subTest(case=label):
                self.write_state(base_document())
                self.expect(PROTOCOL_ERROR, record, label)

    def test_a_valid_looking_record_is_rejected_when_the_whole_candidate_is_invalid(self):
        invalid_fixtures = sorted(FIXTURE_ROOT.glob("*/invalid-*/input.json"))
        self.assertGreaterEqual(len(invalid_fixtures), 5, "the invalid phase-state fixtures are missing")
        for fixture in invalid_fixtures:
            with self.subTest(fixture=str(fixture.relative_to(FIXTURE_ROOT))):
                self.write_state_text(fixture.read_text(encoding="utf-8"))
                self.expect(PROTOCOL_ERROR, {"kind": "patch", "entry": patch_entry(patch_id="create-plan-p0042")})

    def test_a_record_with_a_deviating_shape_is_protocol_error(self):
        for label, record in SHAPE_ERRORS:
            with self.subTest(case=label):
                self.write_state(base_document())
                self.expect(PROTOCOL_ERROR, record, label)

    def test_a_record_that_is_not_an_object_is_protocol_error(self):
        for label, text in NOT_A_RECORD_OBJECT:
            with self.subTest(case=label):
                self.write_state(base_document())
                self.expect(PROTOCOL_ERROR, text, label)

    def test_a_deviating_shape_is_judged_even_when_the_entry_would_be_a_noop(self):
        document = base_document()
        document["packets"][PACKET_ID] = packet_entry()
        self.write_state(document)
        self.expect(NOOP, packet_record())
        self.expect(PROTOCOL_ERROR, with_changes(packet_record(), kind="spec_change"))
        self.expect(PROTOCOL_ERROR, with_changes(packet_record(), extra="x"))

    def test_an_answer_with_a_question_id_equal_to_the_key_is_accepted(self):
        self.write_state(base_document())
        self.expect(WRITTEN, {"kind": "answer", "key": QUESTION_ID,
                              "entry": answer_entry(question_id=QUESTION_ID)})
        self.assertValidatorAccepts()

    def test_an_answer_with_a_null_packet_id_is_written(self):
        self.write_state(base_document())
        self.expect(WRITTEN, {"kind": "answer", "key": QUESTION_ID,
                              "entry": answer_entry(packet_id=None)})
        self.assertValidatorAccepts()

    def test_a_section_of_the_wrong_type_is_protocol_error(self):
        for section, record in (
            ("packets", packet_record()),
            ("answers", {"kind": "answer", "key": QUESTION_ID, "entry": answer_entry()}),
            ("worker_runs", {"kind": "worker_run", "entry": run_entry()}),
            ("artifacts", {"kind": "artifact", "entry": artifact_entry()}),
            ("patches", {"kind": "patch", "entry": patch_entry()}),
            ("classification", {"kind": "classification", "index": 0, "entry": classification_entry()}),
        ):
            with self.subTest(section=section):
                document = base_document()
                document[section] = "not a collection"
                self.write_state(document)
                self.expect(PROTOCOL_ERROR, record)


class TestAC4ValidatorLoad(UpsertCase):
    """The sibling validator is loaded from the script's own directory."""

    copies = 0

    def plugin_copy(self, validator_text=None, with_validator=True):
        """A scratch plugin tree holding the script and, when asked, a validator
        beside it: the real one, or one with the given source text."""
        self.copies += 1
        scripts = self.tmp / f"plugin-{self.copies}" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(SCRIPT, scripts / SCRIPT.name)
        target = scripts / VALIDATOR.name
        if validator_text is not None:
            target.write_text(validator_text, encoding="utf-8")
        elif with_validator:
            shutil.copy2(VALIDATOR, target)
        return scripts

    def test_the_copy_with_the_real_validator_writes(self):
        # Control for the cases below: the copied layout itself works.
        scripts = self.plugin_copy()
        self.write_state(base_document())
        self.assertEqual(self.upsert(packet_record(), script=scripts / SCRIPT.name), WRITTEN)
        self.assertValidatorAccepts()

    def test_a_validator_that_cannot_be_loaded_exits_1_and_leaves_the_file_untouched(self):
        broken = (
            ("no validator file", {"with_validator": False}),
            ("a validator that raises while loading",
             {"validator_text": f'raise RuntimeError("boom {ECHO}")\n'}),
            ("a validator that exits while loading", {"validator_text": "raise SystemExit(3)\n"}),
            ("a validator without validate_phase_state", {"validator_text": "VALUE = 1\n"}),
        )
        for label, options in broken:
            with self.subTest(case=label):
                scripts = self.plugin_copy(**options)
                self.write_state(base_document())
                before = self.phase_file.read_bytes()
                completed = self.run_upsert(packet_record(), script=scripts / SCRIPT.name)
                self.assertExit1WithNothingChanged(completed, label)
                self.assertEqual(self.phase_file.read_bytes(), before, label)
                self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name], label)

    def test_a_validator_that_fails_while_judging_never_lets_the_write_through(self):
        scripts = self.plugin_copy(
            validator_text=f'def validate_phase_state(data):\n    raise RuntimeError("{ECHO}")\n')
        self.write_state(base_document())
        before = self.phase_file.read_bytes()
        completed = self.run_upsert(packet_record(), script=scripts / SCRIPT.name)
        self.assertNotEqual(completed.returncode, 2, completed.stderr)
        self.assertNotIn(WRITTEN, completed.stdout)
        self.assertNotIn(ECHO, completed.stdout + completed.stderr)
        self.assertEqual(self.phase_file.read_bytes(), before)
        self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name])


# ---------------------------------------------------------------------------
# AC-5: exit codes, the safe load, arguments, and side-effect freedom
# ---------------------------------------------------------------------------


class TestAC5SafeLoadAndReadFailures(UpsertCase):
    def test_a_language_object_tag_exits_1_and_constructs_nothing(self):
        for tag in (
            '!!python/object/apply:os.system ["touch {marker}"]',
            '!!python/object/new:os.system ["touch {marker}"]',
            '!!python/name:os.system',
            '!!python/object:collections.OrderedDict {{}}',
        ):
            with self.subTest(tag=tag.split()[0]):
                marker = self.tmp / "constructed.marker"
                text = "schema_version: 1\nfeature: example\nhook: " + tag.format(marker=marker) + f"  # {ECHO}\n"
                self.write_state_text(text)
                before = self.phase_file.read_bytes()
                completed = self.run_upsert(packet_record())
                self.assertExit1WithNothingChanged(completed, tag)
                self.assertFalse(marker.exists(), "an object of the tag was constructed")
                self.assertEqual(self.phase_file.read_bytes(), before)
                self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name])

    def test_a_record_that_is_missing_or_not_json_exits_1(self):
        for label, text in (
            ("empty", ""),
            ("not json", "{not json " + ECHO),
            ("trailing text", '{"kind": "patch"} ' + ECHO),
            ("a yaml mapping", "kind: patch\n"),
        ):
            with self.subTest(case=label):
                self.write_state(base_document())
                before = self.phase_file.read_bytes()
                completed = self.run_upsert(text)
                self.assertExit1WithNothingChanged(completed, label)
                self.assertEqual(self.phase_file.read_bytes(), before)
        with self.subTest(case="missing file"):
            self.write_state(base_document())
            before = self.phase_file.read_bytes()
            completed = self.command(
                "upsert", "--file", str(self.phase_file), "--record", str(self.tmp / "absent.json"))
            self.assertExit1WithNothingChanged(completed, "missing record")
            self.assertEqual(self.phase_file.read_bytes(), before)
        with self.subTest(case="a directory"):
            completed = self.command(
                "upsert", "--file", str(self.phase_file), "--record", str(self.tmp))
            self.assertExit1WithNothingChanged(completed, "directory record")

    def test_a_phase_state_file_that_cannot_be_read_exits_1(self):
        for label, text in (
            ("empty", ""),
            ("not yaml", "key: [unclosed " + ECHO + "\n"),
            ("two documents", "a: 1\n---\nb: 2\n"),
            ("a list", "- 1\n- 2\n"),
            ("a scalar", "just text\n"),
        ):
            with self.subTest(case=label):
                self.write_state_text(text)
                before = self.phase_file.read_bytes()
                completed = self.run_upsert(packet_record())
                self.assertExit1WithNothingChanged(completed, label)
                self.assertEqual(self.phase_file.read_bytes(), before)
        with self.subTest(case="missing file"):
            self.phase_file.unlink()
            self.write_record(packet_record())
            completed = self.command(
                "upsert", "--file", str(self.phase_file), "--record", str(self.record_file))
            self.assertExit1WithNothingChanged(completed, "missing phase-state")
            self.assertEqual(os.listdir(self.state_dir), [])
        with self.subTest(case="a directory"):
            self.write_record(packet_record())
            completed = self.command(
                "upsert", "--file", str(self.state_dir), "--record", str(self.record_file))
            self.assertExit1WithNothingChanged(completed, "directory phase-state")


class TestAC5Arguments(UpsertCase):
    def arguments(self):
        return ["--file", str(self.phase_file), "--record", str(self.record_file)]

    def test_the_full_command_line_is_the_control(self):
        self.write_state(base_document())
        self.write_record(packet_record())
        completed = self.command("upsert", *self.arguments())
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(json.loads(completed.stdout), {"result": WRITTEN})

    def test_an_argument_error_exits_2_with_empty_stdout_and_the_file_untouched(self):
        file_arg, record_arg = str(self.phase_file), str(self.record_file)
        cases = (
            ("no arguments", []),
            ("an unknown subcommand", ["merge", "--file", file_arg, "--record", record_arg]),
            ("an abbreviated subcommand", ["upser", "--file", file_arg, "--record", record_arg]),
            ("a missing --file", ["upsert", "--record", record_arg]),
            ("a missing --record", ["upsert", "--file", file_arg]),
            ("an abbreviated --file", ["upsert", "--fil", file_arg, "--record", record_arg]),
            ("an abbreviated --record", ["upsert", "--file", file_arg, "--rec", record_arg]),
            ("a short option", ["upsert", "-f", file_arg, "--record", record_arg]),
            ("an unknown option", ["upsert", "--file", file_arg, "--record", record_arg, "--force"]),
            ("an extra positional argument", ["upsert", "--file", file_arg, "--record", record_arg, "extra"]),
            ("a missing value", ["upsert", "--file", "--record", record_arg]),
        )
        for label, args in cases:
            with self.subTest(case=label):
                self.write_state(base_document())
                self.write_record(packet_record())
                before = self.phase_file.read_bytes()
                completed = self.command(*args)
                self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
                self.assertEqual(completed.stdout, "", label)
                self.assertEqual(self.phase_file.read_bytes(), before, label)
                self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name], label)


class TestAC5NoSideEffectsOrEcho(UpsertCase):
    def run_four_outcomes(self, script=SCRIPT, env=None):
        """One run per outcome: written, noop, protocol_error and exit 1. The
        record text and the phase-state text of each carries ECHO."""
        results = []
        document = base_document()
        document["last_error"] = ECHO
        self.write_state(document)
        record = {"kind": "patch", "entry": patch_entry(note=ECHO)}
        results.append(self.run_upsert(record, script=script, env=env))  # written
        results.append(self.run_upsert(record, script=script, env=env))  # noop
        diverging = {"kind": "patch", "entry": patch_entry(note=ECHO + "-other")}
        results.append(self.run_upsert(diverging, script=script, env=env))  # protocol_error
        results.append(self.run_upsert("{ " + ECHO, script=script, env=env))  # exit 1
        return results

    def test_no_record_or_file_text_appears_on_stdout_or_stderr(self):
        written, noop, protocol_error, unreadable = self.run_four_outcomes()
        for completed, expected in ((written, WRITTEN), (noop, NOOP), (protocol_error, PROTOCOL_ERROR)):
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertEqual(json.loads(completed.stdout), {"result": expected})
            self.assertNotIn(ECHO, completed.stdout + completed.stderr)
        self.assertEqual(unreadable.returncode, 1)
        self.assertEqual(unreadable.stdout, "")
        self.assertNotIn(ECHO, unreadable.stderr)

    def test_no_git_command_runs(self):
        shim_dir = self.tmp / "shim"
        shim_dir.mkdir()
        log = self.tmp / "git-calls.log"
        shim = shim_dir / "git"
        shim.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\nexit 1\n', encoding="utf-8")
        shim.chmod(0o755)
        env = child_environment(PATH=str(shim_dir) + os.pathsep + os.environ.get("PATH", ""))
        for completed in self.run_four_outcomes(env=env):
            self.assertIn(completed.returncode, (0, 1))
        self.assertFalse(log.exists(), "git was invoked: " + (log.read_text() if log.exists() else ""))

    def test_no_bytecode_cache_appears(self):
        # A copy of the script and its sibling validator in a scratch tree: a
        # loaded validator that was not loaded with bytecode writing off would
        # leave a __pycache__ beside it.
        scripts = self.tmp / "plugin" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(SCRIPT, scripts / SCRIPT.name)
        shutil.copy2(VALIDATOR, scripts / VALIDATOR.name)
        real_before = list_tree(SCRIPTS_DIR)
        self.run_four_outcomes(script=scripts / SCRIPT.name)
        self.assertEqual([p for p in list_tree(scripts.parent) if "__pycache__" in p or p.endswith(".pyc")], [])
        self.assertEqual(sorted(p.name for p in scripts.iterdir()), sorted([SCRIPT.name, VALIDATOR.name]))
        # The same runs against the real script leave em-workflow/scripts/ as it was.
        self.run_four_outcomes()
        self.assertEqual(list_tree(SCRIPTS_DIR), real_before)



# ---------------------------------------------------------------------------
# task0005 AC-1: a pre-change `classification` mapping (TS-29, FR7)
# ---------------------------------------------------------------------------


class TestTask5AC1PreChangeClassification(UpsertCase):
    def pre_change_document(self):
        document = base_document()
        document["classification"] = classification_entry()
        return document

    def record(self, index, **over):
        return {"kind": "classification", "index": index,
                "entry": classification_entry(evidence_ids=[f"FR{index}"], **over)}

    def test_a_record_at_index_1_is_appended_after_the_stored_mapping(self):
        self.write_state(self.pre_change_document())
        record = self.record(1)
        self.expect(WRITTEN, record)
        self.assertEqual(
            self.load_state()["classification"], [classification_entry(), record["entry"]])
        self.assertValidatorAccepts()
        # The appended entry is now an ordinary list position.
        self.expect(NOOP, record)
        self.expect(NOOP, {"kind": "classification", "index": 0, "entry": classification_entry()})

    def test_a_record_at_index_0_equal_to_the_stored_mapping_is_noop(self):
        self.write_state(self.pre_change_document())
        self.expect(NOOP, {"kind": "classification", "index": 0, "entry": classification_entry()})

    def test_a_different_record_at_index_0_is_protocol_error(self):
        self.write_state(self.pre_change_document())
        self.expect(PROTOCOL_ERROR, self.record(0))
        self.expect(PROTOCOL_ERROR, self.record(0, decision="stop", reason="r"))

    def test_an_index_of_2_or_more_is_protocol_error(self):
        self.write_state(self.pre_change_document())
        for index in (2, 3, 99):
            with self.subTest(index=index):
                self.expect(PROTOCOL_ERROR, self.record(index))

    def test_another_kind_is_written_and_the_mapping_stays_entry_0(self):
        for spec in SPECS:
            if spec.kind == "classification":
                continue
            with self.subTest(kind=spec.label):
                self.write_state(self.pre_change_document())
                self.expect(WRITTEN, spec.record(), spec.label)
                stored = self.load_state()["classification"]
                self.assertEqual(stored, [classification_entry()], spec.label)
                self.assertValidatorAccepts(spec.label)
                self.expect(NOOP, spec.record(), spec.label)

    def test_a_record_of_another_kind_that_changes_nothing_leaves_the_mapping_as_it_is(self):
        document = self.pre_change_document()
        document["patches"].append(patch_entry())
        self.write_state(document)
        self.expect(NOOP, {"kind": "patch", "entry": patch_entry()})

    def test_a_stored_mapping_the_validator_rejects_is_protocol_error(self):
        # The mapping is carried as entry 0 unchanged, so it is judged as an
        # entry of the list: a pre-change entry without a classifier is not
        # silently repaired, and nothing is appended after it.
        document = base_document()
        document["classification"] = {"verdict": "goal_not_met"}
        self.write_state(document)
        self.expect(PROTOCOL_ERROR, self.record(1))
        self.expect(PROTOCOL_ERROR, {"kind": "patch", "entry": patch_entry()})


# ---------------------------------------------------------------------------
# task0005 AC-2: a phase-state file that repeats a mapping key (TS-30, TM-6, TM-7)
# ---------------------------------------------------------------------------


def repeated_key_documents():
    """label -> (the plain text, the text with one key repeated). The JSON text
    is YAML flow syntax, so each text is read by the script's YAML load. The
    repeated key carries the same value as the first one, which is the case a
    last-one-wins load cannot tell apart from a document without the repeat."""
    document = base_document()
    document["answers"] = {QUESTION_ID: answer_entry()}
    document["patches"] = [patch_entry()]
    document["last_error"] = ECHO
    plain = json.dumps(document, indent=2) + "\n"

    def repeat(needle, replacement):
        assert plain.count(needle) == 1, needle
        return plain.replace(needle, replacement, 1)

    feature_line = f'  "feature": {json.dumps(document["feature"])},\n'
    patch_line = '      "patch_id": "create-plan-p0001",\n'
    answer_line = '      "source": "user",\n'
    answer_key = f'    "{QUESTION_ID}": {{\n'
    echo_line = f'  "last_error": "{ECHO}",\n'
    return {
        "top level": (plain, repeat(feature_line, feature_line + feature_line)),
        "inside answers (the map)": (
            plain, repeat(answer_key, f'    "{QUESTION_ID}": null,\n' + answer_key)),
        "inside answers (an entry)": (plain, repeat(answer_line, answer_line + answer_line)),
        "inside a list entry": (plain, repeat(patch_line, patch_line + patch_line)),
        "a repeated key whose value is the echo marker": (
            plain, repeat(echo_line, echo_line + echo_line)),
    }


REPEATED_KEY_BLOCK_YAML = "schema_version: 1\nfeature: example\nfeature: example\n"

REPEATED_KEY_RECORDS = (
    ("a new patch, which would be written", {"kind": "patch", "entry": patch_entry(patch_id="create-plan-p0002")}),
    ("the stored patch, which would be noop", {"kind": "patch", "entry": patch_entry()}),
    ("a diverging patch, which would be protocol_error",
     {"kind": "patch", "entry": patch_entry(base_workflow_blob="0123abc")}),
    ("a record of a deviating shape", {"kind": "banana", "entry": {}}),
)


class TestTask5AC2RepeatedKeys(UpsertCase):
    def test_the_plain_text_without_a_repeat_is_read_normally(self):
        # Control: the text builder itself produces a document the script accepts.
        for label, (plain, repeated) in repeated_key_documents().items():
            with self.subTest(case=label):
                self.assertNotEqual(plain, repeated)
                self.write_state_text(plain)
                self.expect(NOOP, {"kind": "patch", "entry": patch_entry()}, label)

    def test_a_repeated_key_exits_1_whatever_the_record(self):
        texts = {label: repeated for label, (_, repeated) in repeated_key_documents().items()}
        texts["block-style top level"] = REPEATED_KEY_BLOCK_YAML
        for label, text in texts.items():
            for record_label, record in REPEATED_KEY_RECORDS:
                with self.subTest(case=label, record=record_label):
                    self.write_state_text(text)
                    before = self.phase_file.read_bytes()
                    completed = self.run_upsert(record)
                    self.assertExit1WithNothingChanged(completed, label)
                    self.assertEqual(self.phase_file.read_bytes(), before, label)
                    self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name], label)


# ---------------------------------------------------------------------------
# task0005 AC-3: the whole candidate is validated before any result (TS-30, TM-6, FR8)
# ---------------------------------------------------------------------------


class TestTask5AC3ValidationBeforeNoop(UpsertCase):
    def faulty_seeded_document(self, spec):
        document = spec.seeded()
        document["patches"].append(patch_entry(patch_id="create-plan-p0099", status="bogus"))
        return document

    def test_a_record_matching_its_stored_entry_is_protocol_error_when_the_file_is_invalid(self):
        for spec in SPECS:
            with self.subTest(kind=spec.label):
                self.write_state(self.faulty_seeded_document(spec))
                self.expect(PROTOCOL_ERROR, spec.record(), spec.label)

    def test_the_same_record_is_noop_once_the_fault_is_gone(self):
        # Control: the fault in the stored content is the only difference.
        for spec in SPECS:
            with self.subTest(kind=spec.label):
                self.write_state(spec.seeded())
                self.expect(NOOP, spec.record(), spec.label)

    def test_an_invalid_stored_entry_is_protocol_error_when_the_record_restates_it(self):
        document = base_document()
        document["patches"].append(patch_entry(status="bogus"))
        self.write_state(document)
        self.expect(PROTOCOL_ERROR, {"kind": "patch", "entry": patch_entry(status="bogus")})


# ---------------------------------------------------------------------------
# task0005 AC-4: the link-free path (TS-30)
# ---------------------------------------------------------------------------


class TestTask5AC4LinkFreePath(UpsertCase):
    FEATURES = ("example", "feature-docs")
    LINK_AT = ("feature-docs", "feature", "phase-state", "file")
    copies = 0

    def build_tree(self, root, feature):
        """{root}/feature-docs/{feature}/phase-state/create-plan.yaml holding a
        valid document; returns the file."""
        directory = root / "feature-docs" / feature / "phase-state"
        directory.mkdir(parents=True)
        target = directory / "create-plan.yaml"
        target.write_text(json.dumps(base_document(), indent=2) + "\n", encoding="utf-8")
        return target

    def linked_tree(self, name, feature, link_at):
        """A tree under {tmp}/{name}-root with a symbolic link at `link_at`
        pointing into a real tree {tmp}/{name}-real. Returns (the --file path
        through the link, the real file the link leads to, the tree root)."""
        real = self.tmp / f"{name}-real"
        real_file = self.build_tree(real, feature)
        real_docs = real / "feature-docs"
        real_feature = real_docs / feature
        real_state = real_feature / "phase-state"
        root = self.tmp / f"{name}-root"
        docs = root / "feature-docs"
        root.mkdir()
        if link_at == "feature-docs":
            docs.symlink_to(real_docs)
        else:
            docs.mkdir()
            if link_at == "feature":
                (docs / feature).symlink_to(real_feature)
            else:
                (docs / feature).mkdir()
                if link_at == "phase-state":
                    (docs / feature / "phase-state").symlink_to(real_state)
                else:
                    (docs / feature / "phase-state").mkdir()
                    (docs / feature / "phase-state" / "create-plan.yaml").symlink_to(real_file)
        return docs / feature / "phase-state" / "create-plan.yaml", real_file, root

    def run_on(self, path, record=None):
        self.write_record(record if record is not None else {"kind": "patch", "entry": patch_entry()})
        return self.command("upsert", "--file", str(path), "--record", str(self.record_file))

    def test_a_plain_path_is_written_for_both_feature_names(self):
        # Control: the record of the link cases is written on a link-free path.
        for feature in self.FEATURES:
            with self.subTest(feature=feature):
                root = self.tmp / f"plain-{feature}"
                target = self.build_tree(root, feature)
                completed = self.run_on(target)
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                self.assertEqual(json.loads(completed.stdout), {"result": WRITTEN})
                self.assertEqual(os.listdir(target.parent), [target.name])

    def test_a_symbolic_link_at_any_component_exits_1_and_the_target_is_unchanged(self):
        for feature in self.FEATURES:
            for link_at in self.LINK_AT:
                with self.subTest(feature=feature, link_at=link_at):
                    path, real_file, root = self.linked_tree(f"{feature}-{link_at}", feature, link_at)
                    target_bytes = real_file.read_bytes()
                    tree_before = list_tree(root)
                    real_before = list_tree(real_file.parents[3])
                    completed = self.run_on(path)
                    self.assertExit1WithNothingChanged(completed, f"{feature}/{link_at}")
                    self.assertEqual(real_file.read_bytes(), target_bytes)
                    self.assertEqual(list_tree(real_file.parents[3]), real_before)
                    self.assertEqual(list_tree(root), tree_before)

    def test_a_link_at_the_outer_feature_docs_is_found_when_the_feature_is_named_feature_docs(self):
        path, real_file, root = self.linked_tree("named", "feature-docs", "feature-docs")
        self.assertTrue((root / "feature-docs").is_symlink())
        self.assertEqual(path.parent.parent.name, "feature-docs")
        target_bytes = real_file.read_bytes()
        completed = self.run_on(path)
        self.assertExit1WithNothingChanged(completed)
        self.assertEqual(real_file.read_bytes(), target_bytes)
        self.assertEqual(os.listdir(real_file.parent), [real_file.name])

    def test_a_path_off_the_shape_exits_1_and_the_file_is_unchanged(self):
        cases = {
            "no feature-docs level": self.tmp / "phase-state" / "create-plan.yaml",
            "no feature level": self.tmp / "feature-docs" / "phase-state" / "create-plan.yaml",
            "the directory is not named phase-state":
                self.tmp / "feature-docs" / "example" / "states" / "create-plan.yaml",
            "an extra level above phase-state":
                self.tmp / "feature-docs" / "example" / "extra" / "phase-state" / "create-plan.yaml",
            "an extra level below phase-state":
                self.tmp / "feature-docs" / "example" / "phase-state" / "nested" / "create-plan.yaml",
            "the file is not a .yaml file":
                self.tmp / "feature-docs" / "example" / "phase-state" / "create-plan.json",
            "the file name is only the suffix":
                self.tmp / "feature-docs" / "example" / "phase-state" / ".yaml",
            "feature-docs is a deeper directory name":
                self.tmp / "other" / "feature-docs-x" / "example" / "phase-state" / "create-plan.yaml",
        }
        for label, path in cases.items():
            with self.subTest(case=label):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(base_document(), indent=2) + "\n", encoding="utf-8")
                before = path.read_bytes()
                listing = sorted(os.listdir(path.parent))
                completed = self.run_on(path)
                self.assertExit1WithNothingChanged(completed, label)
                self.assertEqual(path.read_bytes(), before, label)
                self.assertEqual(sorted(os.listdir(path.parent)), listing, label)

    def test_a_directory_in_place_of_the_file_exits_1(self):
        path = self.state_dir / "create-plan.yaml"
        path.mkdir()
        completed = self.run_on(path)
        self.assertExit1WithNothingChanged(completed)
        self.assertEqual(os.listdir(self.state_dir), [path.name])

    def test_the_root_is_trusted_and_may_itself_be_reached_through_a_link(self):
        real_root = self.tmp / "real-root"
        target = self.build_tree(real_root, "example")
        (self.tmp / "root-link").symlink_to(real_root)
        completed = self.run_on(self.tmp / "root-link" / "feature-docs" / "example" / "phase-state" / target.name)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(json.loads(completed.stdout), {"result": WRITTEN})

    def test_a_written_upsert_leaves_no_temporary_file_in_the_phase_state_directory(self):
        self.write_state(base_document())
        self.assertEqual(self.upsert({"kind": "patch", "entry": patch_entry()}), WRITTEN)
        self.assertEqual(os.listdir(self.state_dir), [self.phase_file.name])

    def test_a_component_swapped_after_the_check_cannot_redirect_the_write(self):
        decoy = self.tmp / "decoy"
        decoy.mkdir()
        decoy_file = decoy / self.phase_file.name
        decoy_file.write_text(json.dumps(base_document(), indent=2) + "\n", encoding="utf-8")
        decoy_bytes = decoy_file.read_bytes()
        parked = self.tmp / "parked"
        # A sibling validator that, when asked to judge the candidate, parks the
        # real phase-state directory and puts a link to the decoy in its place:
        # a swap between the path check and the write, made deterministic.
        scripts = self.tmp / "plugin-swap" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(SCRIPT, scripts / SCRIPT.name)
        (scripts / VALIDATOR.name).write_text(
            "import os\n"
            "def validate_phase_state(data):\n"
            f"    os.rename({str(self.state_dir)!r}, {str(parked)!r})\n"
            f"    os.symlink({str(decoy)!r}, {str(self.state_dir)!r})\n"
            "    return []\n",
            encoding="utf-8")
        self.write_state(base_document())
        before = self.phase_file.read_bytes()
        self.write_record({"kind": "patch", "entry": patch_entry()})
        completed = self.command(
            "upsert", "--file", str(self.phase_file), "--record", str(self.record_file),
            script=scripts / SCRIPT.name)
        self.assertTrue(self.state_dir.is_symlink(), "the swap did not happen")
        self.assertEqual(decoy_file.read_bytes(), decoy_bytes)
        self.assertEqual(os.listdir(decoy), [decoy_file.name])
        # The write stayed in the directory that was checked.
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertEqual(json.loads(completed.stdout), {"result": WRITTEN})
        self.assertEqual(os.listdir(parked), [self.phase_file.name])
        self.assertNotEqual((parked / self.phase_file.name).read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
