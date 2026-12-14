"""Marketplace-driven plugin version match.

For every plugin listed under `plugins` in `.claude-plugin/marketplace.json`,
the version in that plugin's `<source>/.claude-plugin/plugin.json` must equal
the version of the marketplace entry. This module is the only test that
compares plugin versions.

The plugin set comes from the marketplace entries alone. A plugin directory
that the marketplace does not list is never looked at. No baseline, no floor,
no version format rule and no fixed plugin list is held here.

`find_version_problems` is pure: it reads the manifests only through the
lookup it is given, so the negative proofs run it on in-memory fakes.

The filesystem lookup reads a manifest only when its resolved path lies inside
the resolved repository root; a `source` that leaves the root is reported as
manifest absent and nothing outside the root is read.
"""

import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MARKETPLACE_PATH = REPO_ROOT / ".claude-plugin" / "marketplace.json"
MANIFEST_RELATIVE_PATH = Path(".claude-plugin") / "plugin.json"

# Stand-ins for version strings in the fakes. The check compares strings for
# equality only, so the fakes need no real version value.
VALUE_A = "value-a"
VALUE_B = "value-b"


def manifest_path_of(source):
    return "%s/%s" % (source, MANIFEST_RELATIVE_PATH.as_posix())


def declared_version(data):
    """The version held by an entry or manifest, or None when it has none.

    A version is a non-empty string; every other shape counts as no version.
    """
    if not isinstance(data, dict):
        return None
    version = data.get("version")
    if isinstance(version, str) and version != "":
        return version
    return None


def find_version_problems(entries, manifest_for):
    """Check marketplace entries against their plugin manifests.

    `entries` are the marketplace's plugin entries. `manifest_for(source)`
    returns the content of `<source>/.claude-plugin/plugin.json`, or None
    when no manifest exists there. Returns a list of problems in marketplace
    order, each naming the plugin by the entry's `name`; the list is empty
    when every plugin matches.
    """
    problems = []
    for entry in entries:
        name = entry["name"]
        source = entry["source"]
        entry_version = declared_version(entry)
        manifest = manifest_for(source)
        manifest_version = declared_version(manifest)
        if entry_version is None:
            problems.append("%s: marketplace entry has no version" % name)
        if manifest is None:
            problems.append(
                "%s: manifest absent at %s" % (name, manifest_path_of(source))
            )
        elif manifest_version is None:
            problems.append(
                "%s: manifest %s has no version"
                % (name, manifest_path_of(source))
            )
        if (
            entry_version is not None
            and manifest_version is not None
            and entry_version != manifest_version
        ):
            problems.append(
                "%s: manifest version %r differs from marketplace version %r"
                % (name, manifest_version, entry_version)
            )
    return problems


def read_marketplace_entries(marketplace_path):
    data = json.loads(Path(marketplace_path).read_text(encoding="utf-8"))
    return data["plugins"]


def filesystem_manifest_lookup(repo_root):
    """A manifest lookup that resolves each source against `repo_root`.

    A manifest is read only when its resolved path (symlinks followed, `..`
    collapsed) lies inside the resolved `repo_root`, compared by path
    components. Any other manifest, such as one reached by an absolute
    `source`, a `..` escape or a symlink to the outside, counts as absent and
    is never opened.
    """
    root = Path(repo_root).resolve()

    def lookup(source):
        path = (root / source / MANIFEST_RELATIVE_PATH).resolve()
        if not path.is_relative_to(root):
            return None
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    return lookup


def fake_lookup(manifests, consulted=None):
    """A manifest lookup over an in-memory {source: manifest} mapping."""

    def lookup(source):
        if consulted is not None:
            consulted.append(source)
        return manifests.get(source)

    return lookup


def fake_entry(name="fake-plugin", **overrides):
    entry = {"name": name, "source": "./" + name, "version": VALUE_A}
    entry.update(overrides)
    return entry


def imported_top_level_modules(source):
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


class TestRepositoryVersionMatch(unittest.TestCase):
    """AC-1: the check run on the real marketplace and manifests."""

    def test_every_listed_plugin_manifest_version_equals_its_marketplace_version(self):
        entries = read_marketplace_entries(MARKETPLACE_PATH)
        self.assertTrue(entries, "marketplace lists no plugin")
        consulted = []
        filesystem = filesystem_manifest_lookup(REPO_ROOT)

        def recording_lookup(source):
            consulted.append(source)
            return filesystem(source)

        for entry in entries:
            with self.subTest(plugin=entry["name"]):
                problems = find_version_problems([entry], recording_lookup)
                self.assertEqual(problems, [], "\n".join(problems))
        self.assertEqual(consulted, [entry["source"] for entry in entries])


class TestVersionMismatch(unittest.TestCase):
    """AC-2: differing versions are reported under the plugin's name."""

    def test_differing_versions_fail_naming_the_plugin(self):
        entries = [fake_entry("fake-plugin", version=VALUE_A)]
        manifests = {"./fake-plugin": {"version": VALUE_B}}
        problems = find_version_problems(entries, fake_lookup(manifests))
        self.assertEqual(len(problems), 1)
        self.assertIn("fake-plugin", problems[0])

    def test_mismatch_message_states_both_values(self):
        entries = [fake_entry("fake-plugin", version=VALUE_A)]
        manifests = {"./fake-plugin": {"version": VALUE_B}}
        (problem,) = find_version_problems(entries, fake_lookup(manifests))
        self.assertIn(VALUE_A, problem)
        self.assertIn(VALUE_B, problem)

    def test_only_the_mismatching_plugin_is_named(self):
        entries = [
            fake_entry("alpha-plugin"),
            fake_entry("bravo-plugin"),
            fake_entry("charlie-plugin"),
        ]
        manifests = {
            "./alpha-plugin": {"version": VALUE_A},
            "./bravo-plugin": {"version": VALUE_B},
            "./charlie-plugin": {"version": VALUE_A},
        }
        problems = find_version_problems(entries, fake_lookup(manifests))
        self.assertEqual(len(problems), 1)
        self.assertIn("bravo-plugin", problems[0])
        self.assertNotIn("alpha-plugin", problems[0])
        self.assertNotIn("charlie-plugin", problems[0])

    def test_problems_follow_marketplace_order(self):
        entries = [fake_entry("second-bad"), fake_entry("first-bad")]
        manifests = {
            "./second-bad": {"version": VALUE_B},
            "./first-bad": {"version": VALUE_B},
        }
        problems = find_version_problems(entries, fake_lookup(manifests))
        self.assertEqual(len(problems), 2)
        self.assertIn("second-bad", problems[0])
        self.assertIn("first-bad", problems[1])


class TestMissingData(unittest.TestCase):
    """AC-3: absent manifest and absent versions are reported by name."""

    def test_absent_manifest_fails_naming_the_plugin(self):
        entries = [fake_entry("fake-plugin")]
        problems = find_version_problems(entries, fake_lookup({}))
        self.assertEqual(len(problems), 1)
        self.assertIn("fake-plugin", problems[0])
        self.assertIn("./fake-plugin/.claude-plugin/plugin.json", problems[0])

    def test_entry_without_version_fails_naming_the_plugin(self):
        manifests = {"./fake-plugin": {"version": VALUE_A}}
        entry_without_key = fake_entry("fake-plugin")
        del entry_without_key["version"]
        variants = {
            "key absent": entry_without_key,
            "empty string": fake_entry("fake-plugin", version=""),
            "null": fake_entry("fake-plugin", version=None),
            "number": fake_entry("fake-plugin", version=1),
            "list": fake_entry("fake-plugin", version=[VALUE_A]),
        }
        for label, entry in variants.items():
            with self.subTest(entry_version=label):
                problems = find_version_problems([entry], fake_lookup(manifests))
                self.assertEqual(len(problems), 1)
                self.assertIn("fake-plugin", problems[0])

    def test_manifest_without_version_fails_naming_the_plugin(self):
        variants = {
            "key absent": {"name": "fake-plugin"},
            "empty string": {"version": ""},
            "null": {"version": None},
            "number": {"version": 1},
            "list": {"version": [VALUE_A]},
            "not an object": [VALUE_A],
        }
        for label, manifest in variants.items():
            with self.subTest(manifest_version=label):
                manifests = {"./fake-plugin": manifest}
                problems = find_version_problems(
                    [fake_entry("fake-plugin")], fake_lookup(manifests)
                )
                self.assertEqual(len(problems), 1)
                self.assertIn("fake-plugin", problems[0])

    def test_equal_versions_report_no_problem(self):
        entries = [fake_entry("fake-plugin", version=VALUE_A)]
        manifests = {"./fake-plugin": {"version": VALUE_A}}
        self.assertEqual(find_version_problems(entries, fake_lookup(manifests)), [])

    def test_equal_versions_pass_for_every_entry_of_a_list(self):
        entries = [fake_entry("one-plugin"), fake_entry("two-plugin")]
        manifests = {
            "./one-plugin": {"version": VALUE_A},
            "./two-plugin": {"version": VALUE_A},
        }
        self.assertEqual(find_version_problems(entries, fake_lookup(manifests)), [])


class TestPluginSetComesFromMarketplace(unittest.TestCase):
    """AC-4: the marketplace data alone decides which plugins are checked."""

    def test_listed_plugin_absent_from_repository_is_reported_under_its_name(self):
        name = "plugin-absent-from-repository"
        self.assertFalse((REPO_ROOT / name).exists())
        problems = find_version_problems(
            [fake_entry(name)], filesystem_manifest_lookup(REPO_ROOT)
        )
        self.assertEqual(len(problems), 1)
        self.assertIn(name, problems[0])

    def test_manifest_of_unlisted_plugin_is_not_checked(self):
        consulted = []
        entries = [fake_entry("listed-plugin")]
        manifests = {
            "./listed-plugin": {"version": VALUE_A},
            "./unlisted-plugin": {"version": VALUE_B},
        }
        problems = find_version_problems(entries, fake_lookup(manifests, consulted))
        self.assertEqual(problems, [])
        self.assertEqual(consulted, ["./listed-plugin"])

    def test_no_entry_means_no_manifest_is_looked_up(self):
        consulted = []
        manifests = {"./unlisted-plugin": {"version": VALUE_B}}
        problems = find_version_problems([], fake_lookup(manifests, consulted))
        self.assertEqual(problems, [])
        self.assertEqual(consulted, [])


class TestFilesystemLookup(unittest.TestCase):
    """The filesystem lookup resolves a source against the repository root."""

    def test_lookup_returns_manifest_content_and_none_when_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest_dir = Path(tmp) / "present-plugin" / ".claude-plugin"
            manifest_dir.mkdir(parents=True)
            (manifest_dir / "plugin.json").write_text(
                json.dumps({"version": VALUE_A}), encoding="utf-8"
            )
            lookup = filesystem_manifest_lookup(tmp)
            self.assertEqual(lookup("./present-plugin"), {"version": VALUE_A})
            self.assertIsNone(lookup("./missing-plugin"))


def write_manifest(plugin_dir, version):
    """Create `<plugin_dir>/.claude-plugin/plugin.json` holding `version`."""
    manifest = Path(plugin_dir) / MANIFEST_RELATIVE_PATH
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"version": version}), encoding="utf-8")
    return manifest


class TestFilesystemLookupContainment(unittest.TestCase):
    """AC-1 to AC-4 (task0006): the lookup reads only inside the repository root.

    Each case builds a temporary repository root next to a directory outside
    it that holds a manifest with a distinctive version string, and points a
    marketplace entry at that manifest by a different route.
    """

    OUTSIDE_VERSION = "version-held-only-outside-the-root"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "repo"
        self.root.mkdir()
        self.outside = self.base / "outside"
        self.outside_manifest = write_manifest(self.outside, self.OUTSIDE_VERSION)
        self.lookup = filesystem_manifest_lookup(self.root)

    def assert_reported_absent(self, source):
        self.assertIsNone(self.lookup(source))
        entry = fake_entry("escaping-plugin", source=source)
        problems = find_version_problems([entry], self.lookup)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("escaping-plugin", problems[0])
        self.assertIn("manifest absent", problems[0])
        for problem in problems:
            self.assertNotIn(self.OUTSIDE_VERSION, problem)

    def test_absolute_source_outside_root_is_reported_absent(self):
        self.assert_reported_absent(str(self.outside))

    def test_dotdot_source_leaving_root_is_reported_absent(self):
        self.assert_reported_absent("../outside")

    def test_sibling_sharing_the_root_name_prefix_is_reported_absent(self):
        sibling = self.base / (self.root.name + "-sibling")
        write_manifest(sibling, self.OUTSIDE_VERSION)
        self.assertTrue(str(sibling).startswith(str(self.root)))
        self.assert_reported_absent("../" + sibling.name)

    def test_symlinked_plugin_directory_to_outside_is_reported_absent(self):
        (self.root / "linked-plugin").symlink_to(
            self.outside, target_is_directory=True
        )
        self.assert_reported_absent("./linked-plugin")

    def test_symlinked_manifest_file_to_outside_is_reported_absent(self):
        manifest_dir = self.root / "linked-manifest-plugin" / ".claude-plugin"
        manifest_dir.mkdir(parents=True)
        (manifest_dir / "plugin.json").symlink_to(self.outside_manifest)
        self.assert_reported_absent("./linked-manifest-plugin")

    def test_dotdot_source_staying_inside_root_yields_its_manifest(self):
        write_manifest(self.root / "present-plugin", VALUE_A)
        (self.root / "other-directory").mkdir()
        source = "./other-directory/../present-plugin"
        self.assertEqual(self.lookup(source), {"version": VALUE_A})
        entry = fake_entry("present-plugin", source=source, version=VALUE_A)
        self.assertEqual(find_version_problems([entry], self.lookup), [])


class TestStandardLibraryOnly(unittest.TestCase):
    """AC-5: this module imports the standard library only."""

    def test_imports_are_standard_library(self):
        source = Path(__file__).read_text(encoding="utf-8")
        imported = imported_top_level_modules(source)
        self.assertIn("json", imported)
        outside = imported - set(sys.stdlib_module_names)
        self.assertEqual(outside, set(), sorted(outside))

    def test_inspection_flags_a_non_standard_import(self):
        forged = "import json\nimport yaml\nfrom requests import get\n"
        outside = imported_top_level_modules(forged) - set(sys.stdlib_module_names)
        self.assertEqual(outside, {"yaml", "requests"})


if __name__ == "__main__":
    unittest.main()
