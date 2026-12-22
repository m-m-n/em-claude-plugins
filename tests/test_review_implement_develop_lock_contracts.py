"""Tests for task0007: protocol contracts -- lock-aware fix commits,
wake-phase refresh, bootstrap resume.

Covers task0007 Acceptance Criteria
(feature-docs/integration-worktree-orchestration/tasks/task0007.md):

- AC-1: review-phase.md's develop-driven fix-commit instruction holds the
  shared lock across staging + commit; no bare integration-worktree commit
  remains anywhere in the document.
- AC-2: implement-phase.md's wake phase orders refresh -> read/edit ->
  commit, and defines the bounded exit-4 recovery loop (refresh, re-apply,
  retry once, then stop with report).
- AC-3: SKILL.md Step A defines the branch-without-workflow.yaml state with
  a deterministic route back into create-spec, and its shell templates
  reference the project root via a captured shell variable (no literal
  {project_root} inside command text).
- AC-4: Grep audit -- none of the three documents contains an
  integration-ref-advancing command outside the shared-lock discipline.

This is a documentation task (Test Notes: "verification by
inspection/grep, M-1-style audit"), so these are structural/textual checks
over the protocol markdown, following the pattern established by
tests/test_planner_designer_worktree_docs.py (task0005).
"""

import re
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
REVIEW_PHASE_PATH = PLUGIN_ROOT / "references" / "review-phase.md"
IMPLEMENT_PHASE_PATH = PLUGIN_ROOT / "references" / "implement-phase.md"
SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"


def _read(path):
    return path.read_text(encoding="utf-8")


def _bare_git_commit_or_add_lines(text):
    """Lines that are actual shell invocations (start with `git`, ignoring
    markdown backticks/indentation) touching `commit` or `add -A` -- as
    opposed to prose that merely mentions "git commit" inside a sentence."""
    out = []
    for line in text.splitlines():
        stripped = line.strip().strip("`")
        if re.match(r"^git\s", stripped) and re.search(r"\b(commit\b|add -A\b)", stripped):
            out.append(line.strip())
    return out


class TestReviewPhaseFixCommitHoldsSharedLock(unittest.TestCase):
    """AC-1: the develop-driven fix-commit acquires the shared flock across
    staging + commit; no bare integration-worktree commit remains anywhere
    in review-phase.md."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(REVIEW_PHASE_PATH)

    def test_fix_commit_block_acquires_shared_lock_file(self):
        self.assertIn("em-workflow-merge.lock", self.text)
        self.assertIn("flock 9", self.text)

    def test_lock_acquired_before_staging_and_commit(self):
        text = self.text
        lock_idx = text.index("flock 9")
        add_idx = text.index(
            'git -C "$PROJECT_ROOT" add -A -- "${authorized_files[@]}" || exit 1'
        )
        commit_idx = text.index(
            'git -C "$PROJECT_ROOT" commit -m "fix({feature}): review round '
            '{round} loop {N}" || exit 1'
        )
        self.assertLess(lock_idx, add_idx, "staging must happen AFTER acquiring the lock")
        self.assertLess(add_idx, commit_idx, "commit must happen after staging")

    def test_no_bare_commit_banner_present(self):
        self.assertIn(
            "No bare `git add`/`git commit` against the integration worktree "
            "runs outside",
            self.text,
        )

    def test_only_the_locked_add_and_commit_lines_exist(self):
        lines = _bare_git_commit_or_add_lines(self.text)
        allowed = {
            'git -C "$PROJECT_ROOT" add -A -- "${authorized_files[@]}" || exit 1',
            'git -C "$PROJECT_ROOT" commit -m "fix({feature}): review round '
            '{round} loop {N}" || exit 1',
        }
        self.assertEqual(set(lines), allowed)


class TestImplementPhaseWakePhaseOrdering(unittest.TestCase):
    """AC-2: wake phase orders refresh -> read/edit -> commit, and defines
    the bounded exit-4 recovery loop."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(IMPLEMENT_PHASE_PATH)
        i1 = cls.text.index("### I.2.b: Wake phase")
        i2 = cls.text.index("### I.2.c: Failed handling")
        cls.wake_phase_section = cls.text[i1:i2]

    def test_wake_phase_refresh_precedes_workflow_yaml_edit_and_commit(self):
        # workflow-transition-script/task0003: the refresh, the write and the
        # commit are the `wake` op's, stated in that order by step 2's
        # sentence, which precedes the step that builds the op's input.
        section = re.sub(r"\s+", " ", self.wake_phase_section)
        refresh_idx = section.index("refreshes the integration worktree")
        edit_idx = section.index("makes step 3's write on the tree just refreshed")
        commit_idx = section.index(
            "and commits it as `docs({feature}): implement wake phase reconcile`"
        )
        step3_idx = section.index("Update workflow.yaml, then commit")
        self.assertLess(refresh_idx, edit_idx, "refresh must precede the workflow.yaml edit")
        self.assertLess(edit_idx, commit_idx, "the edit must precede its commit")
        self.assertLess(commit_idx, step3_idx)

    def test_exit4_recovery_loop_is_bounded(self):
        text = self.text
        self.assertIn("exit-4 recovery", text)
        self.assertIn("retry `commit-docs.sh` once", text)
        self.assertIn("second exit 4", text)
        self.assertIn("stops the phase", text)

    def test_step_i1_commit_references_exit4_recovery(self):
        # workflow-transition-script/task0003: the commit is the `start`
        # op's; the captured tip is stated as the third argument.
        text = re.sub(r"\s+", " ", self.text)
        self.assertIn(
            "`docs({feature}): implement phase start`, with the captured "
            "tip as the third argument of `commit-docs.sh` (the "
            "`expected_base_tip`; exit-4 recovery: Branch & Worktree Model "
            "above)",
            text,
        )

    def test_wake_phase_commit_references_exit4_recovery(self):
        section = re.sub(r"\s+", " ", self.wake_phase_section)
        self.assertIn(
            "`docs({feature}): implement wake phase reconcile`, with the "
            "captured tip as the third argument of `commit-docs.sh`",
            section,
        )
        self.assertIn(
            "(exit-4 recovery: Branch & Worktree",
            section,
        )


class TestSkillStepAFeatureResolutionAndBootstrapStates(unittest.TestCase):
    """AC-3: SKILL.md Step A defines the branch-without-workflow.yaml state
    with a deterministic route back into create-spec, and its shell
    templates reference the project root via a captured shell variable (no
    literal {project_root} inside command text).

    Also guards (commit b68221d): Step A's old 0/1/N-hit branch-enumeration
    bootstrap states were replaced with explicit feature-name resolution --
    a path argument is the only resume route, and its absence always means
    a new feature with no enumeration or guessing over existing branches."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        step_a_start = cls.text.index("## Step A: feature")
        step_a5_start = cls.text.index("## Step A.5:")
        cls.step_a_section = cls.text[step_a_start:step_a5_start]

    def test_project_root_captured_as_shell_variable(self):
        self.assertIn(
            'PROJECT_ROOT="$(git rev-parse --show-toplevel)"', self.step_a_section
        )

    def test_worktree_add_commands_use_captured_variable_not_literal_project_root(self):
        worktree_add_lines = [
            line
            for line in self.step_a_section.splitlines()
            if "git worktree add" in line
        ]
        self.assertTrue(
            worktree_add_lines, "expected at least one git worktree add template"
        )
        for line in worktree_add_lines:
            self.assertNotIn("{project_root}", line)
            self.assertIn("$PROJECT_ROOT", line)

    def test_branch_without_workflow_yaml_state_routes_to_create_spec(self):
        # task0012 replaced the old create-spec agent reference
        # (agents/requirements-spec-creator.md, deleted by task0013) with
        # the new create-spec phase protocol document -- the existing
        # branch detection/reuse logic this test guards now lives there.
        section = self.step_a_section
        self.assertIn("feature-docs/{feature}/workflow.yaml", section)
        self.assertIn("create-spec フェーズへ直接", section)
        self.assertIn("references/phases/create-spec-phase.md", section)

    def test_explicit_feature_name_resolution_replaces_branch_enumeration(self):
        # commit b68221d replaced Step A's old 0/1/N-hit branch-enumeration
        # bootstrap states with explicit feature-name resolution: a path
        # argument is the only resume route, and its absence always means a
        # new feature -- existing branches are never enumerated or guessed
        # from. This test guards the behaviour that took the old wording's
        # place, not the withdrawn enumeration itself.
        section = self.step_a_section
        # (a) branch + workflow.yaml -> resume Step B (unchanged)
        self.assertIn("Step A.5 → Step B へ進む", section)
        # (b) branch without workflow.yaml -> resume the incomplete
        # create-spec (unchanged)
        self.assertIn("中断された状態", section)
        # (c) a path argument is the only route to resuming an existing
        # feature; its absence always resolves to a new feature, with no
        # enumeration or guessing over existing branches
        self.assertIn("既存 feature の再開はこの経路のみ", section)
        self.assertIn("パス引数が無ければ **新規 feature**", section)
        self.assertIn("既存ブランチの列挙・推測は", section)


class TestNoIntegrationRefAdvanceOutsideSharedLock(unittest.TestCase):
    """AC-4: grep audit -- none of the three documents contains an
    integration-ref-advancing command outside the shared-lock discipline."""

    def test_review_phase_bare_commits_confined_to_locked_block(self):
        text = _read(REVIEW_PHASE_PATH)
        lines = _bare_git_commit_or_add_lines(text)
        allowed = {
            'git -C "$PROJECT_ROOT" add -A -- "${authorized_files[@]}" || exit 1',
            'git -C "$PROJECT_ROOT" commit -m "fix({feature}): review round '
            '{round} loop {N}" || exit 1',
        }
        for line in lines:
            self.assertIn(
                line, allowed, f"unexpected unlocked git commit/add line: {line!r}"
            )

    def test_implement_phase_has_no_raw_git_commit_or_add(self):
        text = _read(IMPLEMENT_PHASE_PATH)
        lines = _bare_git_commit_or_add_lines(text)
        self.assertEqual(lines, [], f"unexpected raw git commit/add lines: {lines}")

    def test_skill_has_no_raw_git_commit_or_add(self):
        text = _read(SKILL_PATH)
        lines = _bare_git_commit_or_add_lines(text)
        self.assertEqual(lines, [], f"unexpected raw git commit/add lines: {lines}")


class TestValidationDetectsRegressions(unittest.TestCase):
    """Proof that the checks above fail meaningfully, per the tdd-testing
    discipline (a test that can never fail is not a test)."""

    def test_bare_commit_line_matcher_flags_an_unlocked_commit(self):
        sample = 'git -C {project_root} add -A -- foo && git -C {project_root} commit -m "x"'
        lines = _bare_git_commit_or_add_lines(sample)
        self.assertTrue(lines)

    def test_bare_commit_line_matcher_ignores_prose_mentioning_commit(self):
        sample = "No bare `git add`/`git commit` against the integration worktree runs outside"
        lines = _bare_git_commit_or_add_lines(sample)
        self.assertEqual(lines, [])


if __name__ == "__main__":
    unittest.main()
