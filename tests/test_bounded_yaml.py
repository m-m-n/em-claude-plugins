"""Tests for em-workflow/scripts/bounded_yaml.py, the common YAML loading module
of tier.py, collect-retrospect.py and verify-record.py
(feature-docs/yaml-load-expansion-limits, task0001; FR1 to FR8, NFR1 to NFR4;
TS-1 to TS-3, TS-8, TS-9; TM-1 to TM-4, TM-7).

The module bounds the input bytes, the nesting depth and the number of nodes
after aliases are expanded, and refuses recursive aliases and merge keys, all
on the node graph before any Python object is built.

This module imports the standard library only (NFR1). The module under test is
loaded by file path with bytecode writing off while its body runs; it imports
PyYAML itself. Benign and at-limit inputs run in the test process. Every
adversarial input (a recursive alias, a merge bomb, a wide alias) runs in a
child process limited to BOUNDED_SECONDS seconds and BOUNDED_MEMORY bytes of
address space, one child at a time and never in parallel (NFR4).

Covers task0001 Acceptance Criteria
(feature-docs/yaml-load-expansion-limits/tasks/task0001.md):

- AC-1: the limits at and one over each boundary, the bounded read, the counting
  of mapping keys, alias occurrences and expanded nodes, and no construction
  for a refused document (TestLimitsOfTheModule, TestBoundedRead,
  TestNoConstructionOnRefusal, TestSingleDocument).
- AC-2: recursive aliases and merge keys (TestRecursiveAliasesAndMergeKeys).
- AC-6: a copy of the scripts whose common module carries lowered limits
  refuses, on every FR1 read path, a document the unmodified scripts accept
  (TestLoweredLimitsReachEveryPath).
- AC-7: the common module absent, raising or incomplete, in a copy of the
  scripts (TestFailClosedLoading); no bytecode (TestNoBytecode); imports
  (TestImports).
- AC-8: every test module of this feature imports the standard library only
  (TestImports).
"""

import ast
import importlib.util
import json
import os
import re
import resource
import shutil
import site
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
PLUGIN_DIR = REPO_ROOT / "em-workflow"
SCRIPTS_DIR = PLUGIN_DIR / "scripts"
MODULE_PATH = SCRIPTS_DIR / "bounded_yaml.py"
GUARD_PATH = PLUGIN_DIR / "hooks" / "doc-redaction-guard.py"
RULES_PATH = PLUGIN_DIR / "references" / "tier-rules.yaml"
THREE_SCRIPTS = ("tier.py", "collect-retrospect.py", "verify-record.py")
TEST_MODULES = (
    "test_bounded_yaml.py",
    "test_tier_decide_record.py",
    "test_tier_upgrade.py",
    "test_collect_retrospect.py",
    "test_verify_record.py",
)

PLACEHOLDER_HOME = "/home/example-user"
USER_BASE = site.getuserbase()

# A child run that has to finish quickly with its address space capped, so a
# regression that expands a shared value cannot take the machine's memory.
BOUNDED_SECONDS = 20
BOUNDED_MEMORY = 2 * 1024 * 1024 * 1024
# A run that accepts a document at a limit takes longer.
AT_LIMIT_SECONDS = 120

NAMES = (
    "MAX_BYTES",
    "MAX_DEPTH",
    "MAX_NODES",
    "BoundedYamlError",
    "read_limited",
    "compose_limited",
    "load_limited",
)


def load_by_path(name, path):
    """PATH as a module of its own, with bytecode writing off while the body
    runs and the previous value put back on every exit."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


bounded = load_by_path("_bounded_yaml_under_test", MODULE_PATH)


def child_environment(bytecode=False):
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPATH", "PYTHONHOME")
    }
    env["HOME"] = PLACEHOLDER_HOME
    env["PYTHONUSERBASE"] = USER_BASE
    return env


def run_child(command, timeout=BOUNDED_SECONDS, memory=BOUNDED_MEMORY, cwd=None):
    """COMMAND (after the interpreter) as a child process of a bounded time and
    address space, with an empty standard input."""

    def limit_memory():
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))

    return subprocess.run(
        [sys.executable, *command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=child_environment(),
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        preexec_fn=limit_memory if memory is not None else None,
    )


def listing(root):
    """Every directory and file under ROOT (recursive), relative to ROOT."""
    return sorted(
        os.path.relpath(os.path.join(directory, name), root)
        for directory, dirs, files in os.walk(root)
        for name in dirs + files
    )


def snapshot(root):
    """Every directory (None) and file (its bytes) under ROOT, by relative
    path."""
    state = {}
    for relative in listing(root):
        path = Path(root) / relative
        state[relative] = path.read_bytes() if path.is_file() else None
    return state


def expanded_node_count(root):
    """The nodes of a composed graph with every alias occurrence expanded."""
    count = 0
    pending = [root]
    while pending:
        node = pending.pop()
        count += 1
        value = node.value
        if isinstance(value, str):
            continue
        for item in value:
            if isinstance(item, tuple):
                pending.extend(item)
            else:
                pending.append(item)
    return count


# --- documents ----------------------------------------------------------------


def padded_document(size, head=b"a: 1\n"):
    """A YAML document of exactly SIZE bytes: HEAD and then a comment line."""
    padding = size - len(head)
    assert padding >= 0
    if padding == 0:
        return head
    if padding == 1:
        return head + b"\n"
    return head + b"#" + b"x" * (padding - 2) + b"\n"


def japanese_document(size):
    """Text whose UTF-8 encoding is exactly SIZE bytes and whose number of
    characters is a third of that: a comment of three-byte characters."""
    head = "a: 1\n#"
    fixed = len(head.encode("utf-8")) + 1  # and the final newline
    remaining = size - fixed
    return head + "x" * (remaining % 3) + "あ" * (remaining // 3) + "\n"


def nested_lists(levels):
    return "[" * levels + "]" * levels + "\n"


def nested_flow_mappings(levels):
    return "{a: " * levels + "1" + "}" * levels + "\n"


def nested_block_mappings(levels):
    lines = [" " * index + "a:" for index in range(levels - 1)]
    lines.append(" " * (levels - 1) + "a: 1")
    return "\n".join(lines) + "\n"


def nested_block_sequences(levels):
    return "- " * levels + "1\n"


def flat_list(items):
    return "[" + ", ".join(["0"] * items) + "]\n"


def circular_alias(elements=5000):
    return "loop: &a [" + ", ".join(["*a"] * elements) + "]\n"


def wide_alias(levels=4, width=5000):
    lines = ["l0: &l0 [" + ", ".join(["x"] * width) + "]"]
    for level in range(1, levels):
        lines.append(
            f"l{level}: &l{level} [" + ", ".join([f"*l{level - 1}"] * width) + "]"
        )
    return "\n".join(lines) + "\n"


def fan_out_two(levels=30):
    lines = ["l0: &l0 [x, x]"]
    for level in range(1, levels):
        lines.append(f"l{level}: &l{level} [*l{level - 1}, *l{level - 1}]")
    return "\n".join(lines) + "\n"


def merge_chain(levels=30):
    lines = ["m0: &m0 {k: 1}"]
    for level in range(1, levels):
        lines.append(f"m{level}: &m{level}\n  <<: [*m{level - 1}, *m{level - 1}]")
    return "\n".join(lines) + "\n"


ADVERSARIAL = {
    "a circular alias of thousands of elements": circular_alias(),
    "multi-level wide aliases": wide_alias(),
    "fan-out-2 aliases over many levels": fan_out_two(),
    "a merge-key chain": merge_chain(),
}

RECURSIVE = {
    "a list holding itself": "&a [*a]",
    "a mapping holding itself": "&a {k: *a}",
    "two levels": "&a [&b [*a]]",
    "inside a mapping value": "x: &a {y: [*a]}",
    "inside a block list": "- &a\n  - *a\n",
}

MERGE_KEYS = {
    "one plain key": "a: &m {x: 1}\nb:\n  <<: *m\n",
    "a plain key in a flow mapping": "{<<: {x: 1}}",
    "an explicit tag on a plain key": "{!!merge x: 1}",
    "an explicit tag on a quoted key": "{!!merge '<<': {x: 1}}",
    "an explicit tag on a sequence": "a: !!merge [1]",
    "a plain scalar as a value": "a: <<",
    "a list of aliases": "m: &m {x: 1}\nb:\n  <<: [*m, *m]\n",
    "a chain of lists of aliases": merge_chain(8),
    "deep inside a list": "- - - {<<: {a: 1}}\n",
}

QUOTED_MERGE = {
    "single-quoted key": ("'<<': 1\n", {"<<": 1}),
    "double-quoted key": ('"<<": 1\n', {"<<": 1}),
    "quoted value": ("a: '<<'\n", {"a": "<<"}),
    "quoted key in a nested mapping": ("a:\n  '<<': {x: 1}\n", {"a": {"<<": {"x": 1}}}),
}

PROBE = r"""
import importlib.util, json, sys
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("bounded_yaml", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
with open(sys.argv[2], encoding="utf-8") as handle:
    cases = json.load(handle)
outcome = {}
for label, text in cases:
    for function in (module.compose_limited, module.load_limited):
        key = label + " / " + function.__name__
        try:
            function(text)
            outcome[key] = "accepted"
        except module.BoundedYamlError:
            outcome[key] = "refused"
        except BaseException as error:
            outcome[key] = "error:" + type(error).__name__
print(json.dumps(outcome))
"""


class ProbeCase(unittest.TestCase):
    def probe(self, cases, module_path=MODULE_PATH):
        """{label / function: accepted, refused or error:Type} for each of
        CASES ((label, text) pairs), computed by one bounded child process."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        cases_path = Path(directory.name) / "cases.json"
        cases_path.write_text(json.dumps(list(cases)), encoding="utf-8")
        completed = run_child(["-B", "-c", PROBE, str(module_path), str(cases_path)])
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)


# --- AC-1: the limits ----------------------------------------------------------


class TestLimitsOfTheModule(unittest.TestCase):
    def accepted(self, data):
        for function in (bounded.compose_limited, bounded.load_limited):
            function(data)

    def refused(self, data):
        for function in (bounded.compose_limited, bounded.load_limited):
            with self.assertRaises(bounded.BoundedYamlError):
                function(data)

    def test_the_limits_are_the_specified_values(self):
        self.assertEqual(bounded.MAX_BYTES, 8388608)
        self.assertEqual(bounded.MAX_DEPTH, 64)
        self.assertEqual(bounded.MAX_NODES, 100000)

    def test_the_module_defines_the_names_of_the_shared_components(self):
        for name in NAMES:
            with self.subTest(name=name):
                self.assertTrue(hasattr(bounded, name))
        self.assertTrue(issubclass(bounded.BoundedYamlError, Exception))

    # bytes

    def test_input_of_exactly_the_byte_limit_is_accepted_and_one_more_byte_is_not(self):
        at_limit = padded_document(bounded.MAX_BYTES)
        self.assertEqual(len(at_limit), bounded.MAX_BYTES)
        self.accepted(at_limit)
        self.accepted(at_limit.decode("utf-8"))
        over = padded_document(bounded.MAX_BYTES + 1)
        self.assertEqual(len(over), bounded.MAX_BYTES + 1)
        self.refused(over)
        self.refused(over.decode("utf-8"))

    def test_the_byte_limit_measures_the_utf8_encoding_of_text(self):
        at_limit = japanese_document(bounded.MAX_BYTES)
        self.assertEqual(len(at_limit.encode("utf-8")), bounded.MAX_BYTES)
        self.assertLess(len(at_limit), bounded.MAX_BYTES // 2)
        self.accepted(at_limit)
        self.accepted(at_limit.encode("utf-8"))
        over = japanese_document(bounded.MAX_BYTES + 3)
        self.assertEqual(len(over.encode("utf-8")), bounded.MAX_BYTES + 3)
        self.assertLess(len(over), bounded.MAX_BYTES)
        self.refused(over)
        self.refused(over.encode("utf-8"))

    def test_input_that_is_not_utf8_is_refused(self):
        self.refused(b"a: \xff\n")
        self.refused("a: \ud800\n")

    # depth

    def test_container_nesting_of_exactly_the_depth_limit_is_accepted(self):
        depth = bounded.MAX_DEPTH
        builders = {
            "flow lists": nested_lists,
            "flow mappings": nested_flow_mappings,
            "block mappings": nested_block_mappings,
            "block sequences": nested_block_sequences,
        }
        for label, build in builders.items():
            with self.subTest(nesting=label, levels=depth):
                self.accepted(build(depth))
            with self.subTest(nesting=label, levels=depth + 1):
                self.refused(build(depth + 1))

    def test_the_root_container_is_the_first_level(self):
        # 64 levels in all: the root mapping and 63 lists below it.
        lists = bounded.MAX_DEPTH - 1
        self.accepted("a: " + nested_lists(lists))
        self.refused("a: " + nested_lists(lists + 1))

    def test_a_scalar_does_not_add_a_level(self):
        self.accepted("a: " + nested_lists(bounded.MAX_DEPTH - 1).replace("]", "0]", 1))

    def test_depth_is_the_level_of_the_reference_position_of_an_alias(self):
        def document(referencing_lists):
            below = bounded.MAX_DEPTH - 24
            anchored = "[" * below + "]" * below
            wrapper = "[" * referencing_lists + "*a" + "]" * referencing_lists
            return f"a: &a {anchored}\nb: {wrapper}\n"

        # The anchored list sits at levels 2 to MAX_DEPTH - 23 where it is
        # defined; below the 23 lists of `b` it reaches level 64.
        self.accepted(document(23))
        self.refused(document(24))

    # nodes

    def test_exactly_the_node_limit_is_accepted_and_one_more_node_is_not(self):
        at_limit = flat_list(bounded.MAX_NODES - 1)
        self.assertEqual(
            expanded_node_count(bounded.compose_limited(at_limit)), bounded.MAX_NODES
        )
        self.accepted(at_limit)
        self.refused(flat_list(bounded.MAX_NODES))

    def test_mapping_keys_are_counted_as_nodes(self):
        pairs = (bounded.MAX_NODES - 2) // 2
        assert 2 + 2 * pairs == bounded.MAX_NODES
        mapping = "{" + ", ".join(f"{index}: 0" for index in range(pairs)) + "}"
        at_limit = f"[{mapping}]\n"
        self.assertEqual(
            expanded_node_count(bounded.compose_limited(at_limit)), bounded.MAX_NODES
        )
        self.accepted(at_limit)
        self.refused(f"[{mapping}, 0]\n")

    def test_every_alias_occurrence_counts_as_a_node(self):
        def document(aliases):
            return "[&a 0, " + ", ".join(["*a"] * aliases) + "]\n"

        at_limit = bounded.MAX_NODES - 2
        self.assertEqual(
            expanded_node_count(bounded.compose_limited(document(at_limit))),
            bounded.MAX_NODES,
        )
        self.accepted(document(at_limit))
        self.refused(document(at_limit + 1))

    def test_expanded_nodes_of_shared_values_are_counted_in_the_walk(self):
        items = (bounded.MAX_NODES - 7) // 3
        spare = bounded.MAX_NODES - (7 + 3 * items)

        def document(extra):
            tail = ", ".join(["*a", "*a"] + ["0"] * (spare + extra))
            return f"a: &a [{', '.join(['0'] * items)}]\nb: [{tail}]\n"

        at_limit = document(0)
        self.assertEqual(
            expanded_node_count(bounded.compose_limited(at_limit)), bounded.MAX_NODES
        )
        self.accepted(at_limit)
        self.refused(document(1))

    def test_shared_values_within_the_limits_are_accepted(self):
        text = "first: &first [1, 2, 3]\nsecond: [*first, *first]\nthird: *first\n"
        self.assertEqual(
            bounded.load_limited(text),
            {"first": [1, 2, 3], "second": [[1, 2, 3], [1, 2, 3]], "third": [1, 2, 3]},
        )

    def test_composition_stops_as_soon_as_the_node_limit_is_exceeded(self):
        events = []
        original = bounded.yaml.SafeLoader.get_event

        def counting(loader):
            events.append(1)
            return original(loader)

        document = flat_list(3 * bounded.MAX_NODES)
        with mock.patch.object(bounded.yaml.SafeLoader, "get_event", counting):
            with self.assertRaises(bounded.BoundedYamlError):
                bounded.compose_limited(document)
        self.assertLess(len(events), bounded.MAX_NODES + 100)

    def test_nesting_is_refused_before_the_children_are_composed(self):
        events = []
        original = bounded.yaml.SafeLoader.get_event

        def counting(loader):
            events.append(1)
            return original(loader)

        depth = bounded.MAX_DEPTH + 1
        document = "[" * depth + flat_list(5000).strip() + "]" * depth
        with mock.patch.object(bounded.yaml.SafeLoader, "get_event", counting):
            with self.assertRaises(bounded.BoundedYamlError):
                bounded.compose_limited(document)
        self.assertLess(len(events), 2 * depth + 10)

    def test_very_deep_nesting_is_refused_as_a_bounded_yaml_error(self):
        levels = 20000
        for text in (nested_lists(levels), nested_flow_mappings(levels)):
            with self.assertRaises(bounded.BoundedYamlError):
                bounded.compose_limited(text)

    def test_the_result_equals_the_safe_load_of_the_library(self):
        text = (
            "name: demo\ncount: 3\nratio: 0.5\nflag: true\nnothing: null\n"
            "when: 2026-12-16\nitems:\n- a\n- [b, c]\n- {d: e}\n"
            "multi: |\n  one\n  two\n"
        )
        self.assertEqual(bounded.load_limited(text), bounded.yaml.safe_load(text))
        self.assertEqual(bounded.load_limited(text.encode("utf-8")), bounded.yaml.safe_load(text))

    def test_compose_limited_returns_the_root_node(self):
        node = bounded.compose_limited("a: [1, 2]\n")
        self.assertTrue(node.tag.endswith(":map"))
        # The mapping, its key, the sequence and its two items.
        self.assertEqual(expanded_node_count(node), 5)


class TestSingleDocument(unittest.TestCase):
    def test_an_empty_stream_gives_none(self):
        for text in ("", "   \n", "# only a comment\n"):
            with self.subTest(text=text):
                self.assertIsNone(bounded.compose_limited(text))
                self.assertIsNone(bounded.load_limited(text))
                self.assertIsNone(bounded.load_limited(text.encode("utf-8")))

    def test_a_document_start_marker_with_one_document_is_accepted(self):
        self.assertEqual(bounded.load_limited("---\na: 1\n"), {"a": 1})

    def test_a_second_document_is_refused(self):
        for text in ("a: 1\n---\nb: 2\n", "---\n- 1\n---\n- 2\n"):
            with self.subTest(text=text):
                with self.assertRaises(bounded.BoundedYamlError):
                    bounded.compose_limited(text)
                with self.assertRaises(bounded.BoundedYamlError):
                    bounded.load_limited(text)

    def test_a_syntax_error_is_a_refusal(self):
        for text in ("a: [1\n", "a: {b\n", "- a\n b: c\n", "a: *undefined\n", "\t- a\n"):
            with self.subTest(text=text):
                with self.assertRaises(bounded.BoundedYamlError):
                    bounded.load_limited(text)

    def test_a_tag_without_a_safe_constructor_is_a_refusal(self):
        with self.assertRaises(bounded.BoundedYamlError):
            bounded.load_limited("a: !!python/object/apply:os.getcwd []\n")

    def test_a_refusal_never_carries_input_text(self):
        marker = "uniq-marker-7f3a91"
        documents = {
            "syntax": f"{marker}: [\n",
            "second document": f"a: {marker}\n---\nb: 1\n",
            "recursion": f"{marker}: &a [*a]\n",
            "merge key": f"{marker}:\n  <<: {{x: 1}}\n",
            "undefined alias": f"{marker}: *{marker}\n",
            "depth": f"{marker}: " + nested_lists(bounded.MAX_DEPTH + 1),
            "not UTF-8": f"{marker}: ".encode("utf-8") + b"\xff\n",
        }
        for label, text in documents.items():
            for function in (bounded.compose_limited, bounded.load_limited):
                with self.subTest(case=label, function=function.__name__):
                    with self.assertRaises(bounded.BoundedYamlError) as caught:
                        function(text)
                    self.assertNotIn(marker, str(caught.exception))
                    self.assertNotIn(marker, repr(caught.exception))

    def test_a_construction_failure_never_carries_input_text(self):
        marker = "uniq-marker-2b8d40"
        with self.assertRaises(bounded.BoundedYamlError) as caught:
            bounded.load_limited(f"{marker}: !!python/object/apply:os.getcwd []\n")
        self.assertNotIn(marker, str(caught.exception))
        self.assertNotIn(marker, repr(caught.exception))


# --- AC-1: the bounded read -----------------------------------------------------


class CountingStream:
    """A binary stream of LENGTH bytes that reports how many bytes were taken
    from it; each read returns at most CHUNK bytes (None for as many as asked
    for)."""

    def __init__(self, length, chunk=None):
        self.remaining = length
        self.taken = 0
        self.chunk = chunk

    def read(self, size=-1):
        if size is None or size < 0:
            size = self.remaining
        if self.chunk is not None:
            size = min(size, self.chunk)
        size = min(size, self.remaining)
        self.remaining -= size
        self.taken += size
        return b"x" * size


class TestBoundedRead(unittest.TestCase):
    def test_a_stream_of_exactly_the_byte_limit_is_returned_whole(self):
        for chunk in (None, 1 << 20, 4097):
            with self.subTest(chunk=chunk):
                stream = CountingStream(bounded.MAX_BYTES, chunk)
                data = bounded.read_limited(stream)
                self.assertEqual(len(data), bounded.MAX_BYTES)
                self.assertIsInstance(data, bytes)
                self.assertEqual(stream.taken, bounded.MAX_BYTES)

    def test_a_longer_stream_is_refused_after_one_byte_more_than_the_limit(self):
        for chunk in (None, 1 << 20, 4097):
            with self.subTest(chunk=chunk):
                stream = CountingStream(3 * bounded.MAX_BYTES, chunk)
                with self.assertRaises(bounded.BoundedYamlError):
                    bounded.read_limited(stream)
                self.assertEqual(stream.taken, bounded.MAX_BYTES + 1)

    def test_a_stream_one_byte_over_the_limit_is_refused(self):
        stream = CountingStream(bounded.MAX_BYTES + 1)
        with self.assertRaises(bounded.BoundedYamlError):
            bounded.read_limited(stream)
        self.assertEqual(stream.taken, bounded.MAX_BYTES + 1)

    def test_a_short_and_an_empty_stream_are_returned(self):
        self.assertEqual(bounded.read_limited(CountingStream(5)), b"xxxxx")
        self.assertEqual(bounded.read_limited(CountingStream(0)), b"")

    def test_an_open_file_is_read_up_to_the_limit_plus_one_byte(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "long.yaml"
        path.write_bytes(padded_document(bounded.MAX_BYTES + 10))
        with open(path, "rb") as handle:
            with self.assertRaises(bounded.BoundedYamlError):
                bounded.read_limited(handle)
            self.assertEqual(handle.tell(), bounded.MAX_BYTES + 1)
        path.write_bytes(padded_document(bounded.MAX_BYTES))
        with open(path, "rb") as handle:
            self.assertEqual(len(bounded.read_limited(handle)), bounded.MAX_BYTES)

    def test_a_text_stream_is_refused(self):
        class TextStream:
            def read(self, size=-1):
                return "a: 1\n"

        with self.assertRaises(bounded.BoundedYamlError):
            bounded.read_limited(TextStream())


# --- AC-1: no object is constructed for a refused document -----------------------


class TestNoConstructionOnRefusal(unittest.TestCase):
    def constructions(self, text):
        calls = []
        original = bounded.yaml.SafeLoader.construct_document

        def counting(loader, node):
            calls.append(1)
            return original(loader, node)

        with mock.patch.object(bounded.yaml.SafeLoader, "construct_document", counting):
            try:
                bounded.load_limited(text)
            except bounded.BoundedYamlError:
                pass
        return len(calls)

    def test_a_document_that_passes_is_constructed_once(self):
        self.assertEqual(self.constructions("a: [1, 2]\n"), 1)

    def test_no_document_that_violates_a_check_is_constructed(self):
        documents = {
            "over the byte limit": padded_document(bounded.MAX_BYTES + 1).decode("utf-8"),
            "over the depth limit": nested_lists(bounded.MAX_DEPTH + 1),
            "over the node limit": flat_list(bounded.MAX_NODES),
            "a second document": "a: 1\n---\nb: 2\n",
            "a syntax error": "a: [1\n",
        }
        documents.update({f"recursive: {k}": v for k, v in RECURSIVE.items()})
        documents.update({f"merge: {k}": v for k, v in MERGE_KEYS.items()})
        for label, text in documents.items():
            with self.subTest(document=label):
                self.assertEqual(self.constructions(text), 0)

    def test_a_violation_placed_before_a_tag_without_a_constructor_is_a_refusal(self):
        text = "[&a [*a], !!python/object/apply:os.getcwd []]\n"
        with self.assertRaises(bounded.BoundedYamlError):
            bounded.compose_limited(text)
        self.assertEqual(self.constructions(text), 0)


# --- AC-2: recursive aliases and merge keys --------------------------------------


class TestRecursiveAliasesAndMergeKeys(ProbeCase):
    def test_recursive_aliases_are_refused_before_construction(self):
        outcome = self.probe(RECURSIVE.items())
        for label in RECURSIVE:
            for function in ("compose_limited", "load_limited"):
                with self.subTest(case=label, function=function):
                    self.assertEqual(outcome[f"{label} / {function}"], "refused")

    def test_every_merge_key_is_refused_before_construction(self):
        outcome = self.probe(MERGE_KEYS.items())
        for label in MERGE_KEYS:
            for function in ("compose_limited", "load_limited"):
                with self.subTest(case=label, function=function):
                    self.assertEqual(outcome[f"{label} / {function}"], "refused")

    def test_a_quoted_merge_key_is_an_ordinary_string_key(self):
        for label, (text, expected) in QUOTED_MERGE.items():
            with self.subTest(case=label):
                self.assertEqual(bounded.load_limited(text), expected)
                bounded.compose_limited(text)

    def test_a_shared_container_that_is_not_recursive_is_accepted(self):
        text = "a: &a [1]\nb: [*a, [*a]]\n"
        self.assertEqual(bounded.load_limited(text), {"a": [1], "b": [[1], [[1]]]})


class TestAdversarialDocumentsAreRefusedWithinTheChildLimits(ProbeCase):
    def test_every_adversarial_document_is_refused_inside_the_limits(self):
        outcome = self.probe(ADVERSARIAL.items())
        for label in ADVERSARIAL:
            for function in ("compose_limited", "load_limited"):
                with self.subTest(case=label, function=function):
                    self.assertEqual(outcome[f"{label} / {function}"], "refused")

    def test_a_wide_alias_is_refused_before_its_children_are_pushed(self):
        # 5000 references to a list of 50000 items, one level of sharing: a
        # walk that pushed the children of each reference before counting them
        # would hold 250 million entries.
        text = (
            "a: &a [" + ", ".join(["0"] * 50000) + "]\n"
            "b: [" + ", ".join(["*a"] * 5000) + "]\n"
        )
        outcome = self.probe([("wide", text)])
        self.assertEqual(outcome["wide / compose_limited"], "refused")
        self.assertEqual(outcome["wide / load_limited"], "refused")


# --- the FR1 read paths of the three scripts --------------------------------------

FEATURE = "demo-feature"
COMMIT = "0123456789abcdef0123456789abcdef01234567"

# A workflow.yaml valid for every consumer: tier.py upgrade (tier reduced, the
# three steps) and upgrade-complete, collect-retrospect.py (one verify entry)
# and verify-record.py (a verify entry with result, round, passed_ids and
# failed_items already present, so that an update keeps the node totals).
WORKFLOW_BASE = (
    "schema_version: 1\n"
    f"feature: {FEATURE}\n"
    "tier: reduced\n"
    "workflow:\n"
    "- id: create-spec\n"
    "  status: completed\n"
    "- id: design\n"
    "  status: skipped\n"
    "- id: create-plan\n"
    "  status: completed\n"
    "- id: verify\n"
    "  status: completed\n"
    "  result: fail\n"
    "  round: 1\n"
    "  passed_ids:\n"
    "  - p-1\n"
    "  failed_items:\n"
    "  - id: f-1\n"
    "    category: spec\n"
)
TIER_BASE = f"schema_version: 2\nfeature: {FEATURE}\ntier: full\nbases: []\n"
ROUND_BASE = "round: 1\nfindings: []\n"
DECISION = {
    "outcome": "decided",
    "tier": "full",
    "decided_by": "threshold_rows:full",
    "reason": "r",
    "jev_available": True,
    "codex_available": True,
    "bases": [],
    "pre_survey_estimate": None,
    "decided_at": "2026-12-16T08:00:00+09:00",
}
ITEMS = {"passed_ids": ["p-2"], "failed_items": [{"id": "f-2", "category": "spec"}]}


def pad_to(data, size):
    """DATA (ending with a newline) followed by one comment line so that it is
    exactly SIZE bytes."""
    return data + padded_document(size - len(data), head=b"")


class Fixture:
    """A feature directory holding the three YAML files and the argument files
    of every FR1 read path."""

    def __init__(self, case):
        directory = tempfile.TemporaryDirectory()
        case.addCleanup(directory.cleanup)
        # The scripts refuse a path whose real path differs.
        self.root = Path(os.path.realpath(directory.name))
        self.feature_dir = self.root / "feature-docs" / FEATURE
        self.files = {
            "workflow": self.feature_dir / "workflow.yaml",
            "tier": self.feature_dir / "phase-state" / "tier.yaml",
            "round": self.feature_dir / "reviews" / "round1.yaml",
        }
        self.reports = self.root / "scratch" / "reports.json"
        self.items = self.root / "scratch" / "items.json"
        self.decision = self.root / "scratch" / "decision.json"

    def write(self, carrier=None, extra="", size=None):
        """All three files in their base form; the CARRIER file gets EXTRA
        (text of top-level members) and, with SIZE, a trailing comment so that
        it is exactly SIZE bytes."""
        texts = {"workflow": WORKFLOW_BASE, "tier": TIER_BASE, "round": ROUND_BASE}
        data = {name: text.encode("utf-8") for name, text in texts.items()}
        if carrier is not None:
            data[carrier] += extra.encode("utf-8")
            if size is not None:
                data[carrier] = pad_to(data[carrier], size)
        for name, path in self.files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data[name])
        self.reports.parent.mkdir(parents=True, exist_ok=True)
        self.reports.write_text(json.dumps({"tasks": []}), encoding="utf-8")
        self.items.write_text(json.dumps(ITEMS), encoding="utf-8")
        self.decision.write_text(json.dumps(DECISION), encoding="utf-8")


class ReadPath:
    def __init__(self, script, carrier, code, arguments):
        self.script = script
        self.carrier = carrier
        self.code = code
        self.arguments = arguments


def _feature(fixture):
    return ["--feature-dir", str(fixture.feature_dir)]


PATHS = {
    "tier record": ReadPath(
        "tier.py",
        "tier",
        "record-invalid",
        lambda f: ["record", *_feature(f)],
    ),
    "tier upgrade": ReadPath(
        "tier.py",
        "workflow",
        "workflow-unreadable",
        lambda f: [
            "upgrade",
            "--workflow", str(f.files["workflow"]),
            "--trigger", "review",
            "--origin-id", "finding-1",
            "--recorded-at-commit", COMMIT,
        ],
    ),
    "tier upgrade-complete": ReadPath(
        "tier.py",
        "workflow",
        "workflow-unreadable",
        lambda f: ["upgrade-complete", *_feature(f)],
    ),
    "collect workflow": ReadPath(
        "collect-retrospect.py",
        "workflow",
        "invalid-workflow",
        lambda f: [*_feature(f), "--implementer-reports", str(f.reports)],
    ),
    "collect review round": ReadPath(
        "collect-retrospect.py",
        "round",
        "invalid-review-round",
        lambda f: [*_feature(f), "--implementer-reports", str(f.reports)],
    ),
    "collect tier record": ReadPath(
        "collect-retrospect.py",
        "tier",
        "invalid-tier-record",
        lambda f: [*_feature(f), "--implementer-reports", str(f.reports)],
    ),
    "verify update": ReadPath(
        "verify-record.py",
        "workflow",
        "workflow-invalid: --workflow",
        lambda f: [
            "--workflow", str(f.files["workflow"]),
            "--result", "fail",
            "--items", str(f.items),
            "--mode", "interactive",
            "--verified-commit", "0" * 40,
        ],
    ),
    "verify cap-status": ReadPath(
        "verify-record.py",
        "workflow",
        "workflow-invalid: --workflow",
        lambda f: ["--cap-status", "--workflow", str(f.files["workflow"])],
    ),
}


# The save-time check of `tier.py record` (a decision and no existing record).
SAVE_PATH = ReadPath(
    "tier.py",
    None,
    "decision-invalid",
    lambda f: ["record", *_feature(f), "--decision", str(f.decision)],
)
SAVE_CHECK = "tier record save check"


def run_path(fixture, name, scripts_dir=SCRIPTS_DIR, bytecode=False,
             timeout=BOUNDED_SECONDS, memory=BOUNDED_MEMORY):
    path = SAVE_PATH if name == SAVE_CHECK else PATHS[name]
    command = [] if bytecode else ["-B"]
    command += [str(Path(scripts_dir) / path.script), *path.arguments(fixture)]

    def limit_memory():
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))

    env = child_environment()
    return subprocess.run(
        [sys.executable, *command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
        cwd=fixture.root,
        stdin=subprocess.DEVNULL,
        preexec_fn=limit_memory if memory is not None else None,
    )


class PathCase(unittest.TestCase):
    def assert_accepted(self, completed, name):
        self.assertEqual(completed.returncode, 0, f"{name}: {completed.stderr}")
        self.assertEqual(completed.stderr, "")
        self.assertNotEqual(completed.stdout, "")

    def assert_refused(self, completed, code, fixture):
        self.assertEqual(completed.returncode, 1, completed.stderr)
        self.assertEqual(completed.stdout, "")
        self.assertEqual(completed.stderr, code + "\n")
        self.assertNotIn(str(fixture.root), completed.stderr)


# --- AC-6: a copy of the scripts whose module carries lowered limits --------------

LOWERED = {"MAX_BYTES": 2048, "MAX_DEPTH": 12, "MAX_NODES": 200}


def copy_plugin(case):
    """The scripts, the doc-redaction guard and the rule table copied into a
    temporary directory in the plugin's own layout; returns the copy's
    scripts directory. Nothing under em-workflow/ is touched."""
    directory = tempfile.TemporaryDirectory()
    case.addCleanup(directory.cleanup)
    plugin = Path(os.path.realpath(directory.name)) / "em-workflow"
    shutil.copytree(SCRIPTS_DIR, plugin / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    (plugin / "hooks").mkdir()
    shutil.copy2(GUARD_PATH, plugin / "hooks" / GUARD_PATH.name)
    (plugin / "references").mkdir()
    shutil.copy2(RULES_PATH, plugin / "references" / RULES_PATH.name)
    return plugin / "scripts"


def lower_limits(scripts_dir, **values):
    """Rewrite only the values of the named constants of the copied module."""
    path = Path(scripts_dir) / "bounded_yaml.py"
    text = path.read_text(encoding="utf-8")
    for name, value in values.items():
        text, count = re.subn(
            rf"(?m)^{name} = .*$", f"{name} = {value}", text
        )
        if count != 1:
            raise AssertionError(f"{name} is not defined on exactly one line")
    path.write_text(text, encoding="utf-8")


class TestLoweredLimitsReachEveryPath(PathCase):
    """AC-6 (TS-3): the three scripts take the limits from the one module."""

    def document(self, limit):
        if limit == "MAX_BYTES":
            return {"size": LOWERED["MAX_BYTES"] * 2}
        if limit == "MAX_DEPTH":
            levels = LOWERED["MAX_DEPTH"] + 8
            return {"extra": "extra: " + "[" * levels + "]" * levels + "\n"}
        return {"extra": "extra: " + flat_list(LOWERED["MAX_NODES"] + 100)}

    def test_every_path_refuses_what_a_lowered_copy_refuses_and_the_original_accepts(self):
        original = copy_plugin(self)
        for limit in LOWERED:
            lowered = copy_plugin(self)
            lower_limits(lowered, **{limit: LOWERED[limit]})
            for name, path in PATHS.items():
                with self.subTest(limit=limit, path=name):
                    fixture = Fixture(self)
                    fixture.write(path.carrier, **self.document(limit))
                    self.assert_accepted(
                        run_path(fixture, name, original, timeout=AT_LIMIT_SECONDS), name
                    )
                    fixture = Fixture(self)
                    fixture.write(path.carrier, **self.document(limit))
                    before = snapshot(fixture.root)
                    completed = run_path(fixture, name, lowered)
                    self.assert_refused(completed, path.code, fixture)
                    self.assertEqual(snapshot(fixture.root), before)

    def test_the_lowered_copy_still_accepts_the_base_documents(self):
        lowered = copy_plugin(self)
        lower_limits(lowered, **LOWERED)
        for name, path in PATHS.items():
            with self.subTest(path=name):
                fixture = Fixture(self)
                fixture.write()
                self.assert_accepted(run_path(fixture, name, lowered), name)

    def test_the_scripts_hold_no_second_definition_of_the_common_limits(self):
        for script in THREE_SCRIPTS:
            tree = ast.parse((SCRIPTS_DIR / script).read_text(encoding="utf-8"))
            assigned = {
                target.id
                for node in ast.walk(tree)
                if isinstance(node, ast.Assign)
                for target in node.targets
                if isinstance(target, ast.Name)
            }
            with self.subTest(script=script):
                self.assertFalse(assigned & set(LOWERED), assigned & set(LOWERED))

    def test_the_module_defines_each_limit_on_a_line_of_its_own(self):
        text = MODULE_PATH.read_text(encoding="utf-8")
        for name in LOWERED:
            with self.subTest(limit=name):
                self.assertEqual(len(re.findall(rf"(?m)^{name} = .*$", text)), 1)


# --- AC-7: fail closed ---------------------------------------------------------------

INCOMPLETE_MODULE = (
    "MAX_BYTES = 8388608\n"
    "MAX_DEPTH = 64\n"
    "MAX_NODES = 100000\n"
    "class BoundedYamlError(Exception):\n"
    "    pass\n"
    "def read_limited(stream):\n"
    "    return stream.read()\n"
    "def compose_limited(data):\n"
    "    return None\n"
)
RAISING_MODULE = "raise RuntimeError('uniq-load-failure-4c2e')\n"
EXITING_MODULE = "import sys\nsys.exit(3)\n"


def break_module(scripts_dir, how):
    path = Path(scripts_dir) / "bounded_yaml.py"
    if how == "absent":
        path.unlink()
    elif how == "raising":
        path.write_text(RAISING_MODULE, encoding="utf-8")
    elif how == "exiting":
        path.write_text(EXITING_MODULE, encoding="utf-8")
    elif how == "lacking a name":
        path.write_text(INCOMPLETE_MODULE, encoding="utf-8")
    else:
        raise AssertionError(how)


class TestFailClosedLoading(PathCase):
    """AC-7 (TS-8): without a usable common module no FR1 path falls back to
    the library's own loader."""

    HOWS = ("absent", "raising", "exiting", "lacking a name")
    # collect-retrospect reads workflow.yaml first, so a run of it with an
    # unusable module stops there; the other two files' own codes are checked
    # on the read functions in the last test of this class.
    STOPS_AT_THE_WORKFLOW = {
        "collect review round": "invalid-workflow",
        "collect tier record": "invalid-workflow",
    }

    def test_every_path_fails_with_its_read_failure_code_and_writes_nothing(self):
        for how in self.HOWS:
            broken = copy_plugin(self)
            break_module(broken, how)
            for name, path in PATHS.items():
                with self.subTest(module=how, path=name):
                    fixture = Fixture(self)
                    fixture.write()
                    before = snapshot(fixture.root)
                    completed = run_path(fixture, name, broken)
                    code = self.STOPS_AT_THE_WORKFLOW.get(name, path.code)
                    self.assert_refused(completed, code, fixture)
                    self.assertNotIn("uniq-load-failure", completed.stderr)
                    self.assertEqual(snapshot(fixture.root), before)

    def test_the_copy_with_an_intact_module_accepts_the_same_documents(self):
        intact = copy_plugin(self)
        for name in PATHS:
            with self.subTest(path=name):
                fixture = Fixture(self)
                fixture.write()
                self.assert_accepted(run_path(fixture, name, intact), name)

    def test_the_save_time_check_of_tier_record_fails_closed_too(self):
        for how in self.HOWS:
            broken = copy_plugin(self)
            break_module(broken, how)
            with self.subTest(module=how):
                fixture = Fixture(self)
                fixture.write()
                fixture.files["tier"].unlink()
                before = snapshot(fixture.root)
                completed = run_path(fixture, SAVE_CHECK, broken)
                self.assert_refused(completed, SAVE_PATH.code, fixture)
                self.assertEqual(snapshot(fixture.root), before)

    def test_the_review_round_and_tier_record_reads_of_collect_fail_with_their_own_codes(self):
        for how in self.HOWS:
            broken = copy_plugin(self)
            break_module(broken, how)
            script = load_by_path(
                f"_collect_retrospect_broken_{how.replace(' ', '_')}",
                broken / "collect-retrospect.py",
            )
            fixture = Fixture(self)
            fixture.write()
            with self.subTest(module=how, file="round"):
                with self.assertRaises(script.Failure) as caught:
                    script.read_round(str(fixture.files["round"]))
                self.assertEqual(caught.exception.line(), "invalid-review-round")
            with self.subTest(module=how, file="tier record"):
                with self.assertRaises(script.Failure) as caught:
                    script.read_tier_decision(str(fixture.feature_dir))
                self.assertEqual(caught.exception.line(), "invalid-tier-record")


# --- AC-7: no bytecode ------------------------------------------------------------------


class TestNoBytecode(PathCase):
    def test_no_path_leaves_a_new_file_under_em_workflow(self):
        before = listing(PLUGIN_DIR)
        for name in PATHS:
            with self.subTest(path=name):
                fixture = Fixture(self)
                fixture.write()
                completed = run_path(
                    fixture, name, bytecode=True, timeout=AT_LIMIT_SECONDS
                )
                self.assert_accepted(completed, name)
                self.assertEqual(listing(PLUGIN_DIR), before)

    def test_the_tier_record_save_check_leaves_no_new_file_either(self):
        before = listing(PLUGIN_DIR)
        fixture = Fixture(self)
        fixture.write()
        fixture.files["tier"].unlink()
        completed = run_path(fixture, SAVE_CHECK, bytecode=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(listing(PLUGIN_DIR), before)


# --- AC-7, AC-8: imports ---------------------------------------------------------------


def imported_modules(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.split(".")[0])
    return modules


class TestImports(unittest.TestCase):
    def test_the_module_and_the_three_scripts_import_only_pyyaml_and_the_standard_library(self):
        allowed = set(sys.stdlib_module_names) | {"yaml"}
        for path in [MODULE_PATH] + [SCRIPTS_DIR / name for name in THREE_SCRIPTS]:
            with self.subTest(file=path.name):
                self.assertEqual(sorted(imported_modules(path) - allowed), [])

    def test_the_module_imports_pyyaml(self):
        self.assertIn("yaml", imported_modules(MODULE_PATH))

    def test_the_module_opens_no_file_prints_nothing_and_writes_nothing(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        called = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        self.assertFalse(called & {"open", "print", "exec", "eval"}, called)
        attributes = {
            node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
        }
        self.assertFalse(attributes & {"stdout", "stderr", "write", "write_text", "write_bytes"})

    def test_every_test_module_of_the_feature_imports_only_the_standard_library(self):
        for name in TEST_MODULES:
            with self.subTest(module=name):
                modules = imported_modules(TESTS_DIR / name)
                self.assertEqual(sorted(modules - set(sys.stdlib_module_names)), [])


if __name__ == "__main__":
    unittest.main()
