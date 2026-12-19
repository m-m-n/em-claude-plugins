"""Tests for task0001 (review-sca-axis): the SCA registry document, and
`scan-dependencies.py`'s `scan` subcommand (ecosystem selection, command
assembly, per-tool normalization, threshold, truncation, determinism and
read-only discipline).

Covers task0001 Acceptance Criteria
(feature-docs/review-sca-axis/tasks/task0001.md):

- AC-1: em-workflow/references/vuln-scanners.yaml exists, carries a
  `version` key and a responsibility-split header comment, and holds for
  each of npm / cargo / pip / go: the selecting manifest filenames, the
  executable, the machine-readable argument form, the severity mapping,
  and the two threshold facts (direct-only, high-and-above).
- AC-2: ecosystem selection and command assembly from a changed-file list
  containing package.json / Cargo.toml / pyproject.toml / requirements.txt
  / go.mod, taking both the tool name and the arguments from the registry.
- AC-3: a representative machine-readable output sample from each of the
  four tools normalizes into a review-output-schema.json-conformant object
  (`source: "tool"`, every finding `category: "vulnerability"`, no property
  outside the schema).
- AC-4: transitive-dependency advisories and below-high-severity advisories
  are absent from `findings` for a sample containing both, dropped at
  normalization time (the objects never exist).
- AC-5: with the ecosystem's executable not resolvable on PATH, the result
  is `skipped: true` with a machine-stable `skip_reason`, `findings` empty,
  no fallback of any kind.
- AC-6: an advisory-sourced field over 4096 bytes truncates with a visible
  marker; no `suggestion` ever carries diff hunk markers.
- AC-7: running `scan` twice over the same inputs yields byte-identical
  output, and a scan leaves the project root's tracked/untracked file
  state unchanged.
- AC-10: scan-dependencies.py registers both `scan` and `file-tasks`;
  `file-tasks` is the marked placeholder.

Also covers vulnerability-composite-site-file task0001 (AC-1, AC-2): the `file`
of every finding of the four normalizers is the composite
`{manifest}#{package}@{advisory_id}` with null lines, two advisories of one
manifest give two different values, and a composite over 4096 bytes is capped
with the truncation marker.

Also covers task0008 (review-sca-axis rework round 1) Acceptance Criteria
for the pip normalizer specifically
(feature-docs/review-sca-axis/tasks/task0008.md):

- AC-5: the pip fixture used below is CAPTURED-shape `pip-audit --format
  json` output (per dependency: name, version, a `vulns` list where each
  entry carries only id / fix_versions / aliases / description) -- no
  per-dependency `direct` field and no per-advisory `severity` string
  anywhere in it.
- AC-6: directness comes from the reviewed manifest's own declared
  dependency set (never a tool-supplied field); a direct package's advisory
  reaches `findings` when its severity is determinable and at or above
  threshold, a transitive one is dropped regardless.
- AC-7: an advisory whose severity cannot be determined from the output is
  never silently treated as below threshold -- it is excluded from
  `findings` but surfaced through the machine-readable skip surface with an
  affected count in `summary`, with no advisory-sourced text in either.

Per Test Notes / IMPLEMENTATION.md Conventions: this module's own imports
stay standard-library only (NFR7) -- the script under test is loaded by
file path (its name contains a hyphen), following
tests/test_validate_worker_output.py's pattern; the script's own PyYAML
import is transitive and does not breach NFR7. `vuln-scanners.yaml` is
independently parsed here with a hand-rolled, restricted-subset parser
(never PyYAML in this module's own imports), matching
tests/test_reviewers_primary_chains.py's convention -- this is a document
check independent of the script's own (real) PyYAML-based parsing
exercised by the scan-flow tests below. Schema conformance is checked by a
structural assertion written directly against the schema document, not a
third-party validator. The execution boundary (tool resolution + subprocess
invocation) is exercised by pointing PATH at a temporary directory: empty
for AC-5, holding a stand-in executable that prints a fixture for AC-3/
AC-4/AC-6/AC-7.
"""

import argparse
import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = REPO_ROOT / "em-workflow" / "references" / "vuln-scanners.yaml"
SCHEMA_PATH = REPO_ROOT / "em-workflow" / "references" / "review-output-schema.json"
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "scan-dependencies.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("scan_dependencies", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


SCAN = _load_module()


def _load_schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# AC-1: vuln-scanners.yaml structural check -- a hand-rolled, restricted-
# subset parser local to this test module (never PyYAML in this module's
# own imports), matching tests/test_reviewers_primary_chains.py.
# ---------------------------------------------------------------------------

def _parse_flow_list(value):
    if not (value.startswith("[") and value.endswith("]")):
        raise ValueError(f"expected a flow list, got: {value!r}")
    inner = value[1:-1].strip()
    if not inner:
        return []
    return [item.strip() for item in inner.split(",")]


def _parse_flow_mapping(value):
    if not (value.startswith("{") and value.endswith("}")):
        raise ValueError(f"expected a flow mapping, got: {value!r}")
    inner = value[1:-1].strip()
    result = {}
    if not inner:
        return result
    for part in inner.split(","):
        k, _, v = part.partition(":")
        result[k.strip()] = v.strip()
    return result


def _parse_value(value):
    if value.startswith("["):
        return _parse_flow_list(value)
    if value.startswith("{"):
        return _parse_flow_mapping(value)
    return value


def parse_vuln_scanners_yaml(text):
    """Restricted-subset parser for vuln-scanners.yaml's `ecosystems:` list.
    Returns a list of per-ecosystem dicts. A key with no value opens a nested
    block mapping whose keys sit two columns deeper (pip's `target_forms`
    table: the form name at indent 6, its keys at indent 8). Raises
    ValueError if no top-level `ecosystems:` key is found or a line inside
    the block violates the expected nesting."""
    lines = text.splitlines()
    ecosystems = []
    in_block = False
    saw_block = False
    stack = []  # (indent of the key, the mapping it opened), innermost last

    for raw in lines:
        line = raw.split("#", 1)[0].rstrip()
        if not in_block:
            if line == "ecosystems:":
                in_block = True
                saw_block = True
            continue
        if not line.strip():
            continue

        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()

        if indent == 0:
            break  # dedent back to column 0: the ecosystems block ended

        if indent == 2:
            if not stripped.startswith("- ecosystem:"):
                raise ValueError(f"expected an ecosystem list item, got: {raw!r}")
            current = {"ecosystem": stripped[len("- ecosystem:"):].strip()}
            ecosystems.append(current)
            stack = [(2, current)]
            continue

        if not stack:
            raise ValueError(f"attribute line before any ecosystem: {raw!r}")

        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        if indent != 2 + 2 * len(stack):
            raise ValueError(f"unexpected indentation: {raw!r}")

        key, sep, value = stripped.partition(":")
        key = key.strip()
        value = value.strip()
        if not sep:
            raise ValueError(f"malformed line: {raw!r}")
        container = stack[-1][1]
        if value == "":
            child = {}
            container[key] = child
            stack.append((indent, child))
        else:
            container[key] = _parse_value(value)

    if not saw_block:
        raise ValueError("no top-level `ecosystems:` key found")
    return ecosystems


EXPECTED_MANIFESTS = {
    "npm": ["package.json"],
    "cargo": ["Cargo.toml"],
    "pip": ["pyproject.toml", "requirements.txt"],
    "go": ["go.mod"],
}
EXPECTED_EXECUTABLES = {
    "npm": "npm",
    "cargo": "cargo-audit",
    "pip": "pip-audit",
    "go": "govulncheck",
}


class TestVulnScannersRegistryStructure(unittest.TestCase):
    """AC-1: the registry document's own content, independent of the
    script's (real) PyYAML-based parsing."""

    @classmethod
    def setUpClass(cls):
        cls.text = REGISTRY_PATH.read_text(encoding="utf-8")
        cls.ecosystems = parse_vuln_scanners_yaml(cls.text)
        cls.by_name = {e["ecosystem"]: e for e in cls.ecosystems}

    def test_registry_file_exists(self):
        self.assertTrue(REGISTRY_PATH.is_file())

    def test_version_key_present(self):
        self.assertRegex(self.text, r"(?m)^version:\s*\d+\s*$")

    def test_header_states_responsibility_split(self):
        header = self.text.split("\nversion:", 1)[0]
        normalized = re.sub(r"\s+", " ", header.replace("#", "")).lower()
        self.assertIn("this registry owns which tool serves each manifest", normalized)
        self.assertIn("scan-dependencies.py owns how to run", normalized)
        self.assertIn("how to normalize", normalized)

    def test_parses_without_error(self):
        self.assertIsInstance(self.ecosystems, list)
        self.assertGreater(len(self.ecosystems), 0)

    def test_exactly_four_expected_ecosystems(self):
        self.assertEqual(set(self.by_name), set(EXPECTED_MANIFESTS))

    def test_manifests_per_ecosystem(self):
        for name, manifests in EXPECTED_MANIFESTS.items():
            with self.subTest(ecosystem=name):
                self.assertEqual(self.by_name[name]["manifests"], manifests)

    def test_executable_per_ecosystem(self):
        for name, exe in EXPECTED_EXECUTABLES.items():
            with self.subTest(ecosystem=name):
                self.assertEqual(self.by_name[name]["executable"], exe)

    def test_args_is_non_empty_list_per_ecosystem(self):
        for name, entry in self.by_name.items():
            with self.subTest(ecosystem=name):
                if name == "pip":
                    # pip's flag and arguments live in its target-form table.
                    self.assertNotIn("args", entry)
                    args = entry["target_forms"]["prepared_requirements"]["args"]
                else:
                    args = entry["args"]
                self.assertIsInstance(args, list)
                self.assertTrue(args)

    def test_pip_entry_carries_its_arguments_in_the_target_form_table(self):
        pip = self.by_name["pip"]
        self.assertEqual(list(pip["target_forms"]), ["prepared_requirements"])
        self.assertEqual(
            pip["target_forms"]["prepared_requirements"],
            {"target_flag": "-r", "args": ["--no-deps", "--disable-pip", "--format", "json"]},
        )

    def test_severity_map_maps_critical_and_high(self):
        for name, entry in self.by_name.items():
            with self.subTest(ecosystem=name):
                self.assertEqual(entry["severity_map"].get("critical"), "critical")
                self.assertEqual(entry["severity_map"].get("high"), "high")

    def test_threshold_direct_only_and_high_floor(self):
        for name, entry in self.by_name.items():
            with self.subTest(ecosystem=name):
                self.assertEqual(entry["threshold"].get("direct_only"), "true")
                self.assertEqual(entry["threshold"].get("min_severity"), "high")


class TestVulnScannersParserDetectsMalformedInput(unittest.TestCase):
    """Regression proof (tdd-testing discipline): the parser above must be
    able to fail, not just succeed on well-formed input."""

    def test_missing_ecosystems_key_raises(self):
        with self.assertRaises(ValueError):
            parse_vuln_scanners_yaml("version: 1\n")

    def test_malformed_list_item_raises(self):
        with self.assertRaises(ValueError):
            parse_vuln_scanners_yaml("ecosystems:\n  - not_ecosystem: npm\n")

    def test_a_nested_block_is_read_and_a_misindented_one_raises(self):
        nested = (
            "ecosystems:\n  - ecosystem: pip\n    target_forms:\n"
            "      form:\n        target_flag: -r\n        args: [a, b]\n"
            "    executable: pip-audit\n"
        )
        parsed = parse_vuln_scanners_yaml(nested)
        self.assertEqual(
            parsed,
            [{
                "ecosystem": "pip",
                "target_forms": {"form": {"target_flag": "-r", "args": ["a", "b"]}},
                "executable": "pip-audit",
            }],
        )
        with self.assertRaises(ValueError):
            parse_vuln_scanners_yaml(nested.replace("        target_flag", "          target_flag"))


# ---------------------------------------------------------------------------
# AC-2 (TS-1): ecosystem selection + command assembly from the real
# registry, via the script's own (real) load_registry/select_ecosystems/
# build_command.
# ---------------------------------------------------------------------------

class TestEcosystemSelectionAndCommandAssembly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = SCAN.load_registry(SCAN.DEFAULT_REGISTRY_PATH)

    def test_selects_all_four_ecosystems_from_changed_files(self):
        changed = [
            "package.json",
            "Cargo.toml",
            "pyproject.toml",
            "requirements.txt",
            "go.mod",
        ]
        selected = SCAN.select_ecosystems(self.registry, changed)
        self.assertEqual({e["ecosystem"] for e in selected}, {"npm", "cargo", "pip", "go"})

    def test_command_assembled_from_registry_tool_and_args(self):
        changed = [
            "package.json",
            "Cargo.toml",
            "pyproject.toml",
            "requirements.txt",
            "go.mod",
        ]
        selected = {e["ecosystem"]: e for e in SCAN.select_ecosystems(self.registry, changed)}
        expected_commands = {
            "npm": ["npm", "audit", "--json", "--workspaces=false"],
            "cargo": ["cargo-audit", "audit", "--json"],
            # pip's flag and arguments belong to its target form; the command
            # builder yields the executable only.
            "pip": ["pip-audit"],
            "go": ["govulncheck", "-json", "./..."],
        }
        for name, expected_cmd in expected_commands.items():
            with self.subTest(ecosystem=name):
                self.assertEqual(SCAN.build_command(selected[name]), expected_cmd)

    def test_no_manifest_in_change_selects_nothing(self):
        selected = SCAN.select_ecosystems(self.registry, ["README.md", "src/app.py"])
        self.assertEqual(selected, [])

    def test_pip_selected_by_either_pyproject_or_requirements(self):
        for changed in (["pyproject.toml"], ["requirements.txt"]):
            with self.subTest(changed=changed):
                selected = SCAN.select_ecosystems(self.registry, changed)
                self.assertEqual({e["ecosystem"] for e in selected}, {"pip"})

    def test_no_manifest_in_change_yields_empty_non_skipped_result(self):
        result = SCAN.run_scan(Path("."), ["README.md"], SCAN.DEFAULT_REGISTRY_PATH)
        self.assertEqual(result["findings"], [])
        self.assertFalse(result["skipped"])
        self.assertIsNone(result["skip_reason"])
        self.assertEqual(result["source"], "tool")


# ---------------------------------------------------------------------------
# Representative machine-readable output fixtures (AC-3/AC-4). Each sample
# contains one advisory that clears the threshold (kept) and at least one
# that does not (dropped: transitive, or below high severity), per Test
# Notes' "a sample that contains both".
# ---------------------------------------------------------------------------

NPM_FIXTURE = {
    "vulnerabilities": {
        "lodash": {
            "name": "lodash",
            "severity": "critical",
            "isDirect": True,
            "range": "<4.17.21",
            "fixAvailable": {"name": "lodash", "version": "4.17.21"},
            "via": [
                {
                    "source": 1096742,
                    "name": "lodash",
                    "title": "Prototype Pollution in lodash",
                    "url": "https://github.com/advisories/GHSA-p6mc-m468-83gw",
                    "severity": "critical",
                    "range": "<4.17.21",
                }
            ],
        },
        "minimist": {
            "name": "minimist",
            "severity": "critical",
            "isDirect": False,
            "range": "<1.2.6",
            "fixAvailable": True,
            "via": [
                {
                    "source": 1097682,
                    "name": "minimist",
                    "title": "Prototype Pollution in minimist",
                    "url": "https://github.com/advisories/GHSA-xvch-5gv4-984h",
                    "severity": "critical",
                    "range": "<1.2.6",
                }
            ],
        },
        "qs": {
            "name": "qs",
            "severity": "moderate",
            "isDirect": True,
            "range": "<6.10.3",
            "fixAvailable": {"name": "qs", "version": "6.10.3"},
            "via": [
                {
                    "source": 1000001,
                    "name": "qs",
                    "title": "Denial of Service in qs",
                    "url": "https://github.com/advisories/GHSA-aaaa-bbbb-cccc",
                    "severity": "moderate",
                    "range": "<6.10.3",
                }
            ],
        },
    }
}

CARGO_FIXTURE = {
    "vulnerabilities": {
        "found": True,
        "list": [
            {
                "advisory": {
                    "id": "RUSTSEC-2023-0001",
                    "title": "Integer overflow in foo",
                    "description": "A crafted input can cause an integer overflow leading to a panic.",
                    "url": "https://rustsec.org/advisories/RUSTSEC-2023-0001",
                },
                "package": {"name": "foo", "version": "1.0.0"},
                "versions": {"patched": [">=1.0.1"]},
                "severity": "high",
                "is_direct": True,
            },
            {
                "advisory": {
                    "id": "RUSTSEC-2023-0002",
                    "title": "Use-after-free in bar",
                    "description": "A transitive dependency has a use-after-free.",
                    "url": "https://rustsec.org/advisories/RUSTSEC-2023-0002",
                },
                "package": {"name": "bar", "version": "2.1.0"},
                "versions": {"patched": [">=2.2.0"]},
                "severity": "critical",
                "is_direct": False,
            },
            {
                "advisory": {
                    "id": "RUSTSEC-2023-0003",
                    "title": "Denial of service in baz",
                    "description": "A direct dependency has a medium-severity DoS.",
                    "url": "https://rustsec.org/advisories/RUSTSEC-2023-0003",
                },
                "package": {"name": "baz", "version": "0.5.0"},
                "versions": {"patched": [">=0.5.1"]},
                "severity": "medium",
                "is_direct": True,
            },
        ],
    }
}

# Captured `pip-audit --format json` output shape (pip-audit 2.7.3). Real
# shape: per dependency, a name/version and a `vulns` list where each
# vulnerability carries id / fix_versions / aliases / description ONLY --
# no per-dependency `direct` field and no per-advisory `severity` field
# anywhere (task0008 AC-5; see also the review finding this task reworks,
# feature-docs/review-sca-axis/reviews/round1.yaml stable_id
# 88eb0b9270643a39). django's advisory description embeds a real CVSS v3.1
# vector (CVE-2021-33203's actual NVD vector) -- the one piece of
# STRUCTURED severity metadata this shape can carry (see
# _pip_severity_from_description); the other two advisories carry none, so
# their severity is undeterminable from this output (task0008 AC-7).
PIP_FIXTURE = {
    "dependencies": [
        {
            "name": "django",
            "version": "3.2.0",
            "vulns": [
                {
                    "id": "PYSEC-2021-9",
                    "fix_versions": ["3.2.1"],
                    "aliases": ["CVE-2021-33203"],
                    "description": (
                        "SQL injection in QuerySet.order_by. "
                        "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
                    ),
                }
            ],
        },
        {
            "name": "urllib3",
            "version": "1.26.0",
            "vulns": [
                {
                    "id": "PYSEC-2021-10",
                    "fix_versions": ["1.26.5"],
                    "aliases": ["CVE-2021-33503"],
                    "description": "Denial of service via a crafted URL.",
                }
            ],
        },
        {
            "name": "requests",
            "version": "2.25.0",
            "vulns": [
                {
                    "id": "PYSEC-2021-11",
                    "fix_versions": ["2.25.1"],
                    "aliases": ["CVE-2021-99999"],
                    "description": "Certificate verification bypass under a specific proxy configuration.",
                }
            ],
        },
    ]
}

# The Go fixture is a REAL `govulncheck -json` capture (sca-go-govulncheck-
# real-output FR6), replayed as raw text -- never a hand-written object. Its
# provenance sits beside it (tests/sca_govulncheck_capture_provenance.md).
# The go.mod variants below are the provenance go.mod (the vulnerable module
# required directly), the same with that requirement marked `// indirect`,
# and the same without it.
GO_CAPTURE_PATH = REPO_ROOT / "tests" / "sca_govulncheck_capture.txt"
GO_CAPTURE_TEXT = GO_CAPTURE_PATH.read_text(encoding="utf-8")
GO_VULNERABLE_MODULE = "golang.org/x/text"
GO_MOD_DIRECT = "module example.com/vulnprobe\n\ngo 1.20\n\nrequire golang.org/x/text v0.3.6\n"
GO_MOD_INDIRECT = GO_MOD_DIRECT.replace("v0.3.6\n", "v0.3.6 // indirect\n")
GO_MOD_WITHOUT_REQUIREMENT = "module example.com/vulnprobe\n\ngo 1.20\n"
GO_MEDIUM_VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N"  # 5.3, medium
GO_CRITICAL_VECTOR = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"  # 9.8, critical
# vulnerability-composite-site-file: the `file` of a finding is
# `{manifest}#{package}@{advisory_id}`. These are the three advisories the
# capture holds for the vulnerable module, written out in full.
GO_CAPTURE_COMPOSITE_FILES = frozenset({
    "go.mod#golang.org/x/text@GO-2021-0113",
    "go.mod#golang.org/x/text@GO-2022-1059",
    "go.mod#golang.org/x/text@GO-2026-5970",
})


def _go_capture_objects(text=GO_CAPTURE_TEXT):
    """The top-level JSON objects of a govulncheck stream, in order."""
    decoder = json.JSONDecoder()
    objs = []
    index = 0
    while True:
        while index < len(text) and text[index].isspace():
            index += 1
        if index >= len(text):
            return objs
        obj, index = decoder.raw_decode(text, index)
        objs.append(obj)


def _go_capture_advisory_ids(module):
    """The OSV ids the capture reports findings for on `module`."""
    ids = []
    for obj in _go_capture_objects():
        finding = obj.get("finding") if isinstance(obj, dict) else None
        if isinstance(finding, dict) and finding["trace"][0]["module"] == module:
            if finding["osv"] not in ids:
                ids.append(finding["osv"])
    return ids


def _go_derived_stream(osv_id, severity):
    """A multi-object stream cut from the capture's own objects: its config
    object, the OSV object for `osv_id` with its top-level `severity` list
    replaced by `severity`, and that id's module-level finding object."""
    objs = _go_capture_objects()
    config = next(o for o in objs if isinstance(o.get("config"), dict))
    osv = copy.deepcopy(next(o for o in objs if o.get("osv", {}).get("id") == osv_id))
    osv["osv"]["severity"] = severity
    finding = next(
        o for o in objs
        if o.get("finding", {}).get("osv") == osv_id and len(o["finding"]["trace"]) == 1
        and "package" not in o["finding"]["trace"][0]
    )
    return "".join(json.dumps(o, indent=2) + "\n" for o in (config, osv, finding))


def _go_undetermined_count(summary):
    """The count in the summary's go undetermined-severity note (0 when the
    note is absent)."""
    match = re.search(
        r" (\d+) go advisor(?:y|ies) with undetermined severity \(go_severity_undetermined\)\.",
        summary,
    )
    return int(match.group(1)) if match else 0


def _write_stub(bin_dir, name, fixture):
    """Writes an executable named `name` into `bin_dir` that always prints
    `fixture` verbatim to stdout, ignoring argv -- a stand-in for the real
    SCA tool (Test Notes: "a stand-in executable that prints a fixture").
    `fixture` is either text, printed byte-for-byte (the raw-text mode every
    Go stub uses), or a JSON-serializable value, JSON-encoded once here (in
    this module's own stdlib `json` import) as npm, cargo and pip callers
    pass it."""
    # The shebang uses sys.executable's absolute path rather than
    # `/usr/bin/env python3` -- these tests deliberately restrict PATH to
    # `bin_dir` alone (so only the stub resolves as the ecosystem's tool),
    # and `env` would otherwise fail to find `python3` under that
    # restricted PATH when the OS invokes the shebang interpreter.
    if isinstance(fixture, str):
        body = f"sys.stdout.buffer.write({fixture.encode('utf-8')!r})\n"
    else:
        body = f"sys.stdout.write({json.dumps(fixture)!r})\n"
    script = bin_dir / name
    script.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"{body}",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script


def assert_conforms_to_schema(testcase, obj, schema):
    """Structural assertion against review-output-schema.json -- not a
    third-party validator (Test Notes)."""
    root_props = schema["properties"]
    for key in schema["required"]:
        testcase.assertIn(key, obj, f"missing required root key {key!r}")
    if schema.get("additionalProperties") is False:
        extra = set(obj) - set(root_props)
        testcase.assertFalse(extra, f"unexpected root keys: {extra}")
    testcase.assertIn(obj["source"], root_props["source"]["enum"])
    testcase.assertIsInstance(obj["findings"], list)
    testcase.assertIsInstance(obj["summary"], str)
    testcase.assertIsInstance(obj["skipped"], bool)
    if obj["skipped"]:
        testcase.assertIsInstance(obj["skip_reason"], str)
    else:
        testcase.assertIsNone(obj["skip_reason"])

    finding_schema = root_props["findings"]["items"]
    finding_props = finding_schema["properties"]
    for finding in obj["findings"]:
        for key in finding_schema["required"]:
            testcase.assertIn(key, finding, f"finding missing required key {key!r}")
        if finding_schema.get("additionalProperties") is False:
            extra = set(finding) - set(finding_props)
            testcase.assertFalse(extra, f"unexpected finding keys: {extra}")
        testcase.assertIn(finding["category"], finding_props["category"]["enum"])
        testcase.assertIn(finding["severity"], finding_props["severity"]["enum"])
        testcase.assertIsInstance(finding["title"], str)
        testcase.assertIsInstance(finding["description"], str)
        testcase.assertIsInstance(finding["suggestion"], str)
        testcase.assertIsInstance(finding["file"], str)
        testcase.assertTrue(finding["line"] is None or isinstance(finding["line"], int))
        testcase.assertTrue(finding["line_end"] is None or isinstance(finding["line_end"], int))


# sca-per-project-scan-binding (FR14): an npm / cargo / go project is launched
# only when its directory holds the manifest AND the ecosystem's anchor
# lockfile (go: go.mod alone), so a scan fixture that must reach its stub
# creates both. Keyed by the stub's tool name.
BINDING_FILES = {
    "npm": {"package.json": "{}\n", "package-lock.json": "{}\n"},
    "cargo-audit": {"Cargo.toml": "[dependencies]\n", "Cargo.lock": "# lock\n"},
    "govulncheck": {"go.mod": "module example.invalid/demo\n"},
}


def _write_binding_files(project_root, tool_name):
    for rel_path, content in BINDING_FILES.get(tool_name, {}).items():
        (Path(project_root) / rel_path).write_text(content, encoding="utf-8")


def _run_scan_with_stub(tool_name, fixture, changed_files, manifest_files=None):
    """`manifest_files`, when given, is a {project-relative path: content}
    mapping written into `project_root` before the scan runs -- needed for
    pip's normalizer, which (unlike the still-fixture-shortcut-carrying
    cargo/go fixtures below) resolves directness by actually reading the
    reviewed manifest from disk (task0008 AC-6). The npm / cargo / go
    manifest and anchor files are created here for the stub's tool
    (`_write_binding_files`)."""
    with tempfile.TemporaryDirectory() as tmp:
        project_root = Path(tmp) / "project"
        project_root.mkdir()
        _write_binding_files(project_root, tool_name)
        for rel_path, content in (manifest_files or {}).items():
            manifest_path = project_root / rel_path
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text(content, encoding="utf-8")
        bin_dir = Path(tmp) / "bin"
        bin_dir.mkdir()
        _write_stub(bin_dir, tool_name, fixture)
        with mock.patch.dict(os.environ, {"PATH": str(bin_dir)}, clear=False):
            return SCAN.run_scan(project_root, changed_files, SCAN.DEFAULT_REGISTRY_PATH)


class TestNormalizationProducesSchemaConformantResult(unittest.TestCase):
    """AC-3 (TS-2): each of the four tools' representative fixture
    normalizes into a schema-conformant object. AC-4 (TS-3): the
    transitive-dependency / below-high-severity advisory in each fixture
    never appears in `findings`."""

    @classmethod
    def setUpClass(cls):
        cls.schema = _load_schema()

    def test_npm_sample_normalizes_and_conforms(self):
        result = _run_scan_with_stub("npm", NPM_FIXTURE, ["package.json"])
        assert_conforms_to_schema(self, result, self.schema)
        self.assertEqual(result["source"], "tool")
        self.assertEqual(len(result["findings"]), 1)
        finding = result["findings"][0]
        self.assertEqual(finding["category"], "vulnerability")
        self.assertEqual(finding["severity"], "critical")
        self.assertTrue(finding["title"].startswith("lodash: GHSA-p6mc-m468-83gw"))
        self.assertEqual(finding["file"], "package.json#lodash@GHSA-p6mc-m468-83gw")

    def test_npm_transitive_and_below_threshold_dropped(self):
        result = _run_scan_with_stub("npm", NPM_FIXTURE, ["package.json"])
        titles = " ".join(f["title"] for f in result["findings"])
        self.assertNotIn("minimist", titles)
        self.assertNotIn("qs:", titles)

    def test_cargo_sample_normalizes_and_conforms(self):
        result = _run_scan_with_stub("cargo-audit", CARGO_FIXTURE, ["Cargo.toml"])
        assert_conforms_to_schema(self, result, self.schema)
        self.assertEqual(len(result["findings"]), 1)
        finding = result["findings"][0]
        self.assertEqual(finding["severity"], "high")
        self.assertTrue(finding["title"].startswith("foo: RUSTSEC-2023-0001"))
        self.assertEqual(finding["file"], "Cargo.toml#foo@RUSTSEC-2023-0001")

    def test_cargo_transitive_and_below_threshold_dropped(self):
        result = _run_scan_with_stub("cargo-audit", CARGO_FIXTURE, ["Cargo.toml"])
        titles = " ".join(f["title"] for f in result["findings"])
        self.assertNotIn("bar:", titles)
        self.assertNotIn("baz:", titles)

    def test_cargo_directness_is_judged_from_the_original_cargo_toml_of_the_reviewed_tree(self):
        # sca-scanner-project-config-isolation FR9: cargo-audit runs from an
        # isolation directory holding only a copy of Cargo.lock, yet a payload
        # without a per-entry `is_direct` flag is still judged against the
        # Cargo.toml of the reviewed project: `foo` is declared there, `bar`
        # (critical, but not declared) is transitive.
        fixture = json.loads(json.dumps(CARGO_FIXTURE))
        for entry in fixture["vulnerabilities"]["list"]:
            entry.pop("is_direct")
        result = _run_scan_with_stub(
            "cargo-audit",
            fixture,
            ["Cargo.toml"],
            manifest_files={"Cargo.toml": '[dependencies]\nfoo = "1"\nbaz = "0.5"\n'},
        )
        self.assertEqual(
            [f["title"].split(":")[0] for f in result["findings"]], ["foo"]
        )
        self.assertEqual(
            [f["file"] for f in result["findings"]], ["Cargo.toml#foo@RUSTSEC-2023-0001"]
        )

    def test_pip_sample_normalizes_and_conforms(self):
        # django is declared in the reviewed requirements.txt (direct) and
        # its advisory's description embeds a determinable CVSS vector
        # (task0008 AC-6); requests is also declared but its advisory
        # carries no determinable severity (AC-7, covered by
        # TestPipNormalizationRealInputContract below); urllib3 is NOT
        # declared, so it is transitive regardless of its own severity.
        result = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["requirements.txt"],
            manifest_files={"requirements.txt": "django==3.2.0\nrequests==2.25.0\n"},
        )
        assert_conforms_to_schema(self, result, self.schema)
        self.assertEqual(len(result["findings"]), 1)
        finding = result["findings"][0]
        self.assertEqual(finding["severity"], "critical")
        self.assertTrue(finding["title"].startswith("django: PYSEC-2021-9"))
        self.assertEqual(finding["file"], "requirements.txt#django@PYSEC-2021-9")

    def test_pip_transitive_and_below_threshold_dropped(self):
        result = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["requirements.txt"],
            manifest_files={"requirements.txt": "django==3.2.0\nrequests==2.25.0\n"},
        )
        titles = " ".join(f["title"] for f in result["findings"])
        self.assertNotIn("urllib3", titles)
        self.assertNotIn("requests", titles)

    def test_go_sample_normalizes_and_conforms(self):
        # Replays the real capture with the provenance go.mod (the
        # vulnerable module required directly). The capture's real severity
        # data decides between a finding and the undetermined note, but an
        # advisory on the directly required module is never silently clean.
        result = _run_scan_with_stub(
            "govulncheck", GO_CAPTURE_TEXT, ["go.mod"], manifest_files={"go.mod": GO_MOD_DIRECT}
        )
        assert_conforms_to_schema(self, result, self.schema)
        self.assertEqual(result["source"], "tool")
        self.assertFalse(result["skipped"])
        self.assertIsNone(result["skip_reason"])
        advisories = _go_capture_advisory_ids(GO_VULNERABLE_MODULE)
        self.assertTrue(advisories, "the capture holds no finding on the vulnerable module")
        undetermined = _go_undetermined_count(result["summary"])
        self.assertEqual(len(result["findings"]) + undetermined, len(advisories))
        for finding in result["findings"]:
            self.assertIn(finding["severity"], ("critical", "high"))
            self.assertTrue(finding["title"].startswith(f"{GO_VULNERABLE_MODULE}: GO-"))
            self.assertIn(finding["file"], GO_CAPTURE_COMPOSITE_FILES)

    def test_go_transitive_and_below_threshold_dropped(self):
        # Marked indirect, or absent from require: not direct, so neither a
        # finding nor counted.
        for label, go_mod in (("indirect", GO_MOD_INDIRECT), ("absent", GO_MOD_WITHOUT_REQUIREMENT)):
            with self.subTest(requirement=label):
                result = _run_scan_with_stub(
                    "govulncheck", GO_CAPTURE_TEXT, ["go.mod"], manifest_files={"go.mod": go_mod}
                )
                self.assertEqual(result["findings"], [])
                self.assertEqual(_go_undetermined_count(result["summary"]), 0)
                self.assertFalse(result["skipped"])
        # A direct advisory with a determinable band below high is dropped
        # too, and is not counted as undetermined.
        stream = _go_derived_stream(
            _go_capture_advisory_ids(GO_VULNERABLE_MODULE)[0],
            [{"type": "CVSS_V3", "score": GO_MEDIUM_VECTOR}],
        )
        result = _run_scan_with_stub(
            "govulncheck", stream, ["go.mod"], manifest_files={"go.mod": GO_MOD_DIRECT}
        )
        self.assertEqual(result["findings"], [])
        self.assertEqual(_go_undetermined_count(result["summary"]), 0)
        self.assertFalse(result["skipped"])


# ---------------------------------------------------------------------------
# vulnerability-composite-site-file task0001 AC-1 (TS-1, TS-2) and AC-2
# (TS-11): the `file` of every `vulnerability` finding is the composite
# `{manifest}#{package}@{advisory_id}`, capped at 4096 bytes. The expected
# values are written out in full, never computed from the finding.
# ---------------------------------------------------------------------------

def _npm_payload(advisory_ids_by_package):
    """An `npm audit --json` payload with one direct, high-severity entry per
    package; each entry carries one `via` advisory per id."""
    vulnerabilities = {}
    for package, advisory_ids in advisory_ids_by_package.items():
        vulnerabilities[package] = {
            "name": package,
            "severity": "high",
            "isDirect": True,
            "range": "<2.0.0",
            "fixAvailable": {"name": package, "version": "2.0.0"},
            "via": [
                {
                    "source": index,
                    "name": package,
                    "title": f"Advisory {advisory_id}",
                    "url": f"https://github.com/advisories/{advisory_id}",
                    "severity": "high",
                    "range": "<2.0.0",
                }
                for index, advisory_id in enumerate(advisory_ids, start=1)
            ],
        }
    return {"vulnerabilities": vulnerabilities}


class TestVulnerabilityFileIsTheCompositeSiteValue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = _load_schema()

    def assertOneCompositeFinding(self, result, composite):
        assert_conforms_to_schema(self, result, self.schema)
        self.assertEqual(len(result["findings"]), 1)
        finding = result["findings"][0]
        self.assertEqual(finding["file"], composite)
        self.assertIsNone(finding["line"])
        self.assertIsNone(finding["line_end"])
        self.assertEqual(finding["category"], "vulnerability")

    def built_finding(self, package_length):
        return SCAN._build_finding(
            manifest_file="package.json",
            package="p" * package_length,
            advisory_id="GHSA-x",
            title="t",
            affected_range=None,
            fixed_version=None,
            summary=None,
            severity="high",
        )

    def test_ac1_npm_file_is_manifest_package_and_advisory_id(self):
        result = _run_scan_with_stub("npm", NPM_FIXTURE, ["package.json"])
        self.assertOneCompositeFinding(result, "package.json#lodash@GHSA-p6mc-m468-83gw")

    def test_ac1_cargo_file_is_manifest_package_and_advisory_id(self):
        result = _run_scan_with_stub("cargo-audit", CARGO_FIXTURE, ["Cargo.toml"])
        self.assertOneCompositeFinding(result, "Cargo.toml#foo@RUSTSEC-2023-0001")

    def test_ac1_pip_file_is_manifest_package_and_advisory_id(self):
        result = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["requirements.txt"],
            manifest_files={"requirements.txt": "django==3.2.0\nrequests==2.25.0\n"},
        )
        self.assertOneCompositeFinding(result, "requirements.txt#django@PYSEC-2021-9")

    def test_ac1_go_file_is_manifest_package_and_advisory_id(self):
        stream = _go_derived_stream(
            "GO-2021-0113", [{"type": "CVSS_V3", "score": GO_CRITICAL_VECTOR}]
        )
        result = _run_scan_with_stub(
            "govulncheck", stream, ["go.mod"], manifest_files={"go.mod": GO_MOD_DIRECT}
        )
        self.assertOneCompositeFinding(result, "go.mod#golang.org/x/text@GO-2021-0113")

    def test_ac1_two_advisories_of_one_package_give_two_different_files(self):
        payload = _npm_payload({"left-pad": ["GHSA-aaaa-aaaa-aaaa", "GHSA-bbbb-bbbb-bbbb"]})
        result = _run_scan_with_stub("npm", payload, ["package.json"])
        assert_conforms_to_schema(self, result, self.schema)
        files = [f["file"] for f in result["findings"]]
        self.assertEqual(
            files,
            [
                "package.json#left-pad@GHSA-aaaa-aaaa-aaaa",
                "package.json#left-pad@GHSA-bbbb-bbbb-bbbb",
            ],
        )
        self.assertEqual(len(set(files)), 2)
        self.assertEqual([(f["line"], f["line_end"]) for f in result["findings"]], [(None, None)] * 2)

    def test_ac1_two_advisories_of_two_packages_give_two_different_files(self):
        payload = _npm_payload(
            {"left-pad": ["GHSA-aaaa-aaaa-aaaa"], "right-pad": ["GHSA-bbbb-bbbb-bbbb"]}
        )
        result = _run_scan_with_stub("npm", payload, ["package.json"])
        assert_conforms_to_schema(self, result, self.schema)
        files = [f["file"] for f in result["findings"]]
        self.assertEqual(
            files,
            [
                "package.json#left-pad@GHSA-aaaa-aaaa-aaaa",
                "package.json#right-pad@GHSA-bbbb-bbbb-bbbb",
            ],
        )
        self.assertEqual(len(set(files)), 2)
        self.assertEqual([(f["line"], f["line_end"]) for f in result["findings"]], [(None, None)] * 2)

    def test_ac2_a_composite_over_4096_bytes_is_capped_and_ends_in_the_marker(self):
        payload = _npm_payload({"p" * 5000: ["GHSA-zzzz-zzzz-zzzz"]})
        result = _run_scan_with_stub("npm", payload, ["package.json"])
        self.assertEqual(len(result["findings"]), 1)
        file_value = result["findings"][0]["file"]
        self.assertLessEqual(len(file_value.encode("utf-8")), 4096)
        self.assertTrue(file_value.endswith(SCAN.TRUNCATION_MARKER))
        self.assertTrue(file_value.startswith("package.json#ppp"))

    def test_ac2_a_composite_of_exactly_4096_bytes_is_kept_whole(self):
        length = 4096 - len("package.json#@GHSA-x")
        file_value = self.built_finding(length)["file"]
        self.assertEqual(len(file_value.encode("utf-8")), 4096)
        self.assertEqual(file_value, "package.json#" + "p" * length + "@GHSA-x")

    def test_ac2_a_composite_of_4097_bytes_is_capped_and_ends_in_the_marker(self):
        length = 4096 - len("package.json#@GHSA-x") + 1
        file_value = self.built_finding(length)["file"]
        self.assertLessEqual(len(file_value.encode("utf-8")), 4096)
        self.assertTrue(file_value.endswith(SCAN.TRUNCATION_MARKER))


# ---------------------------------------------------------------------------
# task0008 AC-5/AC-6/AC-7 (TS-27/TS-2/TS-3): the pip normalizer's real
# input contract -- no per-dependency directness field, no per-advisory
# severity string, directness from the reviewed manifest, and an
# undeterminable severity that is counted rather than silently dropped.
# ---------------------------------------------------------------------------

class TestPipNormalizationRealInputContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = _load_schema()

    def test_fixture_has_no_direct_field_and_no_severity_field(self):
        # AC-5: structural proof against the fixture module constant
        # itself, independent of any run.
        for dep in PIP_FIXTURE["dependencies"]:
            self.assertNotIn("direct", dep)
            for vuln in dep["vulns"]:
                self.assertNotIn("severity", vuln)
                self.assertIn("id", vuln)
                self.assertIn("fix_versions", vuln)
                self.assertIn("aliases", vuln)
                self.assertIn("description", vuln)

    def test_direct_advisory_with_determinable_severity_reaches_findings(self):
        result = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["requirements.txt"],
            manifest_files={"requirements.txt": "django==3.2.0\nrequests==2.25.0\n"},
        )
        assert_conforms_to_schema(self, result, self.schema)
        self.assertEqual(len(result["findings"]), 1)
        finding = result["findings"][0]
        self.assertEqual(finding["severity"], "critical")
        self.assertTrue(finding["title"].startswith("django: PYSEC-2021-9"))

    def test_directness_is_read_from_the_manifest_not_the_tool_payload(self):
        # AC-6: the fixture itself carries no `direct` field at all
        # (test_fixture_has_no_direct_field_and_no_severity_field above);
        # swap which package the reviewed manifest declares and watch the
        # classification follow the manifest.
        with_django_direct = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["requirements.txt"],
            manifest_files={"requirements.txt": "django==3.2.0\n"},
        )
        with_urllib3_direct = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["requirements.txt"],
            manifest_files={"requirements.txt": "urllib3==1.26.0\n"},
        )
        self.assertTrue(any("django" in f["title"] for f in with_django_direct["findings"]))
        self.assertFalse(any("django" in f["title"] for f in with_urllib3_direct["findings"]))

    def test_undetermined_severity_advisory_is_not_treated_as_below_threshold(self):
        # AC-7: requests is direct (declared in the manifest) but its
        # advisory's description carries no determinable severity -- it
        # must be absent from findings WITHOUT being silently discarded as
        # below-threshold: the skip surface names a stable reason and the
        # summary states the affected count, with no advisory-sourced text
        # in either (NFR4) -- "Certificate verification bypass..." (its
        # description) never appears.
        result = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["requirements.txt"],
            manifest_files={"requirements.txt": "django==3.2.0\nrequests==2.25.0\n"},
        )
        self.assertFalse(any("requests" in f["title"] for f in result["findings"]))
        self.assertIn("pip_severity_undetermined", result["summary"])
        self.assertIn("1", result["summary"])
        self.assertNotIn("Certificate verification bypass", result["summary"])
        self.assertFalse(result["skipped"])  # urllib3/django still ran; not a whole-scan skip
        self.assertIsNone(result["skip_reason"])

    def test_undetermined_severity_never_counted_for_a_transitive_package(self):
        # urllib3's advisory ALSO carries no determinable severity, but
        # urllib3 is not declared in the manifest (transitive) -- it must
        # not inflate the undetermined-severity count, since it would be
        # dropped for directness regardless of severity.
        result = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["requirements.txt"],
            manifest_files={"requirements.txt": "django==3.2.0\n"},
        )
        # Only requests's package name never even appears in the manifest
        # here, and urllib3 is transitive -- the sole direct
        # undetermined-severity advisory is requests's, but requests is
        # not declared either in THIS manifest, so nothing is undetermined
        # for a DIRECT package at all.
        self.assertNotIn("pip_severity_undetermined", result["summary"])

    def test_pyproject_toml_pep621_dependencies_resolve_direct_names(self):
        content = (
            "[project]\n"
            'name = "demo"\n'
            "dependencies = [\n"
            '    "django==3.2.0",\n'
            '    "requests==2.25.0",\n'
            "]\n"
        )
        result = _run_scan_with_stub(
            "pip-audit",
            PIP_FIXTURE,
            ["pyproject.toml"],
            manifest_files={"pyproject.toml": content},
        )
        self.assertEqual(len(result["findings"]), 1)
        self.assertTrue(result["findings"][0]["title"].startswith("django: PYSEC-2021-9"))

    def test_normalize_pip_returns_findings_and_skip_info_tuple_directly(self):
        with tempfile.TemporaryDirectory() as tmp:
            project_root = Path(tmp) / "project"
            project_root.mkdir()
            (project_root / "requirements.txt").write_text(
                "django==3.2.0\nrequests==2.25.0\n", encoding="utf-8"
            )
            ecosystem = {
                "ecosystem": "pip",
                "severity_map": {"critical": "critical", "high": "high"},
                "threshold": {"direct_only": True, "min_severity": "high"},
            }
            findings, skip_info = SCAN.normalize_pip(
                ecosystem, PIP_FIXTURE, "requirements.txt", project_root
            )
        self.assertEqual(len(findings), 1)
        self.assertEqual(skip_info, {"reason": "pip_severity_undetermined", "count": 1})


# ---------------------------------------------------------------------------
# AC-5 (TS-4): the ecosystem's tool is not resolvable on PATH.
# ---------------------------------------------------------------------------

class TestToolNotResolvableIsSkip(unittest.TestCase):
    def test_missing_npm_executable_yields_skip_with_empty_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            project_root = Path(tmp) / "project"
            project_root.mkdir()
            empty_bin = Path(tmp) / "empty-bin"
            empty_bin.mkdir()
            with mock.patch.dict(os.environ, {"PATH": str(empty_bin)}, clear=False):
                result = SCAN.run_scan(
                    project_root, ["package.json"], SCAN.DEFAULT_REGISTRY_PATH
                )
        self.assertTrue(result["skipped"])
        self.assertIsInstance(result["skip_reason"], str)
        self.assertIn("npm", result["skip_reason"])
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["source"], "tool")

    def test_skip_reason_is_machine_stable_identifier(self):
        # Called twice with the same (missing-tool) inputs -> identical
        # skip_reason, proving it is a stable identifier, not e.g. a
        # timestamp or a randomly-ordered string.
        with tempfile.TemporaryDirectory() as tmp:
            project_root = Path(tmp) / "project"
            project_root.mkdir()
            empty_bin = Path(tmp) / "empty-bin"
            empty_bin.mkdir()
            with mock.patch.dict(os.environ, {"PATH": str(empty_bin)}, clear=False):
                r1 = SCAN.run_scan(project_root, ["package.json"], SCAN.DEFAULT_REGISTRY_PATH)
                r2 = SCAN.run_scan(project_root, ["package.json"], SCAN.DEFAULT_REGISTRY_PATH)
        self.assertEqual(r1["skip_reason"], r2["skip_reason"])


# ---------------------------------------------------------------------------
# AC-6 (TS-20): untrusted-text truncation.
# ---------------------------------------------------------------------------

class TestUntrustedTextTruncation(unittest.TestCase):
    def test_long_advisory_title_is_truncated_with_marker(self):
        long_title = "A" * 5000
        fixture = {
            "vulnerabilities": {
                "evilpkg": {
                    "name": "evilpkg",
                    "severity": "critical",
                    "isDirect": True,
                    "range": "*",
                    "fixAvailable": {"name": "evilpkg", "version": "9.9.9"},
                    "via": [
                        {
                            "source": 1,
                            "name": "evilpkg",
                            "title": long_title,
                            "url": "https://github.com/advisories/GHSA-zzzz-zzzz-zzzz",
                            "severity": "critical",
                            "range": "*",
                        }
                    ],
                }
            }
        }
        result = _run_scan_with_stub("npm", fixture, ["package.json"])
        self.assertEqual(len(result["findings"]), 1)
        title = result["findings"][0]["title"]
        self.assertLessEqual(len(title.encode("utf-8")), SCAN.UNTRUSTED_TEXT_MAX_BYTES)
        self.assertIn(SCAN.TRUNCATION_MARKER, title)
        self.assertLess(len(title), len(long_title))

    def test_suggestion_is_prose_never_diff_shaped(self):
        result = _run_scan_with_stub("npm", NPM_FIXTURE, ["package.json"])
        self.assertTrue(result["findings"])
        for finding in result["findings"]:
            for marker in ("--- ", "+++ ", "@@ ", "diff --git"):
                self.assertNotIn(marker, finding["suggestion"])

    def test_truncate_helper_never_exceeds_limit_and_marks_visibly(self):
        # `truncate_untrusted` is the shared helper both `scan` (this task)
        # and `file-tasks` (task0005) use -- IMPLEMENTATION.md's single-
        # helper contract, adopted verbatim from task0005's file rather
        # than duplicated.
        truncated = SCAN.truncate_untrusted("B" * 10000)
        self.assertLessEqual(len(truncated.encode("utf-8")), SCAN.UNTRUSTED_TEXT_MAX_BYTES)
        self.assertIn(SCAN.TRUNCATION_MARKER, truncated)

    def test_truncate_helper_leaves_short_text_untouched(self):
        self.assertEqual(SCAN.truncate_untrusted("short text"), "short text")


# ---------------------------------------------------------------------------
# AC-7 (TS-19): determinism and read-only discipline.
# ---------------------------------------------------------------------------

class TestDeterminismAndReadOnlyDiscipline(unittest.TestCase):
    def test_repeated_scan_yields_byte_identical_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            project_root = Path(tmp) / "project"
            project_root.mkdir()
            _write_binding_files(project_root, "npm")
            bin_dir = Path(tmp) / "bin"
            bin_dir.mkdir()
            _write_stub(bin_dir, "npm", NPM_FIXTURE)
            with mock.patch.dict(os.environ, {"PATH": str(bin_dir)}, clear=False):
                r1 = SCAN.run_scan(project_root, ["package.json"], SCAN.DEFAULT_REGISTRY_PATH)
                r2 = SCAN.run_scan(project_root, ["package.json"], SCAN.DEFAULT_REGISTRY_PATH)
        self.assertEqual(json.dumps(r1, sort_keys=True), json.dumps(r2, sort_keys=True))

    def test_scan_leaves_project_root_file_state_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            project_root = Path(tmp) / "project"
            project_root.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=project_root, check=True)
            subprocess.run(
                ["git", "config", "user.email", "t@example.com"], cwd=project_root, check=True
            )
            subprocess.run(["git", "config", "user.name", "t"], cwd=project_root, check=True)
            _write_binding_files(project_root, "npm")  # package.json and its anchor
            subprocess.run(["git", "add", "-A"], cwd=project_root, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=project_root, check=True)

            bin_dir = Path(tmp) / "bin"
            bin_dir.mkdir()
            _write_stub(bin_dir, "npm", NPM_FIXTURE)

            before = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=project_root,
                capture_output=True,
                text=True,
                check=True,
            ).stdout

            with mock.patch.dict(os.environ, {"PATH": str(bin_dir)}, clear=False):
                SCAN.run_scan(project_root, ["package.json"], SCAN.DEFAULT_REGISTRY_PATH)

            after = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=project_root,
                capture_output=True,
                text=True,
                check=True,
            ).stdout
        self.assertEqual(before, after)


# ---------------------------------------------------------------------------
# AC-10: co-ownership skeleton -- both subcommands registered. task0005's
# real `file-tasks` implementation was already on the integration branch
# when this task merged; the parent-side-adoption protocol
# (worktree-task-workflow) adopted that file wholesale and re-applied only
# this task's `scan` half on top, so neither subcommand is a placeholder in
# the merged file (task0005's own tests/test_sca_task_filing.py -- not
# duplicated here -- is what proves `file-tasks` itself still passes).
# ---------------------------------------------------------------------------

class TestCoOwnershipSkeleton(unittest.TestCase):
    def test_both_subcommands_registered(self):
        parser = SCAN.build_parser()
        subparsers_actions = [
            action
            for action in parser._actions
            if isinstance(action, argparse._SubParsersAction)
        ]
        self.assertTrue(subparsers_actions)
        choices = subparsers_actions[0].choices
        self.assertIn("scan", choices)
        self.assertIn("file-tasks", choices)

    def test_scan_is_a_real_implementation_not_a_placeholder(self):
        # Directly proves `scan_command` does real normalization work
        # rather than raising the "implemented by the other task"
        # placeholder ExecutionError a not-yet-merged half would.
        with tempfile.TemporaryDirectory() as tmp:
            project_root = Path(tmp) / "project"
            project_root.mkdir()
            changed_files_path = Path(tmp) / "changed.json"
            changed_files_path.write_text(json.dumps(["README.md"]), encoding="utf-8")
            args = argparse.Namespace(
                project_root=str(project_root),
                changed_files=str(changed_files_path),
                registry=None,
            )
            result = SCAN.scan_command(args)
        self.assertEqual(result["source"], "tool")
        self.assertFalse(result["skipped"])

    def test_file_tasks_still_dispatches_to_its_own_real_command(self):
        # AC-10's merge-keeps-the-other-real-half guarantee, checked at the
        # dispatch-wiring level (not re-testing file_tasks's own behavior,
        # which is tests/test_sca_task_filing.py's job): the `file-tasks`
        # subparser's registered callback is task0005's real
        # `file_tasks_command`, not this task's placeholder mechanism.
        parser = SCAN.build_parser()
        args = parser.parse_args(
            ["file-tasks", "--project-root", "x", "--feature", "y", "--findings", "z"]
        )
        self.assertIs(args.func, SCAN.file_tasks_command)


# ---------------------------------------------------------------------------
# CLI-level check: `scan` produces exactly one JSON object on stdout, exit 0.
# ---------------------------------------------------------------------------

class TestScanCliProducesOneObjectExitZero(unittest.TestCase):
    def test_scan_subcommand_end_to_end_via_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            project_root = Path(tmp) / "project"
            project_root.mkdir()
            _write_binding_files(project_root, "npm")
            bin_dir = Path(tmp) / "bin"
            bin_dir.mkdir()
            _write_stub(bin_dir, "npm", NPM_FIXTURE)
            changed_files_path = Path(tmp) / "changed.json"
            changed_files_path.write_text(json.dumps(["package.json"]), encoding="utf-8")

            proc_env = dict(os.environ)
            proc_env["PATH"] = str(bin_dir)
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "scan",
                    "--project-root",
                    str(project_root),
                    "--changed-files",
                    str(changed_files_path),
                ],
                capture_output=True,
                text=True,
                env=proc_env,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result["source"], "tool")
        self.assertEqual(len(result["findings"]), 1)


if __name__ == "__main__":
    unittest.main()
