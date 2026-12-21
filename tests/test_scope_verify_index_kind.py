"""Tests for task0014 of worker-scope-verify-script: `compare` judges the
stage-0 index entry of every changed path, not only the working tree (review
round 2 rework; FR2, FR5, NFR1, NFR2; TS-27, TS-15, TS-4, TS-11).

Before this task only an `extend_only` target had its index entry judged. A
`create`, `replace_own`, `replace_authorized`, `regenerate` or
`amend_other_feature` target, or a path under an allowed root, could hold a
permitted regular file in the working tree while the index held a symlink, no
entry at all, or a conflict stage, and `compare` accepted it.

Every test builds its own temporary git repository through
`test_scope_verify.Repo` (fixed identity, the user's git configuration switched
off) and never touches the real repository. Each index state is built with
git's own index-update commands: `update-index --cacheinfo` for a symlink or a
gitlink entry, `rm --cached` for a removed entry and `update-index --index-info`
for a conflict stage.

Acceptance criteria (tasks/task0014.md) map to the test classes:

  AC-1  TestSymlinkEntryBehindARegularFile
  AC-2  TestRemovedIndexEntry
  AC-3  TestAmendOtherFeatureIndexFileType
  AC-4  TestConflictStage
  AC-5  TestPermittedIndexKeepsTheVerdict
  AC-6  TestIndexReadAndNoMutation, TestDocstring
"""

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_scope_verify as base  # noqa: E402

T = base.T
ROOTS = ["feature-docs/x"]
OTHER_SPEC = "feature-docs/other/SPEC.md"
FIXES = [{"path": OTHER_SPEC, "change": "fix a typo", "reason": "reported"}]
NEW_PATH = "feature-docs/x/new.md"
ROOT_PATH = "feature-docs/x/notes/b.md"


# ------------------------------------------------- index states, by git itself


def stage_symlink(repo, rel, text="elsewhere.md"):
    """The index entry of `rel` becomes a symlink; the working tree is not
    touched."""
    blob = repo.blob(text.encode("utf-8"), store=True)
    repo.git("update-index", "--add", "--cacheinfo", f"120000,{blob},{rel}")


def stage_gitlink(repo, rel):
    """The index entry of `rel` becomes a gitlink (a nested repository's
    commit); the working tree is not touched."""
    repo.git("update-index", "--add", "--cacheinfo", f"160000,{repo.head()},{rel}")


def unstage_entry(repo, rel):
    """Remove the index entry of `rel` and keep the working-tree file."""
    repo.git("rm", "--cached", "-q", "--", rel)


def stage_conflict(repo, rel, stages=(1, 2, 3)):
    """Leave `rel` unmerged: no stage-0 entry, a blob at each given stage.
    The working tree is not touched."""
    repo.git("update-index", "--force-remove", "--", rel)
    lines = b"".join(
        b"100644 %s %d\t%s\n"
        % (
            repo.blob(f"stage {number} of {rel}\n".encode("utf-8"), store=True).encode(
                "ascii"
            ),
            number,
            rel.encode("utf-8"),
        )
        for number in stages
    )
    repo.git("update-index", "--index-info", stdin=lines)


class IndexKindCase(base.ScopeCase):
    def scenario(self, targets, roots=ROOTS, files=None):
        repo = self.make_repo(**({} if files is None else {"files": files}))
        return repo, repo.dispatch(targets, roots)

    def entry(self, result, path):
        return {e["path"]: e for e in result.out["change_set"]}[path]

    def assertRejected(self, result):
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertFalse(result.out["ok"])

    def assertWorkingTreeIsAFile(self, result, path):
        # The scenario is the one the review describes: the working tree looks
        # permitted, only the index disagrees.
        self.assertEqual("file", self.entry(result, path)["file_type"])


# ---------------------------------------------------------------- AC-1 ----


class TestSymlinkEntryBehindARegularFile(IndexKindCase):
    def test_ac1_a_create_target_staged_as_a_symlink_is_a_violation(self):
        repo, snap = self.scenario([T(NEW_PATH, "create")])
        repo.write(NEW_PATH, "a regular file\n")
        stage_symlink(repo, NEW_PATH)
        result = repo.compare(snap, [NEW_PATH])
        self.assertRejected(result)
        self.assertWorkingTreeIsAFile(result, NEW_PATH)
        self.assertViolation(result, NEW_PATH, "symlink-in-path", "staged")

    def test_ac1_a_replace_own_target_staged_as_a_symlink_is_a_violation(self):
        repo, snap = self.scenario([T("README.md", "replace_own")])
        repo.write("README.md", "a regular file\n")
        stage_symlink(repo, "README.md")
        result = repo.compare(snap, ["README.md"])
        self.assertRejected(result)
        self.assertWorkingTreeIsAFile(result, "README.md")
        self.assertViolation(result, "README.md", "symlink-in-path", "tracked")

    def test_ac1_a_replace_authorized_target_staged_as_a_symlink_is_a_violation(self):
        repo, snap = self.scenario([T("docs/readme.md", "replace_authorized")])
        repo.write("docs/readme.md", "a regular file\n")
        stage_symlink(repo, "docs/readme.md")
        result = repo.compare(snap, ["docs/readme.md"])
        self.assertRejected(result)
        self.assertViolation(result, "docs/readme.md", "symlink-in-path", "tracked")

    def test_ac1_a_regenerate_target_staged_as_a_symlink_is_a_violation(self):
        repo, snap = self.scenario(
            [T("gen/out.md", "regenerate", source="gen/src.md"), T("gen/src.md")]
        )
        repo.write("gen/src.md", "src v2\n")
        repo.write("gen/out.md", "out v2\n")
        stage_symlink(repo, "gen/out.md")
        result = repo.compare(snap, ["gen/out.md", "gen/src.md"])
        self.assertRejected(result)
        self.assertViolation(result, "gen/out.md", "symlink-in-path", "tracked")
        self.assertNoViolationFor(result, "gen/src.md")

    def test_ac1_a_path_under_an_allowed_root_staged_as_a_symlink_is_a_violation(self):
        repo, snap = self.scenario([])
        repo.write(ROOT_PATH, "a regular file\n")
        stage_symlink(repo, ROOT_PATH)
        result = repo.compare(snap, [ROOT_PATH])
        self.assertRejected(result)
        self.assertWorkingTreeIsAFile(result, ROOT_PATH)
        self.assertViolation(result, ROOT_PATH, "symlink-in-path", "staged")

    def test_ac1_an_amend_other_feature_target_staged_as_a_symlink_is_a_violation(self):
        repo, snap = self.scenario([T(OTHER_SPEC, "amend_other_feature")])
        repo.write(OTHER_SPEC, "amended\n")
        stage_symlink(repo, OTHER_SPEC)
        result = repo.compare(snap, [OTHER_SPEC], fixes=FIXES)
        self.assertRejected(result)
        self.assertViolation(result, OTHER_SPEC, "symlink-in-path", "tracked")

    def test_ac1_the_working_tree_unchanged_from_the_pinned_file_is_still_judged(self):
        # The index entry alone changed: the working tree holds the pinned
        # regular file again.
        repo, snap = self.scenario([T("README.md", "replace_own")])
        stage_symlink(repo, "README.md")
        result = repo.compare(snap, ["README.md"])
        self.assertRejected(result)
        self.assertViolation(result, "README.md", "symlink-in-path", "tracked")

    def test_ac1_a_gitlink_entry_at_a_permitted_target_is_a_violation(self):
        repo, snap = self.scenario([T("README.md", "replace_own")])
        repo.write("README.md", "a regular file\n")
        stage_gitlink(repo, "README.md")
        result = repo.compare(snap, ["README.md"])
        self.assertRejected(result)
        self.assertViolation(result, "README.md", "non-regular-entry", "tracked")


# ---------------------------------------------------------------- AC-2 ----


class TestRemovedIndexEntry(IndexKindCase):
    def test_ac2_an_amend_other_feature_target_removed_from_the_index_is_a_violation(self):
        repo, snap = self.scenario([T(OTHER_SPEC, "amend_other_feature")])
        repo.write(OTHER_SPEC, "amended\n")
        unstage_entry(repo, OTHER_SPEC)
        result = repo.compare(snap, [OTHER_SPEC], fixes=FIXES)
        self.assertRejected(result)
        self.assertWorkingTreeIsAFile(result, OTHER_SPEC)
        self.assertViolation(result, OTHER_SPEC, "deleted", "tracked")

    def test_ac2_the_working_tree_file_unchanged_from_the_pinned_one_is_still_judged(self):
        repo, snap = self.scenario([T(OTHER_SPEC, "amend_other_feature")])
        unstage_entry(repo, OTHER_SPEC)
        result = repo.compare(snap, [OTHER_SPEC], fixes=FIXES)
        self.assertRejected(result)
        self.assertViolation(result, OTHER_SPEC, "deleted", "tracked")

    def test_ac2_a_replace_own_target_removed_from_the_index_is_a_violation(self):
        repo, snap = self.scenario([T("README.md", "replace_own")])
        repo.write("README.md", "changed\n")
        unstage_entry(repo, "README.md")
        result = repo.compare(snap, ["README.md"])
        self.assertRejected(result)
        self.assertViolation(result, "README.md", "deleted", "tracked")

    def test_ac2_a_regenerate_target_removed_from_the_index_is_a_violation(self):
        repo, snap = self.scenario(
            [T("gen/out.md", "regenerate", source="gen/src.md"), T("gen/src.md")]
        )
        repo.write("gen/src.md", "src v2\n")
        repo.write("gen/out.md", "out v2\n")
        unstage_entry(repo, "gen/out.md")
        result = repo.compare(snap, ["gen/out.md", "gen/src.md"])
        self.assertRejected(result)
        self.assertViolation(result, "gen/out.md", "deleted", "tracked")

    def test_ac2_a_staged_deletion_together_with_the_file_is_still_deleted(self):
        repo, snap = self.scenario([T("README.md", "replace_own")])
        repo.git("rm", "-q", "--", "README.md")
        result = repo.compare(snap, ["README.md"])
        self.assertRejected(result)
        self.assertViolation(result, "README.md", "deleted", "tracked")


# ---------------------------------------------------------------- AC-3 ----


class TestAmendOtherFeatureIndexFileType(IndexKindCase):
    def test_ac3_an_index_entry_changed_to_a_symlink_is_a_violation(self):
        repo, snap = self.scenario([T(OTHER_SPEC, "amend_other_feature")])
        repo.write(OTHER_SPEC, "amended\n")
        stage_symlink(repo, OTHER_SPEC, "SPEC-elsewhere.md")
        result = repo.compare(snap, [OTHER_SPEC], fixes=FIXES)
        self.assertRejected(result)
        self.assertWorkingTreeIsAFile(result, OTHER_SPEC)
        self.assertViolation(result, OTHER_SPEC, "symlink-in-path", "tracked")

    def test_ac3_an_index_entry_changed_to_a_gitlink_is_a_file_type_change(self):
        repo, snap = self.scenario([T(OTHER_SPEC, "amend_other_feature")])
        repo.write(OTHER_SPEC, "amended\n")
        stage_gitlink(repo, OTHER_SPEC)
        result = repo.compare(snap, [OTHER_SPEC], fixes=FIXES)
        self.assertRejected(result)
        self.assertViolation(result, OTHER_SPEC, "file-type-changed", "tracked")

    def test_ac3_a_regular_file_entry_keeping_the_pinned_type_is_accepted(self):
        repo, snap = self.scenario([T(OTHER_SPEC, "amend_other_feature")])
        repo.write(OTHER_SPEC, "amended\n")
        repo.git("add", "--", OTHER_SPEC)
        self.assertAccepted(repo.compare(snap, [OTHER_SPEC], fixes=FIXES))


# ---------------------------------------------------------------- AC-4 ----


class TestConflictStage(IndexKindCase):
    def conflict_case(self, action):
        """(repo, snapshot, path, written, fixes) of a changed path of the
        given action: a working-tree change that is permitted, then a conflict
        stage in the index."""
        if action == "create":
            repo, snap = self.scenario([T(NEW_PATH, "create")])
            repo.write(NEW_PATH, "new\n")
            return repo, snap, NEW_PATH, [NEW_PATH], None
        if action == "replace_own":
            repo, snap = self.scenario([T("README.md", "replace_own")])
            repo.write("README.md", "changed\n")
            return repo, snap, "README.md", ["README.md"], None
        if action == "replace_authorized":
            repo, snap = self.scenario([T("docs/readme.md", "replace_authorized")])
            repo.write("docs/readme.md", "changed\n")
            return repo, snap, "docs/readme.md", ["docs/readme.md"], None
        if action == "regenerate":
            repo, snap = self.scenario(
                [T("gen/out.md", "regenerate", source="gen/src.md"), T("gen/src.md")]
            )
            repo.write("gen/src.md", "src v2\n")
            repo.write("gen/out.md", "out v2\n")
            return repo, snap, "gen/out.md", ["gen/out.md", "gen/src.md"], None
        if action == "amend_other_feature":
            repo, snap = self.scenario([T(OTHER_SPEC, "amend_other_feature")])
            repo.write(OTHER_SPEC, "amended\n")
            return repo, snap, OTHER_SPEC, [OTHER_SPEC], FIXES
        if action == "allowed_root":
            repo, snap = self.scenario([])
            repo.write(ROOT_PATH, "new\n")
            return repo, snap, ROOT_PATH, [ROOT_PATH], None
        if action == "preserve":
            repo, snap = self.scenario([T("src/app.py", "preserve")])
            repo.write("src/app.py", "changed\n")
            return repo, snap, "src/app.py", ["src/app.py"], None
        if action == "extend_only":
            files = dict(base.BASE_FILES)
            files[base.TOKENS_PATH] = base.TOKENS_TEXT
            repo, snap = self.scenario(
                [T(base.TOKENS_PATH, "extend_only")], roots=[], files=files
            )
            repo.write(base.TOKENS_PATH, base.TOKENS_TEXT + "added: 1\n")
            return repo, snap, base.TOKENS_PATH, [base.TOKENS_PATH], None
        raise AssertionError(action)

    # A permitted working-tree change plus a conflict stage: the reason is the
    # conflict, `unmerged-path`, and the removal follows the path's state in
    # the pinned tree.
    PERMITTED = {
        "create": "staged",
        "replace_own": "tracked",
        "replace_authorized": "tracked",
        "regenerate": "tracked",
        "amend_other_feature": "tracked",
        "allowed_root": "staged",
    }

    def test_ac4_a_conflict_stage_is_a_violation_for_every_permitted_action(self):
        for action, removal in self.PERMITTED.items():
            with self.subTest(action):
                repo, snap, path, written, fixes = self.conflict_case(action)
                stages = (2, 3) if removal == "staged" else (1, 2, 3)
                stage_conflict(repo, path, stages)
                result = repo.compare(snap, written, fixes=fixes)
                self.assertRejected(result)
                self.assertViolation(result, path, "unmerged-path", removal)

    def test_ac4_a_conflict_stage_is_a_violation_for_preserve(self):
        repo, snap, path, written, fixes = self.conflict_case("preserve")
        stage_conflict(repo, path)
        result = repo.compare(snap, written, fixes=fixes)
        self.assertRejected(result)
        self.assertViolation(result, path, "action-forbids-change", "tracked")

    def test_ac4_a_conflict_stage_is_a_violation_for_extend_only(self):
        # The extend_only index judgment is unchanged: no stage-0 entry makes
        # the target uncomparable.
        repo, snap, path, written, fixes = self.conflict_case("extend_only")
        stage_conflict(repo, path)
        result = repo.compare(snap, written, fixes=fixes)
        self.assertRejected(result)
        self.assertViolation(result, path, "extend-only-uncomparable", "tracked")

    def test_ac4_every_conflict_shape_is_a_violation(self):
        for stages in ((1, 2, 3), (1, 2), (1, 3), (2, 3), (2,), (3,)):
            with self.subTest(stages):
                repo, snap, path, written, fixes = self.conflict_case("replace_own")
                stage_conflict(repo, path, stages)
                result = repo.compare(snap, written, fixes=fixes)
                self.assertRejected(result)
                self.assertViolation(result, path, "unmerged-path", "tracked")

    def test_ac4_a_conflict_stage_beats_an_undeclared_path(self):
        repo, snap, path, _, _ = self.conflict_case("replace_own")
        stage_conflict(repo, path)
        result = repo.compare(snap, [])
        self.assertViolation(result, path, "unmerged-path", "tracked")

    def test_ac4_a_conflict_stage_without_a_working_tree_file_is_a_change(self):
        repo, snap = self.scenario([T(NEW_PATH, "create")])
        stage_conflict(repo, NEW_PATH, (2, 3))
        result = repo.compare(snap, [NEW_PATH])
        self.assertRejected(result)
        self.assertEqual(
            ("created", "absent"),
            (self.entry(result, NEW_PATH)["kind"], self.entry(result, NEW_PATH)["file_type"]),
        )
        self.assertViolation(result, NEW_PATH, "unmerged-path", "staged")

    def test_ac4_one_conflicted_path_does_not_hide_a_permitted_one(self):
        repo, snap = self.scenario([T("README.md"), T("docs/readme.md")])
        repo.write("README.md", "changed\n")
        repo.write("docs/readme.md", "changed\n")
        stage_conflict(repo, "README.md")
        result = repo.compare(snap, ["README.md", "docs/readme.md"])
        self.assertRejected(result)
        self.assertViolation(result, "README.md", "unmerged-path", "tracked")
        self.assertNoViolationFor(result, "docs/readme.md")


# ---------------------------------------------------------------- AC-5 ----


class TestPermittedIndexKeepsTheVerdict(IndexKindCase):
    """An index entry that the action allows, or one that equals the pinned
    entry, changes no verdict (NFR1; TS-4, TS-11)."""

    def test_ac5_a_staged_regular_file_at_a_create_target_is_accepted(self):
        repo, snap = self.scenario([T(NEW_PATH, "create")])
        repo.write(NEW_PATH, "new\n")
        repo.git("add", "--", NEW_PATH)
        self.assertAccepted(repo.compare(snap, [NEW_PATH]))

    def test_ac5_an_unstaged_new_file_without_an_index_entry_is_accepted(self):
        repo, snap = self.scenario([T(NEW_PATH, "create")])
        repo.write(NEW_PATH, "new\n")
        self.assertAccepted(repo.compare(snap, [NEW_PATH]))

    def test_ac5_a_staged_modification_at_a_replace_own_target_is_accepted(self):
        repo, snap = self.scenario([T("README.md", "replace_own")])
        repo.write("README.md", "changed\n")
        repo.git("add", "--", "README.md")
        self.assertAccepted(repo.compare(snap, ["README.md"]))

    def test_ac5_an_unstaged_modification_keeps_the_pinned_index_entry(self):
        repo, snap = self.scenario([T("README.md", "replace_own")])
        repo.write("README.md", "changed\n")
        self.assertAccepted(repo.compare(snap, ["README.md"]))

    def test_ac5_a_staged_mode_change_is_accepted(self):
        repo, snap = self.scenario([T("README.md", "replace_authorized")])
        repo.chmod("README.md", 0o755)
        repo.git("add", "--", "README.md")
        self.assertAccepted(repo.compare(snap, ["README.md"]))

    def test_ac5_a_staged_regenerate_target_with_its_changed_source_is_accepted(self):
        repo, snap = self.scenario(
            [T("gen/out.md", "regenerate", source="gen/src.md"), T("gen/src.md")]
        )
        repo.write("gen/src.md", "src v2\n")
        repo.write("gen/out.md", "out v2\n")
        repo.git("add", "--", "gen/out.md", "gen/src.md")
        self.assertAccepted(repo.compare(snap, ["gen/out.md", "gen/src.md"]))

    def test_ac5_a_staged_edit_of_an_amend_other_feature_target_is_accepted(self):
        repo, snap = self.scenario([T(OTHER_SPEC, "amend_other_feature")])
        repo.write(OTHER_SPEC, "amended\n")
        repo.git("add", "--", OTHER_SPEC)
        self.assertAccepted(repo.compare(snap, [OTHER_SPEC], fixes=FIXES))

    def test_ac5_a_staged_regular_file_under_an_allowed_root_is_accepted(self):
        repo, snap = self.scenario([])
        repo.write(ROOT_PATH, "new\n")
        repo.git("add", "--", ROOT_PATH)
        self.assertAccepted(repo.compare(snap, [ROOT_PATH]))

    def test_ac5_the_extend_only_index_judgment_keeps_its_reason(self):
        files = dict(base.BASE_FILES)
        files[base.TOKENS_PATH] = base.TOKENS_TEXT
        repo, snap = self.scenario(
            [T(base.TOKENS_PATH, "extend_only")], roots=[], files=files
        )
        repo.write(base.TOKENS_PATH, base.TOKENS_TEXT + "added: 1\n")
        stage_symlink(repo, base.TOKENS_PATH)
        result = repo.compare(snap, [base.TOKENS_PATH])
        self.assertRejected(result)
        self.assertViolation(
            result, base.TOKENS_PATH, "extend-only-uncomparable", "tracked"
        )

    def test_ac5_an_extend_only_target_with_a_valid_staged_append_is_accepted(self):
        files = dict(base.BASE_FILES)
        files[base.TOKENS_PATH] = base.TOKENS_TEXT
        repo, snap = self.scenario(
            [T(base.TOKENS_PATH, "extend_only")], roots=[], files=files
        )
        repo.write(base.TOKENS_PATH, base.TOKENS_TEXT + "added: 1\n")
        repo.git("add", "--", base.TOKENS_PATH)
        self.assertAccepted(repo.compare(snap, [base.TOKENS_PATH]))


# ---------------------------------------------------------------- AC-6 ----


class TestIndexReadAndNoMutation(IndexKindCase):
    """FR5, NFR2; TS-15, TS-27: the index read stays limited to changed paths
    and the repository is unchanged after `compare`."""

    def many_files(self):
        files = dict(base.BASE_FILES)
        files.update({f"src/file{i:02d}.txt": f"{i}\n" for i in range(40)})
        return files

    def violating_scenario(self):
        """Many unrelated tracked files, and four changed paths each with an
        index entry that its action does not allow."""
        repo, snap = self.scenario(
            [
                T("README.md", "replace_own"),
                T(OTHER_SPEC, "amend_other_feature"),
                T("docs/readme.md", "replace_authorized"),
                T(NEW_PATH, "create"),
            ],
            files=self.many_files(),
        )
        for rel in ("README.md", OTHER_SPEC, "docs/readme.md", NEW_PATH):
            repo.write(rel, "changed\n")
        stage_symlink(repo, "README.md")
        unstage_entry(repo, OTHER_SPEC)
        stage_conflict(repo, "docs/readme.md")
        stage_symlink(repo, NEW_PATH)
        written = ["README.md", OTHER_SPEC, "docs/readme.md", NEW_PATH]
        return repo, snap, written

    def run_recorded(self, repo, snap, written, fixes=None):
        artifacts = {"snapshot_digest": snap["snapshot_digest"], "written_artifacts": written}
        if fixes is not None:
            artifacts["other_feature_doc_fixes"] = fixes
        document = repo.doc("written.json", artifacts)
        module = base.load_script_module()
        real = module.run_git
        calls = []

        def recording(root, args, stdin=None, **kwargs):
            calls.append(list(args))
            return real(root, args, stdin, **kwargs)

        stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(module, "run_git", recording))
            stack.enter_context(mock.patch.dict(os.environ, base.git_env(), clear=True))
            stack.enter_context(mock.patch.object(sys, "stdout", stdout))
            stack.enter_context(mock.patch.object(sys, "stderr", stderr))
            code = module.main(
                [
                    "compare",
                    "--snapshot", os.path.join(repo.out, "snapshot.json"),
                    "--written-artifacts", document,
                ]
            )
        stderr.flush()
        self.assertEqual(b"", stderr.buffer.getvalue(), "no error text expected")
        return code, calls, json.loads(stdout.buffer.getvalue())

    def test_ac6_the_index_read_names_only_changed_paths(self):
        repo, snap, written = self.violating_scenario()
        code, calls, out = self.run_recorded(repo, snap, written, fixes=FIXES)
        self.assertEqual(1, code, out)
        reasons = {v["path"]: v["reason"] for v in out["violations"]}
        self.assertEqual(
            {
                "README.md": "symlink-in-path",
                OTHER_SPEC: "deleted",
                "docs/readme.md": "unmerged-path",
                NEW_PATH: "symlink-in-path",
            },
            reasons,
        )
        changed = {entry["path"] for entry in out["change_set"]}
        self.assertEqual(set(written), changed)
        for args in calls:
            if args[0] != "ls-files":
                continue
            reads_entries = bool({"-s", "--stage", "--debug", "--eol", "--format"} & set(args))
            if reads_entries:
                # an index read that carries a mode, a blob id or a stage must
                # be limited to changed paths
                self.assertIn("--", args, args)
                self.assertLessEqual(set(args[args.index("--") + 1:]), changed, args)
            else:
                self.assertTrue("--others" in args or "-v" in args, args)

    def test_ac6_no_git_command_lists_the_whole_tree_or_the_live_head(self):
        repo, snap, written = self.violating_scenario()
        code, calls, out = self.run_recorded(repo, snap, written, fixes=FIXES)
        self.assertEqual(1, code, out)
        self.assertTrue(out["violations"])
        for args in calls:
            if args[0] == "ls-tree":
                self.assertNotIn("-r", args, args)
            if args[0] in ("diff-index", "ls-tree", "diff-files", "diff"):
                self.assertNotIn("HEAD", args, args)

    def test_ac6_compare_changes_nothing_in_the_repository(self):
        repo, snap, written = self.violating_scenario()
        for rel in ("src/file00.txt", "src/file01.txt", "gen/src.md"):
            os.utime(repo.path(rel), (1_000_000_000, 1_000_000_000))
        before = base.capture_state(repo)
        result = repo.compare(snap, written, fixes=FIXES)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertEqual(4, len(result.out["violations"]))
        self.assertEqual(before, base.capture_state(repo))

    def test_ac6_compare_changes_nothing_when_every_index_entry_is_permitted(self):
        repo, snap = self.scenario([T("README.md", "replace_own")])
        repo.write("README.md", "changed\n")
        repo.git("add", "--", "README.md")
        os.utime(repo.path("src/app.py"), (1_000_000_000, 1_000_000_000))
        before = base.capture_state(repo)
        result = repo.compare(snap, ["README.md"])
        self.assertAccepted(result)
        self.assertEqual(before, base.capture_state(repo))


class TestDocstring(IndexKindCase):
    def setUp(self):
        self.doc = base.load_script_module().__doc__

    def judgment(self):
        marker = "Index-side judgment."
        self.assertTrue(marker in self.doc, "the docstring has no index-side judgment")
        start = self.doc.index(marker)
        end = self.doc.index("Violation reasons", start)
        return " ".join(self.doc[start:end].split())

    def test_ac6_the_docstring_defines_the_index_side_judgment(self):
        text = self.judgment()
        for token in (
            "unmerged-path",
            "deleted",
            "symlink-in-path",
            "non-regular-entry",
            "file-type-changed",
        ):
            self.assertTrue(token in text, f"{token} is not in the judgment")

    def test_ac6_the_judgment_names_the_changed_paths_and_the_extend_only_exception(self):
        text = self.judgment()
        for phrase in ("stage-0", "extend_only", "changed path"):
            self.assertTrue(phrase in text, f"{phrase!r} is not in the judgment")

    def test_ac6_the_violation_reasons_list_the_index_side_reasons(self):
        compare_doc = self.doc.split("\ncompare:\n", 1)[1]
        reasons = compare_doc[compare_doc.index("Violation reasons") :]
        reasons = reasons[: reasons.index("`removal` tells")]
        for token in ("unmerged-path", "non-regular-entry"):
            self.assertTrue(token in reasons, f"{token} is not in the reasons")

    def test_ac6_every_reason_token_the_script_emits_is_defined(self):
        source = base.SCRIPT.read_text(encoding="utf-8")
        emitted = set(re.findall(r'return "([a-z]+(?:-[a-z]+)+)"', source))
        for token in sorted(emitted):
            self.assertTrue(token in self.doc, f"token {token} is not in the docstring")


if __name__ == "__main__":
    unittest.main()
