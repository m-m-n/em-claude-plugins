"""Tests for task0015 of worker-scope-verify-script: the unstage removal and
the rollback list of `em-workflow/scripts/scope-verify.py compare` (review
round 2 rework; FR2, FR5, NFR2).

`compare` never hands a file that may predate the dispatch, or a path reached
through a symlink, to a removal that moves the working-tree file, while it
still undoes the index entry the worker added for it (removal `unstage`); and
it reports, for every changed path that is not a violation, what undoing that
path needs (`rollback`), so that a result the orchestrator does not adopt can
be undone completely.

Every test builds its own temporary git repository (fixed author and committer
identity through the environment) through `test_scope_verify_ignore_rules.Repo`
and never touches the real repository or the user's git configuration. The
script is run as a child process unless a test needs to record its git
invocations (NFR2), in which case it is loaded in-process by the helper of
that module. Nothing is loaded when this module is imported.

Acceptance criteria (tasks/task0015.md) map to the test classes:

  AC-1  TestIgnoredFileForceAddedWithoutARuleChange
  AC-2  TestIgnoredFileExposedByARuleChange
  AC-3  TestIndexEntryBeneathASymlink
  AC-4  TestNonIgnoredPathsKeepTheirRemoval
  AC-5  TestRollbackList
  AC-6  TestCandidateOnlyAndNoMutation

The removal vocabulary asserted here is the one the script's module docstring
owns.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_scope_verify_ignore_rules as ign  # noqa: E402

ROOT = ign.ROOT
T = ign.T


class RollbackCase(ign.CostCase):
    """The assertions of the ignore-rule test module plus the ones that read
    the `rollback` member."""

    def rollback(self, result):
        return {item["path"]: item["removal"] for item in result.out["rollback"]}

    def assertRollback(self, result, path, removal):
        found = self.rollback(result)
        self.assertIn(path, found, f"{path!r} is not in rollback: {result.out}")
        self.assertEqual(removal, found[path], result.out["rollback"])

    def assertNotInRollback(self, result, *paths):
        found = self.rollback(result)
        for path in paths:
            self.assertNotIn(path, found, f"{path!r} is in rollback: {result.out}")

    def removals(self, result):
        return {v["path"]: v["removal"] for v in result.out["violations"]}

    def update_index_entry(self, repo, path, source):
        """An index entry for `path` that holds the blob `source` of the
        pinned tree, added with git's own index-update command (no working-tree
        file is read)."""
        sha = repo.git("rev-parse", f"HEAD:{source}").strip()
        repo.git("update-index", "--add", "--cacheinfo", f"100644,{sha},{path}")


# ---------------------------------------------------------------- AC-1 ----


class TestIgnoredFileForceAddedWithoutARuleChange(RollbackCase):
    """TM-1, TS-28: an ignored file that was present before the dispatch,
    force-added to the index by the worker, while no rule source changed."""

    def ignored_repo(self, **kwargs):
        repo = self.make_repo(ignore="*.tmp\n", **kwargs)
        repo.write("cache.tmp", "c\n")
        return repo

    def test_ac1_a_force_added_ignored_file_outside_the_scope_is_unstage(self):
        repo = self.ignored_repo()
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "cache.tmp")
        result = repo.compare(snap, [])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertViolation(result, "cache.tmp", "outside-allowed-roots", "unstage")

    def test_ac1_the_removal_is_never_staged_or_retain(self):
        repo = self.ignored_repo()
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "cache.tmp")
        result = repo.compare(snap, ["cache.tmp"])
        self.assertNotIn(self.removals(result)["cache.tmp"], ("staged", "retain"))

    def test_ac1_a_declared_force_added_ignored_file_is_unstage(self):
        repo = self.ignored_repo()
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "cache.tmp")
        result = repo.compare(snap, ["cache.tmp"])
        self.assertViolation(result, "cache.tmp", "outside-allowed-roots", "unstage")

    def test_ac1_a_file_ignored_by_a_directory_rule_is_unstage(self):
        repo = self.make_repo(ignore="cache/\n")
        repo.write("cache/a.bin", "a\n")
        repo.write("cache/sub/b.bin", "b\n")
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "cache/a.bin", "cache/sub/b.bin")
        result = repo.compare(snap, [])
        self.assertViolation(result, "cache/a.bin", "outside-allowed-roots", "unstage")
        self.assertViolation(result, "cache/sub/b.bin", "outside-allowed-roots", "unstage")

    def test_ac1_a_file_ignored_by_the_global_excludes_file_is_unstage(self):
        repo = self.make_repo()
        repo.write_global_ignore("*.cache\n")
        repo.write("a.cache", "a\n")
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "a.cache")
        result = repo.compare(snap, [])
        self.assertViolation(result, "a.cache", "outside-allowed-roots", "unstage")

    def test_ac1_a_file_ignored_by_the_exclude_file_is_unstage(self):
        main = self.make_repo()
        main.write_exclude("*.cache\n")
        repo = main.linked()
        repo.write("a.cache", "a\n")
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "a.cache")
        result = repo.compare(snap, [])
        self.assertViolation(result, "a.cache", "outside-allowed-roots", "unstage")

    def test_ac1_an_ignored_file_that_is_still_ignored_and_not_added_is_no_change(self):
        repo = self.ignored_repo()
        snap = repo.dispatch([], [ROOT])
        result = repo.compare(snap, [])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertEqual([], result.out["change_set"])

    def test_ac1_each_new_index_entry_is_decided_on_its_own(self):
        repo = self.ignored_repo()
        snap = repo.dispatch([], [ROOT])
        repo.write("fresh.txt", "f\n")
        repo.git("add", "-f", "cache.tmp")
        repo.git("add", "fresh.txt")
        result = repo.compare(snap, ["cache.tmp", "fresh.txt"])
        self.assertViolation(result, "cache.tmp", "outside-allowed-roots", "unstage")
        self.assertViolation(result, "fresh.txt", "outside-allowed-roots", "staged")


# ---------------------------------------------------------------- AC-2 ----


class TestIgnoredFileExposedByARuleChange(RollbackCase):
    """TM-1, TS-28, TS-17: the same file exposed by a rule change."""

    def test_ac2_an_exposed_file_that_is_also_added_is_unstage(self):
        sc = ign.exposed_file(self)
        sc.repo.git("add", "cache.tmp")
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertViolation(result, "cache.tmp", "outside-allowed-roots", "unstage")

    def test_ac2_an_exposed_file_without_an_index_entry_keeps_retain(self):
        sc = ign.exposed_file(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertViolation(result, "cache.tmp", "outside-allowed-roots", "retain")

    def test_ac2_only_the_exposed_file_with_an_index_entry_is_unstage(self):
        repo = self.make_repo(ignore="*.tmp\n")
        repo.write("added.tmp", "a\n")
        repo.write("plain.tmp", "p\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "")
        repo.git("add", "added.tmp")
        result = repo.compare(snap, [".gitignore"])
        self.assertViolation(result, "added.tmp", "outside-allowed-roots", "unstage")
        self.assertViolation(result, "plain.tmp", "outside-allowed-roots", "retain")

    def test_ac2_the_files_of_an_exposed_directory_follow_their_own_index_entry(self):
        repo = self.make_repo(ignore="cache/\n")
        repo.write("cache/a.bin", "a\n")
        repo.write("cache/sub/b.bin", "b\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "")
        repo.git("add", "cache/sub/b.bin")
        result = repo.compare(snap, [".gitignore"])
        self.assertRemoval(result, "cache/a.bin", "retain")
        self.assertRemoval(result, "cache/sub/b.bin", "unstage")

    def test_ac2_a_nested_ignore_file_deleted_exposes_a_file_added_to_the_index(self):
        repo = self.make_repo(files={**ign.BASE_FILES, "sub/.gitignore": "*.dat\n"})
        repo.write("sub/old.dat", "o\n")
        snap = repo.dispatch([T("sub/.gitignore")], [ROOT])
        repo.remove("sub/.gitignore")
        repo.git("add", "sub/old.dat")
        result = repo.compare(snap, ["sub/.gitignore"])
        self.assertRemoval(result, "sub/old.dat", "unstage")
        self.assertViolation(result, "sub/.gitignore", "deleted", "tracked")


# ---------------------------------------------------------------- AC-3 ----


class TestIndexEntryBeneathASymlink(RollbackCase):
    """TM-2, TS-28: an index entry for a path beneath a symlink segment that is
    absent from the pinned tree."""

    def linked_repo(self):
        """A repository whose worker, after the snapshot, makes `linkdir` a
        symlink to the tracked directory `src`."""
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        os.symlink("src", repo.path("linkdir"))
        return repo, snap

    def test_ac3_an_index_entry_beneath_a_symlink_is_unstage_never_staged(self):
        repo, snap = self.linked_repo()
        self.update_index_entry(repo, "linkdir/app.py", "src/app.py")
        result = repo.compare(snap, [])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertViolation(result, "linkdir/app.py", "symlink-in-path", "unstage")

    def test_ac3_the_path_resolves_to_a_tracked_file_that_is_left_where_it_is(self):
        repo, snap = self.linked_repo()
        self.update_index_entry(repo, "linkdir/app.py", "src/app.py")
        result = repo.compare(snap, ["linkdir/app.py"])
        self.assertNotEqual("staged", self.removals(result)["linkdir/app.py"])
        self.assertTrue(os.path.isfile(repo.path("src/app.py")))

    def test_ac3_an_entry_whose_working_tree_file_is_absent_is_unstage(self):
        repo, snap = self.linked_repo()
        self.update_index_entry(repo, "linkdir/missing/deep.txt", "src/app.py")
        result = repo.compare(snap, [])
        self.assertViolation(
            result, "linkdir/missing/deep.txt", "symlink-in-path", "unstage"
        )

    def test_ac3_a_symlink_at_a_middle_segment_is_unstage(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        os.makedirs(repo.path("outer"))
        os.symlink(os.path.join("..", "src"), repo.path("outer/link"))
        self.update_index_entry(repo, "outer/link/app.py", "src/app.py")
        result = repo.compare(snap, [])
        self.assertViolation(result, "outer/link/app.py", "symlink-in-path", "unstage")

    def test_ac3_the_symlink_itself_is_not_beneath_a_symlink_and_stays_untracked(self):
        repo, snap = self.linked_repo()
        result = repo.compare(snap, ["linkdir"])
        self.assertViolation(result, "linkdir", "symlink-in-path", "untracked")

    def test_ac3_an_added_symlink_with_a_plain_parent_is_staged(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        os.symlink("app.py", repo.path("src/alias.py"))
        repo.git("add", "src/alias.py")
        result = repo.compare(snap, [])
        self.assertViolation(result, "src/alias.py", "symlink-in-path", "staged")


# ---------------------------------------------------------------- AC-4 ----


class TestNonIgnoredPathsKeepTheirRemoval(RollbackCase):
    """TS-28, TS-18: a new path the pinned rules did not ignore keeps `staged`
    with an index entry and `untracked` without one; a changed path of the
    pinned tree keeps `tracked`."""

    def test_ac4_a_new_file_with_an_index_entry_is_staged_without_one_untracked(self):
        sc = ign.staged_and_unstaged(self)
        result = sc.repo.compare(sc.snap, sc.written)
        self.assertViolation(result, "staged.txt", "outside-allowed-roots", "staged")
        self.assertViolation(result, "plain.txt", "outside-allowed-roots", "untracked")
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac4_the_same_holds_while_an_ignore_file_changed(self):
        repo = self.make_repo(ignore="*.log\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "*.log\n*.bak\n")
        repo.write("staged.txt", "s\n")
        repo.git("add", "staged.txt")
        repo.write("plain.txt", "p\n")
        repo.write("src/app.py", "print(2)\n")
        result = repo.compare(snap, [".gitignore", "staged.txt", "plain.txt", "src/app.py"])
        self.assertViolation(result, "staged.txt", "outside-allowed-roots", "staged")
        self.assertViolation(result, "plain.txt", "outside-allowed-roots", "untracked")
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac4_a_force_added_file_that_only_the_current_rules_ignore_is_staged(self):
        repo = self.make_repo(ignore="hide/\n!hide/\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "!hide/\nhide/\n")
        repo.write("hide/payload.txt", "p\n")
        repo.git("add", "-f", "hide/payload.txt")
        result = repo.compare(snap, [".gitignore", "hide/payload.txt"])
        self.assertRemoval(result, "hide/payload.txt", "staged")

    def test_ac4_a_staged_modification_of_a_pinned_path_keeps_tracked(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        repo.write("src/app.py", "print(2)\n")
        repo.git("add", "src/app.py")
        result = repo.compare(snap, ["src/app.py"])
        self.assertViolation(result, "src/app.py", "not-a-target", "tracked")

    def test_ac4_a_pinned_path_that_lies_beneath_a_symlink_keeps_tracked(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        repo.write("src/app.py", "print(2)\n")
        result = repo.compare(snap, ["src/app.py"])
        self.assertRemoval(result, "src/app.py", "tracked")

    def test_ac4_an_index_entry_without_a_working_tree_file_is_staged(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        self.update_index_entry(repo, "gone.txt", "src/app.py")
        result = repo.compare(snap, [])
        self.assertRemoval(result, "gone.txt", "staged")


# ---------------------------------------------------------------- AC-5 ----


class TestRollbackList(RollbackCase):
    """TS-29: `rollback` lists every non-violating changed path once with the
    removal that undoing it needs."""

    def test_ac5_nothing_changed_gives_an_empty_rollback_on_exit_0(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        result = repo.compare(snap, [])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertIn("rollback", result.out)
        self.assertEqual([], result.out["rollback"])

    def test_ac5_the_output_carries_the_pinned_members(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        result = repo.compare(snap, [])
        self.assertEqual(
            {"ok", "head_moved", "binding_changed", "violations", "change_set", "rollback"},
            set(result.out),
        )

    def test_ac5_a_permitted_modified_target_is_tracked(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("src/app.py")], [ROOT])
        repo.write("src/app.py", "print(2)\n")
        result = repo.compare(snap, ["src/app.py"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertEqual([{"path": "src/app.py", "removal": "tracked"}], result.out["rollback"])

    def test_ac5_a_permitted_created_file_is_untracked_or_staged(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        repo.write("feature-docs/x/plain.md", "p\n")
        repo.write("feature-docs/x/added.md", "a\n")
        repo.git("add", "feature-docs/x/added.md")
        result = repo.compare(snap, ["feature-docs/x/plain.md", "feature-docs/x/added.md"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertEqual(
            [
                {"path": "feature-docs/x/added.md", "removal": "staged"},
                {"path": "feature-docs/x/plain.md", "removal": "untracked"},
            ],
            result.out["rollback"],
        )

    def test_ac5_a_permitted_declared_path_that_may_predate_the_dispatch_is_unstage(self):
        repo = self.make_repo(ignore="*.tmp\n")
        repo.write("feature-docs/x/keep.tmp", "k\n")
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "feature-docs/x/keep.tmp")
        result = repo.compare(snap, ["feature-docs/x/keep.tmp"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertEqual(
            [{"path": "feature-docs/x/keep.tmp", "removal": "unstage"}],
            result.out["rollback"],
        )

    def test_ac5_a_permitted_declared_path_exposed_by_a_rule_change_is_retain(self):
        repo = self.make_repo(ignore="*.tmp\n")
        repo.write("feature-docs/x/keep.tmp", "k\n")
        snap = repo.dispatch([T(".gitignore")], [ROOT])
        repo.write(".gitignore", "")
        result = repo.compare(snap, [".gitignore", "feature-docs/x/keep.tmp"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertEqual(
            [
                {"path": ".gitignore", "removal": "tracked"},
                {"path": "feature-docs/x/keep.tmp", "removal": "retain"},
            ],
            result.out["rollback"],
        )

    def forced_keep_tmp(self, roots):
        """A pre-existing ignored file that the worker force-adds, in a dispatch
        whose allowed roots are `roots`."""
        repo = self.make_repo(ignore="*.tmp\n")
        repo.write("feature-docs/x/keep.tmp", "k\n")
        snap = repo.dispatch([], roots)
        repo.git("add", "-f", "feature-docs/x/keep.tmp")
        return repo, snap

    def test_ac5_the_same_path_has_the_same_removal_as_a_violation_and_in_rollback(self):
        repo, snap = self.forced_keep_tmp([ROOT])
        permitted = repo.compare(snap, ["feature-docs/x/keep.tmp"])
        self.assertEqual(0, permitted.code, (permitted.out, permitted.err))
        self.assertRollback(permitted, "feature-docs/x/keep.tmp", "unstage")
        # the same change outside the allowed roots is a violation
        repo, snap = self.forced_keep_tmp(["elsewhere"])
        refused = repo.compare(snap, ["feature-docs/x/keep.tmp"])
        self.assertViolation(
            refused, "feature-docs/x/keep.tmp", "outside-allowed-roots", "unstage"
        )
        self.assertNotInRollback(refused, "feature-docs/x/keep.tmp")

    def test_ac5_every_changed_path_is_in_violations_or_in_rollback_exactly_once(self):
        repo = self.make_repo(ignore="*.tmp\n")
        repo.write("feature-docs/x/keep.tmp", "k\n")
        repo.write("cache.tmp", "c\n")
        snap = repo.dispatch([T("src/app.py")], [ROOT])
        repo.write("src/app.py", "print(2)\n")
        repo.write("feature-docs/x/new.md", "n\n")
        repo.write("stray.txt", "s\n")
        repo.git("add", "-f", "feature-docs/x/keep.tmp", "cache.tmp")
        repo.git("add", "stray.txt")
        written = ["src/app.py", "feature-docs/x/new.md", "feature-docs/x/keep.tmp", "cache.tmp"]
        result = repo.compare(snap, written + ["declared-only.txt"])
        self.assertEqual(1, result.code, (result.out, result.err))
        changed = {e["path"] for e in result.out["change_set"]}
        in_violations = {v["path"] for v in result.out["violations"]} & changed
        in_rollback = [item["path"] for item in result.out["rollback"]]
        self.assertEqual(len(in_rollback), len(set(in_rollback)), in_rollback)
        self.assertEqual(set(), in_violations & set(in_rollback))
        self.assertEqual(changed, in_violations | set(in_rollback))
        self.assertRollback(result, "src/app.py", "tracked")
        self.assertRollback(result, "feature-docs/x/new.md", "untracked")
        self.assertRollback(result, "feature-docs/x/keep.tmp", "unstage")
        self.assertRemoval(result, "cache.tmp", "unstage")
        self.assertRemoval(result, "stray.txt", "staged")
        # a declared path that did not change is no change-set path
        self.assertRemoval(result, "declared-only.txt", "none")
        self.assertNotInRollback(result, "declared-only.txt")

    def test_ac5_rollback_is_sorted_by_path_and_has_exactly_two_members_per_item(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        for name in ("z.md", "a.md", "m.md"):
            repo.write(f"feature-docs/x/{name}", "x\n")
        result = repo.compare(
            snap, [f"feature-docs/x/{name}" for name in ("z.md", "a.md", "m.md")]
        )
        paths = [item["path"] for item in result.out["rollback"]]
        self.assertEqual(sorted(paths), paths)
        self.assertEqual(3, len(paths))
        for item in result.out["rollback"]:
            self.assertEqual({"path", "removal"}, set(item))

    def test_ac5_rollback_is_present_on_exit_1_without_a_permitted_change(self):
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        repo.write("stray.txt", "s\n")
        result = repo.compare(snap, ["stray.txt"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertEqual([], result.out["rollback"])

    def test_ac5_a_path_whose_index_flag_changed_is_a_violation_and_not_in_rollback(self):
        repo = self.make_repo()
        snap = repo.dispatch([T("src/app.py")], [ROOT])
        repo.write("src/app.py", "print(2)\n")
        repo.git("update-index", "--assume-unchanged", "src/app.py")
        result = repo.compare(snap, ["src/app.py"])
        self.assertViolation(result, "src/app.py", "index-flag-changed", "tracked")
        self.assertIn("src/app.py", {e["path"] for e in result.out["change_set"]})
        self.assertNotInRollback(result, "src/app.py")


# ---------------------------------------------------------------- AC-6 ----


class TestCandidateOnlyAndNoMutation(RollbackCase):
    """NFR2, FR5, TS-28, TS-15."""

    def scenario(self):
        """A repository with many tracked files, a pre-existing ignored file
        that the worker force-adds and a permitted new file."""
        repo = self.make_repo(files=ign.many_files(), ignore="*.tmp\n")
        repo.write("cache.tmp", "c\n")
        snap = repo.dispatch([], [ROOT])
        repo.git("add", "-f", "cache.tmp")
        repo.write("feature-docs/x/new.md", "n\n")
        return repo, snap, ["feature-docs/x/new.md"]

    def judged_paths(self, calls, repo):
        """The paths every `git check-ignore` of the private repository was
        given."""
        paths = []
        for call in calls:
            if call.root != repo.root and call.args[0] == "check-ignore":
                paths.extend(
                    item[2:] if item.startswith("./") else item
                    for item in call.stdin.decode("utf-8").split("\0")
                    if item
                )
        return paths

    def test_ac6_the_ignore_decision_runs_over_the_new_index_entry_only(self):
        repo, snap, written = self.scenario()
        code, calls, out = repo.run_recorded(repo.compare_args(snap, written))
        self.assertEqual(1, code, out)
        self.assertEqual(["cache.tmp"], self.judged_paths(calls, repo))
        removals = {v["path"]: v["removal"] for v in out["violations"]}
        self.assertEqual({"cache.tmp": "unstage"}, removals)
        self.assertEqual(
            [{"path": "feature-docs/x/new.md", "removal": "untracked"}], out["rollback"]
        )

    def test_ac6_only_candidate_paths_are_hashed_and_no_tracked_path_is_listed(self):
        repo, snap, written = self.scenario()
        code, calls, out = repo.run_recorded(repo.compare_args(snap, written))
        self.assertEqual(1, code, out)
        present = [e["path"] for e in out["change_set"] if e["file_type"] != "absent"]
        self.assertEqual(sorted(present), self.hashed(calls))
        self.assertEqual(["cache.tmp", "feature-docs/x/new.md"], sorted(present))
        self.assertNoWholeTreeAccess(calls)

    def test_ac6_a_run_without_a_new_index_entry_runs_no_ignore_decision(self):
        repo = self.make_repo(files=ign.many_files(), ignore="*.tmp\n")
        snap = repo.dispatch([], [ROOT])
        repo.write("feature-docs/x/new.md", "n\n")
        code, calls, out = repo.run_recorded(
            repo.compare_args(snap, ["feature-docs/x/new.md"])
        )
        self.assertEqual(0, code, out)
        self.assertEqual([], [c for c in calls if c.args[0] == "check-ignore"])
        self.assertEqual(
            [{"path": "feature-docs/x/new.md", "removal": "untracked"}], out["rollback"]
        )

    def test_ac6_no_git_command_that_writes_runs_in_the_worktree(self):
        repo, snap, written = self.scenario()
        _, calls, _ = repo.run_recorded(repo.compare_args(snap, written))
        writing = {
            "add", "rm", "mv", "update-index", "checkout", "reset", "restore",
            "commit", "stash", "clean", "write-tree", "update-ref", "gc",
        }
        used = {c.args[0] for c in calls if c.root == repo.root}
        self.assertEqual(set(), used & writing)

    def mutation_scenarios(self):
        yield "force-added-ignored-file", self.scenario()
        sc = ign.exposed_file(self)
        sc.repo.git("add", "cache.tmp")
        yield "exposed-and-added", (sc.repo, sc.snap, sc.written)
        repo = self.make_repo()
        snap = repo.dispatch([], [ROOT])
        os.symlink("src", repo.path("linkdir"))
        self.update_index_entry(repo, "linkdir/app.py", "src/app.py")
        yield "beneath-a-symlink", (repo, snap, [])
        repo = self.make_repo()
        snap = repo.dispatch([T("src/app.py")], [ROOT])
        repo.write("src/app.py", "print(2)\n")
        yield "permitted-modified-target", (repo, snap, ["src/app.py"])

    def test_ac6_compare_changes_no_file_no_index_byte_and_no_ref(self):
        for name, (repo, snap, written) in self.mutation_scenarios():
            with self.subTest(scenario=name):
                before = ign.capture_state(repo)
                result = repo.compare(snap, written)
                self.assertIn(result.code, (0, 1), (result.out, result.err))
                self.assertEqual(before, ign.capture_state(repo))
                self.assertEqual([], os.listdir(repo.scratch))


if __name__ == "__main__":
    unittest.main()
