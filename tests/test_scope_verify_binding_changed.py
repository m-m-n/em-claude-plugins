"""Tests for task0001 of git-binding-change-stop: `compare` of
`em-workflow/scripts/scope-verify.py` reports a change of the content of git
configuration files as `binding_changed: true` instead of exiting 2 (FR1, NFR1,
NFR3, NFR4; TS-1 to TS-4, TM-1).

Every test builds its own temporary repositories through
`test_scope_verify_git_state.Sandbox` (a main repository and a linked worktree
of it, whose git directory and common directory lie outside the worktree, with
the global and the system git configuration inside the temporary directory) and
never touches the real repository or the host's git configuration.

Acceptance criteria (tasks/task0001.md) map to the test classes:

  AC-1  TestToleratedConfigurationChange (TS-1, TS-2)
  AC-2  TestBindingDifferenceStaysExit2 (TM-1, TS-3)
  AC-3  TestRecordsAreInTheSnapshot, TestBindingIsJudgedBeforeAnyChangeIsRead
  AC-4  TestBindingChangedMember (TS-4)
  AC-5  TestReadOnly (NFR3)
  AC-7  TestModuleDocstring

AC-6 (the revised exit-2 cases) lives in test_scope_verify_git_state.py, and
the pinned member set of the existing output tests in test_scope_verify.py and
test_scope_verify_rollback.py.
"""

import hashlib
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_scope_verify_git_state as base  # noqa: E402

T = base.T
ROOTS = ["feature-docs/x"]
NEW_PATH = "feature-docs/x/new.md"
MEMBERS = {"ok", "head_moved", "binding_changed", "violations", "change_set", "rollback"}


def snapshot_digest(body):
    """Rule R1's normalization: keys sorted, separators `,` and `:`, non-ASCII
    unescaped, UTF-8."""
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


class BindingCase(base.GitStateCase):
    def alt_hooks(self, sb):
        return os.path.join(sb.base, "alt-hooks")

    def write_hook(self, path, text="#!/bin/sh\nexit 0\n", executable=True):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(path, 0o755 if executable else 0o644)

    def assertTolerated(self, result):
        self.assertIn(result.code, (0, 1), (result.out, result.err))
        self.assertIs(True, result.out["binding_changed"], result.out)

    def without_binding_changed(self, result):
        return {k: v for k, v in result.out.items() if k != "binding_changed"}

    def rewritten_snapshot(self, sb, snap, change):
        """Write the snapshot document with `change(body)` applied and the
        digest recomputed, and return it: compare with the returned object, so
        that the written-artifacts document carries the new digest and the
        digest check passes."""
        body = json.loads(json.dumps(snap["snapshot"]))
        change(body)
        document = {"snapshot": body, "snapshot_digest": snapshot_digest(body)}
        path = os.path.join(sb.out, "snapshot.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(document, handle)
        return document


# ---------------------------------------------------------------- AC-1 ----


class TestToleratedConfigurationChange(BindingCase):
    """AC-1 (TS-1, TS-2): a change of the content of a configuration file that
    exists at both times is no exit 2; the change set and the verdict are those
    of the same worker change without it."""

    def worker_change_and_compare(self, setup, configure, worker):
        """compare outputs of two identical sandboxes: one where `configure`
        runs between the snapshot and the compare, one where it does not."""
        results = []
        for configured in (True, False):
            sb = self.make_sandbox()
            if setup is not None:
                setup(sb)
            snap = sb.dispatch([T("README.md")], ROOTS)
            if configured:
                configure(sb)
            declared = worker(sb)
            results.append(sb.compare(snap, declared))
        return results

    def test_ts1_branch_section_added_to_the_common_configuration(self):
        def worker(sb):
            sb.write("README.md", "worker\n")
            return ["README.md"]

        changed, plain = self.worker_change_and_compare(
            None,
            lambda sb: sb.git_main("config", "branch.topic.description", "added"),
            worker,
        )
        self.assertTolerated(changed)
        self.assertIs(False, plain.out["binding_changed"])
        self.assertEqual(self.without_binding_changed(plain), self.without_binding_changed(changed))
        self.assertEqual(["README.md"], [c["path"] for c in changed.out["change_set"]])
        self.assertEqual([{"path": "README.md", "removal": "tracked"}], changed.out["rollback"])

    def test_ts2_branch_section_deleted_and_an_untracked_worker_file(self):
        def worker(sb):
            sb.write(NEW_PATH, "new\n")
            return [NEW_PATH]

        changed, plain = self.worker_change_and_compare(
            lambda sb: sb.git_main("config", "branch.topic.description", "before"),
            lambda sb: sb.git_main("config", "--remove-section", "branch.topic"),
            worker,
        )
        self.assertTolerated(changed)
        self.assertEqual(self.without_binding_changed(plain), self.without_binding_changed(changed))
        self.assertEqual(
            [{"path": NEW_PATH, "removal": "untracked"}], changed.out["rollback"]
        )
        self.assertEqual(
            [(NEW_PATH, "created")],
            [(c["path"], c["kind"]) for c in changed.out["change_set"]],
        )

    def test_a_scope_violation_is_still_reported_with_binding_changed(self):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("README.md", "preserve")], ROOTS)
        sb.git_main("config", "test.key", "changed")
        sb.write("README.md", "changed\n")
        result = sb.compare(snap, ["README.md"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertIs(True, result.out["binding_changed"])
        self.assertViolation(result, "README.md", "action-forbids-change", "tracked")

    def test_head_moved_is_still_reported_with_binding_changed(self):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("README.md")], ROOTS)
        sb.git_main("config", "test.key", "changed")
        sb.advance_branch_externally("feature")
        result = sb.compare(snap, [])
        self.assertTolerated(result)
        self.assertTrue(result.out["head_moved"])

    def test_every_configuration_file_kind_is_tolerated(self):
        included = lambda sb: os.path.join(sb.base, "included.gitconfig")

        def common(sb):
            sb.git_main("config", "test.key", "changed")

        def per_worktree(sb):
            sb.git("config", "--worktree", "test.wt", "after")

        def global_file(sb):
            sb.append_abs(sb.global_config, "[test]\n\tkey = changed\n")

        def system_file(sb):
            sb.append_abs(sb.system_config, "[test]\n\tkey = changed\n")

        def included_file(sb):
            sb.write_abs(included(sb), "[test]\n\tkey = after\n")

        def setup_per_worktree(sb):
            sb.git("config", "--worktree", "test.wt", "before")

        # an empty global or system file holds no entry, so git reports no
        # origin for it: the files start with one entry
        def setup_global(sb):
            sb.write_abs(sb.global_config, "[test]\n\tkey = before\n")

        def setup_system(sb):
            sb.write_abs(sb.system_config, "[test]\n\tkey = before\n")

        def setup_included(sb):
            sb.write_abs(included(sb), "[test]\n\tkey = before\n")
            with open(sb.global_config, "w", encoding="utf-8") as handle:
                handle.write(f"[include]\n\tpath = {included(sb)}\n")

        cases = (
            ("common", None, common),
            ("per-worktree", setup_per_worktree, per_worktree),
            ("global", setup_global, global_file),
            ("system", setup_system, system_file),
            ("included", setup_included, included_file),
        )
        for label, setup, mutate in cases:
            with self.subTest(label):
                sb = self.make_sandbox()
                if setup is not None:
                    setup(sb)
                snap = sb.dispatch()
                mutate(sb)
                self.assertTolerated(sb.compare(snap, []))

    def test_a_configuration_symlink_to_a_changed_file_is_tolerated(self):
        def setup(sb):
            target = os.path.join(sb.base, "real.gitconfig")
            sb.write_abs(target, "[test]\n\tkey = before\n")
            os.remove(sb.global_config)
            os.symlink(target, sb.global_config)

        sb = self.make_sandbox()
        setup(sb)
        snap = sb.dispatch()
        sb.write_abs(os.path.join(sb.base, "real.gitconfig"), "[test]\n\tkey = after\n")
        self.assertTolerated(sb.compare(snap, []))


# ---------------------------------------------------------------- AC-2 ----


class TestBindingDifferenceStaysExit2(BindingCase):
    """AC-2 (TM-1, TS-3): every other binding difference, a `core.ignorecase`
    change and a HEAD reference change exit 2 with nothing on stdout."""

    def check_exit_2(self, mutate, setup=None, written=()):
        sb = self.make_sandbox()
        if setup is not None:
            setup(sb)
        snap = sb.dispatch()
        mutate(sb)
        self.assertExit2(sb.compare(snap, list(written)))

    def hook(self, sb, name="pre-commit"):
        return os.path.join(sb.hooks_dir(), name)

    def test_hook_added(self):
        self.check_exit_2(lambda sb: self.write_hook(self.hook(sb, "post-commit")))

    def test_hook_content_changed(self):
        self.check_exit_2(
            lambda sb: self.write_hook(self.hook(sb), "#!/bin/sh\necho changed\n"),
            setup=lambda sb: self.write_hook(self.hook(sb)),
        )

    def test_hook_owner_execute_bit_changed(self):
        self.check_exit_2(
            lambda sb: os.chmod(self.hook(sb), 0o644),
            setup=lambda sb: self.write_hook(self.hook(sb)),
        )

    def test_hooks_path_set(self):
        self.check_exit_2(
            lambda sb: sb.git_main("config", "core.hooksPath", self.alt_hooks(sb))
        )

    def test_repository_exclude_file_changed(self):
        self.check_exit_2(
            lambda sb: sb.append_abs(
                os.path.join(sb.common_dir, "info", "exclude"), "*.log\n"
            )
        )

    def test_replace_ref_added(self):
        def mutate(sb):
            tree = sb.git("rev-parse", "HEAD^{tree}").strip()
            other = sb.git("commit-tree", tree, "-m", "other").strip()
            sb.git("replace", sb.head(), other)

        self.check_exit_2(mutate)

    def test_include_that_adds_a_configuration_file(self):
        def mutate(sb):
            sb.write_abs(
                os.path.join(sb.common_dir, "extra.gitconfig"), "[test]\n\tkey = v\n"
            )
            sb.git_main("config", "include.path", "extra.gitconfig")

        self.check_exit_2(mutate)

    def test_ignorecase_turned_on(self):
        self.check_exit_2(lambda sb: sb.git_main("config", "core.ignorecase", "true"))

    def test_ignorecase_turned_off(self):
        self.check_exit_2(
            lambda sb: sb.git_main("config", "core.ignorecase", "false"),
            setup=lambda sb: sb.git_main("config", "core.ignorecase", "true"),
        )

    def test_per_worktree_configuration_that_appears(self):
        def mutate(sb):
            self.assertFalse(os.path.exists(os.path.join(sb.git_dir, "config.worktree")))
            sb.git("config", "--worktree", "test.wt", "new")

        self.check_exit_2(mutate)

    def test_per_worktree_configuration_that_vanishes(self):
        self.check_exit_2(
            lambda sb: os.remove(os.path.join(sb.git_dir, "config.worktree")),
            setup=lambda sb: sb.git("config", "--worktree", "test.wt", "value"),
        )

    def test_included_configuration_file_that_vanishes(self):
        included = lambda sb: os.path.join(sb.base, "included.gitconfig")

        def setup(sb):
            sb.write_abs(included(sb), "[test]\n\tkey = v\n")
            with open(sb.global_config, "w", encoding="utf-8") as handle:
                handle.write(f"[include]\n\tpath = {included(sb)}\n")

        self.check_exit_2(lambda sb: os.remove(included(sb)), setup=setup)

    def test_configuration_file_replaced_by_a_symlink_to_the_same_content(self):
        def mutate(sb):
            target = os.path.join(sb.base, "real.gitconfig")
            with open(sb.system_config, "rb") as handle:
                sb.write_abs(target, handle.read())
            os.remove(sb.system_config)
            os.symlink(target, sb.system_config)

        self.check_exit_2(mutate, setup=lambda sb: sb.write_abs(sb.system_config, "[test]\n\tkey = v\n"))

    def test_symlinked_configuration_file_pointed_at_another_file(self):
        def setup(sb):
            for name in ("one.gitconfig", "two.gitconfig"):
                sb.write_abs(os.path.join(sb.base, name), "[test]\n\tkey = v\n")
            os.remove(sb.global_config)
            os.symlink(os.path.join(sb.base, "one.gitconfig"), sb.global_config)

        def mutate(sb):
            os.remove(sb.global_config)
            os.symlink(os.path.join(sb.base, "two.gitconfig"), sb.global_config)

        self.check_exit_2(mutate, setup=setup)

    def test_head_switched_to_another_reference(self):
        self.check_exit_2(lambda sb: sb.git("switch", "-q", "--detach"))

    def test_configuration_content_together_with_the_exclude_file(self):
        def mutate(sb):
            sb.git_main("config", "test.key", "changed")
            sb.append_abs(os.path.join(sb.common_dir, "info", "exclude"), "*.log\n")

        self.check_exit_2(mutate)

    def test_configuration_content_together_with_a_hook(self):
        def mutate(sb):
            sb.git_main("config", "test.key", "changed")
            self.write_hook(self.hook(sb, "post-commit"))

        self.check_exit_2(mutate)

    def test_configuration_content_together_with_a_global_excludes_file(self):
        excludes = lambda sb: os.path.join(sb.base, "global-ignore")

        def setup(sb):
            sb.write_abs(excludes(sb), "*.log\n")
            with open(sb.global_config, "w", encoding="utf-8") as handle:
                handle.write(f"[core]\n\texcludesFile = {excludes(sb)}\n")

        def mutate(sb):
            sb.git_main("config", "test.key", "changed")
            sb.append_abs(excludes(sb), "*.tmp\n")

        self.check_exit_2(mutate, setup=setup)

    def test_exit_2_wins_over_a_scope_violation(self):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("README.md", "preserve")], ROOTS)
        self.write_hook(self.hook(sb, "post-commit"))
        sb.write("README.md", "changed\n")
        self.assertExit2(sb.compare(snap, ["README.md"]))


# ---------------------------------------------------------------- AC-3 ----


class TestRecordsAreInTheSnapshot(BindingCase):
    """AC-3 (TM-1): the `core.ignorecase` value and the configuration-file
    classification are members of `snapshot`, so `snapshot_digest` covers them,
    and a document without them is an input error."""

    def test_the_snapshot_carries_both_records(self):
        sb = self.make_sandbox()
        sb.git_main("config", "core.ignorecase", "true")
        sb.write_abs(sb.global_config, "[test]\n\tkey = global\n")
        sb.write_abs(sb.system_config, "[test]\n\tkey = system\n")
        snap = sb.dispatch()
        body = snap["snapshot"]
        self.assertIs(True, body["ignore_case"])
        listed = body["config_files"]
        self.assertEqual(sorted(listed), listed)
        for name in ("config", "config.worktree"):
            self.assertIn(os.path.join(sb.common_dir if name == "config" else sb.git_dir, name), listed)
        self.assertIn(sb.global_config, listed)
        self.assertIn(sb.system_config, listed)
        self.assertEqual(set(listed) - set(body["git_binding"]["controls"]["files"]), set())
        self.assertNotIn(os.path.join(sb.common_dir, "info", "exclude"), listed)

    def test_ignore_case_is_false_when_the_setting_is_unset(self):
        sb = self.make_sandbox()
        self.assertIs(False, sb.dispatch()["snapshot"]["ignore_case"])

    def edited_document(self, sb, snap, change):
        """The snapshot document with `change(body)` applied and the old digest
        kept; the written-artifacts document is the one of the original."""
        body = json.loads(json.dumps(snap["snapshot"]))
        change(body)
        with open(os.path.join(sb.out, "snapshot.json"), "w", encoding="utf-8") as handle:
            json.dump({"snapshot": body, "snapshot_digest": snap["snapshot_digest"]}, handle)

    def test_editing_ignore_case_without_the_digest_is_exit_2(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        self.edited_document(sb, snap, lambda body: body.update(ignore_case=True))
        self.assertExit2(sb.compare(snap, []))

    def test_editing_the_classification_without_the_digest_is_exit_2(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        self.edited_document(sb, snap, lambda body: body.update(config_files=[]))
        self.assertExit2(sb.compare(snap, []))

    def test_a_document_without_ignore_case_is_an_input_error(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        new = self.rewritten_snapshot(sb, snap, lambda body: body.pop("ignore_case"))
        result = sb.compare(new, [])
        self.assertExit2(result)
        self.assertIn("ignore_case", result.err)

    def test_a_document_without_the_classification_is_an_input_error(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        new = self.rewritten_snapshot(sb, snap, lambda body: body.pop("config_files"))
        result = sb.compare(new, [])
        self.assertExit2(result)
        self.assertIn("config_files", result.err)

    def test_a_malformed_record_is_an_input_error(self):
        for label, member, change in (
            ("ignore_case not a boolean", "ignore_case", lambda body: body.update(ignore_case="false")),
            ("config_files not a list", "config_files", lambda body: body.update(config_files="x")),
            ("config_files holds a non-string", "config_files", lambda body: body.update(config_files=[1])),
        ):
            with self.subTest(label):
                sb = self.make_sandbox()
                snap = sb.dispatch()
                new = self.rewritten_snapshot(sb, snap, change)
                result = sb.compare(new, [])
                self.assertExit2(result)
                self.assertIn(member, result.err)

    def test_a_rewritten_document_with_both_records_is_read(self):
        # The control for the input-error tests above: the same rewrite with
        # the digest recomputed and the records kept is read.
        sb = self.make_sandbox()
        snap = sb.dispatch()
        new = self.rewritten_snapshot(sb, snap, lambda body: None)
        self.assertEqual(0, sb.compare(new, []).code)

    def test_a_consistent_edit_of_the_classification_is_exit_2(self):
        # Dropping a configuration file from the classification (with the
        # digest recomputed) makes the classification differ from the one the
        # worktree reports now.
        sb = self.make_sandbox()
        snap = sb.dispatch()
        new = self.rewritten_snapshot(
            sb, snap, lambda body: body.update(config_files=body["config_files"][:-1])
        )
        result = sb.compare(new, [])
        self.assertExit2(result)
        self.assertIn("binding changed", result.err)


class TestBindingIsJudgedBeforeAnyChangeIsRead(BindingCase):
    """AC-3: in a binding exit-2 case `compare` hashes no worktree path and
    reads no change."""

    ALLOWED = {"config", "rev-parse", "for-each-ref"}

    def run_in_process(self, sb, argv):
        module = base.load_script_module()
        calls = []
        real = module.run_git

        def recording(root, args, stdin=None, **kwargs):
            calls.append(list(args))
            return real(root, args, stdin, **kwargs)

        stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with mock.patch.object(module, "run_git", recording), \
                mock.patch.dict(os.environ, sb.env(), clear=True), \
                mock.patch.object(sys, "stdout", stdout), \
                mock.patch.object(sys, "stderr", stderr):
            code = module.main(argv)
        stdout.flush()
        return code, calls, stdout.buffer.getvalue()

    def check(self, mutate):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("README.md")], ROOTS)
        sb.write("README.md", "worker\n")
        sb.write(NEW_PATH, "new\n")
        mutate(sb)
        code, calls, out = self.run_in_process(
            sb, sb.compare_argv(snap, ["README.md", NEW_PATH])
        )
        self.assertEqual(2, code)
        self.assertEqual(b"", out)
        self.assertEqual([], [a for a in calls if a[0] == "hash-object"])
        self.assertEqual(set(), {a[0] for a in calls} - self.ALLOWED, calls)

    def test_a_hook_added(self):
        self.check(lambda sb: self.write_hook(os.path.join(sb.hooks_dir(), "post-commit")))

    def test_configuration_content_with_a_changed_exclude_file(self):
        def mutate(sb):
            sb.git_main("config", "test.key", "changed")
            sb.append_abs(os.path.join(sb.common_dir, "info", "exclude"), "*.log\n")

        self.check(mutate)

    def test_ignorecase_toggled(self):
        self.check(lambda sb: sb.git_main("config", "core.ignorecase", "true"))

    def test_a_tolerated_change_still_reads_the_changes(self):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("README.md")], ROOTS)
        sb.write("README.md", "worker\n")
        sb.git_main("config", "test.key", "changed")
        code, calls, out = self.run_in_process(sb, sb.compare_argv(snap, ["README.md"]))
        self.assertEqual(0, code)
        self.assertEqual(
            ["README.md"],
            [p for a in calls if a[0] == "hash-object" for p in a[a.index("--") + 1:]],
        )


# ---------------------------------------------------------------- AC-4 ----


class TestBindingChangedMember(BindingCase):
    """AC-4 (TS-4): every exit 0 and exit 1 output carries `binding_changed`;
    it is false when the binding has no difference."""

    def test_exit_0_with_nothing_changed(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        result = sb.compare(snap, [])
        self.assertEqual(0, result.code)
        self.assertIs(False, result.out["binding_changed"])
        self.assertEqual(MEMBERS, set(result.out))

    def test_exit_0_with_a_permitted_change(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        sb.write("README.md", "changed\n")
        result = sb.compare(snap, ["README.md"])
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertIs(False, result.out["binding_changed"])
        self.assertEqual(MEMBERS, set(result.out))

    def test_exit_1_with_a_violation(self):
        sb = self.make_sandbox()
        snap = sb.dispatch([T("README.md", "preserve")])
        sb.write("README.md", "changed\n")
        result = sb.compare(snap, ["README.md"])
        self.assertEqual(1, result.code, (result.out, result.err))
        self.assertIs(False, result.out["binding_changed"])
        self.assertEqual(MEMBERS, set(result.out))

    def test_member_order(self):
        sb = self.make_sandbox()
        snap = sb.dispatch()
        result = sb.compare(snap, [])
        self.assertEqual(
            ["ok", "head_moved", "binding_changed", "violations", "change_set", "rollback"],
            list(result.out),
        )

    def test_the_marker_is_a_double_quoted_literal_in_the_source(self):
        self.assertIn('"binding_changed"', base.SCRIPT.read_text(encoding="utf-8"))

    def test_the_same_configuration_content_is_no_change(self):
        # A configuration file rewritten with the same bytes is no difference.
        sb = self.make_sandbox()
        snap = sb.dispatch()
        with open(sb.system_config, "rb") as handle:
            data = handle.read()
        sb.write_abs(sb.system_config, data)
        result = sb.compare(snap, [])
        self.assertEqual(0, result.code)
        self.assertIs(False, result.out["binding_changed"])


# ---------------------------------------------------------------- AC-5 ----


class TestReadOnly(BindingCase):
    """AC-5 (NFR3): a tolerated change is left as it is, and nothing else
    changes."""

    def test_the_run_changes_nothing_and_the_configuration_stays_changed(self):
        sb = self.make_sandbox()
        sb.flag("src/app.py", "assume-unchanged")
        snap = sb.dispatch([T("README.md")], ROOTS)
        sb.git_main("config", "branch.topic.description", "added")
        sb.write("README.md", "worker\n")
        sb.write(NEW_PATH, "new\n")
        sb.stale_stat_info()
        config_before = {}
        for path in (os.path.join(sb.common_dir, "config"), sb.global_config, sb.system_config):
            with open(path, "rb") as handle:
                config_before[path] = handle.read()
        before = base.capture_state(sb)
        result = sb.compare(snap, ["README.md", NEW_PATH])
        self.assertTolerated(result)
        self.assertEqual(before, base.capture_state(sb))
        for path, data in config_before.items():
            with open(path, "rb") as handle:
                self.assertEqual(data, handle.read(), path)
        self.assertEqual(
            "added", sb.git_main("config", "--get", "branch.topic.description").strip()
        )


# ---------------------------------------------------------------- AC-7 ----


class TestModuleDocstring(unittest.TestCase):
    """AC-7: the module docstring states the two new snapshot records, the
    `binding_changed` member and what still exits 2."""

    @classmethod
    def docstring(cls):
        return " ".join((base.load_script_module().__doc__ or "").split())

    def test_the_snapshot_records_are_listed(self):
        doc = self.docstring()
        self.assertIn("ignore_case ", doc)
        self.assertIn("config_files ", doc)
        self.assertIn("`core.ignorecase`", doc)

    def test_the_member_is_defined(self):
        doc = self.docstring()
        self.assertIn("binding_changed ", doc)
        self.assertIn("`binding_changed` true", doc)

    def test_the_exit_2_list_names_what_still_exits_2(self):
        doc = self.docstring()
        start = doc.index("Binding judgment.")
        paragraph = doc[start : doc.index("Exit 0 (no violation) or 1", start)]
        for phrase in (
            "hooks directory",
            "owner-execute bit",
            "replace refs",
            "set of control-file paths",
            "config_files",
            "core.ignorecase",
            "HEAD points at another reference",
            "appeared or vanished",
        ):
            self.assertIn(phrase, paragraph)



# ------------------------------- foreign-branch-tracking-config/task0001 ----
# Appended tracking sections of other branches are no difference of the binding.


def section(name, remote="origin", merge=None):
    merge = "refs/heads/" + name if merge is None else merge
    return f'[branch "{name}"]\n\tremote = {remote}\n\tmerge = {merge}\n'


class TrackingCase(BindingCase):
    SECRET_URL = "https://user:s3cretTOKEN@example.invalid/repo.git"

    def common_config(self, sb):
        return os.path.join(sb.common_dir, "config")

    def add_origin(self, sb):
        bare = os.path.join(sb.base, "origin.git")
        sb.git_in(sb.base, "init", "-q", "--bare", bare)
        sb.git_main("remote", "add", "origin", bare)

    def push_tracking(self, sb, *branches):
        for branch in branches:
            sb.git_main("branch", branch)
            sb.git_main("push", "-q", "-u", "origin", branch)

    def append(self, sb, text):
        sb.append_abs(self.common_config(sb), text)

    def binding_after(self, mutate, setup=None):
        """compare's outcome when `mutate` runs between snapshot and compare
        in a sandbox that has the remote `origin`."""
        sb = self.make_sandbox()
        self.add_origin(sb)
        if setup is not None:
            setup(sb)
        snap = sb.dispatch()
        mutate(sb)
        return sb.compare(snap, [])

    def check_binding_changed(self, cases):
        for label, setup, mutate in cases:
            with self.subTest(label):
                result = self.binding_after(mutate, setup)
                self.assertEqual(0, result.code, (result.out, result.err))
                self.assertIs(True, result.out["binding_changed"], result.out)


class TestAppendedTrackingIsTolerated(TrackingCase):
    """AC-1 (TS-1, TS-2): tracking sections a real push of another branch
    appended are no binding difference; the other members are those of the same
    worker change without the push."""

    def outputs_with_and_without(self, branches):
        results = []
        for pushed in (True, False):
            sb = self.make_sandbox()
            self.add_origin(sb)
            snap = sb.dispatch([T("README.md")], ROOTS)
            if pushed:
                self.push_tracking(sb, *branches)
            sb.write("README.md", "worker\n")
            sb.write("src/app.py", "undeclared\n")
            results.append(sb.compare(snap, ["README.md"]))
        return results

    def check_tolerated(self, branches):
        pushed, plain = self.outputs_with_and_without(branches)
        self.assertEqual(1, pushed.code, (pushed.out, pushed.err))
        self.assertIs(False, pushed.out["binding_changed"], pushed.out)
        self.assertEqual(plain.out, pushed.out)
        self.assertEqual(["src/app.py"], [v["path"] for v in pushed.out["violations"]])

    def test_ts1_a_push_of_one_other_branch(self):
        self.check_tolerated(["other"])

    def test_ts2_pushes_of_two_other_branches(self):
        self.check_tolerated(["other", "team/second-topic"])

    def test_a_push_of_a_non_ascii_branch_name(self):
        self.check_tolerated(["topic-\u00e9"])

    def test_a_clean_worktree_exits_0(self):
        result = self.binding_after(lambda sb: self.push_tracking(sb, "other"))
        self.assertEqual(0, result.code, (result.out, result.err))
        self.assertIs(False, result.out["binding_changed"], result.out)


class TestOtherChangesStayDetected(TrackingCase):
    """AC-2 (TS-3, TS-4, TS-6, TS-7): every other configuration change keeps
    `binding_changed` true."""

    def test_ts3_the_branch_of_head_or_a_detached_head(self):
        self.check_binding_changed(
            (
                ("branch of HEAD", None, lambda sb: self.append(sb, section("feature"))),
                (
                    "detached HEAD",
                    lambda sb: sb.git("switch", "-q", "--detach"),
                    lambda sb: self.append(sb, section("other")),
                ),
            )
        )

    def test_ts4_an_addition_in_another_form(self):
        good = section("other")
        head = '[branch "other"]\n'
        remote = "\tremote = origin\n"
        merge = "\tmerge = refs/heads/other\n"
        forms = (
            ("lone remote", head + remote),
            ("lone merge", head + merge),
            ("duplicate remote", head + remote + remote + merge),
            ("duplicate merge", head + remote + merge + merge),
            ("another key", good + "\tpushRemote = origin\n"),
            ("comment after", good + "# note\n"),
            ("comment before", "# note\n" + good),
            ("trailing comment", head + "\tremote = origin # note\n" + merge),
            ("blank line", "\n" + good),
            ("quoted value", head + '\tremote = "origin"\n' + merge),
            ("escaped name", '[branch "ot\\her"]\n' + remote + merge),
            ("carriage returns", good.replace("\n", "\r\n")),
            ("trailing space", head + "\tremote = origin \n" + merge),
            ("merge before remote", head + merge + remote),
            ("no final line break", good[:-1]),
            ("same branch twice", good + good),
            ("another section", good + "[alias]\n\tx = !true\n"),
        )
        self.check_binding_changed(
            [(label, None, lambda sb, text=text: self.append(sb, text)) for label, text in forms]
        )

    def test_ts6_a_changed_or_removed_entry_or_a_mixed_edit(self):
        def tracked(sb):
            self.append(sb, section("old"))

        def rewrite(before, after):
            def mutate(sb):
                with open(self.common_config(sb), "rb") as handle:
                    data = handle.read()
                self.assertIn(before, data)
                sb.write_abs(self.common_config(sb), data.replace(before, after))

            return mutate

        def then_append(mutate):
            def both(sb):
                mutate(sb)
                self.append(sb, section("other"))

            return both

        changed = rewrite(b"merge = refs/heads/old", b"merge = refs/heads/new")
        removed = rewrite(section("old").encode(), b"")
        self.check_binding_changed(
            (
                ("changed entry", tracked, changed),
                ("removed entry", tracked, removed),
                ("changed entry and addition", tracked, then_append(changed)),
                ("removed entry and addition", tracked, then_append(removed)),
                (
                    "another edit and addition",
                    None,
                    then_append(lambda sb: sb.git_main("config", "test.key", "v")),
                ),
                (
                    "same-length edit of the recorded part",
                    lambda sb: sb.git_main("config", "test.key", "aaaa"),
                    then_append(rewrite(b"key = aaaa", b"key = bbbb")),
                ),
                (
                    "recorded content without a final line break",
                    lambda sb: self.append(sb, "[test]\n\tkey = v"),
                    lambda sb: self.append(sb, section("other")),
                ),
            )
        )

    def test_ts6_a_branch_that_already_has_a_tracking_entry(self):
        def add(sb):
            self.append(sb, section("other"))

        def global_entry(key, value):
            return lambda sb: sb.write_abs(
                sb.global_config, f'[branch "other"]\n\t{key} = {value}\n'
            )

        self.check_binding_changed(
            (
                ("common configuration", add, add),
                ("global remote", global_entry("remote", "origin"), add),
                ("global merge", global_entry("merge", "refs/heads/other"), add),
            )
        )

    def test_ts7_another_configuration_file(self):
        def append_to(path_of):
            return lambda sb: sb.append_abs(path_of(sb), section("other"))

        def both(path_of):
            def mutate(sb):
                self.append(sb, section("other"))
                sb.append_abs(path_of(sb), "[test]\n\tkey = v\n")

            return mutate

        def global_file(sb):
            return sb.global_config

        def per_worktree(sb):
            return os.path.join(sb.git_dir, "config.worktree")

        def with_per_worktree(sb):
            sb.git("config", "--worktree", "test.wt", "value")

        def with_global(sb):
            # An empty file is no configuration file of the worktree yet.
            sb.write_abs(sb.global_config, "[test]\n\tkey = global\n")

        self.check_binding_changed(
            (
                ("global", with_global, append_to(global_file)),
                ("per-worktree", with_per_worktree, append_to(per_worktree)),
                ("common and global", with_global, both(global_file)),
                ("common and per-worktree", with_per_worktree, both(per_worktree)),
            )
        )

    def test_a_symlinked_common_configuration_tolerates_nothing(self):
        def setup(sb):
            target = os.path.join(sb.base, "real-common.gitconfig")
            os.rename(self.common_config(sb), target)
            os.symlink(target, self.common_config(sb))

        self.check_binding_changed(
            (("symlink", setup, lambda sb: self.append(sb, section("other"))),)
        )


class TestAddedValuesAreRestricted(TrackingCase):
    """AC-3 (TS-5, TM-1): the remote is the name of a remote with a url and the
    merge names the same branch."""

    def test_ts5_remote_and_merge_values(self):
        def empty_url(sb):
            self.append(sb, '[remote "empty"]\n\turl =\n')

        def dot_url(sb):
            self.append(sb, '[remote "."]\n\turl = /nowhere\n')

        cases = (
            ("URL", None, {"remote": "https://example.invalid/r.git"}),
            ("command transport", None, {"remote": "ext::sh -c true"}),
            ("dot", None, {"remote": "."}),
            ("dot with a url", dot_url, {"remote": "."}),
            ("unknown name", None, {"remote": "nowhere"}),
            ("name with an empty url", empty_url, {"remote": "empty"}),
            ("another branch", None, {"merge": "refs/heads/main"}),
            ("another namespace", None, {"merge": "refs/tags/other"}),
            ("short name", None, {"merge": "other"}),
        )
        self.check_binding_changed(
            [
                (label, setup, lambda sb, v=values: self.append(sb, section("other", **v)))
                for label, setup, values in cases
            ]
        )


class TestAdditionKeepsExit2(TrackingCase):
    """AC-4 (TS-8): the addition never lowers an exit 2."""

    def test_ts8_addition_together_with_an_exit_2_difference(self):
        for label, mutate in (
            ("hooks path", lambda sb: sb.git_main("config", "core.hooksPath", self.alt_hooks(sb))),
            ("core.ignorecase", lambda sb: sb.git_main("config", "core.ignorecase", "true")),
            ("HEAD reference", lambda sb: sb.git("switch", "-q", "--detach")),
        ):
            with self.subTest(label):

                def both(sb, mutate=mutate):
                    self.push_tracking(sb, "other")
                    mutate(sb)

                self.assertExit2(self.binding_after(both))


class TestCommonConfigRecord(TrackingCase):
    """AC-5 (TS-9, TM-2): the snapshot records the path and the byte length of
    the common configuration file and no value of it."""

    def test_ts9_the_record_holds_path_and_length(self):
        sb = self.make_sandbox()
        sb.git_main("remote", "add", "origin", self.SECRET_URL)
        sb.git_main("config", "test.key", "distinctive-config-value")
        snap = sb.dispatch()
        path = self.common_config(sb)
        self.assertEqual(
            {"path": path, "length": os.path.getsize(path)},
            snap["snapshot"].get("common_config"),
        )
        document = json.dumps(snap)
        for value in (self.SECRET_URL, "s3cretTOKEN", "distinctive-config-value"):
            self.assertNotIn(value, document)

    def test_a_symlinked_common_configuration_has_no_length(self):
        sb = self.make_sandbox()
        path = self.common_config(sb)
        target = os.path.join(sb.base, "real-common.gitconfig")
        os.rename(path, target)
        os.symlink(target, path)
        self.assertEqual(
            {"path": path, "length": None}, sb.dispatch()["snapshot"].get("common_config")
        )

    def test_a_document_without_or_with_a_malformed_record_is_exit_2(self):
        def with_record(**members):
            return lambda body: body["common_config"].update(members)

        for label, change in (
            ("missing", lambda body: body.pop("common_config")),
            ("not an object", lambda body: body.update(common_config="x")),
            ("no path", lambda body: body["common_config"].pop("path")),
            ("path not a string", with_record(path=1)),
            ("no length", lambda body: body["common_config"].pop("length")),
            ("length not an integer", with_record(length="1")),
            ("length a boolean", with_record(length=True)),
            ("negative length", with_record(length=-1)),
            ("another member", with_record(value="x")),
        ):
            with self.subTest(label):
                sb = self.make_sandbox()
                snap = sb.dispatch()
                new = self.rewritten_snapshot(sb, snap, change)
                result = sb.compare(new, [])
                self.assertExit2(result)
                self.assertIn("common_config", result.err)


class TestTrackingContract(TrackingCase):
    """AC-6 (TS-10, TS-11): the docstring states the record and the tolerated
    addition; snapshot and compare change nothing."""

    def test_ts10_the_docstring_states_the_record_and_the_addition(self):
        doc = TestModuleDocstring.docstring()
        self.assertIn("common_config ", doc)
        self.assertIn("Tolerated addition.", doc)

    def test_ts11_snapshot_and_compare_write_nothing(self):
        sb = self.make_sandbox()
        self.add_origin(sb)

        def read_configs():
            contents = {}
            for path in (self.common_config(sb), sb.global_config, sb.system_config):
                with open(path, "rb") as handle:
                    contents[path] = handle.read()
            return contents

        before, configs = base.capture_state(sb), read_configs()
        snap = sb.dispatch()
        self.assertEqual(before, base.capture_state(sb))
        self.assertEqual(configs, read_configs())
        self.push_tracking(sb, "other")
        sb.stale_stat_info()
        before, configs = base.capture_state(sb), read_configs()
        result = sb.compare(snap, [])
        self.assertIs(False, result.out["binding_changed"], (result.out, result.err))
        self.assertEqual(before, base.capture_state(sb))
        self.assertEqual(configs, read_configs())

if __name__ == "__main__":
    unittest.main()
