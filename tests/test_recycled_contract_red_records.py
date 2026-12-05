"""Tests for recycled-contract-red-records task0001: the two test records
`test-docs/recycled-task-id-contract/task0001.tests.yaml` and
`test-docs/recycled-task-id-contract/task0003.tests.yaml` follow the tests.yaml
rules of `em-workflow/agents/implementer.md` Step 4c, and the deviations that
were corrected in them do not come back.

Covers task0001 Acceptance Criteria
(feature-docs/recycled-contract-red-records/tasks/task0001.md):

- AC-1 (FR1, NFR4): checks (a) and (b) on the task0003 record
  (TestTask0003TargetsNotRecordedAsObservedRed,
  TestTask0003TargetsUseNoForbiddenExpression).
- AC-2 (FR2, NFR4): checks (c) and (d) on the task0001 record
  (TestTask0001Ac6ListsEveryAddedId, TestTask0001Ac6ReasonNamesBackedClasses).
- AC-4 (FR4): the explicit target list, the four checks and every non-vacuity
  guard (TestTargetList, TestRecordReader, TestRecordReaderOnRealRecords,
  TestExpectedMethodSource, TestCheckA, TestCheckB, TestCheckC, TestCheckD).
- AC-6 (NFR1): this module imports only the standard library
  (TestModuleImports).

The record contents that no mechanical check covers (the wording of the
task0001 `notes`, and which checks the task0003 `red_reason` values name) are
reviewed against the task plan.

Each check takes the record path as input, so the same check runs on the real
record and on a synthetic record written to a temporary directory. The reader
understands only the subset of YAML that `test/README.md` (Record notation)
describes; it uses no YAML library.
"""

import ast
import re
import sys
import tempfile
import unittest
from collections import namedtuple
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RECORD_DIR = REPO_ROOT / "test-docs" / "recycled-task-id-contract"
TASK0001_RECORD = RECORD_DIR / "task0001.tests.yaml"
TASK0003_RECORD = RECORD_DIR / "task0003.tests.yaml"
# Exactly two records, named explicitly. Never a glob or a directory scan of
# test-docs/.
TARGET_RECORDS = (TASK0001_RECORD, TASK0003_RECORD)

PIN_SOURCE = REPO_ROOT / "tests" / "test_hook_classification_pin.py"
PIN_MODULE_ID = "tests." + PIN_SOURCE.stem
FAILURE_MODES_CLASS = "TestParseClassificationTableFailureModes"
NON_VACUITY_CLASS = "TestNonVacuityGuards"
ADDED_CLASSES = (FAILURE_MODES_CLASS, NON_VACUITY_CLASS)

TASK0003_TARGET_ACS = ("AC-1", "AC-6", "AC-7", "AC-8", "AC-9")
TASK0001_AC6 = "AC-6"

# Matched case-insensitively against a whitespace-normalized red_reason.
FORBIDDEN_EXPRESSIONS = ("unverified", "unconfirmed assumption", '"red"')

EXISTING_AC6_IDS = (
    "tests.test_hook_classification_pin.TestHookClassificationPin."
    "test_documented_classification_matches_observed_classification_for_every_row",
    "tests.test_hook_classification_pin.TestPinIsNotAVacuousCheck."
    "test_inverted_classification_produces_a_disagreement",
    "tests.test_hook_classification_pin.TestPinIsNotAVacuousCheck."
    "test_row_with_unresolvable_path_fails",
    "tests.test_hook_classification_pin.TestPinIsNotAVacuousCheck."
    "test_agreeing_table_produces_no_disagreements",
    "tests.test_hook_classification_pin.TestObserveHookSource."
    "test_bash_guard_reads_workflow_yaml_but_not_task_status",
    "tests.test_hook_classification_pin.TestObserveHookSource."
    "test_bare_workflow_yaml_mention_without_status_accessor_is_false",
    "tests.test_hook_classification_pin.TestObserveHookSource."
    "test_removing_the_status_carveout_flips_observation_to_false",
)

Entry = namedtuple("Entry", ["tests", "red_confirmed", "red_reason"])


# --- record reader -----------------------------------------------------------

_AC_KEY_RE = re.compile(r"^  ([^\s:#][^:]*):\s*$")
_FIELD_KEY_RE = re.compile(r"^    ([A-Za-z_][\w-]*):(.*)$")
_FOLDED_HEADER_RE = re.compile(r"^>[+-]?$")
_LIST_ITEM_RE = re.compile(r"^\s*- (.+)$")
_ID_RE = re.compile(r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*$")
_TEST_CLASS_RE = re.compile(r"(?<![A-Za-z0-9_])Test[A-Z][A-Za-z0-9_]*")
_REQUIRED_FIELDS = ("tests", "red_confirmed", "red_reason")


def display_path(path):
    try:
        return str(Path(path).relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def normalize_whitespace(text):
    """Every run of whitespace, line breaks included, becomes one space;
    leading and trailing whitespace is dropped."""
    return re.sub(r"\s+", " ", text).strip()


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _is_blank(line):
    return not line.strip()


def _is_blank_or_comment(line):
    stripped = line.strip()
    return not stripped or stripped.startswith("#")


def _strip_trailing_comment(text):
    return re.sub(r"\s+#.*$", "", text).strip()


def _unquote(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _fail(path, ac_key, message):
    where = display_path(path) if ac_key is None else f"{display_path(path)}: {ac_key}"
    raise AssertionError(f"{where}: {message}")


def _split_ac_blocks(path):
    """Return `[(ac_key, body_lines)]` for the `acceptance_tests` block, in file
    order. The block ends at the next top-level key."""
    lines = path.read_text(encoding="utf-8").splitlines()
    starts = [
        number
        for number, line in enumerate(lines)
        if re.match(r"^acceptance_tests:\s*(#.*)?$", line)
    ]
    if len(starts) != 1:
        _fail(path, None, f"expected exactly one `acceptance_tests:` block, found {len(starts)}")
    blocks = []
    for line in lines[starts[0] + 1 :]:
        if re.match(r"^ *\t", line):
            _fail(path, None, f"tab in indentation: {line!r}")
        if _is_blank(line):
            if blocks:
                blocks[-1][1].append(line)
            continue
        if _indent(line) == 0:
            if line.startswith("#"):
                continue
            break
        if _indent(line) == 2:
            match = _AC_KEY_RE.match(line)
            if match is None:
                _fail(path, None, f"unrecognised acceptance_tests entry {line!r}")
            if any(key == match.group(1) for key, _ in blocks):
                _fail(path, match.group(1), "duplicate AC key")
            blocks.append((match.group(1), []))
            continue
        if not blocks:
            _fail(path, None, f"content before the first AC key: {line!r}")
        blocks[-1][1].append(line)
    if not blocks:
        _fail(path, None, "`acceptance_tests:` holds no AC keys")
    return blocks


def _read_tests_field(path, ac_key, rest, body):
    inline = _strip_trailing_comment(rest)
    items = [line for line in body if not _is_blank_or_comment(line)]
    if inline.startswith("["):
        if items:
            _fail(path, ac_key, "`tests` flow sequence is followed by more content")
        if not inline.endswith("]"):
            _fail(path, ac_key, "`tests` flow sequence does not close on its key line")
        inner = inline[1:-1].strip()
        values = [] if not inner else [_unquote(part.strip()) for part in inner.split(",")]
    elif inline:
        _fail(path, ac_key, f"`tests` has the unsupported form {inline!r}")
    else:
        if not items:
            _fail(path, ac_key, "`tests` has neither a value nor items")
        values = []
        for line in items:
            match = _LIST_ITEM_RE.match(line)
            if match is None:
                _fail(path, ac_key, f"`tests` holds content that is not a list item: {line!r}")
            values.append(_unquote(_strip_trailing_comment(match.group(1))))
    for value in values:
        if _ID_RE.match(value) is None:
            _fail(path, ac_key, f"`tests` entry {value!r} is not a dotted test ID")
    return values


def _read_red_confirmed_field(path, ac_key, rest, body):
    value = _strip_trailing_comment(rest)
    if any(not _is_blank_or_comment(line) for line in body):
        _fail(path, ac_key, "`red_confirmed` is not a single plain scalar")
    if value not in ("true", "false"):
        _fail(path, ac_key, f"`red_confirmed` is {value!r}, expected true or false")
    return value == "true"


def _read_red_reason_field(path, ac_key, rest, body):
    if _FOLDED_HEADER_RE.match(_strip_trailing_comment(rest)) is None:
        _fail(path, ac_key, f"`red_reason` must be a folded block scalar, found {rest.strip()!r}")
    text = normalize_whitespace(" ".join(line.strip() for line in body))
    if not text:
        _fail(path, ac_key, "`red_reason` is empty")
    return text


def _read_entry(path, ac_key, body):
    fields = {}
    current = None
    for line in body:
        match = _FIELD_KEY_RE.match(line)
        if match is not None:
            key = match.group(1)
            if key in fields:
                _fail(path, ac_key, f"duplicate field `{key}`")
            fields[key] = (match.group(2), [])
            current = key
            continue
        if current is None:
            if _is_blank(line):
                continue
            _fail(path, ac_key, f"content before the first field: {line!r}")
        fields[current][1].append(line)
    for needed in _REQUIRED_FIELDS:
        if needed not in fields:
            _fail(path, ac_key, f"missing field `{needed}`")
    return Entry(
        tests=_read_tests_field(path, ac_key, *fields["tests"]),
        red_confirmed=_read_red_confirmed_field(path, ac_key, *fields["red_confirmed"]),
        red_reason=_read_red_reason_field(path, ac_key, *fields["red_reason"]),
    )


def read_record(path):
    """Return `{ac_key: Entry}` for the record at `path`, in file order. Any
    structure the reader does not support fails (AssertionError) with a
    message naming the file and the AC key; it never yields an empty value in
    place of an error."""
    return {
        ac_key: _read_entry(path, ac_key, body) for ac_key, body in _split_ac_blocks(path)
    }


def read_entry(path, ac_key):
    entries = read_record(path)
    if ac_key not in entries:
        _fail(path, ac_key, "AC key not found in the record")
    return entries[ac_key]


# --- expected method source --------------------------------------------------


def read_test_methods(source_path, class_names):
    """Return `{class_name: [test method names]}` by parsing the module text
    with `ast`. The module is neither imported nor executed. A class that is
    not found, or holds no test method, fails."""
    tree = ast.parse(Path(source_path).read_text(encoding="utf-8"), filename=str(source_path))
    prefix = unittest.TestLoader.testMethodPrefix
    result = {}
    for name in class_names:
        found = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name]
        if len(found) != 1:
            raise AssertionError(
                f"{display_path(source_path)}: expected exactly one class {name}, found {len(found)}"
            )
        methods = [
            node.name
            for node in found[0].body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith(prefix)
        ]
        if not methods:
            raise AssertionError(f"{display_path(source_path)}: class {name} holds no test method")
        result[name] = methods
    return result


def expected_added_ids(source_path=PIN_SOURCE):
    """The canonical IDs of every test method of the FailureModes class, then
    of the NonVacuityGuards class, in source order."""
    methods = read_test_methods(source_path, ADDED_CLASSES)
    return [
        f"{PIN_MODULE_ID}.{class_name}.{method}"
        for class_name in ADDED_CLASSES
        for method in methods[class_name]
    ]


# --- the four checks ---------------------------------------------------------


def check_a(path):
    """task0003 target entries are not recorded as observed red: every one has
    `red_confirmed: false` and an empty `tests`."""
    entries = read_record(path)
    problems = []
    for ac_key in TASK0003_TARGET_ACS:
        if ac_key not in entries:
            _fail(path, ac_key, "AC key not found in the record")
        entry = entries[ac_key]
        if entry.red_confirmed is not False:
            problems.append(f"{display_path(path)}: {ac_key}: red_confirmed is true, expected false")
        if entry.tests:
            problems.append(
                f"{display_path(path)}: {ac_key}: tests holds {len(entry.tests)} ID(s), expected []"
            )
    if problems:
        raise AssertionError("\n".join(problems))


def check_b(path):
    """No task0003 target entry's normalized red_reason contains a forbidden
    expression."""
    entries = read_record(path)
    problems = []
    for ac_key in TASK0003_TARGET_ACS:
        if ac_key not in entries:
            _fail(path, ac_key, "AC key not found in the record")
        lowered = entries[ac_key].red_reason.lower()
        for expression in FORBIDDEN_EXPRESSIONS:
            if expression in lowered:
                problems.append(
                    f"{display_path(path)}: {ac_key}: red_reason contains the "
                    f"forbidden expression {expression}"
                )
    if problems:
        raise AssertionError("\n".join(problems))


def check_c(path):
    """task0001 AC-6's `tests` lists the canonical ID of every method the
    expected method source returns."""
    expected = expected_added_ids()
    listed = read_entry(path, TASK0001_AC6).tests
    missing = [test_id for test_id in expected if test_id not in listed]
    if missing:
        raise AssertionError(
            f"{display_path(path)}: {TASK0001_AC6}: tests is missing {len(missing)} "
            "added ID(s):\n" + "\n".join(f"  {test_id}" for test_id in missing)
        )


def named_test_classes(text):
    """The Test class names in `text`, in order of first appearance. A name is
    an identifier token that starts with `Test` followed by an uppercase
    letter; a possessive or punctuation after it is not part of the token."""
    names = []
    for name in _TEST_CLASS_RE.findall(text):
        if name not in names:
            names.append(name)
    return names


def class_segment(test_id):
    parts = test_id.split(".")
    return parts[2] if len(parts) >= 3 else None


def check_d(path):
    """Every Test class named in task0001 AC-6's normalized red_reason is the
    class segment of at least one ID in AC-6's `tests`."""
    entry = read_entry(path, TASK0001_AC6)
    backed = {class_segment(test_id) for test_id in entry.tests}
    unbacked = [name for name in named_test_classes(entry.red_reason) if name not in backed]
    if unbacked:
        raise AssertionError(
            f"{display_path(path)}: {TASK0001_AC6}: red_reason names Test class(es) with "
            "no ID in tests:\n" + "\n".join(f"  {name}" for name in unbacked)
        )


# --- synthetic records -------------------------------------------------------

CONFORMING_REASON = (
    "Reading the module found four methods that paired a hook path with a",
    "classification. Verified by a grep after the edit; no failure of that",
    "check was observed before the implementation.",
)
CONFORMING_AC6_REASON = (
    "The existing tests were observed red by swapping the document. The",
    "TestParseClassificationTableFailureModes tests were green from their",
    "first writing against synthetic text. No red of the",
    "TestNonVacuityGuards tests is recorded here.",
)


def _render_entry(ac_key, tests, red_confirmed, reason_lines):
    lines = [f"  {ac_key}:"]
    if tests:
        lines.append("    tests:")
        lines.extend(f"      - {test_id}" for test_id in tests)
    else:
        lines.append("    tests: []")
    lines.append(f"    red_confirmed: {red_confirmed}")
    lines.append("    red_reason: >-")
    lines.extend(f"      {line}" for line in reason_lines)
    return lines


def _render_record(task_id, entries):
    lines = [
        f"task_id: {task_id}",
        "baseline_failures: []",
        "final_failures: []",
        "acceptance_tests:",
    ]
    for entry in entries.values():
        lines.extend(_render_entry(*entry))
    lines.extend(["notes: >-", "  Synthetic record."])
    return "\n".join(lines) + "\n"


def write_task0003_style(directory, overrides=None):
    """A synthetic task0003-style record. `overrides` maps an AC key to
    `(tests, red_confirmed, reason_lines)` and replaces that entry."""
    entries = {
        key: (key, [], "false", CONFORMING_REASON) for key in TASK0003_TARGET_ACS
    }
    for key, (tests, red_confirmed, reason_lines) in (overrides or {}).items():
        entries[key] = (key, tests, red_confirmed, reason_lines)
    path = Path(directory) / "task0003.tests.yaml"
    path.write_text(_render_record("task0003", entries), encoding="utf-8")
    return path


def write_task0001_style(directory, tests=None, reason_lines=CONFORMING_AC6_REASON):
    """A synthetic task0001-style record whose AC-6 follows the rules unless
    `tests` or `reason_lines` is replaced."""
    if tests is None:
        tests = task0001_ac6_ids()
    entries = {TASK0001_AC6: (TASK0001_AC6, tests, "true", reason_lines)}
    path = Path(directory) / "task0001.tests.yaml"
    path.write_text(_render_record("task0001", entries), encoding="utf-8")
    return path


def task0001_ac6_ids():
    """The 20 IDs a conforming AC-6 holds: the existing ones, then the added."""
    return list(EXISTING_AC6_IDS) + expected_added_ids()


def write_raw(directory, text):
    path = Path(directory) / "raw.tests.yaml"
    path.write_text(text, encoding="utf-8")
    return path


class TempDirTestCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.directory = Path(holder.name)


# --- target list -------------------------------------------------------------


class TestTargetList(unittest.TestCase):
    def test_target_list_names_exactly_the_two_records(self):
        self.assertEqual(
            [display_path(path) for path in TARGET_RECORDS],
            [
                "test-docs/recycled-task-id-contract/task0001.tests.yaml",
                "test-docs/recycled-task-id-contract/task0003.tests.yaml",
            ],
        )

    def test_both_target_records_exist(self):
        for path in TARGET_RECORDS:
            with self.subTest(record=display_path(path)):
                self.assertTrue(path.is_file(), f"{display_path(path)} does not exist")


# --- reader ------------------------------------------------------------------


class TestRecordReaderOnRealRecords(unittest.TestCase):
    def test_task0003_record_yields_ac1_to_ac9(self):
        self.assertEqual(
            list(read_record(TASK0003_RECORD)), [f"AC-{n}" for n in range(1, 10)]
        )

    def test_task0001_record_yields_ac1_to_ac7(self):
        self.assertEqual(
            list(read_record(TASK0001_RECORD)), [f"AC-{n}" for n in range(1, 8)]
        )

    def test_block_list_and_flow_sequence_forms_are_both_read(self):
        entries = read_record(TASK0003_RECORD)
        self.assertEqual(len(entries["AC-4"].tests), 5)
        self.assertEqual(len(entries["AC-2"].tests), 1)

    def test_every_target_entry_yields_a_non_empty_red_reason(self):
        entries = read_record(TASK0003_RECORD)
        for ac_key in TASK0003_TARGET_ACS:
            with self.subTest(ac=ac_key):
                self.assertTrue(entries[ac_key].red_reason)

    def test_task0001_ac6_starts_with_the_seven_existing_ids_in_order(self):
        tests = read_entry(TASK0001_RECORD, TASK0001_AC6).tests
        self.assertEqual(tuple(tests[: len(EXISTING_AC6_IDS)]), EXISTING_AC6_IDS)


class TestRecordReader(TempDirTestCase):
    def test_folded_red_reason_is_returned_whitespace_normalized(self):
        path = write_task0003_style(
            self.directory, {"AC-1": ([], "false", ("one   two", "", "three"))}
        )
        self.assertEqual(read_entry(path, "AC-1").red_reason, "one two three")

    def test_both_tests_forms_and_red_confirmed_are_read(self):
        path = write_raw(
            self.directory,
            "acceptance_tests:\n"
            "  AC-1:\n"
            "    tests: [tests.a.B.c, tests.a.B.d]\n"
            "    red_confirmed: true\n"
            "    red_reason: >-\n"
            "      text\n"
            "  AC-2:\n"
            "    tests:\n"
            "      - tests.a.B.c  # note\n"
            "    red_confirmed: false\n"
            "    red_reason: >-\n"
            "      text\n",
        )
        entries = read_record(path)
        self.assertEqual(entries["AC-1"].tests, ["tests.a.B.c", "tests.a.B.d"])
        self.assertTrue(entries["AC-1"].red_confirmed)
        self.assertEqual(entries["AC-2"].tests, ["tests.a.B.c"])
        self.assertFalse(entries["AC-2"].red_confirmed)

    def test_unsupported_or_missing_structure_fails_naming_file_and_ac_key(self):
        field_tail = "    red_confirmed: false\n    red_reason: >-\n      text\n"
        cases = {
            "missing_acceptance_tests": ("task_id: x\n", None),
            "missing_tests_field": (
                "acceptance_tests:\n  AC-1:\n    red_confirmed: false\n"
                "    red_reason: >-\n      text\n",
                "AC-1",
            ),
            "missing_red_reason_field": (
                "acceptance_tests:\n  AC-1:\n    tests: []\n    red_confirmed: false\n",
                "AC-1",
            ),
            "duplicated_field": (
                "acceptance_tests:\n  AC-1:\n    tests: []\n    tests: []\n" + field_tail,
                "AC-1",
            ),
            "duplicated_ac_key": (
                "acceptance_tests:\n  AC-1:\n    tests: []\n"
                + field_tail
                + "  AC-1:\n    tests: []\n"
                + field_tail,
                "AC-1",
            ),
            "plain_red_reason": (
                "acceptance_tests:\n  AC-1:\n    tests: []\n    red_confirmed: false\n"
                "    red_reason: not folded\n",
                "AC-1",
            ),
            "red_confirmed_not_boolean": (
                "acceptance_tests:\n  AC-1:\n    tests: []\n    red_confirmed: maybe\n"
                "    red_reason: >-\n      text\n",
                "AC-1",
            ),
            "tests_with_no_value_or_items": (
                "acceptance_tests:\n  AC-1:\n    tests:\n" + field_tail,
                "AC-1",
            ),
            "tests_item_is_free_text": (
                "acceptance_tests:\n  AC-1:\n    tests:\n      - some free text\n" + field_tail,
                "AC-1",
            ),
            "flow_sequence_spanning_lines": (
                "acceptance_tests:\n  AC-1:\n    tests: [tests.a.B.c,\n      tests.a.B.d]\n"
                + field_tail,
                "AC-1",
            ),
            "empty_red_reason": (
                "acceptance_tests:\n  AC-1:\n    tests: []\n    red_confirmed: false\n"
                "    red_reason: >-\n",
                "AC-1",
            ),
        }
        for label, (text, ac_key) in cases.items():
            with self.subTest(case=label):
                path = write_raw(self.directory, text)
                with self.assertRaises(AssertionError) as raised:
                    read_record(path)
                self.assertIn(path.name, str(raised.exception))
                if ac_key is not None:
                    self.assertIn(ac_key, str(raised.exception))

    def test_missing_ac_key_fails_naming_file_and_ac_key(self):
        path = write_task0001_style(self.directory)
        with self.assertRaises(AssertionError) as raised:
            read_entry(path, "AC-99")
        self.assertIn(path.name, str(raised.exception))
        self.assertIn("AC-99", str(raised.exception))


# --- expected method source --------------------------------------------------


class TestExpectedMethodSource(TempDirTestCase):
    def test_pin_source_yields_ten_failure_modes_and_three_non_vacuity_methods(self):
        methods = read_test_methods(PIN_SOURCE, ADDED_CLASSES)
        self.assertEqual(len(methods[FAILURE_MODES_CLASS]), 10)
        self.assertEqual(len(methods[NON_VACUITY_CLASS]), 3)

    def test_expected_ids_are_canonical_method_ids_without_duplicate(self):
        ids = expected_added_ids()
        self.assertEqual(len(ids), 13)
        self.assertEqual(len(set(ids)), 13)
        for test_id in ids:
            with self.subTest(test_id=test_id):
                self.assertRegex(test_id, r"^tests\.test_hook_classification_pin\.Test\w+\.test_\w+$")

    def test_class_that_is_not_found_fails_instead_of_yielding_an_empty_set(self):
        source = self.directory / "source.py"
        source.write_text("class TestOther:\n    def test_a(self):\n        pass\n", encoding="utf-8")
        with self.assertRaises(AssertionError) as raised:
            read_test_methods(source, ("TestMissing",))
        self.assertIn("TestMissing", str(raised.exception))

    def test_source_is_parsed_statically_not_executed(self):
        source = self.directory / "source.py"
        source.write_text(
            "raise RuntimeError('the module body was executed')\n"
            "class TestA:\n"
            "    def test_one(self):\n        pass\n"
            "    def helper(self):\n        pass\n"
            "    def test_two(self):\n        pass\n",
            encoding="utf-8",
        )
        self.assertEqual(read_test_methods(source, ("TestA",)), {"TestA": ["test_one", "test_two"]})


# --- check (a) ---------------------------------------------------------------


class TestTask0003TargetsNotRecordedAsObservedRed(unittest.TestCase):
    def test_every_target_entry_is_false_with_empty_tests(self):
        check_a(TASK0003_RECORD)


class TestCheckA(TempDirTestCase):
    def test_conforming_synthetic_record_is_accepted(self):
        check_a(write_task0003_style(self.directory))

    def test_target_entry_with_red_confirmed_true_is_rejected(self):
        path = write_task0003_style(self.directory, {"AC-7": ([], "true", CONFORMING_REASON)})
        with self.assertRaises(AssertionError) as raised:
            check_a(path)
        self.assertIn(path.name, str(raised.exception))
        self.assertIn("AC-7", str(raised.exception))

    def test_target_entry_with_non_empty_tests_is_rejected(self):
        path = write_task0003_style(
            self.directory, {"AC-9": (["tests.a.B.c"], "false", CONFORMING_REASON)}
        )
        with self.assertRaises(AssertionError) as raised:
            check_a(path)
        self.assertIn("AC-9", str(raised.exception))

    def test_every_violating_target_entry_is_named(self):
        overrides = {key: ([], "true", CONFORMING_REASON) for key in TASK0003_TARGET_ACS}
        path = write_task0003_style(self.directory, overrides)
        with self.assertRaises(AssertionError) as raised:
            check_a(path)
        for key in TASK0003_TARGET_ACS:
            self.assertIn(key, str(raised.exception))


# --- check (b) ---------------------------------------------------------------


class TestTask0003TargetsUseNoForbiddenExpression(unittest.TestCase):
    def test_no_target_reason_contains_a_forbidden_expression(self):
        check_b(TASK0003_RECORD)


class TestCheckB(TempDirTestCase):
    def test_conforming_synthetic_record_is_accepted(self):
        check_b(write_task0003_style(self.directory))

    def test_unverified_in_a_value_folded_across_several_lines_is_rejected(self):
        reason = (
            "Before the task the module was checked by reading, and the",
            "outcome stayed",
            "Unverified",
            "until the grep ran.",
        )
        path = write_task0003_style(self.directory, {"AC-1": ([], "false", reason)})
        with self.assertRaises(AssertionError) as raised:
            check_b(path)
        self.assertIn("AC-1", str(raised.exception))
        self.assertIn("unverified", str(raised.exception))

    def test_unconfirmed_assumption_split_by_a_line_break_is_rejected(self):
        reason = ("Before verifying this was an unconfirmed", "assumption about the diff.")
        path = write_task0003_style(self.directory, {"AC-6": ([], "false", reason)})
        with self.assertRaises(AssertionError) as raised:
            check_b(path)
        self.assertIn("AC-6", str(raised.exception))
        self.assertIn("unconfirmed assumption", str(raised.exception))

    def test_double_quoted_word_red_is_rejected(self):
        reason = ('The criterion was unmet ("red" by inspection) before', "the deletion.")
        path = write_task0003_style(self.directory, {"AC-7": ([], "false", reason)})
        with self.assertRaises(AssertionError) as raised:
            check_b(path)
        self.assertIn("AC-7", str(raised.exception))
        self.assertIn('"red"', str(raised.exception))

    def test_expression_in_a_non_target_entry_is_not_reported(self):
        path = write_task0003_style(
            self.directory, {"AC-2": ([], "false", ("unverified",))}
        )
        check_b(path)


# --- check (c) ---------------------------------------------------------------


class TestTask0001Ac6ListsEveryAddedId(unittest.TestCase):
    def test_ac6_tests_contain_every_failure_modes_and_non_vacuity_id(self):
        check_c(TASK0001_RECORD)

    def test_ac6_tests_hold_twenty_ids_without_duplicate_existing_ids_first(self):
        tests = read_entry(TASK0001_RECORD, TASK0001_AC6).tests
        self.assertEqual(len(tests), 20)
        self.assertEqual(len(set(tests)), 20)
        self.assertEqual(tuple(tests[:7]), EXISTING_AC6_IDS)
        self.assertEqual(tests[7:], expected_added_ids())


class TestCheckC(TempDirTestCase):
    def test_conforming_synthetic_record_is_accepted(self):
        check_c(write_task0001_style(self.directory))

    def test_ac6_missing_a_failure_modes_id_is_rejected_and_names_it(self):
        added = expected_added_ids()
        missing = added[3]
        self.assertIn(FAILURE_MODES_CLASS, missing)
        tests = list(EXISTING_AC6_IDS) + [i for i in added if i != missing]
        path = write_task0001_style(self.directory, tests=tests)
        with self.assertRaises(AssertionError) as raised:
            check_c(path)
        self.assertIn(missing, str(raised.exception))

    def test_ac6_missing_a_non_vacuity_id_is_rejected_and_names_it(self):
        added = expected_added_ids()
        missing = added[-1]
        self.assertIn(NON_VACUITY_CLASS, missing)
        tests = list(EXISTING_AC6_IDS) + [i for i in added if i != missing]
        path = write_task0001_style(self.directory, tests=tests)
        with self.assertRaises(AssertionError) as raised:
            check_c(path)
        self.assertIn(missing, str(raised.exception))

    def test_ac6_without_any_added_id_lists_all_thirteen_as_missing(self):
        path = write_task0001_style(self.directory, tests=list(EXISTING_AC6_IDS))
        with self.assertRaises(AssertionError) as raised:
            check_c(path)
        for test_id in expected_added_ids():
            self.assertIn(test_id, str(raised.exception))


# --- check (d) ---------------------------------------------------------------


class TestTask0001Ac6ReasonNamesBackedClasses(unittest.TestCase):
    def test_every_test_class_named_in_the_reason_has_an_id_in_tests(self):
        check_d(TASK0001_RECORD)


class TestCheckD(TempDirTestCase):
    def test_conforming_synthetic_record_is_accepted(self):
        check_d(write_task0001_style(self.directory))

    def test_reason_naming_a_class_without_an_id_is_rejected_and_names_it(self):
        reason = ("The TestUnlistedClass tests were green from their first writing.",)
        path = write_task0001_style(self.directory, reason_lines=reason)
        with self.assertRaises(AssertionError) as raised:
            check_d(path)
        self.assertIn("TestUnlistedClass", str(raised.exception))

    def test_reason_class_removed_from_tests_is_rejected(self):
        tests = [i for i in task0001_ac6_ids() if FAILURE_MODES_CLASS not in i]
        path = write_task0001_style(self.directory, tests=tests)
        with self.assertRaises(AssertionError) as raised:
            check_d(path)
        self.assertIn(FAILURE_MODES_CLASS, str(raised.exception))

    def test_possessive_after_a_class_name_is_not_part_of_the_token(self):
        self.assertEqual(
            named_test_classes("TestFooBar's tests and TestBaz, then Testing and Test"),
            ["TestFooBar", "TestBaz"],
        )

    def test_class_name_split_across_lines_is_read_as_a_different_unbacked_name(self):
        reason = ("The TestParseClassification", "TableFailureModes tests were green.")
        path = write_task0001_style(self.directory, reason_lines=reason)
        with self.assertRaises(AssertionError) as raised:
            check_d(path)
        self.assertIn("TestParseClassification", str(raised.exception))


# --- imports -----------------------------------------------------------------


def non_standard_library_imports(source):
    """Return the imported module names in `source` that are not standard
    library modules, plus any relative import, `yaml` and any `test*` module."""
    offenders = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                offenders.append("." * node.level + (node.module or ""))
                continue
            names = [node.module]
        else:
            continue
        for name in names:
            top = name.split(".")[0]
            if top not in sys.stdlib_module_names or top.startswith("test") or top == "yaml":
                offenders.append(name)
    return offenders


class TestModuleImports(unittest.TestCase):
    def test_this_module_imports_only_standard_library_modules(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertEqual(non_standard_library_imports(source), [])

    def test_judge_accepts_a_standard_library_only_source(self):
        self.assertEqual(
            non_standard_library_imports("import ast\nfrom pathlib import Path\nimport unittest\n"),
            [],
        )

    def test_judge_rejects_a_yaml_library_import(self):
        self.assertEqual(non_standard_library_imports("import yaml\n"), ["yaml"])

    def test_judge_rejects_another_test_module_import(self):
        self.assertEqual(
            non_standard_library_imports(
                "from tests import test_hook_classification_pin\n"
                "import test_hook_classification_pin\n"
                "from . import sibling\n"
            ),
            ["tests", "test_hook_classification_pin", "."],
        )

    def test_judge_rejects_a_third_party_import(self):
        self.assertEqual(non_standard_library_imports("import requests\n"), ["requests"])


if __name__ == "__main__":
    unittest.main()
