"""Text inspection of em-workflow/references/review-phase.md for the
`deleted_files` list of the review-deleted-paths feature (task0002).

Acceptance criteria covered:

- AC-1: Phase R0 step 2 states both develop-driven commands with
  `--no-renames` and `--diff-filter=D`, `changed_files` as the remainder, the
  standalone `git diff HEAD` forms with untracked files in `changed_files`, the
  feature-docs exclusion on both lists, the size gates on both lists together
  and an empty `deleted_files` in whole-codebase mode (FR1).
- AC-2: Phase R0 step 3 keeps the `changed_files` checks, gives each deleted
  path the character rejection, the nothing-exists check without following
  symlinks and the realpath containment, aborts before any dispatch without
  sanitizing and without a round record, and builds `diff_cmd_quoted` from both
  lists with the same quoting and command form (FR2, NFR1, TM-4, TM-5).
- AC-3: Phase R2 passes `deleted_files` to review-shards and in every reviewer
  input block directly after `changed_files`, normalized; a shard dispatch
  splits the shard's paths between the two lists and builds `diff_cmd_quoted`
  from all of them; `spec` receives both full lists (FR4).
- AC-4: Phase R3a lists `deleted_files` in the evaluator input, normalized
  (FR5).
- AC-5: Phase R3b step 1 keeps a finding or `dismissed_sites` entry whose
  `file` is in the orchestrator-held `deleted_files` past the existence check
  and still applies the lexical check; step 7 caps only a finding in neither
  list; the Phase R4 candidate gate stays `file ∈ changed_files` and a finding
  on a deleted path is never a candidate and counts in the residual
  critical/high count (FR7, TM-7, TM-8).
- AC-6: the Phase R4 re-review passes the same `diff_base`, `changed_files`,
  `deleted_files` and `perspective_count` as the round's Phase R2 run; the
  round record `scope` holds `deleted_files` directly after `changed_files` and
  is stated to be always written (FR6).
- AC-7: every pinned phrase has a copy of the document with that phrase broken
  that fails the check, and every test module whose pin this task refreshed
  carries the refresh comment (NFR4).

Each section is cut from the whitespace-normalized document by anchors that
are not part of a pinned phrase, so text in one section cannot satisfy a check
of another. A broken copy is the whole document with one pinned phrase removed
inside its own section; the removal must hit, so a broken copy is never
identical to the real text.

Task0004 of review-deleted-paths adds, for Phase R0 step 3:

- AC-1: both forms of the review command carry `--no-renames`, the split-review
  commands carry it as well, and with renames off the old path of a rename shows
  as a deletion; a copy without the option in either form fails (FR2).
- AC-2 (TS-6): the two commands, taken from the document text and run in a
  temporary git repository whose own configuration turns rename detection on
  (isolated from the user's global git configuration), show the old path of an
  unchanged rename as a deleted file whose lines are all removed lines; the same
  commands without the option show a rename and no deletion (FR2).
- AC-3: step 3 states that the command compares the baseline with the working
  tree at the time it runs and cites the review protocol and the evaluation
  contract for a deleted path whose diff is missing or holds content other than
  the deletion, without restating that handling; a copy with the old claim
  restored fails (FR2, TM-6).
- AC-7: the four test modules whose digest pin task0004 refreshed carry the
  refresh comment (NFR4).
"""

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"

REFRESH_MARKER = "Refreshed by task0002 of review-deleted-paths"
REFRESHED_TEST_MODULES = (
    "test_review_phase_shard_dispatch.py",
    "test_review_phase_coverage_record.py",
    "test_occurrence_condition_review_phase.py",
    "test_cyber_policy_refused_routing_em_workflow.py",
    "test_tier_record_schema_v2.py",
    "test_review_phase_llm_led.py",
)

REFRESH_MARKER_TASK4 = "Refreshed by task0004 of review-deleted-paths"
REFRESHED_TEST_MODULES_TASK4 = (
    "test_tier_record_schema_v2.py",
    "test_occurrence_condition_review_phase.py",
    "test_cyber_policy_refused_routing_em_workflow.py",
    "test_cyber_policy_refused_skip_semantics.py",
)


def _norm(text):
    return re.sub(r"\s+", " ", text).strip()


def _read_raw():
    return REVIEW_PHASE_PATH.read_text(encoding="utf-8")


def _bounds(norm, start, end):
    """(start index, end index) of the section that begins at the anchor
    `start` and ends before the anchor `end`; None when either is missing."""
    s = norm.find(start)
    if s == -1:
        return None
    e = norm.find(end, s + len(start))
    if e == -1:
        return None
    return s, e


def _section(norm, start, end):
    found = _bounds(norm, start, end)
    return "" if found is None else norm[found[0]:found[1]]


def _missing(norm, start, end, phrases):
    part = _section(norm, start, end)
    if not part:
        return list(phrases)
    return [p for p in phrases if p not in part]


def _break(norm, start, end, phrase):
    """`norm` with `phrase` removed once inside its own section. Fails loudly
    when the removal cannot apply."""
    found = _bounds(norm, start, end)
    assert found is not None, f"section {start!r} is not in the document"
    s, e = found
    part = norm[s:e]
    assert phrase in part, f"{phrase!r} is not in the section of {start!r}"
    return norm[:s] + part.replace(phrase, "", 1) + norm[e:]


def _present(norm, start, end, phrases):
    """The phrases that the section states; an empty section states none."""
    part = _section(norm, start, end)
    return [p for p in phrases if p in part]


def _replace_in_section(norm, start, end, old, new):
    """`norm` with `old` replaced once inside its own section. Fails loudly
    when the replacement cannot apply."""
    found = _bounds(norm, start, end)
    assert found is not None, f"section {start!r} is not in the document"
    s, e = found
    part = norm[s:e]
    assert old in part, f"{old!r} is not in the section of {start!r}"
    return norm[:s] + part.replace(old, new, 1) + norm[e:]


def _append_to_section(norm, start, end, text):
    """`norm` with `text` added at the end of its section."""
    found = _bounds(norm, start, end)
    assert found is not None, f"section {start!r} is not in the document"
    e = found[1]
    return norm[:e] + text + " " + norm[e:]


class _Doc:
    _raw = None
    _norm = None

    @classmethod
    def raw(cls):
        if cls._raw is None:
            cls._raw = _read_raw()
        return cls._raw

    @classmethod
    def norm(cls):
        if cls._norm is None:
            cls._norm = _norm(cls.raw())
        return cls._norm


# (label, start anchor, end anchor, pinned phrases)
R0_STEP2 = (
    "Phase R0 step 2",
    "2. Determine",
    "3. **Validate every path**",
    [
        "`review_mode`, `changed_files` and `deleted_files`",
        "`deleted_files = git -C {project_root} diff --name-only --no-renames "
        "--diff-filter=D {base_commit} HEAD`",
        "`changed_files = git -C {project_root} diff --name-only --no-renames "
        "{base_commit} HEAD` minus `deleted_files`",
        "Exclude `feature-docs/{feature}/**` (docs are not review targets) "
        "from both lists",
        "`deleted_files = git diff --name-only --no-renames --diff-filter=D "
        "HEAD`",
        "`changed_files = git diff --name-only --no-renames HEAD` minus "
        "`deleted_files`",
        "merged with `git ls-files --others --exclude-standard` (untracked "
        "files; they always go to `changed_files`, never to `deleted_files`)",
        "either list non-empty ⇒ diff mode",
        "whole-codebase mode (enumerate via Glob; `deleted_files` is empty",
        "to the two lists together",
    ],
)

R0_STEP3 = (
    "Phase R0 step 3",
    "3. **Validate every path**",
    "4. Locate SPEC.md",
    [
        "of `changed_files` (reject leading `-`, newline, CR, NUL; reject "
        "symlinks via `lstat` — never `stat` —, require a regular file, and "
        "require `realpath` to stay under project_root — same "
        "containment/symlink treatment step 4 applies to spec_path; abort on "
        "violation, never sanitize)",
        "Each path of `deleted_files` gets the same character rejection "
        "(leading `-`, newline, CR, NUL)",
        "nothing exists at the path under project_root",
        "checked with `lstat`, never `stat`, so a symlink is never followed",
        "its `realpath` must stay under project_root",
        "a deleted path is never required to be a regular file",
        "A violation in either list aborts the review phase before any "
        "dispatch, is never sanitized, and writes no round record",
        "build `diff_cmd_quoted` from the paths of both lists",
        "with the same `printf %q` quoting and the same command form for "
        "every path",
        "see the diff of every deleted path",
    ],
)

# Task0004 (FR2): both forms of the review command turn rename detection off.
# The two command pins that task0002 kept in R0_STEP3 moved here with the
# option added.
R0_STEP3_RENAMES = (
    "Phase R0 step 3 commands with rename detection off",
    R0_STEP3[1],
    R0_STEP3[2],
    [
        "develop-駆動 `git --literal-pathspecs -C {project_root} diff "
        "--no-renames {base_commit} -- <quoted paths>`",
        "standalone `git --literal-pathspecs diff --no-renames HEAD -- "
        "<quoted paths>`",
        "`--no-renames` turns rename detection off",
        "the old path of a rename shows as a deletion",
        "The split-review commands use the same form, so they carry "
        "`--no-renames` as well",
    ],
)

# Task0004 (FR2, TM-6): what the command reads, and where the handling of a
# deleted path whose diff is not a deletion is owned.
R0_STEP3_WORKING_TREE = (
    "Phase R0 step 3 working tree statement",
    R0_STEP3[1],
    R0_STEP3[2],
    [
        "compares the baseline ({base_commit}, or HEAD in standalone) with "
        "the working tree at the time the command runs",
        "the diff of a deleted path is a deletion only while nothing exists "
        "at the path",
        "when the diff of a deleted path is missing or holds content other "
        "than the deletion",
        "review-protocol.md (Review Target Resolution)",
        "review-evaluation-contract.md (Independent Inspection Duty)",
        "this step does not restate it",
    ],
)

# Phrases step 3 must not state: the old claim that a deleted path's diff is
# fixed at R0, and the reviewer handling that review-protocol.md and
# review-evaluation-contract.md own.
R0_STEP3_ABSENT = (
    "fixed at R0",
    "not consulted again",
    "ignores it and reports it",
    "added line",
    "never `Read`",
)

# The claim of the base text, restored by the forged copy of AC-3.
OLD_STEP3_CLAIM = (
    "A deleted path's diff is the comparison of the baseline fixed at R0 "
    "(standalone: the content at HEAD) against empty content; the working "
    "tree is not consulted again for it. If a reviewer's diff output shows an "
    "added line (any content other than a deletion) at a deleted path, that "
    "content is not review input: the reviewer ignores it and reports it as a "
    "signal that the working tree changed after R0 validation."
)

R2_MEASURE = (
    "Phase R2 measurement paragraph",
    "**Measure the review input first.**",
    "Read references/reviewers.yaml.",
    [
        "`changed_files` exactly as Phase R0 step 3 validated them "
        "(project-relative), `deleted_files` exactly as that step validated "
        "them (project-relative; an empty list when nothing is deleted), and "
        "`perspective_count`",
    ],
)

R2_INPUT_BLOCK = (
    "Phase R2 reviewer input block",
    "Every dispatch — primary harness reviewer or Claude fallback",
    "**Dispatch per shard.**",
    [
        "review_mode, protocol_path, schema_path, changed_files, "
        "deleted_files, diff_cmd_quoted, spec_path when perspective == spec",
        "Normalize `changed_files`, `deleted_files` and `spec_path` to "
        "**project_root-based absolute paths**",
        "is defined by `protocol_path` and `evaluation_contract_path`; this "
        "document does not restate it",
    ],
)

R2_SHARD = (
    "Phase R2 per-shard dispatch",
    "**Dispatch per shard.**",
    "Record per run (per perspective",
    [
        "the round's full `changed_files`, `deleted_files` and "
        "`diff_cmd_quoted`",
        "the shard's paths that belong to the round's `deleted_files` go to "
        "`deleted_files`, the rest to `changed_files`",
        "normalized to project_root-based absolute paths as above",
        "`diff_cmd_quoted` is built from all of the shard's paths",
        "a shard is expressed only through `changed_files`, `deleted_files` "
        "and `diff_cmd_quoted`",
        "receives both full lists, `changed_files` and `deleted_files`",
    ],
)

R3A = (
    "Phase R3a evaluator input",
    "## Phase R3a: Evaluation (single Opus evaluator)",
    "## Phase R3b: Mechanical gates on the evaluation",
    [
        "`project_root`, `review_mode`, `changed_files`, `deleted_files`, "
        "`round`",
        "`changed_files`, `deleted_files` and `spec_path` are normalized to "
        "project_root-based absolute paths exactly as for reviewers "
        "(Phase R2)",
    ],
)

R3B_STEP1 = (
    "Phase R3b step 1",
    "1. `file` lexical check",
    "2. `severity`",
    [
        "reject absolute paths, `..` segments, NUL. Then the existence check "
        "under project_root (reject missing).",
        "The existence check does not drop a finding, or a `dismissed_sites` "
        "entry, whose `file` is in the round's `deleted_files`",
        "the list the orchestrator itself enumerated in Phase R0, never a "
        "value read from agent output",
        "the lexical check still applies to every `file`",
        'For a composite `file` value both checks read its manifest part, as '
        'the "`vulnerability` site identity" paragraph below defines it.',
    ],
)

R3B_STEP7 = (
    "Phase R3b step 7",
    "7. Confidence",
    "Dedupe within category",
    [
        "hard cap `50` for a finding whose `file` is in neither "
        "`changed_files` nor `deleted_files`",
        "These are the ONLY confidence arithmetic the orchestrator performs.",
    ],
)

R4_GATE = (
    "Phase R4 candidate gate",
    "Candidate gate per loop:",
    "Approval condition:",
    [
        "AND `file ∈ changed_files`",
        "In the `file ∈ changed_files` condition, `changed_files` is the "
        "round's full list, not the paths of one shard.",
        "A finding whose `file` is in `deleted_files` is therefore never a "
        "candidate",
        "it counts in the residual critical/high count",
    ],
)

R4_REREVIEW = (
    "Phase R4 re-review shards",
    "Re-review shards and pass record:",
    "Loop termination:",
    [
        "with the same `diff_base`, `changed_files`, `deleted_files` and "
        "`perspective_count` as the round's Phase R2 run",
    ],
)

R5_PROSE = (
    "Phase R5 prose",
    "## Phase R5: Persist the round record",
    "## Phase R6: Report (Japanese)",
    [
        "The round record's `scope` carries `deleted_files` directly after "
        "`changed_files`",
        "always written, as an empty list when the round has no deleted path",
    ],
)


def _check(section):
    label, start, end, phrases = section
    return _missing(_Doc.norm(), start, end, phrases)


class _SectionPins:
    """Shared checks (a mixin, so the runner collects it only through the
    classes below): the shipped text holds every pinned phrase of the sections
    a subclass lists, and every pinned phrase is load bearing."""

    SECTIONS = ()

    def test_shipped_document_states_every_pinned_phrase(self):
        for section in self.SECTIONS:
            with self.subTest(section=section[0]):
                self.assertTrue(
                    _section(_Doc.norm(), section[1], section[2]),
                    f"{section[0]} is not in the document",
                )
                self.assertEqual(_check(section), [])

    def test_every_pinned_phrase_is_load_bearing(self):
        norm = _Doc.norm()
        for label, start, end, phrases in self.SECTIONS:
            for phrase in phrases:
                with self.subTest(section=label, phrase=phrase):
                    broken = _break(norm, start, end, phrase)
                    self.assertNotEqual(broken, norm)
                    self.assertEqual(
                        _missing(broken, start, end, phrases), [phrase]
                    )


class TestAC1PhaseR0Step2(_SectionPins, unittest.TestCase):
    SECTIONS = (R0_STEP2,)

    def test_every_command_form_carries_its_diff_options(self):
        part = _section(_Doc.norm(), R0_STEP2[1], R0_STEP2[2])
        self.assertEqual(part.count("--diff-filter=D"), 2)
        self.assertEqual(part.count("--no-renames"), 4)

    def test_forged_step_2_with_renames_left_on_is_rejected(self):
        norm = _Doc.norm()
        old = (
            "`changed_files = git -C {project_root} diff --name-only "
            "--no-renames {base_commit} HEAD`"
        )
        self.assertIn(old, _section(norm, R0_STEP2[1], R0_STEP2[2]))
        forged = norm.replace(
            old,
            "`changed_files = git -C {project_root} diff --name-only "
            "{base_commit} HEAD`",
            1,
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R0_STEP2[1:]), [])

    def test_forged_untracked_files_in_deleted_files_is_rejected(self):
        norm = _Doc.norm()
        old = "never to `deleted_files`)"
        self.assertIn(old, _section(norm, R0_STEP2[1], R0_STEP2[2]))
        forged = norm.replace(old, "also to `deleted_files`)", 1)
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R0_STEP2[1:]), [])


class TestAC2PhaseR0Step3(_SectionPins, unittest.TestCase):
    SECTIONS = (R0_STEP3,)

    def test_the_regular_file_requirement_stays_on_changed_files_only(self):
        part = _section(_Doc.norm(), R0_STEP3[1], R0_STEP3[2])
        self.assertEqual(part.count("require a regular file"), 1)

    def test_forged_deleted_path_that_may_exist_is_rejected(self):
        norm = _Doc.norm()
        old = "nothing exists at the path under project_root"
        part = _section(norm, R0_STEP3[1], R0_STEP3[2])
        self.assertIn(old, part)
        forged = norm.replace(
            old, "the path exists under project_root as a regular file", 1
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R0_STEP3[1:]), [])

    def test_forged_sanitizing_of_a_violating_deleted_path_is_rejected(self):
        norm = _Doc.norm()
        old = "is never sanitized, and writes no round record"
        part = _section(norm, R0_STEP3[1], R0_STEP3[2])
        self.assertIn(old, part)
        forged = norm.replace(
            old, "is sanitized, and writes a round record", 1
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R0_STEP3[1:]), [])


class TestAC3PhaseR2(_SectionPins, unittest.TestCase):
    SECTIONS = (R2_MEASURE, R2_INPUT_BLOCK, R2_SHARD)

    def test_deleted_files_follows_changed_files_directly_in_the_block(self):
        part = _section(_Doc.norm(), R2_INPUT_BLOCK[1], R2_INPUT_BLOCK[2])
        self.assertIn("changed_files, deleted_files, diff_cmd_quoted", part)

    def test_forged_block_with_deleted_files_after_diff_cmd_is_rejected(self):
        norm = _Doc.norm()
        old = "changed_files, deleted_files, diff_cmd_quoted"
        forged = norm.replace(
            old, "changed_files, diff_cmd_quoted, deleted_files", 1
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R2_INPUT_BLOCK[1:]), [])

    def test_forged_shard_with_the_whole_shard_in_changed_files_is_rejected(
        self,
    ):
        norm = _Doc.norm()
        old = (
            "the shard's paths that belong to the round's `deleted_files` go "
            "to `deleted_files`, the rest to `changed_files`"
        )
        part = _section(norm, R2_SHARD[1], R2_SHARD[2])
        self.assertIn(old, part)
        forged = norm.replace(
            old, "`changed_files` is that shard's paths", 1
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R2_SHARD[1:]), [])


class TestAC4PhaseR3a(_SectionPins, unittest.TestCase):
    SECTIONS = (R3A,)

    def test_forged_evaluator_input_without_deleted_files_is_rejected(self):
        norm = _Doc.norm()
        old = "`changed_files`, `deleted_files`, `round`"
        part = _section(norm, R3A[1], R3A[2])
        self.assertIn(old, part)
        forged = norm.replace(old, "`changed_files`, `round`", 1)
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R3A[1:]), [])


class TestAC5PhaseR3bAndR4Gate(_SectionPins, unittest.TestCase):
    SECTIONS = (R3B_STEP1, R3B_STEP7, R4_GATE)

    def test_step_1_names_the_orchestrator_list_not_agent_output(self):
        part = _section(_Doc.norm(), R3B_STEP1[1], R3B_STEP1[2])
        self.assertIn("never a value read from agent output", part)

    def test_forged_step_1_that_trusts_the_agent_for_deletion_is_rejected(
        self,
    ):
        norm = _Doc.norm()
        old = (
            "the list the orchestrator itself enumerated in Phase R0, never a "
            "value read from agent output"
        )
        part = _section(norm, R3B_STEP1[1], R3B_STEP1[2])
        self.assertIn(old, part)
        forged = norm.replace(
            old, "as the finding itself says it was deleted", 1
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R3B_STEP1[1:]), [])

    def test_forged_step_1_without_the_lexical_check_is_rejected(self):
        norm = _Doc.norm()
        old = "the lexical check still applies to every `file`"
        part = _section(norm, R3B_STEP1[1], R3B_STEP1[2])
        self.assertIn(old, part)
        forged = norm.replace(old, "no further check applies", 1)
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R3B_STEP1[1:]), [])

    def test_forged_step_7_that_caps_a_deleted_path_is_rejected(self):
        norm = _Doc.norm()
        old = "in neither `changed_files` nor `deleted_files`"
        part = _section(norm, R3B_STEP7[1], R3B_STEP7[2])
        self.assertIn(old, part)
        forged = norm.replace(old, "outside `changed_files`", 1)
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R3B_STEP7[1:]), [])

    def test_forged_candidate_gate_that_admits_deleted_paths_is_rejected(self):
        norm = _Doc.norm()
        old = "AND `file ∈ changed_files`"
        part = _section(norm, R4_GATE[1], R4_GATE[2])
        self.assertIn(old, part)
        forged = norm.replace(
            old, "AND `file ∈ changed_files ∪ deleted_files`", 1
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R4_GATE[1:]), [])


def _scope_keys(raw):
    """The keys of the `scope:` block of the Phase R5 record example, in
    order; an empty list when the block is not there."""
    r5 = raw.find("## Phase R5: Persist the round record")
    if r5 == -1:
        return []
    start = raw.find("\nscope:\n", r5)
    if start == -1:
        return []
    keys = []
    for line in raw[start + len("\nscope:\n"):].splitlines():
        if not line.startswith("  "):
            break
        match = re.match(r"^  ([A-Za-z_][A-Za-z0-9_]*):", line)
        if match:
            keys.append(match.group(1))
    return keys


class TestAC6ReReviewAndRecord(_SectionPins, unittest.TestCase):
    SECTIONS = (R4_REREVIEW, R5_PROSE)

    def test_scope_of_the_record_example_holds_deleted_files_after_changed(
        self,
    ):
        keys = _scope_keys(_Doc.raw())
        self.assertEqual(
            keys,
            [
                "review_mode",
                "base_commit",
                "head_commit",
                "changed_files",
                "deleted_files",
            ],
        )

    def test_forged_scope_with_deleted_files_before_changed_is_rejected(self):
        raw = _Doc.raw()
        r5 = raw.index("## Phase R5: Persist the round record")
        old = "  changed_files: [...]\n  deleted_files:"
        self.assertIn(old, raw[r5:])
        forged = raw[:r5] + raw[r5:].replace(
            old, "  deleted_files: [...]\n  changed_files:", 1
        )
        self.assertNotEqual(forged, raw)
        keys = _scope_keys(forged)
        self.assertNotEqual(keys[3:5], ["changed_files", "deleted_files"])

    def test_forged_scope_without_deleted_files_is_rejected(self):
        raw = _Doc.raw()
        r5 = raw.index("## Phase R5: Persist the round record")
        match = re.search(r"\n  deleted_files:[^\n]*", raw[r5:])
        self.assertIsNotNone(match)
        forged = raw[:r5] + raw[r5:].replace(match.group(0), "", 1)
        self.assertNotEqual(forged, raw)
        self.assertNotIn("deleted_files", _scope_keys(forged))

    def test_forged_re_review_without_deleted_files_is_rejected(self):
        norm = _Doc.norm()
        old = "`diff_base`, `changed_files`, `deleted_files` and"
        part = _section(norm, R4_REREVIEW[1], R4_REREVIEW[2])
        self.assertIn(old, part)
        forged = norm.replace(old, "`diff_base`, `changed_files` and", 1)
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R4_REREVIEW[1:]), [])


class TestTask0004AC1RenamesOff(_SectionPins, unittest.TestCase):
    """AC-1: both forms of the review command carry `--no-renames`."""

    SECTIONS = (R0_STEP3_RENAMES,)

    def test_both_command_forms_carry_the_option(self):
        for label in ("develop-駆動", "standalone"):
            with self.subTest(command=label):
                self.assertIn("--no-renames", _command_tokens(label))

    def test_forged_develop_driven_command_without_the_option_is_rejected(
        self,
    ):
        norm = _Doc.norm()
        forged = _replace_in_section(
            norm,
            R0_STEP3_RENAMES[1],
            R0_STEP3_RENAMES[2],
            "diff --no-renames {base_commit} -- <quoted paths>",
            "diff {base_commit} -- <quoted paths>",
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R0_STEP3_RENAMES[1:]), [])

    def test_forged_standalone_command_without_the_option_is_rejected(self):
        norm = _Doc.norm()
        forged = _replace_in_section(
            norm,
            R0_STEP3_RENAMES[1],
            R0_STEP3_RENAMES[2],
            "diff --no-renames HEAD -- <quoted paths>",
            "diff HEAD -- <quoted paths>",
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R0_STEP3_RENAMES[1:]), [])

    def test_forged_split_review_commands_without_the_option_are_rejected(
        self,
    ):
        norm = _Doc.norm()
        forged = _replace_in_section(
            norm,
            R0_STEP3_RENAMES[1],
            R0_STEP3_RENAMES[2],
            "so they carry `--no-renames` as well",
            "so nothing else changes",
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R0_STEP3_RENAMES[1:]), [])


CALL_TIMEOUT_SECONDS = 60
RENAMED_CONTENT = "alpha\nbeta\ngamma\n"
OLD_PATH = "src/old.txt"
NEW_PATH = "src/new.txt"


class _TempRepo:
    """A temporary git repository whose own configuration turns rename
    detection on. A private home, no system configuration and no global
    configuration keep the user's git settings out of the result."""

    def __init__(self, test):
        self._temp = tempfile.TemporaryDirectory()
        test.addCleanup(self._temp.cleanup)
        base = Path(self._temp.name).resolve()
        self.root = base / "project"
        self.root.mkdir()
        self.elsewhere = base / "elsewhere"
        self.elsewhere.mkdir()
        home = base / "home"
        home.mkdir()
        self._environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        self._environment.update(
            {
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(home / "xdg"),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_AUTHOR_NAME": "Test",
                "GIT_AUTHOR_EMAIL": "test@example.invalid",
                "GIT_COMMITTER_NAME": "Test",
                "GIT_COMMITTER_EMAIL": "test@example.invalid",
            }
        )
        self.run(["git", "init", "-q"])
        self.run(["git", "config", "diff.renames", "true"])
        self.run(["git", "config", "commit.gpgsign", "false"])

    def run(self, argv, cwd=None):
        completed = subprocess.run(
            argv,
            cwd=self.root if cwd is None else cwd,
            env=self._environment,
            capture_output=True,
            timeout=CALL_TIMEOUT_SECONDS,
        )
        if completed.returncode != 0:
            raise AssertionError(
                f"{argv!r} failed: {completed.stderr.decode('utf-8', 'replace')}"
            )
        return completed.stdout.decode("utf-8", errors="replace")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit_all(self, message):
        self.run(["git", "add", "-A"])
        self.run(["git", "commit", "-q", "-m", message])
        return self.run(["git", "rev-parse", "HEAD"]).strip()


def _command_tokens(label):
    """The tokens of the review command that the document states after
    `label`, without the trailing `-- <quoted paths>`."""
    part = _section(_Doc.norm(), R0_STEP3[1], R0_STEP3[2])
    found = re.findall(
        re.escape(label) + r" `(git [^`]*?) -- <quoted paths>`", part
    )
    assert len(found) == 1, f"expected one {label!r} command, got {found!r}"
    return found[0].split(" ")


def _argv(tokens, substitutions, paths, without_option=False):
    """The command as an argument list: placeholders filled in, the option
    optionally removed, and each path a separate argument after `--`."""
    argv = [substitutions.get(token, token) for token in tokens]
    if without_option:
        argv = [token for token in argv if token != "--no-renames"]
    for token in argv:
        assert "{" not in token, f"unfilled placeholder in {token!r}"
    return argv + ["--"] + list(paths)


def _file_records(diff_text):
    """The `diff --git` records of a diff, each a list of its lines."""
    records = []
    current = None
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            current = [line]
            records.append(current)
        elif current is not None:
            current.append(line)
    return records


def _record_of(diff_text, path):
    for record in _file_records(diff_text):
        if record[0] == f"diff --git a/{path} b/{path}":
            return record
    return None


def _hunk_lines(record):
    """The lines of a record after its first hunk header, the `\\ No newline`
    markers excluded."""
    for index, line in enumerate(record):
        if line.startswith("@@"):
            return [l for l in record[index + 1:] if not l.startswith("\\")]
    return []


class TestTask0004AC2RenameBehaviour(unittest.TestCase):
    """AC-2 (TS-6): the commands taken from the document, run on an unchanged
    rename in a repository whose own configuration turns rename detection on."""

    def assert_old_path_is_a_deletion(self, output, command):
        record = _record_of(output, OLD_PATH)
        self.assertIsNotNone(
            record, f"{command!r} shows no record for {OLD_PATH}:\n{output}"
        )
        self.assertTrue(
            any(line.startswith("deleted file mode ") for line in record),
            f"{command!r} does not show {OLD_PATH} as a deleted file:\n{output}",
        )
        body = _hunk_lines(record)
        self.assertTrue(body, f"{command!r} shows no removed lines:\n{output}")
        self.assertTrue(
            all(line.startswith("-") for line in body),
            f"{command!r} shows a line that is not a removed line:\n{output}",
        )

    def assert_rename_and_no_deletion(self, output, command):
        self.assertIn(f"rename from {OLD_PATH}", output, command)
        self.assertIn(f"rename to {NEW_PATH}", output, command)
        self.assertNotIn("deleted file mode", output, command)
        self.assertIsNone(_record_of(output, OLD_PATH), command)

    def develop_driven_repo(self):
        repo = _TempRepo(self)
        repo.write(OLD_PATH, RENAMED_CONTENT)
        base_commit = repo.commit_all("base")
        repo.run(["git", "mv", OLD_PATH, NEW_PATH])
        repo.commit_all("rename without content change")
        return repo, base_commit

    def standalone_repo(self):
        repo = _TempRepo(self)
        repo.write(OLD_PATH, RENAMED_CONTENT)
        repo.commit_all("base")
        repo.run(["git", "mv", OLD_PATH, NEW_PATH])
        return repo

    def run_develop_driven(self, repo, base_commit, without_option):
        argv = _argv(
            _command_tokens("develop-駆動"),
            {"{project_root}": str(repo.root), "{base_commit}": base_commit},
            [OLD_PATH, NEW_PATH],
            without_option=without_option,
        )
        # The command carries -C, so it runs from a directory outside the
        # repository, as reviewers do.
        return argv, repo.run(argv, cwd=repo.elsewhere)

    def run_standalone(self, repo, without_option):
        argv = _argv(
            _command_tokens("standalone"),
            {},
            [OLD_PATH, NEW_PATH],
            without_option=without_option,
        )
        return argv, repo.run(argv)

    def test_develop_driven_command_shows_the_old_path_as_a_deletion(self):
        repo, base_commit = self.develop_driven_repo()
        argv, output = self.run_develop_driven(repo, base_commit, False)
        self.assert_old_path_is_a_deletion(output, argv)

    def test_develop_driven_command_without_the_option_shows_a_rename(self):
        repo, base_commit = self.develop_driven_repo()
        argv, output = self.run_develop_driven(repo, base_commit, True)
        self.assert_rename_and_no_deletion(output, argv)

    def test_standalone_command_shows_the_old_path_as_a_deletion(self):
        repo = self.standalone_repo()
        argv, output = self.run_standalone(repo, False)
        self.assert_old_path_is_a_deletion(output, argv)

    def test_standalone_command_without_the_option_shows_a_rename(self):
        repo = self.standalone_repo()
        argv, output = self.run_standalone(repo, True)
        self.assert_rename_and_no_deletion(output, argv)

    def test_the_commands_come_from_the_document_text(self):
        self.assertEqual(
            _command_tokens("develop-駆動")[:2],
            ["git", "--literal-pathspecs"],
        )
        self.assertEqual(
            _command_tokens("standalone")[:2], ["git", "--literal-pathspecs"]
        )


class TestTask0004AC3WorkingTreeStatement(_SectionPins, unittest.TestCase):
    """AC-3: step 3 states what the command reads and cites the owners of the
    handling of a deleted path whose diff is not a deletion."""

    SECTIONS = (R0_STEP3_WORKING_TREE,)

    def test_the_shipped_step_does_not_state_the_old_claim_or_the_handling(
        self,
    ):
        self.assertEqual(
            _present(
                _Doc.norm(),
                R0_STEP3_RENAMES[1],
                R0_STEP3_RENAMES[2],
                R0_STEP3_ABSENT,
            ),
            [],
        )

    def test_every_absent_phrase_is_detected_when_it_is_restored(self):
        norm = _Doc.norm()
        for phrase in R0_STEP3_ABSENT:
            with self.subTest(phrase=phrase):
                forged = _append_to_section(
                    norm, R0_STEP3[1], R0_STEP3[2], phrase
                )
                self.assertNotEqual(forged, norm)
                self.assertEqual(
                    _present(forged, R0_STEP3[1], R0_STEP3[2], R0_STEP3_ABSENT),
                    [phrase],
                )

    def test_forged_step_with_the_old_claim_restored_is_rejected(self):
        norm = _Doc.norm()
        forged = _append_to_section(
            norm, R0_STEP3[1], R0_STEP3[2], OLD_STEP3_CLAIM
        )
        self.assertNotEqual(forged, norm)
        restored = [p for p in R0_STEP3_ABSENT if p in OLD_STEP3_CLAIM]
        self.assertEqual(len(restored), 4)
        self.assertEqual(
            _present(forged, R0_STEP3[1], R0_STEP3[2], R0_STEP3_ABSENT),
            restored,
        )

    def test_forged_step_that_drops_the_citation_of_the_protocol_is_rejected(
        self,
    ):
        norm = _Doc.norm()
        forged = _replace_in_section(
            norm,
            R0_STEP3_WORKING_TREE[1],
            R0_STEP3_WORKING_TREE[2],
            "review-protocol.md (Review Target Resolution)",
            "the protocol",
        )
        self.assertNotEqual(forged, norm)
        self.assertNotEqual(_missing(forged, *R0_STEP3_WORKING_TREE[1:]), [])


class TestAC7RefreshedPinsAreMarked(unittest.TestCase):
    def test_every_refreshed_test_module_carries_the_refresh_comment(self):
        for name in REFRESHED_TEST_MODULES:
            with self.subTest(module=name):
                text = (REPO_ROOT / "tests" / name).read_text(
                    encoding="utf-8"
                )
                self.assertIn("# " + REFRESH_MARKER, text)

    def test_every_module_refreshed_by_task0004_carries_the_refresh_comment(
        self,
    ):
        for name in REFRESHED_TEST_MODULES_TASK4:
            with self.subTest(module=name):
                text = (REPO_ROOT / "tests" / name).read_text(
                    encoding="utf-8"
                )
                self.assertIn("# " + REFRESH_MARKER_TASK4, text)

    def test_the_sections_are_cut_from_a_non_trivial_document(self):
        self.assertGreater(len(_Doc.norm()), 50000)
        for label, start, end, phrases in (
            R0_STEP2,
            R0_STEP3,
            R0_STEP3_RENAMES,
            R0_STEP3_WORKING_TREE,
            R2_MEASURE,
            R2_INPUT_BLOCK,
            R2_SHARD,
            R3A,
            R3B_STEP1,
            R3B_STEP7,
            R4_GATE,
            R4_REREVIEW,
            R5_PROSE,
        ):
            with self.subTest(section=label):
                self.assertGreater(
                    len(_section(_Doc.norm(), start, end)), 100
                )
                self.assertGreater(len(phrases), 0)


if __name__ == "__main__":
    unittest.main()
