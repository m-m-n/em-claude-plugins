"""Document tests for worker-scope-verify-script/task0003 (TS-16, create-spec
part): the "Scope verification" section of
`em-workflow/references/phases/create-spec-phase.md` tells the orchestrator
to run `scripts/scope-verify.py` (snapshot before, compare after every
dispatch) and keeps only what the orchestrator itself does with the results,
and the Validation layers table of
`em-workflow/references/contracts/worker-envelope.md` shows the new owner
split.

Covers task0003's Acceptance Criteria
(feature-docs/worker-scope-verify-script/tasks/task0003.md):

- AC-1: the precondition, the snapshot call and its exit codes, and the
  `Pre-dispatch verification` that follows the snapshot.
- AC-2: the five numbered post-dispatch steps in order, `compare` against the
  pinned SHA, `head_moved`, the Stale handling reset literal, the closing
  paragraph, and the absence of the git command strings the script now owns.
- AC-3 (TM-1): violation removal stays with the orchestrator, driven by the
  `removal` values.
- AC-4 (TM-5): the snapshot document and `snapshot_digest`, the post-return
  document written after the return, and the `compare` exit 2 stop.
- AC-5: the Exclusivity subsection is byte-identical to the base revision,
  the H2 heading list is unchanged, and the audit statement is kept.
- AC-6: the Validation layers table of worker-envelope.md and Rule R1's
  byte-identity.

Later change (worker-scope-verify-script/task0020): the Stale handling step
syncs through `scripts/integration-refresh.py` (the Artifact-commit exit-4
recovery of `references/phase-state.md`) instead of its reset literal, so
`test_step_5_keeps_the_integration_branch_reset_literal` now pins the refresh
script and the absence of the literal; the re-dispatch bullets are unchanged.
`tests/test_scope_verify_rollback_docs.py` pins the rest of that handling.

Method: slice the documents by heading and by the bold label of a numbered
step, whitespace-normalize, and assert presence or absence of tokens and
phrases. The module reads only the two documents and never reads the
scripts. The byte-identity pins are sha256 values computed from the base
revision before the documents were edited. Every absence matcher has a
forged-text case showing it fires. Standard library only.
"""

import hashlib
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
CREATE_SPEC_PATH = PLUGIN_ROOT / "references" / "phases" / "create-spec-phase.md"
ENVELOPE_PATH = PLUGIN_ROOT / "references" / "contracts" / "worker-envelope.md"

SCOPE_HEADING = "Scope verification"
EXCLUSIVITY_H3 = "Exclusivity assumption (normative)"
CONTAINMENT_H3 = "Pre-dispatch containment validation"
PRECONDITION_H3_PREFIX = "Precondition"
SNAPSHOT_H3 = "Pre-dispatch snapshot"
POST_DISPATCH_H3 = "Post-dispatch comparison (in this order)"

# sha256 of the base revision's text (computed before the documents were
# edited): the Exclusivity subsection from its heading through the line
# before the next H3, and Rule R1 from its H2 heading through the line before
# "## Validation layers".
EXCLUSIVITY_SUBSECTION_SHA256 = (
    "6895df7a3a4792bc237121a316c6a92cb194af5283a6c04f04bef79ec96f03aa"
)
RULE_R1_SHA256 = "03448f7c204e6104268bda6205ee4212af62350ed2d8a775cc000b6aebcf7011"

# The H2 headings of create-spec-phase.md at the base revision, in order.
CREATE_SPEC_H2_TITLES = [
    "1. Purpose and ownership",
    "2. Inputs and preconditions",
    "3. Bootstrap and durable-state boundary",
    "4. Reconcile on entry",
    "5. Analyst dispatch loop",
    "6. Question normalization",
    "7. Interactive answer handling",
    "8. Batch answer handling",
    "9. Spec writer dispatch",
    "10. Artifact validation",
    "11. workflow.yaml construction",
    "11a. Design-system determination",
    "12. Command approval gate",
    "13. Completion",
    "Termination conditions",
    "Loop-stop conditions (progress fingerprint)",
    "Scope verification",
    "Gate option vocabulary",
]

STEP_LABELS = (
    "Compute the worker's change set",
    "Judge permitted scope",
    "Remove any violation",
    "Evaluate whether HEAD moved",
    "Stale handling",
)

# The command strings the scripts now own (AC-2); none may appear anywhere
# in the section.
BANNED_STRINGS = (
    "git status",
    "git rev-parse",
    "git hash-object",
    "git ls-files",
    "diff-index",
)

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_STEP_RE = re.compile(r"^(\d+)\. \*\*(.+?)\*\*")


# ---------------------------------------------------------------------------
# Helpers (document slicing and matchers)
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalize: any run of whitespace becomes one space."""
    return " ".join(text.split())


def _outside_fences(text):
    """[(line_index, line)] for every line outside a fenced code block."""
    kept = []
    in_fence = False
    for idx, line in enumerate(text.splitlines()):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            kept.append((idx, line))
    return kept


def _h2_titles(text):
    return [line[3:].strip() for _i, line in _outside_fences(text) if line.startswith("## ")]


def _slice_by_heading(text, prefix, title_start, stop_prefixes):
    """The raw text of the block whose heading line starts with
    `prefix + title_start`, through the line before the next line (outside
    fences) that starts with one of `stop_prefixes`. Exactly one heading must
    match."""
    lines = text.splitlines()
    heading = prefix + title_start
    starts = [i for i, line in _outside_fences(text) if line.startswith(heading)]
    if len(starts) != 1:
        raise AssertionError(
            f"expected exactly one heading starting {heading!r}, found {len(starts)}"
        )
    start = starts[0]
    end = len(lines)
    for i, line in _outside_fences(text):
        if i > start and line.startswith(stop_prefixes):
            end = i
            break
    return "\n".join(lines[start:end]) + "\n"


def _h2(text, title):
    return _slice_by_heading(text, "## ", title, ("## ",))


def _h3(section, title_start):
    return _slice_by_heading(section, "### ", title_start, ("### ", "## "))


def _numbered_steps(subsection):
    """({label: raw step text}, closing text). A step starts at a column-0
    `N. **Label**` line and runs while the following lines are blank or
    indented; the first column-0 line that is not a step ends the list and
    starts the closing text."""
    lines = subsection.splitlines()
    steps = {}
    order = []
    current = None
    closing = []
    in_steps = False
    for line in lines:
        match = _STEP_RE.match(line)
        if match:
            in_steps = True
            current = match.group(2).rstrip(".:")
            order.append(current)
            steps[current] = [line]
            continue
        if not in_steps:
            continue
        if current is not None and (not line.strip() or line[:1].isspace()):
            steps[current].append(line)
            continue
        current = None
        closing.append(line)
    return (
        order,
        {label: "\n".join(body) for label, body in steps.items()},
        "\n".join(closing),
    )


def _bullet(text, starts_with):
    """A top-level `- ` bullet beginning with `starts_with`, through its
    indented continuation lines."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("- " + starts_with):
            collected = [line]
            for follower in lines[i + 1:]:
                if not follower.strip() or not follower[:1].isspace():
                    break
                collected.append(follower)
            return "\n".join(collected)
    raise AssertionError(f"no bullet starts with {starts_with!r}")


def _banned_in(text):
    return [s for s in BANNED_STRINGS if s in text]


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _layer_rows(envelope_text):
    """{layer_number: (name_cell, owner_cell)} of the Validation layers
    table."""
    section = _slice_by_heading(
        envelope_text, "## ", "Validation layers", ("## ",)
    )
    rows = {}
    for match in re.finditer(
        r"^\|\s*(\d+)\s*\|(.+?)\|(.+?)\|\s*$", section, re.MULTILINE
    ):
        rows[int(match.group(1))] = (match.group(2).strip(), match.group(3).strip())
    return rows, section


class _ScopeCase(unittest.TestCase):
    """Slices of the create-spec document shared by the AC classes."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CREATE_SPEC_PATH)
        cls.section = _h2(cls.text, SCOPE_HEADING)
        cls.flat = _norm(cls.section)
        cls.precondition = _h3(cls.section, PRECONDITION_H3_PREFIX)
        cls.snapshot = _h3(cls.section, SNAPSHOT_H3)
        cls.post = _h3(cls.section, POST_DISPATCH_H3)
        cls.order, cls.steps, cls.closing = _numbered_steps(cls.post)


# ---------------------------------------------------------------------------
# Matcher self-tests (each absence or shape matcher has a forged-text case)
# ---------------------------------------------------------------------------


class TestMatchersFireOnForgedText(unittest.TestCase):
    def test_banned_string_matcher_fires_on_each_command(self):
        for banned in BANNED_STRINGS:
            self.assertEqual(_banned_in(f"run `{banned} --porcelain` here"), [banned])
        self.assertEqual(_banned_in("run the script and read its result"), [])

    def test_h2_slicer_is_fence_aware(self):
        text = "## A\nbody\n```\n## not a heading\n```\n## B\nother\n"
        self.assertEqual(_h2_titles(text), ["A", "B"])
        self.assertIn("## not a heading", _h2(text, "A"))
        self.assertNotIn("other", _h2(text, "A"))

    def test_h3_slicer_stops_at_the_next_h3(self):
        text = "## S\n### One\nfirst\n### Two\nsecond\n"
        self.assertEqual(_h3(text, "One"), "### One\nfirst\n")

    def test_step_splitter_separates_steps_and_closing_paragraph(self):
        sub = (
            "### Post\n\nintro\n\n1. **Alpha** — a.\n   - nested\n"
            "2. **Beta**: b.\n\nClosing text.\n"
        )
        order, steps, closing = _numbered_steps(sub)
        self.assertEqual(order, ["Alpha", "Beta"])
        self.assertIn("nested", steps["Alpha"])
        self.assertNotIn("Closing", steps["Beta"])
        self.assertIn("Closing text.", closing)

    def test_layer_row_parser_reads_owner_cells(self):
        text = "## Validation layers\n\n| # | L | O |\n|---|---|---|\n| 1 | A | Script |\n| 7 | B | Orchestrator |\n"
        rows, _section = _layer_rows(text)
        self.assertEqual(rows, {1: ("A", "Script"), 7: ("B", "Orchestrator")})

    def test_hash_pin_changes_when_one_byte_changes(self):
        self.assertNotEqual(_sha256("abc\n"), _sha256("abd\n"))


# ---------------------------------------------------------------------------
# AC-1: the precondition, the snapshot call and Pre-dispatch verification
# ---------------------------------------------------------------------------


class TestAc1PreDispatchSnapshotCall(_ScopeCase):
    """AC-1 (FR1, FR7, TS-16)."""

    def test_the_section_names_the_scope_script_by_path(self):
        self.assertIn("`scripts/scope-verify.py`", self.flat)

    def test_precondition_has_the_write_policy_document_written_outside_the_worktree(self):
        flat = _norm(self.precondition)
        self.assertIn("write-policy document", flat)
        self.assertIn("`write_policy.targets`", flat)
        self.assertIn("`allowed_write_roots`", flat)
        self.assertIn("with its file-writing tool", flat)
        self.assertIn("outside the integration worktree", flat)

    def test_snapshot_runs_before_every_dispatch(self):
        flat = _norm(self.precondition)
        self.assertIn("Before every dispatch", flat)
        self.assertRegex(
            self.precondition,
            r'scope-verify\.py"? snapshot --worktree \S+.* --write-policy ',
        )

    def test_the_write_policy_document_precedes_the_snapshot_call(self):
        flat = _norm(self.precondition)
        self.assertLess(
            flat.index("write-policy document"), flat.index("--write-policy")
        )

    def test_exit_1_aborts_without_dispatching_and_reports_the_offending_paths(self):
        bullet = _norm(_bullet(self.precondition, "Exit `1`"))
        self.assertIn("Abort without dispatching", bullet)
        self.assertIn("report the offending paths", bullet)

    def test_exit_1_never_force_cleans(self):
        bullet = _norm(_bullet(self.precondition, "Exit `1`"))
        self.assertIn("never force-cleans", bullet)
        self.assertIn("no automatic delete", bullet)
        self.assertIn("no `reset --hard` to force cleanliness", bullet)

    def test_exit_2_aborts(self):
        bullet = _norm(_bullet(self.precondition, "Exit `2`"))
        self.assertIn("Abort without dispatching", bullet)

    def test_exit_0_continues_with_the_snapshot_document(self):
        bullet = _norm(_bullet(self.precondition, "Exit `0`"))
        self.assertIn("snapshot", bullet)

    def test_the_clean_check_is_a_fail_closed_check_at_every_dispatch(self):
        flat = _norm(self.precondition)
        self.assertIn("fail-closed check performed at every single dispatch", flat)

    def test_pre_dispatch_verification_follows_the_snapshot(self):
        flat = _norm(self.snapshot)
        self.assertIn("`references/artifact-digest.md`", flat)
        self.assertIn("`Pre-dispatch verification`", flat)
        self.assertLess(
            flat.index("snapshot document"), flat.index("`Pre-dispatch verification`")
        )

    def test_the_verification_digests_are_not_git_blob_ids(self):
        flat = _norm(self.snapshot)
        self.assertIn("not a git blob id", flat)
        self.assertIn("`Digest definition`", flat)

    def test_the_snapshot_lists_and_hashes_no_tracked_path(self):
        flat = _norm(self.snapshot)
        self.assertIn("No whole-tree working-tree-content hashing pass runs here", flat)
        self.assertIn("no whole-index blob-ID/mode listing pass runs here either", flat)

    def test_the_snapshot_records_pin_untracked_set_and_extend_only_baselines(self):
        flat = _norm(self.snapshot)
        self.assertIn("pinned HEAD SHA", flat)
        self.assertIn("untracked", flat)
        self.assertIn("`extend_only` baselines", flat)
        self.assertIn("TASK.md", flat)


# ---------------------------------------------------------------------------
# AC-2: the five post-dispatch steps
# ---------------------------------------------------------------------------


class TestAc2PostDispatchSteps(_ScopeCase):
    """AC-2 (FR2, FR6, TS-16)."""

    def test_the_five_numbered_steps_keep_their_order(self):
        self.assertEqual(self.order, list(STEP_LABELS))

    def test_the_steps_are_numbered_one_to_five(self):
        numbers = [
            int(_STEP_RE.match(line).group(1))
            for line in self.post.splitlines()
            if _STEP_RE.match(line)
        ]
        self.assertEqual(numbers, [1, 2, 3, 4, 5])

    def test_step_1_runs_compare_against_the_pinned_sha(self):
        step = _norm(self.steps["Compute the worker's change set"])
        self.assertRegex(step, r'scope-verify\.py"? compare --snapshot ')
        self.assertIn("--written-artifacts", step)
        self.assertIn("pinned HEAD SHA", step)
        self.assertIn("always, regardless of whether HEAD moved", step)

    def test_step_1_keeps_the_head_layer_out_of_the_change_set(self):
        step = _norm(self.steps["Compute the worker's change set"])
        self.assertIn("The HEAD layer is **never** part of this comparison", step)
        self.assertIn("the live, possibly-moved `HEAD` ref", step)

    def test_step_1_keeps_deletions_mode_and_kind_changes_detectable(self):
        step = _norm(self.steps["Compute the worker's change set"])
        self.assertIn(
            "deletions, mode changes, and kind changes (file ⇔ symlink ⇔ absent)",
            step,
        )

    def test_step_1_records_the_observed_state_the_recheck_compares(self):
        step = _norm(self.steps["Compute the worker's change set"])
        for kind in ("`created`", "`modified`", "`deleted`"):
            self.assertIn(kind, step)
        self.assertIn("blob identifier", step)
        self.assertIn("mode", step)

    def test_step_4_reads_head_moved(self):
        step = _norm(self.steps["Evaluate whether HEAD moved"])
        self.assertIn("`head_moved`", step)

    def test_step_5_keeps_the_integration_branch_reset_literal(self):
        # worker-scope-verify-script/task0020 (D6): the step syncs through
        # `scripts/integration-refresh.py` (the Artifact-commit exit-4
        # recovery of references/phase-state.md) instead of its reset literal;
        # the re-dispatch bullets stay.
        step = _norm(self.steps["Stale handling"])
        self.assertIn("scripts/integration-refresh.py", step)
        self.assertNotIn("reset --hard em-workflow/{feature}/integration", step)
        self.assertIn("Re-dispatch under a new `request_id`", step)
        self.assertIn("Recompute `input_digest` and `write_policy`", step)

    def test_the_closing_paragraph_is_kept(self):
        closing = _norm(self.closing)
        self.assertIn("Running step 1 before evaluating HEAD movement", closing)
        self.assertIn("never folded into the baseline of the next snapshot", closing)
        self.assertIn("never misreported as the worker's violation", closing)

    def test_the_section_contains_none_of_the_git_command_strings(self):
        self.assertEqual(_banned_in(self.section), [])

    def test_step_2_summarizes_every_rule_family(self):
        step = _norm(self.steps["Judge permitted scope"])
        self.assertIn("performed by `compare`", step)
        self.assertIn("`written_artifacts`", step)
        self.assertIn("`write_policy.targets`", step)
        self.assertIn("`allowed_write_roots`", step)
        self.assertIn("`extend_only`", step)
        self.assertIn("project-root-relative", step)
        self.assertIn("`realpath`", step)
        self.assertIn("segments", step)
        self.assertIn("`feature-docs/example2`", step)
        self.assertIn("`feature-docs/example`", step)
        self.assertIn("symlink", step)
        self.assertIn("case-sensitive", step)
        self.assertIn("case-insensitive", step)

    def test_the_section_leaves_reason_tokens_to_the_script(self):
        self.assertIn("docstring", self.flat)


# ---------------------------------------------------------------------------
# AC-3 (TM-1): violation removal stays with the orchestrator
# ---------------------------------------------------------------------------


class TestAc3ViolationRemoval(_ScopeCase):
    """AC-3 (TM-1, FR5, FR6, TS-16)."""

    def setUp(self):
        self.step = _norm(self.steps["Remove any violation"])

    def test_removal_is_assigned_to_the_orchestrator_by_the_removal_values(self):
        self.assertIn("orchestrator", self.step.lower())
        for value in ("`tracked`", "`untracked`", "`none`"):
            self.assertIn(value, self.step)
        self.assertIn("`removal`", self.step)

    def test_tracked_violations_are_restored_from_the_snapshot_blob(self):
        # The value bullets are indented under the step, so they are read from
        # the normalized step text.
        self.assertRegex(
            self.step,
            r"`tracked`: restore both the index and the working tree from the snapshot's blob",
        )

    def test_untracked_violations_go_to_gio_trash(self):
        self.assertRegex(self.step, r"`untracked`: move \S+ aside with `gio trash --`")

    def test_gio_unavailable_deletes_and_moves_nothing(self):
        self.assertIn("`gio` is unavailable", self.step)
        self.assertIn("do not delete or move anything", self.step)
        self.assertIn("abort the phase", self.step)

    def test_none_means_nothing_to_undo(self):
        self.assertRegex(self.step, r"`none`: nothing in the worktree to undo")

    def test_the_scripts_never_remove_anything(self):
        self.assertIn("the scripts never remove, move, restore or stage anything", self.step)

    def test_violations_are_removed_before_stale_handling_when_head_moved(self):
        self.assertRegex(
            self.step,
            r"HEAD moved.*removed here, before stale handling",
        )

    def test_removal_precedes_the_head_evaluation_and_stale_handling(self):
        self.assertLess(
            self.order.index("Remove any violation"),
            self.order.index("Evaluate whether HEAD moved"),
        )
        self.assertLess(
            self.order.index("Evaluate whether HEAD moved"),
            self.order.index("Stale handling"),
        )

    def test_step_4_aborts_after_removal_when_head_did_not_move(self):
        step = _norm(self.steps["Evaluate whether HEAD moved"])
        self.assertIn("aborts after step 3's removal", step)


# ---------------------------------------------------------------------------
# AC-4 (TM-5): snapshot document, snapshot_digest, post-return document
# ---------------------------------------------------------------------------


class TestAc4SnapshotDocumentAndDigest(_ScopeCase):
    """AC-4 (TM-5, FR1, FR2, TS-16)."""

    def test_the_whole_snapshot_stdout_object_is_written_as_the_snapshot_document(self):
        flat = _norm(self.snapshot)
        self.assertIn("the whole stdout object", flat)
        self.assertIn("snapshot document", flat)
        self.assertIn("with its file-writing tool", flat)
        self.assertIn("outside the integration worktree", flat)

    def test_snapshot_digest_is_kept_for_the_post_return_document(self):
        flat = _norm(self.snapshot)
        self.assertIn("keeps `snapshot_digest`", flat)
        self.assertIn("post-return document", flat)

    def test_the_post_return_document_is_written_only_after_the_worker_returned(self):
        step = _norm(self.steps["Compute the worker's change set"])
        self.assertIn("post-return document", step)
        self.assertRegex(step, r"only after the worker (has )?returned")
        self.assertIn("`snapshot_digest`", step)
        self.assertIn("`written_artifacts`", step)
        self.assertIn("`other_feature_doc_fixes`", step)

    def test_the_post_return_document_is_written_with_the_file_writing_tool(self):
        step = _norm(self.steps["Compute the worker's change set"])
        self.assertIn("with its file-writing tool", step)
        self.assertIn("outside the integration worktree", step)

    def test_compare_exit_2_stops_the_phase_and_adopts_nothing(self):
        step = _norm(self.steps["Compute the worker's change set"])
        self.assertRegex(step, r"Exit `2`")
        self.assertIn("stops the phase", step)
        self.assertIn("adopts nothing", step)

    def test_the_snapshot_digest_check_is_named_with_the_exit_2_stop(self):
        step = _norm(self.steps["Compute the worker's change set"])
        self.assertIn("snapshot digest", step)

    def test_a_snapshot_document_rewritten_during_dispatch_never_widens_scope(self):
        flat = _norm(self.snapshot)
        self.assertIn("`snapshot_digest`", flat)
        self.assertIn("never widens", flat)


# ---------------------------------------------------------------------------
# AC-5: kept content
# ---------------------------------------------------------------------------


class TestAc5KeptContent(_ScopeCase):
    """AC-5 (NFR5, TS-16)."""

    def test_the_exclusivity_subsection_is_byte_identical_to_the_base_revision(self):
        sub = _h3(self.section, EXCLUSIVITY_H3)
        self.assertEqual(_sha256(sub), EXCLUSIVITY_SUBSECTION_SHA256)

    def test_the_h2_heading_list_is_unchanged(self):
        self.assertEqual(_h2_titles(self.text), CREATE_SPEC_H2_TITLES)

    def test_the_audit_statement_is_kept(self):
        self.assertIn(
            "the latter is an audit, not the primary control", self.flat
        )
        self.assertIn(
            "cannot be recovered by anything the post-dispatch comparison does",
            self.flat,
        )

    def test_the_pre_dispatch_check_is_the_primary_control(self):
        containment = _norm(_h3(self.section, CONTAINMENT_H3))
        self.assertIn("Validating containment before dispatch is the only point", containment)

    def test_the_lead_paragraph_and_the_plain_diff_paragraph_are_kept(self):
        self.assertIn(
            "Referenced (not duplicated) by `references/phases/create-plan-phase.md`",
            self.flat,
        )
        self.assertIn("Renders design-input.md 5.11.3.", self.flat)
        self.assertIn("A plain pre/post `git diff` is not used", self.flat)

    def test_the_head_layer_versus_index_and_working_tree_table_is_kept(self):
        self.assertIn("| HEAD SHA / HEAD tree | Staleness detection only", self.flat)
        self.assertIn("| index + working tree |", self.flat)
        self.assertIn("The HEAD layer's diff must never be counted", self.flat)

    def test_the_section_order_is_precondition_containment_snapshot_post_dispatch(self):
        positions = [
            self.section.index("### " + title)
            for title in (
                PRECONDITION_H3_PREFIX,
                EXCLUSIVITY_H3,
                CONTAINMENT_H3,
                SNAPSHOT_H3,
                POST_DISPATCH_H3,
            )
        ]
        self.assertEqual(positions, sorted(positions))


# ---------------------------------------------------------------------------
# AC-6: the Validation layers table and Rule R1
# ---------------------------------------------------------------------------


class TestAc6ValidationLayersOwnerSplit(unittest.TestCase):
    """AC-6 (FR7, NFR5, TS-16)."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(ENVELOPE_PATH)
        cls.rows, cls.section = _layer_rows(cls.text)

    def test_the_table_has_seven_rows(self):
        self.assertEqual(sorted(self.rows), [1, 2, 3, 4, 5, 6, 7])

    def test_the_layer_names_are_unchanged(self):
        names = {n: _norm(row[0]) for n, row in self.rows.items()}
        self.assertEqual(names[1], "Syntax validation (parses as JSON/YAML)")
        self.assertEqual(names[2], "Structural validation")
        self.assertTrue(names[3].startswith("Revision validation (`input_digest`"))
        self.assertTrue(names[4].startswith("Scope validation (dispatch-window"))
        self.assertEqual(
            names[5],
            "Artifact validation (declared-file existence and digest match)",
        )
        self.assertTrue(names[6].startswith("Cross-artifact validation"))
        self.assertEqual(names[7], "State-machine postcondition")

    def test_layers_1_2_3_6_and_7_keep_their_owners(self):
        owners = {n: _norm(row[1]) for n, row in self.rows.items()}
        self.assertEqual(owners[1], "Script")
        self.assertEqual(owners[2], "Script")
        self.assertEqual(owners[3], "Script (`--dry-run-apply`)")
        self.assertEqual(owners[6], "Script")
        self.assertEqual(owners[7], "Orchestrator")

    def test_layer_4_names_the_scope_script_and_leaves_removal_and_stale_handling(self):
        owner = _norm(self.rows[4][1])
        self.assertTrue(owner.startswith("Script"))
        self.assertIn("`scripts/scope-verify.py`", owner)
        self.assertIn("Orchestrator", owner)
        self.assertIn("violation removal", owner)
        self.assertIn("stale handling", owner)

    def test_layer_5_names_the_calculating_scripts_and_leaves_the_recording_write(self):
        owner = _norm(self.rows[5][1])
        self.assertTrue(owner.startswith("Script"))
        self.assertIn("`scripts/artifact-digest.py`", owner)
        self.assertIn("`scripts/worker-return.py`", owner)
        self.assertIn("Orchestrator", owner)
        self.assertIn("recording write", owner)

    def test_layer_5_names_the_two_sites_that_run_the_return_script(self):
        owner = _norm(self.rows[5][1])
        self.assertIn("design step", owner)
        self.assertIn("create-plan", owner)

    def test_the_lead_sentence_says_the_layers_are_split_between_scripts_and_the_orchestrator(self):
        lead = _norm(self.section.split("|", 1)[0])
        self.assertIn("split between scripts and the orchestrator", lead)
        self.assertNotIn("split between the validation script", lead)

    def test_every_owner_cell_is_a_script_or_orchestrator_cell(self):
        for number, (_name, owner) in self.rows.items():
            self.assertTrue(
                owner.startswith("Script") or owner.startswith("Orchestrator"),
                f"layer {number}: {owner!r}",
            )

    def test_rule_r1_is_byte_identical_to_the_base_revision(self):
        start = self.text.index("## Rule R1: `input_digest` and staleness detection")
        end = self.text.index("## Validation layers")
        self.assertEqual(_sha256(self.text[start:end]), RULE_R1_SHA256)

    def test_the_provenance_line_is_kept(self):
        self.assertIn("(Provenance: design-input.md 5.11.2.)", self.section)


if __name__ == "__main__":
    unittest.main()
