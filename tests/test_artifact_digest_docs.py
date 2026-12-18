"""Document tests for worker-digest-ownership task0002.

`em-workflow/references/artifact-digest.md` is the single owner of the
artifact digest definition, the calculation means, the pre-dispatch
`expect_digest` verification, layer-5 recording, the legacy-record rule and
the list of dispatch sites. Every `write_policy` dispatch site cites it.

Covers task0002's Acceptance Criteria
(feature-docs/worker-digest-ownership/tasks/task0002.md):

- AC-1 (FR2, FR7, TM-1): the owner's `Digest definition` and `Calculation`.
- AC-2 (FR3, TM-2, TM-5): `Pre-dispatch verification` and
  `Layer 5 recording`.
- AC-3 (FR8, TM-3): `Legacy records`.
- AC-4 (FR2, FR3, TS3): create-spec-phase.md's snapshot row, section 9 and
  section 10.
- AC-5 (FR3, NFR2, TS11): create-plan-phase.md, rework-task-synthesis.md
  and the develop skill cite the owner; the `Dispatch sites` registry rows.
- AC-6 (FR4, TM-4, TS12): the develop skill's design step branch.

Method (the task plan's Test Notes): slice by heading, whitespace-normalize,
assert presence or absence of tokens and phrases. Never full-document
equality and never a line-break position. Every absence assertion is paired
with a forged-text case proving its matcher would fire. Standard library
only (NFR3).
"""

import ast
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

OWNER_PATH = PLUGIN_ROOT / "references" / "artifact-digest.md"
SCRIPT_PATH = PLUGIN_ROOT / "scripts" / "artifact-digest.py"
OWNER_CITATION = "references/artifact-digest.md"
CREATE_SPEC_PATH = PLUGIN_ROOT / "references" / "phases" / "create-spec-phase.md"
CREATE_PLAN_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"
REWORK_SYNTHESIS_PATH = PLUGIN_ROOT / "references" / "rework-task-synthesis.md"
DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"

OWNER_SECTIONS = (
    "Digest definition",
    "Calculation",
    "Pre-dispatch verification",
    "Layer 5 recording",
    "Legacy records",
    "Dispatch sites",
)

# The four dispatch sites the SPEC names, as the six registry rows the task
# plan fixes (a create-spec site and a create-plan site each take two rows:
# one per owner section that site cites).
EXPECTED_REGISTRY = {
    ("references/phases/create-spec-phase.md", "9. Spec writer dispatch"):
        {"Pre-dispatch verification"},
    ("references/phases/create-spec-phase.md", "10. Artifact validation"):
        {"Layer 5 recording"},
    ("skills/develop/SKILL.md", "design ステップ分岐"):
        {"Pre-dispatch verification", "Layer 5 recording"},
    ("references/phases/create-plan-phase.md", "4. Planner dispatch"):
        {"Pre-dispatch verification"},
    ("references/phases/create-plan-phase.md", "8. Validation"):
        {"Layer 5 recording"},
    ("references/rework-task-synthesis.md", "10. Workflow state transition"):
        {"Pre-dispatch verification", "Layer 5 recording"},
}

GIT_HASH_OBJECT = "git hash-object"

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_BACKTICK_RE = re.compile(r"`([^`]+)`")


# ---------------------------------------------------------------------------
# Helpers (document slicing and matchers)
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalize: any run of whitespace becomes one space."""
    return " ".join(text.split())


def _headings(text):
    """[(line_index, level, title)] for every ATX heading outside a fenced
    code block."""
    found = []
    in_fence = False
    for idx, line in enumerate(text.splitlines()):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if match:
            found.append((idx, len(match.group(1)), match.group(2)))
    return found


def _section(text, title, level=None):
    """The body of the one heading whose title equals `title`, up to the next
    heading of the same or a higher level. Exactly one heading must match."""
    lines = text.splitlines()
    heads = _headings(text)
    hits = [
        (i, h) for i, h in enumerate(heads)
        if h[2] == title and (level is None or h[1] == level)
    ]
    if len(hits) != 1:
        raise AssertionError(
            f"expected exactly one heading {title!r}, found {len(hits)}"
        )
    pos, (start, lvl, _title) = hits[0]
    end = len(lines)
    for nxt_line, nxt_lvl, _nxt in heads[pos + 1:]:
        if nxt_lvl <= lvl:
            end = nxt_line
            break
    return "\n".join(lines[start + 1:end])


def _paragraph(text, marker):
    """The blank-line-delimited block whose whitespace-normalized text
    contains `marker`."""
    for block in re.split(r"\n\s*\n", text):
        if marker in _norm(block):
            return block
    raise AssertionError(f"no paragraph contains {marker!r}")


def _bullet(text, starts_with):
    """A top-level `- ` bullet beginning with `starts_with`, through its
    continuation lines (up to the next bullet or blank line)."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("- " + starts_with):
            collected = [line]
            for follower in lines[i + 1:]:
                if not follower.strip() or follower.startswith("- "):
                    break
                collected.append(follower)
            return "\n".join(collected)
    raise AssertionError(f"no bullet starts with {starts_with!r}")


def _table_row(text, starts_with):
    for line in text.splitlines():
        if line.startswith(starts_with):
            return line
    raise AssertionError(f"no table row starts with {starts_with!r}")


def _names_git_hash_object(text):
    return GIT_HASH_OBJECT in text


def _cites_owner(text, section_name):
    """True when the (whitespace-normalized) text names the owner path and
    the owner section name."""
    flat = _norm(text)
    return OWNER_CITATION in flat and section_name in flat


# Wording that belongs to the owner's definition or procedure. A site
# section that carries any of it restates the owner instead of citing it
# (NFR2).
_RESTATEMENT_MARKERS = (
    "raw bytes",
    "raw-byte",
    "lowercase hex",
    "hexadecimal",
    "生バイト",
    "16 進",
    "artifact-digest.py",
    "not_a_regular_file",
    "single-quoted",
    "single quote",
)


def _restatement_markers_in(text):
    flat = _norm(text).lower()
    return [m for m in _RESTATEMENT_MARKERS if m.lower() in flat]


def _parse_registry(owner_text):
    """{(document, section): (worker, {covers})} read from the owner's
    `Dispatch sites` table. Independent of the invariant checker's parser."""
    body = _section(owner_text, "Dispatch sites", level=2)
    rows = {}
    for line in body.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 4:
            continue
        tokens = [_BACKTICK_RE.findall(c) for c in cells]
        if not all(tokens):
            continue  # header and separator rows carry no backticked token
        document, section, worker = (t[0] for t in tokens[:3])
        rows[(document, section)] = (worker, set(tokens[3]))
    return rows


# ---------------------------------------------------------------------------
# Matcher self-tests (each absence assertion has a forged-text case)
# ---------------------------------------------------------------------------


class TestMatchersFireOnForgedText(unittest.TestCase):
    def test_git_hash_object_matcher_fires(self):
        self.assertTrue(
            _names_git_hash_object("hash it with `git hash-object --` first")
        )
        self.assertFalse(_names_git_hash_object("hash it with the script"))

    def test_citation_matcher_requires_path_and_section_name(self):
        good = "see `references/artifact-digest.md`,\n`Pre-dispatch\nverification`"
        self.assertTrue(_cites_owner(good, "Pre-dispatch verification"))
        self.assertFalse(
            _cites_owner("see `Pre-dispatch verification`", "Pre-dispatch verification")
        )
        self.assertFalse(
            _cites_owner("see `references/artifact-digest.md`", "Layer 5 recording")
        )

    def test_restatement_matcher_fires(self):
        for forged in (
            "the sha256 of the file's raw bytes",
            "`sha256:` plus 64 lowercase hex digits",
            "run python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/artifact-digest.py\"",
            "an `not_a_regular_file` element",
            "each path as one single-quoted word",
            "ファイルの生バイト列の sha256",
        ):
            self.assertTrue(_restatement_markers_in(forged), forged)
        self.assertFalse(
            _restatement_markers_in("cites the owner and verifies the targets")
        )

    def test_section_slicer_is_fence_aware_and_level_aware(self):
        text = (
            "## A\nbody a\n```\n## not a heading\n```\n### A.1\nsub\n"
            "## B\nbody b\n"
        )
        body = _section(text, "A")
        self.assertIn("body a", body)
        self.assertIn("## not a heading", body)
        self.assertIn("sub", body)
        self.assertNotIn("body b", body)

    def test_section_slicer_rejects_missing_and_duplicate_headings(self):
        with self.assertRaises(AssertionError):
            _section("## A\nx\n", "B")
        with self.assertRaises(AssertionError):
            _section("## A\nx\n## A\ny\n", "A")

    def test_registry_parser_reads_backticked_cells(self):
        text = (
            "## Dispatch sites\n\n"
            "| Document | Section | Worker | Covers |\n|---|---|---|---|\n"
            "| `d.md` | `1. S` | `w` | `Pre-dispatch verification`, "
            "`Layer 5 recording` |\n"
        )
        self.assertEqual(
            _parse_registry(text),
            {("d.md", "1. S"): ("w", {"Pre-dispatch verification", "Layer 5 recording"})},
        )


# ---------------------------------------------------------------------------
# AC-1: Digest definition and Calculation
# ---------------------------------------------------------------------------


class TestOwnerDocumentStructure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(OWNER_PATH)

    def test_owner_document_has_exactly_the_six_level_2_sections(self):
        level2 = [t for _i, lvl, t in _headings(self.text) if lvl == 2]
        self.assertEqual(level2, list(OWNER_SECTIONS))


class TestDigestDefinition(unittest.TestCase):
    """AC-1 (first half)."""

    @classmethod
    def setUpClass(cls):
        cls.section = _norm(_section(_read(OWNER_PATH), "Digest definition", level=2))

    def test_gives_one_definition_for_the_three_uses(self):
        self.assertIn("raw bytes", self.section)
        self.assertIn("`sha256:`", self.section)
        self.assertIn("64 lowercase hexadecimal digits", self.section)
        for use in ("`expect_digest`", "`artifacts[].sha256`", "layer-5"):
            self.assertIn(use, self.section)

    def test_distinguishes_the_digest_from_the_git_blob_id(self):
        self.assertIn("git blob id", self.section)
        self.assertRegex(self.section, r"not (?:any of|the|a)\b")

    def test_distinguishes_the_digest_from_input_digest(self):
        self.assertIn("`input_digest`", self.section)
        self.assertIn("rule R1", self.section)
        self.assertIn("references/contracts/worker-envelope.md", self.section)

    def test_leaves_the_workflow_blob_definitions_unchanged(self):
        self.assertIn("`workflow_blob`", self.section)
        self.assertIn("`base_workflow_blob`", self.section)
        self.assertRegex(self.section, r"current definitions?")

    def test_does_not_name_the_git_command_as_a_means(self):
        # `git hash-object` lives only in the post-dispatch comparison and in
        # the owner's `Legacy records`.
        self.assertFalse(_names_git_hash_object(self.section))


class TestCalculation(unittest.TestCase):
    """AC-1 (second half): invocation, result reading, exit codes, TM-1."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _section(_read(OWNER_PATH), "Calculation", level=2)
        cls.section = _norm(cls.raw)

    def test_names_the_python3_invocation_with_a_double_quoted_script_path(self):
        self.assertRegex(
            self.section,
            r'python3 "\$\{CLAUDE_PLUGIN_ROOT\}/scripts/artifact-digest\.py"',
        )

    def test_invocation_is_followed_by_single_quoted_target_paths(self):
        self.assertRegex(
            self.section,
            r'artifact-digest\.py" \'[^\']+\'',
        )

    def test_states_the_quoting_rule_tm1(self):
        self.assertIn("single-quoted", self.section)
        self.assertIn("one", self.section)
        self.assertRegex(
            self.section,
            r"single quote, a line break or NUL is never put into a command",
        )

    def test_quoting_rule_covers_both_failure_sites(self):
        self.assertRegex(self.section, r"before dispatch .{0,40}mismatch")
        self.assertRegex(self.section, r"layer 5 .{0,60}(?:validation )?failure")

    def test_states_how_the_result_is_read(self):
        self.assertIn("one JSON array", self.section)
        self.assertIn("argument order", self.section)
        self.assertIn("duplicates", self.section)
        self.assertIn("`path`", self.section)
        self.assertIn("`sha256`", self.section)

    def test_names_every_error_token(self):
        for token in ("`missing`", "`not_a_regular_file`", "`unreadable`"):
            self.assertIn(token, self.section)

    def test_states_the_meaning_of_each_exit_code(self):
        self.assertRegex(self.section, r"`0`[^.]*every element has a (?:`sha256`|digest)")
        self.assertRegex(self.section, r"`1`[^.]*(?:at least one|any) element")
        self.assertRegex(self.section, r"`2`[^.]*no argument")

    def test_states_that_the_call_is_not_a_workflow_yaml_command(self):
        self.assertIn("not a `workflow.yaml` command", self.section)
        self.assertIn("hooks/bash_guard.py", self.section)

    def test_does_not_name_the_git_command_as_a_means(self):
        self.assertFalse(_names_git_hash_object(self.section))


# ---------------------------------------------------------------------------
# AC-2: Pre-dispatch verification and Layer 5 recording
# ---------------------------------------------------------------------------


class TestPreDispatchVerification(unittest.TestCase):
    """AC-2 (first half), TM-5."""

    @classmethod
    def setUpClass(cls):
        cls.section = _norm(
            _section(_read(OWNER_PATH), "Pre-dispatch verification", level=2)
        )

    def test_states_the_timing_after_snapshot_immediately_before_dispatch(self):
        self.assertIn("clean-worktree precondition", self.section)
        self.assertIn("pre-dispatch snapshot", self.section)
        self.assertIn("references/phases/create-spec-phase.md", self.section)
        self.assertIn("immediately before the dispatch", self.section)

    def test_states_the_target_set(self):
        self.assertIn("every `write_policy.targets` entry", self.section)
        self.assertIn("requires `expect_digest`", self.section)
        self.assertIn("references/contracts/spec-writer-contract.md", self.section)

    def test_states_the_source_of_expect_digest(self):
        self.assertRegex(
            self.section, r"`expect_digest` values .{0,80}same calculation"
        )
        self.assertIn("action-decision time", self.section)

    def test_states_the_mismatch_outcome(self):
        self.assertRegex(self.section, r"no dispatch")
        self.assertIn("stale", self.section)
        self.assertIn("action decision", self.section)

    def test_an_error_element_counts_as_a_mismatch(self):
        self.assertRegex(self.section, r"(?:mismatch|differs).{0,120}`error`|`error`.{0,120}mismatch")

    def test_replace_authorized_mismatch_re_requests_approval(self):
        self.assertRegex(
            self.section, r"`replace_authorized`.{0,80}re-requests? approval"
        )

    def test_the_worker_never_repeats_the_verification(self):
        self.assertRegex(self.section, r"worker never repeats")
        self.assertIn("exclusivity assumption", self.section)
        self.assertIn("post-dispatch scope comparison", self.section)


class TestLayer5Recording(unittest.TestCase):
    """AC-2 (second half), TM-2."""

    @classmethod
    def setUpClass(cls):
        cls.section = _norm(_section(_read(OWNER_PATH), "Layer 5 recording", level=2))

    def test_runs_after_layer_4_passes(self):
        self.assertRegex(self.section, r"after layer 4 .{0,40}passes")

    def test_one_calculation_over_every_written_artifacts_path(self):
        self.assertIn("one `Calculation` call", self.section)
        self.assertIn("every `written_artifacts` path", self.section)

    def test_records_path_sha256_and_produced_by(self):
        self.assertIn("`{path, sha256, produced_by}`", self.section)

    def test_records_into_the_dispatching_phases_phase_state_file(self):
        for name in (
            "`create-spec.yaml`",
            "`design.yaml`",
            "`create-plan.yaml`",
            "`rework.yaml`",
        ):
            self.assertIn(name, self.section)
        self.assertIn("references/phase-state.md", self.section)
        self.assertIn("idempotency", self.section)

    def test_never_uses_a_worker_supplied_sha256_tm2(self):
        self.assertRegex(
            self.section,
            r"`sha256` the worker put in an entry is never (?:read|used)",
        )

    def test_preserve_targets_are_not_recorded(self):
        self.assertRegex(self.section, r"`preserve` targets? .{0,80}not recorded")

    def test_both_token_files_are_recorded_when_both_are_written(self):
        self.assertRegex(
            self.section,
            r"`tokens\.yaml` and `tokens\.html` are both written, both are recorded",
        )

    def test_an_error_element_fails_layer_5(self):
        self.assertRegex(self.section, r"error element\b.{0,120}fails layer 5")


# ---------------------------------------------------------------------------
# AC-3: Legacy records
# ---------------------------------------------------------------------------


class TestLegacyRecords(unittest.TestCase):
    """AC-3 (FR8, TM-3)."""

    @classmethod
    def setUpClass(cls):
        cls.section = _norm(_section(_read(OWNER_PATH), "Legacy records", level=2))

    def test_computes_the_legacy_digest_as_the_git_blob_id(self):
        self.assertIn("`git hash-object --`", self.section)
        self.assertIn("git blob id", self.section)

    def test_equality_after_dropping_an_optional_prefix_is_the_only_test(self):
        self.assertRegex(self.section, r"optional `sha256:` prefix")
        self.assertRegex(self.section, r"equal(?:ity)?")
        self.assertRegex(self.section, r"only test")

    def test_length_or_format_never_decides_tm3(self):
        self.assertRegex(self.section, r"[Ll]ength or format never decides")
        self.assertIn("64", self.section)  # a SHA-256 repository's blob ids

    def test_a_match_is_superseded_by_the_new_digest_at_layer_5(self):
        self.assertRegex(self.section, r"(?i)new digest.{0,120}supersedes|supersedes.{0,80}new digest")
        self.assertIn("Layer 5 recording", self.section)

    def test_a_non_match_goes_to_the_overwrite_gate_or_batch_policy(self):
        self.assertIn("`{phase}.artifact-overwrite`", self.section)
        self.assertIn("references/batch-policies.yaml", self.section)

    def test_applies_to_three_phases_and_leaves_rework_unchanged(self):
        for phase in ("create-spec", "design", "create-plan"):
            self.assertIn(phase, self.section)
        self.assertRegex(self.section, r"(?i)rework.{0,40}action choice is unchanged")

    def test_the_legacy_call_follows_the_quoting_rule(self):
        self.assertRegex(self.section, r"same (?:single-)?quot\w+ rule|quoting rule")


# ---------------------------------------------------------------------------
# AC-4: create-spec-phase.md (TS3)
# ---------------------------------------------------------------------------


class TestCreateSpecPhaseWiring(unittest.TestCase):
    """AC-4 (FR2, FR3, TS3).

    worker-scope-verify-script task0003: scripts/scope-verify.py takes the
    snapshot and the post-dispatch comparison, so the Pre-dispatch snapshot
    subsection no longer carries a `write_policy.targets` digests table row.
    It cites the owner's `Pre-dispatch verification` instead, and the whole
    Scope verification section names no git command the script now owns.
    """

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CREATE_SPEC_PATH)
        cls.scope = _section(cls.text, "Scope verification", level=2)
        cls.snapshot = _section(cls.text, "Pre-dispatch snapshot", level=3)
        cls.sec9 = _section(cls.text, "9. Spec writer dispatch", level=2)
        cls.sec10 = _section(cls.text, "10. Artifact validation", level=2)
        cls.digest_bullet = _bullet(cls.sec10, "Artifact digests (layer 5)")

    def test_snapshot_section_has_no_targets_digest_table_row(self):
        self.assertNotIn("| `write_policy.targets` digests", self.snapshot)

    def test_snapshot_section_does_not_name_git_hash_object(self):
        self.assertFalse(_names_git_hash_object(self.snapshot))

    def test_snapshot_section_cites_the_owner_pre_dispatch_verification(self):
        self.assertTrue(
            _cites_owner(self.snapshot, "Pre-dispatch verification"), self.snapshot
        )

    def test_section_10_artifact_digests_item_does_not_name_git_hash_object(self):
        self.assertFalse(_names_git_hash_object(self.digest_bullet))

    def test_section_10_artifact_digests_item_cites_layer_5_recording(self):
        self.assertTrue(
            _cites_owner(self.digest_bullet, "Layer 5 recording"), self.digest_bullet
        )
        self.assertIn("phase-state/create-spec.yaml", _norm(self.digest_bullet))

    def test_section_9_cites_pre_dispatch_verification(self):
        self.assertTrue(_cites_owner(self.sec9, "Pre-dispatch verification"))

    def test_sections_9_and_10_do_not_name_git_hash_object(self):
        self.assertFalse(_names_git_hash_object(self.sec9))
        self.assertFalse(_names_git_hash_object(self.sec10))

    def test_snapshot_paragraph_states_the_targets_digest_is_not_a_git_blob_id(self):
        paragraph = _norm(_paragraph(self.snapshot, "not a git blob id"))
        self.assertIn("`Digest definition`", paragraph)
        self.assertIn("references/artifact-digest.md", paragraph)

    def test_snapshot_section_keeps_blob_lookup_and_hashing_out_of_the_snapshot(self):
        flat = _norm(self.snapshot)
        self.assertIn(
            "No whole-tree working-tree-content hashing pass runs here", flat
        )
        self.assertIn(
            "the snapshot lists and hashes no tracked path", flat
        )

    def test_post_dispatch_content_reading_limitation_is_still_present(self):
        post = _section(self.text, "Post-dispatch comparison (in this order)", level=3)
        self.assertIn(
            "read only for a path the comparison already reports as changed",
            _norm(post),
        )

    def test_post_dispatch_comparison_runs_compare_and_names_no_git_hash_object(self):
        post = _section(self.text, "Post-dispatch comparison (in this order)", level=3)
        self.assertIn("scope-verify.py", _norm(post))
        self.assertFalse(_names_git_hash_object(post))

    def test_scope_verification_section_names_no_git_hash_object(self):
        self.assertFalse(_names_git_hash_object(self.scope))


# ---------------------------------------------------------------------------
# AC-5: the other citing sites and the registry (TS11)
# ---------------------------------------------------------------------------


def _site_text(document, section):
    path = PLUGIN_ROOT / document
    text = _read(path)
    heads = {t: lvl for _i, lvl, t in _headings(text)}
    return _section(text, section, level=heads[section])


class TestDispatchSitesRegistry(unittest.TestCase):
    """AC-5, registry half."""

    @classmethod
    def setUpClass(cls):
        cls.rows = _parse_registry(_read(OWNER_PATH))

    def test_registry_lists_the_six_rows_with_their_covers(self):
        actual = {key: covers for key, (_worker, covers) in self.rows.items()}
        self.assertEqual(actual, EXPECTED_REGISTRY)

    def test_every_row_names_one_worker_with_an_agent_definition(self):
        for (document, section), (worker, _covers) in self.rows.items():
            agent = PLUGIN_ROOT / "agents" / f"{worker}.md"
            self.assertTrue(agent.is_file(), f"{document} / {section}: {worker}")

    def test_registry_names_four_distinct_dispatch_workers(self):
        self.assertEqual(len({worker for worker, _c in self.rows.values()}), 4)

    def test_every_registry_row_resolves_to_a_real_section(self):
        for (document, section) in self.rows:
            self.assertTrue((PLUGIN_ROOT / document).is_file(), document)
            _site_text(document, section)  # raises when absent or duplicated

    def test_every_worker_is_covered_for_both_owner_procedures(self):
        by_worker = {}
        for (_doc, _sec), (worker, covers) in self.rows.items():
            by_worker.setdefault(worker, set()).update(covers)
        for worker, covers in by_worker.items():
            self.assertEqual(
                covers,
                {"Pre-dispatch verification", "Layer 5 recording"},
                worker,
            )


class TestEverySiteCitesTheOwner(unittest.TestCase):
    """AC-5, citation half: each registry row's section names the owner path
    and every owner section its `Covers` lists; none restates the owner or
    names the git command."""

    @classmethod
    def setUpClass(cls):
        cls.rows = _parse_registry(_read(OWNER_PATH))

    def test_each_site_section_cites_its_covered_owner_sections(self):
        for (document, section), (_worker, covers) in self.rows.items():
            text = _site_text(document, section)
            for owner_section in covers:
                self.assertTrue(
                    _cites_owner(text, owner_section),
                    f"{document} / {section} lacks a citation of {owner_section}",
                )

    def test_no_site_section_names_git_hash_object(self):
        for (document, section) in self.rows:
            self.assertFalse(
                _names_git_hash_object(_site_text(document, section)),
                f"{document} / {section}",
            )

    def test_no_site_section_restates_the_digest_format_or_procedure(self):
        for (document, section) in self.rows:
            self.assertEqual(
                _restatement_markers_in(_site_text(document, section)),
                [],
                f"{document} / {section}",
            )

    def test_create_plan_phase_never_names_git_hash_object(self):
        self.assertFalse(_names_git_hash_object(_read(CREATE_PLAN_PATH)))

    def test_create_plan_sections_4_and_8_state_the_wiring_and_the_phase_state_file(self):
        sec4 = _norm(_site_text("references/phases/create-plan-phase.md", "4. Planner dispatch"))
        sec8 = _norm(_site_text("references/phases/create-plan-phase.md", "8. Validation"))
        self.assertIn("`write_policy.targets`", sec4)
        self.assertRegex(sec4, r"(?i)before the (?:`Task`|Task) dispatch|before dispatch")
        self.assertIn("phase-state/create-plan.yaml", sec8)
        self.assertIn("layer 5", sec8)

    def test_rework_dispatch_input_paragraph_records_into_rework_yaml(self):
        text = _read(REWORK_SYNTHESIS_PATH)
        sec = _site_text("references/rework-task-synthesis.md", "10. Workflow state transition")
        paragraph = _norm(_paragraph(sec, "Dispatch input (step 2, all four routes)"))
        self.assertIn(OWNER_CITATION, paragraph)
        self.assertIn("phase-state/rework.yaml", paragraph)
        self.assertRegex(paragraph, r"action choice is unchanged")
        self.assertIn("Dispatch input (step 2, all four routes)", text)

    def test_rework_existing_plugin_versioning_sentences_are_intact(self):
        paragraph = _norm(
            _paragraph(
                _site_text("references/rework-task-synthesis.md", "10. Workflow state transition"),
                "Dispatch input (step 2, all four routes)",
            )
        )
        self.assertIn(
            "this document restates neither the field's definition nor its resolution rules",
            paragraph,
        )


# ---------------------------------------------------------------------------
# AC-6: the develop skill's design step branch (TS12)
# ---------------------------------------------------------------------------


class TestDesignStepBranchDigestWiring(unittest.TestCase):
    """AC-6 (FR4, TM-4, TS12)."""

    @classmethod
    def setUpClass(cls):
        text = _read(DEVELOP_SKILL_PATH)
        cls.raw = _section(text, "design ステップ分岐", level=3)
        cls.section = _norm(cls.raw)

    def test_replace_own_is_decided_against_phase_state_design_yaml(self):
        self.assertRegex(
            self.section,
            r"`replace_own`.{0,160}`phase-state/design\.yaml`.{0,160}一致",
        )

    def test_the_comparison_follows_the_owner_including_legacy_records(self):
        self.assertTrue(_cites_owner(self.section, "Legacy records"))

    def test_absent_design_yaml_routes_existing_outputs_to_the_overwrite_gate(self):
        self.assertRegex(
            self.section,
            r"`phase-state/design\.yaml` が無.{0,200}(?:DESIGN\.md|mockup).{0,200}`design\.artifact-overwrite`",
        )
        self.assertIn("references/batch-policies.yaml", self.section)

    def test_the_absent_route_mirrors_legacy_feature_compatibility(self):
        self.assertIn("Legacy feature compatibility", self.section)
        self.assertIn("references/phase-state.md", self.section)

    def test_token_file_actions_stay_with_the_designer_contract(self):
        self.assertRegex(
            self.section,
            r"`tokens\.yaml` / `tokens\.html`.{0,80}designer-contract\.md",
        )

    def test_pre_dispatch_verification_precedes_the_designer_dispatch(self):
        verify_idx = self.section.index("Pre-dispatch verification")
        dispatch_idx = self.section.index("em-workflow:designer")
        self.assertLess(verify_idx, dispatch_idx)

    def test_a_mismatch_means_no_dispatch_stale_and_back_to_step_3(self):
        self.assertRegex(
            self.section,
            r"不一致.{0,60}dispatch しない.{0,100}stale.{0,100}3 に戻",
        )

    def test_layer_4_and_layer_5_recording_into_design_yaml(self):
        self.assertIn("layer 4", self.section)
        self.assertRegex(self.section, r"Scope verification")
        self.assertTrue(_cites_owner(self.section, "Layer 5 recording"))
        self.assertRegex(
            self.section,
            r"`phase-state/design\.yaml`.{0,80}`phase: design`",
        )

    def test_both_token_files_are_recorded_when_written(self):
        self.assertRegex(
            self.section,
            r"`tokens\.yaml` と `tokens\.html`.{0,40}両方.{0,40}記録",
        )

    def test_a_skipped_design_step_dispatches_nothing_and_creates_no_design_yaml(self):
        self.assertRegex(
            self.section,
            r"`skipped`.{0,120}dispatch しない.{0,80}`phase-state/design\.yaml`.{0,40}作らない",
        )

    def test_the_section_does_not_name_git_hash_object_or_restate_the_owner(self):
        self.assertFalse(_names_git_hash_object(self.section))
        self.assertEqual(_restatement_markers_in(self.section), [])

    def test_existing_pinned_phrases_are_intact(self):
        for phrase in (
            "em-workflow:designer",
            "事前条件から再開する",
            "status は 変更しない",
            "`kind: em_workflow` かつ yaml が無く html だけ実在する場合",
            "`designer-contract.md` の対応表どおりに",
        ):
            self.assertIn(phrase, self.section)
        # The raw, line-wrapped form an existing test pins byte-for-byte.
        self.assertIn("status は\n     変更しない", self.raw)
        ordering = [
            self.section.index("`kind: none`"),
            self.section.index("`kind: em_workflow` かつ yaml が無く html だけ実在する場合"),
            self.section.index("`designer-contract.md` の対応表どおりに"),
        ]
        self.assertEqual(ordering, sorted(ordering))


# ---------------------------------------------------------------------------
# artifact-digest-intermediate-symlink task0002 (FR7, NFR3, TS-7)
#
# The script's docstring, the comment attached to `OPEN_FLAGS` and the
# reference's "Calculation" section say that a symlink at any component of a
# path yields `not_a_regular_file`, and that exit code 2 also covers a platform
# that lacks the capabilities the walk needs.
#
# The docstring and the comment are read from the script's file text and
# sliced by line; the reference is sliced by its heading. Nothing here runs
# the script, so these tests do not depend on the walk behaviour (D1).
# Existing test methods above stay unchanged (NFR3, IMPLEMENTATION.md
# "Conventions").
# ---------------------------------------------------------------------------

ANY_COMPONENT_PHRASE = "any of whose components is a symlink"

# A word that widens a statement beyond the final element: "any / every / no /
# other / intermediate ... component(s)", or "intermediate" on its own.
_BROADENING_RE = re.compile(
    r"\b(?:any|every|each|all|no|other|intermediate)\b(?:\s+\w+){0,2}?"
    r"\s+(?:of whose\s+)?components?\b|\bintermediate\b",
    re.IGNORECASE,
)
_FINAL_COMPONENT_RE = re.compile(
    r"\b(?:final|last)\b(?:\s+path)?\s+(?:component|element)\b", re.IGNORECASE
)
_SYMLINK_RULE_RE = re.compile(r"symlink|follow|resolv", re.IGNORECASE)
_NO_FOLLOW_ANY_COMPONENT_RE = re.compile(
    r"\b(?:any|every|no)\b(?:\s+\w+){0,2}?\s+(?:of whose\s+)?components?\b",
    re.IGNORECASE,
)


def _script_docstring():
    return ast.get_docstring(ast.parse(_read(SCRIPT_PATH))) or ""


def _indent_of(line):
    return len(line) - len(line.lstrip(" "))


def _docstring_entry(docstring, first_line_pattern):
    """The one docstring line that matches `first_line_pattern`, with its
    continuation lines: the following non-blank lines indented deeper than it.
    Exactly one line must match."""
    lines = docstring.splitlines()
    hits = [i for i, line in enumerate(lines) if re.search(first_line_pattern, line)]
    if len(hits) != 1:
        raise AssertionError(
            f"expected exactly one docstring line matching {first_line_pattern!r}, "
            f"found {len(hits)}"
        )
    start = hits[0]
    collected = [lines[start]]
    for follower in lines[start + 1:]:
        if not follower.strip() or _indent_of(follower) <= _indent_of(lines[start]):
            break
        collected.append(follower)
    return "\n".join(collected)


def _open_flags_comment(source):
    """The text of the comment block attached to (directly above) the
    `OPEN_FLAGS` assignment, whitespace-normalized, without the `#` marks."""
    lines = source.splitlines()
    hits = [i for i, line in enumerate(lines) if line.startswith("OPEN_FLAGS")]
    if len(hits) != 1:
        raise AssertionError(f"expected one OPEN_FLAGS assignment, found {len(hits)}")
    block = []
    idx = hits[0] - 1
    while idx >= 0 and lines[idx].startswith("#"):
        block.append(lines[idx].lstrip("#").strip())
        idx -= 1
    if not block:
        raise AssertionError("OPEN_FLAGS has no attached comment")
    return _norm(" ".join(reversed(block)))


def _states_no_follow_for_any_component(text):
    """True when the text speaks of any / every / no component of the path and
    of a symlink."""
    flat = _norm(text)
    return bool(_NO_FOLLOW_ANY_COMPONENT_RE.search(flat)) and "symlink" in flat


def _final_component_limited_sentences(text):
    """Sentences that bind the no-follow rule to the final (or last) element
    alone: they name the final or last component or element and a
    symlink / follow / resolve rule, and carry no widening word."""
    flagged = []
    for sentence in re.split(r"(?<=[.!?;])\s+", _norm(text)):
        if (
            _FINAL_COMPONENT_RE.search(sentence)
            and _SYMLINK_RULE_RE.search(sentence)
            and not _BROADENING_RE.search(sentence)
        ):
            flagged.append(sentence)
    return flagged


def _phrase_count(text, phrase):
    return _norm(text).count(phrase)


def _occurrences_outside_section(text, title, phrase, level=2):
    """How many occurrences of `phrase` in the whole document fall outside the
    section `title`."""
    return _phrase_count(text, phrase) - _phrase_count(
        _section(text, title, level=level), phrase
    )


class TestIntermediateSymlinkMatchersFireOnForgedText(unittest.TestCase):
    """Every absence assertion below is paired with a forged-text case."""

    def test_final_component_limit_matcher_fires(self):
        for forged in (
            "The final path component is never resolved through a symlink.",
            "Only the last component is checked for a symlink.",
            "A symlink in the final element is not followed.",
        ):
            with self.subTest(forged=forged):
                self.assertTrue(_final_component_limited_sentences(forged), forged)

    def test_final_component_limit_matcher_passes_widened_wording(self):
        for sentence in (
            "No component of the path is followed as a symlink.",
            "A symlink at any component, the final one included, is not followed.",
            "This set opens the final element without following a symlink, and "
            "no component of the path is followed.",
            "The intermediate components and the final element are opened "
            "without following a symlink.",
            "This set opens the final element and never waits on a FIFO.",
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(_final_component_limited_sentences(sentence), [])

    def test_any_component_matcher_requires_a_component_scope_and_a_symlink(self):
        self.assertTrue(
            _states_no_follow_for_any_component(
                "a path any of whose components is a symlink"
            )
        )
        self.assertTrue(
            _states_no_follow_for_any_component(
                "No component of the path is followed as a symlink"
            )
        )
        self.assertFalse(
            _states_no_follow_for_any_component(
                "The final path component is never resolved through a symlink"
            )
        )
        self.assertFalse(_states_no_follow_for_any_component("any component"))

    def test_outside_section_counter_fires_on_a_repeat_elsewhere(self):
        phrase = "any of whose components is a symlink"
        inside_only = (
            "## Calculation\nA path any of whose\ncomponents is a symlink.\n"
            "## Other\nnothing\n"
        )
        repeated = inside_only + "## Third\nany of whose components is a symlink\n"
        self.assertEqual(
            _occurrences_outside_section(inside_only, "Calculation", phrase), 0
        )
        self.assertEqual(
            _occurrences_outside_section(repeated, "Calculation", phrase), 1
        )

    def test_docstring_entry_slicer_takes_continuation_lines_only(self):
        doc = (
            "Error tokens:\n"
            "    a_token   first line\n"
            "              continuation\n"
            "    b_token   next entry\n"
        )
        entry = _docstring_entry(doc, r"^\s+a_token\s")
        self.assertIn("continuation", entry)
        self.assertNotIn("b_token", entry)
        with self.assertRaises(AssertionError):
            _docstring_entry(doc, r"^\s+missing_token\s")

    def test_open_flags_comment_reader_takes_the_attached_block_only(self):
        source = (
            "X = 1\n\n# not attached\n\n# first\n# second\nOPEN_FLAGS = (\n    1\n)\n"
        )
        self.assertEqual(_open_flags_comment(source), "first second")
        with self.assertRaises(AssertionError):
            _open_flags_comment("OPEN_FLAGS = 0\n")


class TestScriptDocstringIntermediateSymlink(unittest.TestCase):
    """AC-1 and the docstring half of AC-2 (FR7, TS-7)."""

    @classmethod
    def setUpClass(cls):
        cls.docstring = _script_docstring()
        cls.token_line = _docstring_entry(cls.docstring, r"^\s+not_a_regular_file\s{2,}")
        cls.entry_kinds = _paragraph(cls.docstring, "Entry kinds:")
        cls.exit_two = _docstring_entry(cls.docstring, r"^\s+2\s{2,}")

    def test_ac1_token_line_says_a_symlink_at_any_component_yields_the_token(self):
        flat = _norm(self.token_line)
        self.assertTrue(_states_no_follow_for_any_component(flat), flat)
        self.assertIn("not_a_regular_file", flat)

    def test_ac1_token_line_keeps_the_final_element_kinds(self):
        flat = _norm(self.token_line)
        for kind in ("directory", "symlink", "FIFO", "device", "socket"):
            self.assertIn(kind, flat)

    def test_ac1_entry_kinds_says_no_component_is_followed_as_a_symlink(self):
        flat = _norm(self.entry_kinds)
        self.assertTrue(_states_no_follow_for_any_component(flat), flat)
        self.assertIn("not_a_regular_file", flat)

    def test_ac1_token_line_does_not_limit_the_rule_to_the_final_component(self):
        self.assertEqual(_final_component_limited_sentences(self.token_line), [])

    def test_ac1_entry_kinds_does_not_limit_the_rule_to_the_final_component(self):
        self.assertEqual(_final_component_limited_sentences(self.entry_kinds), [])

    def test_ac2_exit_code_2_line_includes_the_missing_capability_case(self):
        flat = _norm(self.exit_two)
        self.assertRegex(flat, r"\bplatform\b[^.;]*\black")
        self.assertIn("descriptor-relative open", flat)
        self.assertIn("no-follow", flat)
        self.assertIn("directory-only", flat)

    def test_ac2_exit_code_2_line_prints_no_array(self):
        self.assertIn("no array", _norm(self.exit_two))

    def test_ac2_exit_code_2_line_keeps_the_existing_cases(self):
        flat = _norm(self.exit_two)
        self.assertIn("usage on stderr", flat)
        self.assertIn("not valid UTF-8", flat)
        self.assertIn("internal failure", flat)


class TestOpenFlagsCommentIntermediateSymlink(unittest.TestCase):
    """The comment half of AC-2 (FR7, TS-7)."""

    @classmethod
    def setUpClass(cls):
        cls.comment = _open_flags_comment(_read(SCRIPT_PATH))

    def test_ac2_comment_states_that_no_component_of_the_path_is_followed(self):
        self.assertRegex(
            self.comment, r"(?i)\bno component of the path\b[^.]{0,40}\bfollowed\b"
        )

    def test_ac2_comment_says_intermediate_components_are_opened_as_directories(self):
        self.assertRegex(self.comment, r"(?i)\bintermediate components\b")
        self.assertRegex(self.comment, r"(?i)\bas directories\b")

    def test_ac2_comment_still_covers_the_final_element(self):
        self.assertIn("final element", self.comment)
        self.assertRegex(self.comment, r"(?i)without following a symlink")

    def test_ac2_comment_does_not_imply_only_the_final_component_is_protected(self):
        self.assertEqual(_final_component_limited_sentences(self.comment), [])
        self.assertNotRegex(
            self.comment, r"(?i)\bonly (?:the )?(?:final|last)\b"
        )

    def test_ac2_open_flags_keeps_its_name_as_a_module_constant(self):
        tree = ast.parse(_read(SCRIPT_PATH))
        names = {
            target.id
            for node in tree.body
            if isinstance(node, ast.Assign)
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        self.assertIn("OPEN_FLAGS", names)


class TestCalculationIntermediateSymlink(unittest.TestCase):
    """AC-3 and AC-4 (FR7, TS-7): the reference's "Calculation" section."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(OWNER_PATH)
        cls.raw = _section(cls.text, "Calculation", level=2)
        cls.not_a_regular_file = _norm(_bullet(cls.raw, "`not_a_regular_file`"))
        cls.exit_two = _norm(_bullet(cls.raw, "`2`"))

    def test_ac3_not_a_regular_file_item_names_a_symlink_at_any_component(self):
        self.assertIn(
            "or a path any of whose components is a symlink", self.not_a_regular_file
        )

    def test_ac3_not_a_regular_file_item_keeps_the_final_element_kinds(self):
        for kind in ("directory", "symlink", "FIFO", "device", "socket"):
            self.assertIn(kind, self.not_a_regular_file)

    def test_ac3_exit_code_2_item_includes_the_missing_capability_case(self):
        self.assertRegex(self.exit_two, r"\bplatform\b[^.;]*\black")
        self.assertIn("descriptor-relative open", self.exit_two)
        self.assertIn("no-follow", self.exit_two)
        self.assertIn("directory-only", self.exit_two)

    def test_ac3_exit_code_2_item_keeps_the_existing_cases_and_no_array(self):
        self.assertIn("no argument was given", self.exit_two)
        self.assertIn("not valid UTF-8", self.exit_two)
        self.assertIn("failed unexpectedly", self.exit_two)
        self.assertIn("standard output carries no array", self.exit_two)

    def test_ac4_the_phrase_occurs_in_the_calculation_section(self):
        self.assertGreaterEqual(_phrase_count(self.raw, ANY_COMPONENT_PHRASE), 1)

    def test_ac4_the_phrase_occurs_nowhere_outside_the_calculation_section(self):
        self.assertEqual(
            _occurrences_outside_section(
                self.text, "Calculation", ANY_COMPONENT_PHRASE
            ),
            0,
        )

    def test_ac4_no_dispatch_site_section_repeats_the_phrase(self):
        for (document, section) in _parse_registry(self.text):
            self.assertNotIn(
                ANY_COMPONENT_PHRASE,
                _norm(_site_text(document, section)),
                f"{document} / {section}",
            )


# ---------------------------------------------------------------------------
# artifact-digest-empty-targets task0001 (FR1, FR2, FR4, NFR3)
#
# `Pre-dispatch verification` says what happens when zero targets require an
# `expect_digest`; `Layer 5 recording` says what happens when
# `written_artifacts` has zero entries. In both cases `Calculation` is not run,
# because a call with no argument exits with code 2 and the owner's procedure
# reads that as a mismatch or a failure.
#
# Each section is cut out by its heading and whitespace-normalized; the tests
# check that key phrases are present and where they sit relative to the
# `Calculation` step, never a whole sentence or a line position. Existing test
# methods above stay unchanged.
# ---------------------------------------------------------------------------

# "zero ... require `expect_digest`": the count is keyed on the requirement the
# write-policy model assigns to an action, not on the value of a field.
_ZERO_TARGETS_RE = r"\bzero\b.{0,60}\brequires?\s+`expect_digest`"
# "`written_artifacts` ... zero entries".
_ZERO_ARTIFACTS_RE = r"`written_artifacts`.{0,40}\bzero entries\b"
_CALCULATION_NOT_RUN_RE = r"`Calculation` is not run"
_VERIFICATION_SUCCEEDS_RE = r"\bverification succeeds\b"
_NOT_A_MISMATCH_RE = r"\bnot a mismatch\b"
_NOTHING_RECORDED_RE = r"\bnothing is recorded\b"
# The existing step each zero-count rule must come ahead of.
_VERIFY_CALCULATION_STEP_RE = r"runs `Calculation` over"
_RECORD_CALCULATION_STEP_RE = r"one `Calculation` call over every `written_artifacts` path"
# How far after the zero-count phrase its consequences must appear.
_RULE_WINDOW = 400


def _precedes(flat, first_pattern, second_pattern):
    """True when both patterns match and the first match starts before the
    second one."""
    first = re.search(first_pattern, flat)
    second = re.search(second_pattern, flat)
    return bool(first and second and first.start() < second.start())


def _follows_within(flat, anchor_pattern, later_pattern, window=_RULE_WINDOW):
    """True when `later_pattern` matches within `window` characters after the
    start of the first match of `anchor_pattern`."""
    anchor = re.search(anchor_pattern, flat)
    if not anchor:
        return False
    return bool(
        re.search(later_pattern, flat[anchor.start():anchor.start() + window])
    )


class TestEmptyTargetsMatchersFireOnForgedText(unittest.TestCase):
    """The matchers below fire on crafted text and stay quiet on text that
    does not state the rule."""

    def test_zero_targets_matcher_requires_the_expect_digest_requirement(self):
        for forged in (
            "When zero targets require `expect_digest`, nothing is checked.",
            "When zero `write_policy.targets` entries require `expect_digest`, "
            "nothing is checked.",
        ):
            with self.subTest(forged=forged):
                self.assertTrue(re.search(_ZERO_TARGETS_RE, _norm(forged)), forged)

    def test_zero_targets_matcher_ignores_wording_about_null_values(self):
        for forged in (
            "When every `expect_digest` is null, nothing is checked.",
            "When no target carries a non-null `expect_digest`, nothing is checked.",
            "A target whose action requires `expect_digest` is checked.",
        ):
            with self.subTest(forged=forged):
                self.assertIsNone(re.search(_ZERO_TARGETS_RE, _norm(forged)), forged)

    def test_zero_artifacts_matcher_is_tied_to_written_artifacts(self):
        self.assertTrue(
            re.search(
                _ZERO_ARTIFACTS_RE,
                "when the result's `written_artifacts` has zero entries,",
            )
        )
        self.assertIsNone(
            re.search(_ZERO_ARTIFACTS_RE, "when the result has zero entries,")
        )

    def test_precedes_helper_checks_order_and_presence(self):
        self.assertTrue(_precedes("a then b", r"a", r"b"))
        self.assertFalse(_precedes("b then a", r"a", r"b"))
        self.assertFalse(_precedes("only a", r"a", r"b"))
        self.assertFalse(_precedes("only b", r"a", r"b"))

    def test_follows_within_helper_bounds_the_window(self):
        self.assertTrue(_follows_within("a" + " " * 5 + "b", r"a", r"b", window=10))
        self.assertFalse(_follows_within("a" + " " * 50 + "b", r"a", r"b", window=10))
        self.assertFalse(_follows_within("b only", r"a", r"b", window=10))

    def test_a_phrase_in_another_section_does_not_satisfy_a_sliced_check(self):
        forged = (
            "## Pre-dispatch verification\n\nNothing about zero here.\n\n"
            "## Layer 5 recording\n\nWhen zero targets require `expect_digest`,\n"
            "`Calculation` is not run.\n"
        )
        sliced = _norm(_section(forged, "Pre-dispatch verification", level=2))
        self.assertIsNone(re.search(_ZERO_TARGETS_RE, sliced))
        self.assertIsNone(re.search(_CALCULATION_NOT_RUN_RE, sliced))


class TestPreDispatchZeroTargets(unittest.TestCase):
    """AC-1 (FR1, TM-1): the zero-target rule of `Pre-dispatch verification`."""

    @classmethod
    def setUpClass(cls):
        cls.section = _norm(
            _section(_read(OWNER_PATH), "Pre-dispatch verification", level=2)
        )

    def test_ac1_zero_count_phrase_is_tied_to_the_expect_digest_requirement(self):
        self.assertRegex(self.section, _ZERO_TARGETS_RE)

    def test_ac1_states_that_calculation_is_not_run(self):
        self.assertRegex(self.section, _CALCULATION_NOT_RUN_RE)

    def test_ac1_states_that_the_verification_succeeds_and_is_not_a_mismatch(self):
        self.assertRegex(self.section, _VERIFICATION_SUCCEEDS_RE)
        self.assertRegex(self.section, _NOT_A_MISMATCH_RE)

    def test_ac1_the_consequences_sit_with_the_zero_count_phrase(self):
        for consequence in (
            _CALCULATION_NOT_RUN_RE,
            _VERIFICATION_SUCCEEDS_RE,
            _NOT_A_MISMATCH_RE,
        ):
            with self.subTest(consequence=consequence):
                self.assertTrue(
                    _follows_within(self.section, _ZERO_TARGETS_RE, consequence),
                    consequence,
                )

    def test_ac1_the_dispatch_proceeds_in_the_zero_case(self):
        self.assertTrue(
            _follows_within(
                self.section, _ZERO_TARGETS_RE, r"\bdispatch proceeds\b"
            )
        )

    def test_ac1_the_zero_rule_comes_ahead_of_the_calculation_step(self):
        self.assertTrue(
            _precedes(self.section, _ZERO_TARGETS_RE, _VERIFY_CALCULATION_STEP_RE),
            self.section,
        )

    def test_ac1_an_empty_list_and_an_all_create_list_both_count_as_zero(self):
        self.assertRegex(self.section, r"empty `targets` list")
        self.assertRegex(self.section, r"no entry requires `expect_digest`")
        self.assertRegex(self.section, r"all `create`")

    def test_ac1_one_or_more_targets_keep_the_existing_procedure(self):
        self.assertRegex(
            self.section,
            r"one or more targets require `expect_digest`.{0,120}unchanged",
        )

    def test_ac1_the_existing_mismatch_conditions_are_kept(self):
        self.assertRegex(self.section, r"`sha256` differs from its `expect_digest`")
        self.assertRegex(self.section, r"carries an `error`")
        self.assertRegex(self.section, r"quoting rule keeps out of a command")
        self.assertRegex(self.section, r"exit code of `2`")


class TestLayer5ZeroArtifacts(unittest.TestCase):
    """AC-2 (FR2, TM-2): the zero-artifact rule of `Layer 5 recording`."""

    @classmethod
    def setUpClass(cls):
        cls.section = _norm(_section(_read(OWNER_PATH), "Layer 5 recording", level=2))

    def test_ac2_zero_count_phrase_is_tied_to_written_artifacts(self):
        self.assertRegex(self.section, _ZERO_ARTIFACTS_RE)

    def test_ac2_states_that_calculation_is_not_run(self):
        self.assertRegex(self.section, _CALCULATION_NOT_RUN_RE)

    def test_ac2_states_that_nothing_is_recorded(self):
        self.assertRegex(self.section, _NOTHING_RECORDED_RE)

    def test_ac2_the_consequences_sit_with_the_zero_count_phrase(self):
        for consequence in (_CALCULATION_NOT_RUN_RE, _NOTHING_RECORDED_RE):
            with self.subTest(consequence=consequence):
                self.assertTrue(
                    _follows_within(self.section, _ZERO_ARTIFACTS_RE, consequence),
                    consequence,
                )

    def test_ac2_an_empty_completed_result_is_left_to_another_layers_rules(self):
        self.assertRegex(self.section, r"empty `completed` result is acceptable")
        self.assertRegex(self.section, r"not decided here")
        self.assertRegex(self.section, r"rules of the layer that handles")
        self.assertTrue(
            _follows_within(
                self.section, _ZERO_ARTIFACTS_RE, r"not decided here", window=600
            )
        )

    def test_ac2_the_zero_rule_comes_ahead_of_the_calculation_step(self):
        self.assertTrue(
            _precedes(self.section, _ZERO_ARTIFACTS_RE, _RECORD_CALCULATION_STEP_RE),
            self.section,
        )

    def test_ac2_one_or_more_entries_keep_the_existing_procedure(self):
        self.assertRegex(
            self.section, r"one or more entries.{0,160}unchanged"
        )
        self.assertRegex(self.section, _RECORD_CALCULATION_STEP_RE)
        self.assertRegex(self.section, r"error element\b.{0,120}fails layer 5")
        self.assertRegex(self.section, r"an exit code of `2`")



# ---------------------------------------------------------------------------
# rework-replan-artifact-digest task0001 (FR1 to FR7, NFR3, NFR4; TS-1 to TS-4)
#
# create-plan's per-target action decision also accepts a match against the
# last `artifacts` entry for the path in `phase-state/rework.yaml`. The rule
# is owned by spec-writer-contract.md, "How the orchestrator chooses each
# target's action before dispatch". create-plan-phase.md section 4, the part
# of section 13 before its subsection, and the subsection "Feature-docs
# correction dispatch" cite that section by path and section name and state
# none of the rule.
#
# Each document is cut out by its heading and whitespace-normalized; the tests
# check key tokens and phrases, never a whole sentence or a line position.
# Every presence matcher has a forged copy on which it fails, and every
# absence matcher has a forged copy on which it fires. Existing test methods
# above stay unchanged.
# ---------------------------------------------------------------------------

SPEC_WRITER_CONTRACT_PATH = (
    PLUGIN_ROOT / "references" / "contracts" / "spec-writer-contract.md"
)
ACTION_CHOICE_PATH_CITATION = "references/contracts/spec-writer-contract.md"
ACTION_CHOICE_TITLE = (
    "How the orchestrator chooses each target's action before dispatch"
)
SECTION_4_TITLE = "4. Planner dispatch"
SECTION_13_TITLE = "13. Final-path correction dispatch"
FEATURE_DOCS_CORRECTION_TITLE = "Feature-docs correction dispatch"
REWORK_YAML = "phase-state/rework.yaml"

# How far after the owner path the section name may appear in a citation.
_CITATION_WINDOW = 200

# The statements the owner section makes about create-plan's planning-lineage
# rule: (test scenario, label, pattern, token). `pattern` is matched against
# the whitespace-normalized section, case-insensitively. `token` is a text
# whose removal from the section must make the pattern fail (the forged copy).
OWNER_STATEMENTS = (
    (
        "TS-1",
        "last entry for the path in phase-state/create-plan.yaml",
        r"last `artifacts` entry for that path in `phase-state/create-plan\.yaml`",
        "phase-state/create-plan.yaml",
    ),
    (
        "TS-1",
        "last entry for the path in phase-state/rework.yaml",
        r"last `artifacts` entry for that path in `phase-state/rework\.yaml`",
        REWORK_YAML,
    ),
    (
        "TS-1",
        "replace_own for a match",
        r"`replace_own`.{0,300}last `artifacts` entry for that path in "
        r"`phase-state/create-plan\.yaml`",
        "`replace_own`",
    ),
    (
        "TS-1",
        "earlier entries and other paths do not count",
        r"earlier entries for the same path",
        "earlier entries for the same path",
    ),
    (
        "TS-1",
        "other phase-state files do not count",
        r"other phase-state files do not count",
        "other phase-state files do not count",
    ),
    (
        "TS-1",
        "scope: re-planning after a spec-change transition or a tier upgrade",
        r"re-planning after a spec-change transition or a tier upgrade",
        "re-planning after a spec-change transition or a tier upgrade",
    ),
    (
        "TS-1",
        "scope: the section 4 planner dispatch",
        r"`references/phases/create-plan-phase\.md` section 4",
        "`references/phases/create-plan-phase.md` section 4",
    ),
    (
        "TS-1",
        "scope: the section 13 final-path correction dispatch",
        r"final-path correction dispatch",
        "final-path correction dispatch",
    ),
    (
        "TS-1",
        "scope: the section 13 feature-docs correction dispatch",
        r"feature-docs correction dispatch",
        "feature-docs correction dispatch",
    ),
    (
        "TS-2",
        "no match: the create-plan.artifact-overwrite gate",
        r"\bneither\b.{0,200}`create-plan\.artifact-overwrite`",
        "`create-plan.artifact-overwrite`",
    ),
    (
        "TS-2",
        "no match: the batch-policies.yaml decision",
        r"`create-plan\.artifact-overwrite`.{0,200}"
        r"`references/batch-policies\.yaml`",
        "`references/batch-policies.yaml`",
    ),
    (
        "TS-2",
        "no other condition gives replace_own",
        r"no other condition gives `replace_own`",
        "other condition gives `replace_own`",
    ),
    (
        "TS-3",
        "rework.yaml counts only for phase rework and a matching feature",
        r"phase `rework`.{0,60}feature equal to the workflow's feature",
        "feature equal to the workflow's feature",
    ),
    (
        "TS-3",
        "no record: an absent file",
        r"\babsent file\b",
        "absent file",
    ),
    (
        "TS-3",
        "no record: an unreadable or malformed file",
        r"unreadable or malformed file",
        "unreadable or malformed file",
    ),
    (
        "TS-3",
        "no record: a mismatched phase or feature",
        r"mismatched phase or feature",
        "mismatched phase or feature",
    ),
    (
        "TS-3",
        "no record: no artifacts entry for the path",
        r"no `artifacts` entry for the path",
        "no `artifacts` entry for the path",
    ),
    (
        "TS-3",
        "no record is counted as no record from rework.yaml",
        r"\bno record from `phase-state/rework\.yaml`",
        "no record from `phase-state/rework.yaml`",
    ),
    (
        "TS-3",
        "the decision then rests on create-plan.yaml alone",
        r"rests on the `phase-state/create-plan\.yaml` comparison alone",
        "comparison alone",
    ),
    (
        "TS-3",
        "rework.yaml recorded values follow Legacy records",
        r"`phase-state/rework\.yaml`.{0,250}"
        r"`references/artifact-digest\.md` \"Legacy records\"",
        "\"Legacy records\"",
    ),
)


def _owner_section_of(contract_text):
    return _norm(_section(contract_text, ACTION_CHOICE_TITLE, level=2))


def _statements_of(scenario):
    return [entry for entry in OWNER_STATEMENTS if entry[0] == scenario]


def _statement_gaps(flat, statements=OWNER_STATEMENTS):
    """Labels of the statements whose pattern does not match `flat`."""
    return [
        label
        for _scenario, label, pattern, _token in statements
        if not re.search(pattern, flat, re.IGNORECASE)
    ]


def _section_head(text, title, level):
    """The body of the one heading `title`, up to the next heading of any
    level: for a level-2 section, the part before its first subsection."""
    _section(text, title, level=level)  # exactly one such heading
    lines = text.splitlines()
    heads = _headings(text)
    for pos, (start, lvl, head_title) in enumerate(heads):
        if head_title == title and lvl == level:
            end = heads[pos + 1][0] if pos + 1 < len(heads) else len(lines)
            return "\n".join(lines[start + 1:end])
    raise AssertionError(f"no heading {title!r}")


def _cites_action_choice_owner(text):
    """True when the (whitespace-normalized) text names the contract path and,
    within a citation's reach after it, the owner section's name."""
    flat = _norm(text)
    start = flat.find(ACTION_CHOICE_PATH_CITATION)
    while start != -1:
        reach = flat[start:start + len(ACTION_CHOICE_PATH_CITATION) + _CITATION_WINDOW]
        if ACTION_CHOICE_TITLE in reach:
            return True
        start = flat.find(ACTION_CHOICE_PATH_CITATION, start + 1)
    return False


def _names_rework_yaml(text):
    return REWORK_YAML in text


def _site_slices(create_plan_text):
    """The three create-plan citation sites, by label."""
    return {
        "section 4": _section(create_plan_text, SECTION_4_TITLE, level=2),
        "section 13 before its subsection": _section_head(
            create_plan_text, SECTION_13_TITLE, level=2
        ),
        "Feature-docs correction dispatch": _section(
            create_plan_text, FEATURE_DOCS_CORRECTION_TITLE, level=3
        ),
    }


_FORGED_CITATION = (
    "The orchestrator chooses the action of each `write_policy.targets` entry by "
    "`references/contracts/spec-writer-contract.md`, \"How the orchestrator "
    "chooses each target's action before dispatch\"."
)


class TestPlanningLineageMatchersFireOnForgedText(unittest.TestCase):
    """TS-1 to TS-4 non-vacuity: each presence matcher fails on a forged copy
    that lacks its statement, and each absence matcher fires on a forged copy
    that carries the token."""

    @classmethod
    def setUpClass(cls):
        cls.contract = _read(SPEC_WRITER_CONTRACT_PATH)
        cls.owner = _owner_section_of(cls.contract)

    def test_each_owner_statement_fails_on_the_section_without_its_token(self):
        for _scenario, label, pattern, token in OWNER_STATEMENTS:
            with self.subTest(statement=label):
                self.assertIn(
                    token, self.owner,
                    "the forged copy would equal the section; the token "
                    "must be in the owner section for this check to mean "
                    "anything",
                )
                forged = _norm(self.owner.replace(token, ""))
                self.assertIsNone(
                    re.search(pattern, forged, re.IGNORECASE),
                    f"statement still matches without {token!r}",
                )
                self.assertIn(label, _statement_gaps(forged))

    def test_the_rework_yaml_statement_is_the_one_that_fails_without_rework_yaml(self):
        forged = _norm(self.owner.replace(REWORK_YAML, ""))
        gaps = _statement_gaps(forged)
        self.assertIn("last entry for the path in phase-state/rework.yaml", gaps)
        self.assertNotIn(
            "last entry for the path in phase-state/create-plan.yaml", gaps
        )

    def test_the_owner_statements_do_not_count_as_satisfied_outside_the_section(self):
        # The rule sits in the next section instead of the owner section: the
        # slice by heading must not find it.
        forged = (
            f"## {ACTION_CHOICE_TITLE}\n\nthe introductory paragraph only.\n\n"
            "## `completed` payload\n\n" + self.owner + "\n"
        )
        sliced = _owner_section_of(forged)
        self.assertEqual(
            len(_statement_gaps(sliced)), len(OWNER_STATEMENTS)
        )

    def test_the_owner_section_slice_matches_exactly_one_heading(self):
        with self.assertRaises(AssertionError):
            _owner_section_of("## Something else\n\ntext\n")
        with self.assertRaises(AssertionError):
            _owner_section_of(
                f"## {ACTION_CHOICE_TITLE}\n\na\n\n## {ACTION_CHOICE_TITLE}\n\nb\n"
            )

    def test_git_hash_object_fires_on_a_forged_owner_section(self):
        forged = self.owner + " compare it with `git hash-object --` first."
        self.assertTrue(_names_git_hash_object(forged))
        self.assertFalse(_names_git_hash_object(self.owner))

    def test_citation_matcher_accepts_the_citation_and_rejects_forged_copies(self):
        self.assertTrue(_cites_action_choice_owner(_FORGED_CITATION))
        self.assertTrue(
            _cites_action_choice_owner(
                "see `references/contracts/spec-writer-contract.md`,\n"
                "\"How the orchestrator chooses each\ntarget's action before "
                "dispatch\""
            )
        )
        without_path = _FORGED_CITATION.replace(ACTION_CHOICE_PATH_CITATION, "")
        without_title = _FORGED_CITATION.replace(ACTION_CHOICE_TITLE, "")
        self.assertFalse(_cites_action_choice_owner(without_path))
        self.assertFalse(_cites_action_choice_owner(without_title))
        self.assertFalse(_cites_action_choice_owner(""))
        far_title = (
            "`references/contracts/spec-writer-contract.md` "
            + "x " * (_CITATION_WINDOW // 2 + 50)
            + ACTION_CHOICE_TITLE
        )
        self.assertFalse(_cites_action_choice_owner(far_title))

    def test_absence_matchers_fire_on_a_forged_site_slice(self):
        site = _FORGED_CITATION
        self.assertFalse(_names_git_hash_object(site))
        self.assertEqual(_restatement_markers_in(site), [])
        self.assertFalse(_names_rework_yaml(site))
        self.assertTrue(
            _names_git_hash_object(site + " hash it with `git hash-object --`.")
        )
        self.assertTrue(
            _restatement_markers_in(site + " It hashes the file's raw bytes.")
        )
        self.assertTrue(
            _names_rework_yaml(site + " It reads `phase-state/rework.yaml`.")
        )

    def test_rework_yaml_probe_is_not_part_of_the_restatement_marker_list(self):
        # The marker list is also applied to references/rework-task-synthesis.md
        # section 10, which names `phase-state/rework.yaml` by design.
        self.assertEqual(
            _restatement_markers_in("it writes `phase-state/rework.yaml`"), []
        )
        self.assertTrue(_names_rework_yaml("it writes `phase-state/rework.yaml`"))

    def test_section_13_head_slice_stops_before_the_subsection(self):
        forged = (
            f"## {SECTION_13_TITLE}\n\n**Pre-dispatch.** no citation here.\n\n"
            f"### {FEATURE_DOCS_CORRECTION_TITLE}\n\n{_FORGED_CITATION}\n\n"
            "## 14. Next\n\ntext\n"
        )
        slices = _site_slices(
            "## 4. Planner dispatch\n\ntext\n\n## 5. Question loop\n\nx\n\n"
            + forged
        )
        self.assertFalse(
            _cites_action_choice_owner(slices["section 13 before its subsection"])
        )
        self.assertTrue(
            _cites_action_choice_owner(slices["Feature-docs correction dispatch"])
        )

    def test_section_13_head_slice_keeps_the_text_before_the_first_subsection(self):
        forged = (
            f"## {SECTION_13_TITLE}\n\n{_FORGED_CITATION}\n\n"
            f"### {FEATURE_DOCS_CORRECTION_TITLE}\n\nno citation here.\n"
        )
        head = _section_head(forged, SECTION_13_TITLE, level=2)
        self.assertTrue(_cites_action_choice_owner(head))
        sub = _section(forged, FEATURE_DOCS_CORRECTION_TITLE, level=3)
        self.assertFalse(_cites_action_choice_owner(sub))

    def test_section_slices_reject_a_missing_site(self):
        with self.assertRaises(AssertionError):
            _site_slices("## 4. Planner dispatch\n\ntext\n")


class TestActionChoiceOwnerStatesPlanningLineageRule(unittest.TestCase):
    """TS-1, TS-2, TS-3 (AC-1, AC-2, AC-3): the owner section of
    spec-writer-contract.md states create-plan's planning-lineage rule."""

    @classmethod
    def setUpClass(cls):
        cls.contract = _read(SPEC_WRITER_CONTRACT_PATH)
        cls.owner = _owner_section_of(cls.contract)

    def _assert_scenario_statements(self, scenario):
        statements = _statements_of(scenario)
        self.assertTrue(statements, scenario)
        for _scenario, label, pattern, _token in statements:
            with self.subTest(statement=label):
                self.assertRegex(self.owner, f"(?i){pattern}")

    def test_ts1_names_both_phase_state_files_with_the_last_entry_rule_and_the_scope(self):
        self._assert_scenario_statements("TS-1")

    def test_ts2_routes_a_create_plan_target_with_no_match_to_the_gate_and_batch_policy(self):
        self._assert_scenario_statements("TS-2")

    def test_ts3_states_the_rework_yaml_read_conditions_and_legacy_records(self):
        self._assert_scenario_statements("TS-3")

    def test_ts3_owner_section_does_not_name_git_hash_object(self):
        self.assertFalse(_names_git_hash_object(self.owner))

    def test_no_owner_statement_is_left_unchecked(self):
        self.assertEqual(_statement_gaps(self.owner), [])


class TestCreatePlanSitesCiteActionChoiceOwner(unittest.TestCase):
    """TS-4 (AC-4): create-plan-phase.md section 4, the part of section 13
    before its subsection, and the subsection each cite the owner by path and
    section name, and restate none of it."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CREATE_PLAN_PATH)
        cls.slices = _site_slices(cls.text)

    def test_there_are_exactly_three_sites(self):
        self.assertEqual(len(self.slices), 3)

    def test_ts4_each_site_cites_the_owner_path_and_section_name(self):
        for label, body in self.slices.items():
            with self.subTest(site=label):
                self.assertTrue(
                    _cites_action_choice_owner(body),
                    f"{label} lacks a citation of "
                    f"{ACTION_CHOICE_PATH_CITATION} / {ACTION_CHOICE_TITLE}",
                )

    def test_ts4_no_site_names_git_hash_object(self):
        for label, body in self.slices.items():
            with self.subTest(site=label):
                self.assertFalse(_names_git_hash_object(body))

    def test_ts4_no_site_carries_a_restatement_marker(self):
        for label, body in self.slices.items():
            with self.subTest(site=label):
                self.assertEqual(_restatement_markers_in(body), [])

    def test_ts4_no_site_names_phase_state_rework_yaml(self):
        for label, body in self.slices.items():
            with self.subTest(site=label):
                self.assertFalse(_names_rework_yaml(body))

    def test_ts4_the_document_as_a_whole_still_never_names_git_hash_object(self):
        self.assertFalse(_names_git_hash_object(self.text))

    def test_the_site_slices_fail_the_citation_when_the_citation_is_taken_out(self):
        for label, body in self.slices.items():
            with self.subTest(site=label):
                flat = _norm(body)
                self.assertIn(ACTION_CHOICE_PATH_CITATION, flat)
                forged = flat.replace(ACTION_CHOICE_PATH_CITATION, "")
                self.assertFalse(_cites_action_choice_owner(forged))
                forged = flat.replace(ACTION_CHOICE_TITLE, "")
                self.assertFalse(_cites_action_choice_owner(forged))


# ---------------------------------------------------------------------------
# rework-replan-artifact-digest task0002 (FR1, FR3, FR4, FR7, NFR1 to NFR4;
# TS-9, TS-10)
#
# create-plan's per-target action decision is owned by spec-writer-contract.md,
# "How the orchestrator chooses each target's action before dispatch". The
# places below name target paths and dispatch-specific constraints and fix no
# plan-document action of their own:
#
# - planner-contract.md: the `write_policy` paragraph of "Additional input:
#   `planning_inputs`" and the write_policy bullet of each of the two
#   correction subsections;
# - create-plan-phase.md: the `write_policy` bullet of section 4, the
#   Pre-dispatch and Dispatch paragraphs of section 13, and the two paragraphs
#   of "Feature-docs correction dispatch" that choose and carry the actions;
# - spec-writer-contract.md: the `replace_own` row of the action table;
# - implementation-planner.md: the own-documents bullet of "Feature-docs
#   correction".
#
# Each place is cut out by its heading and whitespace-normalized; the tests
# check key tokens and phrases, never a whole sentence or a line position.
# Every presence matcher has a forged copy on which it fails, and every
# absence matcher has a forged copy on which it fires. Existing test methods
# and the helpers above stay unchanged.
# ---------------------------------------------------------------------------

PLANNER_CONTRACT_PATH = (
    PLUGIN_ROOT / "references" / "contracts" / "planner-contract.md"
)
PLANNER_AGENT_PATH = PLUGIN_ROOT / "agents" / "implementation-planner.md"
PLANNING_INPUTS_TITLE = "Additional input: `planning_inputs`"
PATH_CORRECTION_VALUE_TITLE = "path_correction (dispatch-resolved value)"
FEATURE_DOCS_VALUE_TITLE = "feature_docs_correction (dispatch-resolved value)"
WRITE_POLICY_ACTIONS_TITLE = "The `write_policy` actions"
AGENT_FEATURE_DOCS_TITLE = "Feature-docs correction"

S_PLANNING_INPUTS = "planner-contract planning_inputs write_policy paragraph"
S_PATH_CORRECTION = "planner-contract path_correction write_policy bullet"
S_FEATURE_DOCS = "planner-contract feature_docs_correction write_policy bullet"
S_SECTION_4 = "create-plan section 4 write_policy bullet"
S_PRE_DISPATCH = "create-plan section 13 Pre-dispatch paragraph"
S_DISPATCH = "create-plan section 13 Dispatch paragraph"
S_FD_CHOOSE = "create-plan feature-docs correction action paragraph"
S_FD_DISPATCH = "create-plan feature-docs correction dispatch paragraph"
S_ROW = "spec-writer-contract replace_own row"
S_AGENT = "implementation-planner own-documents bullet"

PLANNER_CONTRACT_SLICES = (S_PLANNING_INPUTS, S_PATH_CORRECTION, S_FEATURE_DOCS)
OWNER_CITING_SLICES = PLANNER_CONTRACT_SLICES + (
    S_PRE_DISPATCH, S_FD_CHOOSE,
)
CREATE_PLAN_SLICES = (
    S_SECTION_4, S_PRE_DISPATCH, S_DISPATCH, S_FD_CHOOSE, S_FD_DISPATCH,
)
ALL_TASK0002_SLICES = (
    PLANNER_CONTRACT_SLICES + CREATE_PLAN_SLICES + (S_ROW, S_AGENT)
)

_PLAN_DOCUMENT_ACTIONS = (
    "create|replace_own|replace_authorized|preserve|extend_only|regenerate|"
    "amend_other_feature"
)
_FIXED_ACTION_RE = re.compile(
    r"\bhas action `(?:" + _PLAN_DOCUMENT_ACTIONS + r")`", re.IGNORECASE
)
_LAST_ENTRY_RE = re.compile(r"\blast `artifacts` entry\b", re.IGNORECASE)
_NOT_APPLY_RE = re.compile(r"\bdo not apply here\b", re.IGNORECASE)
_ACTION_ROW_RE = re.compile(r"^\| `[a-z_]+` \|", re.MULTILINE)


def _nested_bullet(text, starts_with):
    """A `- ` bullet at any indentation beginning with `starts_with`, through
    its continuation lines (up to the next bullet or blank line)."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.lstrip().startswith("- " + starts_with):
            collected = [line]
            for follower in lines[i + 1:]:
                if not follower.strip() or follower.lstrip().startswith("- "):
                    break
                collected.append(follower)
            return "\n".join(collected)
    raise AssertionError(f"no bullet starts with {starts_with!r}")


def _task0002_slices(planner_contract, create_plan, spec_writer, agent):
    """The ten places, by label, each cut out of its document."""
    section_13_head = _section_head(create_plan, SECTION_13_TITLE, level=2)
    feature_docs = _section(create_plan, FEATURE_DOCS_CORRECTION_TITLE, level=3)
    return {
        S_PLANNING_INPUTS: _paragraph(
            _section_head(planner_contract, PLANNING_INPUTS_TITLE, level=2),
            "`write_policy` is also part of the input",
        ),
        S_PATH_CORRECTION: _bullet(
            _section(planner_contract, PATH_CORRECTION_VALUE_TITLE, level=3),
            "**write_policy**",
        ),
        S_FEATURE_DOCS: _bullet(
            _section(planner_contract, FEATURE_DOCS_VALUE_TITLE, level=3),
            "**write_policy**",
        ),
        S_SECTION_4: _bullet(
            _section(create_plan, SECTION_4_TITLE, level=2),
            "`write_policy` for the artifacts it may write",
        ),
        S_PRE_DISPATCH: _paragraph(section_13_head, "**Pre-dispatch.**"),
        S_DISPATCH: _paragraph(section_13_head, "**Dispatch.**"),
        S_FD_CHOOSE: _paragraph(
            feature_docs, "The orchestrator chooses the action of each"
        ),
        S_FD_DISPATCH: _paragraph(feature_docs, "The dispatch is `Task("),
        S_ROW: _table_row(
            _section(spec_writer, WRITE_POLICY_ACTIONS_TITLE, level=3),
            "| `replace_own` |",
        ),
        S_AGENT: _nested_bullet(
            _section(agent, AGENT_FEATURE_DOCS_TITLE, level=2),
            "The own feature's",
        ),
    }


def _load_task0002_slices():
    return _task0002_slices(
        _read(PLANNER_CONTRACT_PATH),
        _read(CREATE_PLAN_PATH),
        _read(SPEC_WRITER_CONTRACT_PATH),
        _read(PLANNER_AGENT_PATH),
    )


def _fixes_a_plan_document_action(text):
    return bool(_FIXED_ACTION_RE.search(_norm(text)))


def _names_last_entry_rule(text):
    return bool(_LAST_ENTRY_RE.search(_norm(text)))


def _says_actions_do_not_apply(text):
    return bool(_NOT_APPLY_RE.search(_norm(text)))


def _names_restatement_marker(text):
    return bool(_restatement_markers_in(text))


# (label, matcher that is true on a violation, text that makes it fire)
TASK0002_ABSENCE_MATCHERS = (
    (
        "git hash-object",
        _names_git_hash_object,
        " Compare it with `git hash-object --` first.",
    ),
    (
        "a restatement marker",
        _names_restatement_marker,
        " It hashes the file's raw bytes.",
    ),
    (
        "phase-state/rework.yaml",
        _names_rework_yaml,
        " It reads `phase-state/rework.yaml`.",
    ),
    (
        "the last-entry rule",
        _names_last_entry_rule,
        " The last `artifacts` entry for that path counts.",
    ),
    (
        "a fixed plan-document action",
        _fixes_a_plan_document_action,
        " On this dispatch the plan document has action `replace_own`.",
    ),
    (
        "the old 'do not apply here' wording",
        _says_actions_do_not_apply,
        " The actions that document names do not apply here.",
    ),
)

# The statements each place makes: (test scenario, slice, label, pattern,
# token). `pattern` is matched against the whitespace-normalized slice,
# case-insensitively. `token` is a text whose removal from the slice must make
# the pattern fail (the forged copy).
TASK0002_STATEMENTS = (
    (
        "TS-9", S_PLANNING_INPUTS,
        "each existing task plan under tasks/ is a write_policy target",
        r"each existing task plan under `tasks/`[^.]{0,120}"
        r"`write_policy\.targets`",
        "existing task plan",
    ),
    (
        "TS-9", S_PLANNING_INPUTS,
        "a task plan that does not yet exist stays under allowed_write_roots",
        r"task plan that does not yet exist stays under "
        r"`allowed_write_roots` \(`tasks/`\)",
        "does not yet exist",
    ),
    (
        "TS-9", S_PLANNING_INPUTS,
        "written_artifacts reports each path created",
        r"`written_artifacts` reporting each path created",
        "`written_artifacts`",
    ),
    (
        "TS-9", S_PLANNING_INPUTS,
        "this contract fixes the paths only",
        r"fixes the paths of these targets only",
        "fixes the paths of these targets only",
    ),
    (
        "TS-9", S_PLANNING_INPUTS,
        "create is for a path that does not exist",
        r"`create` for a path that does not exist",
        "`create` for a path",
    ),
    (
        "TS-9", S_PLANNING_INPUTS,
        "the TASK.md extend_only and amend_other_feature actions stay fixed",
        r"`extend_only`.{0,400}`amend_other_feature`.{0,400}\bfixed\b",
        "fixed",
    ),
    (
        "TS-9", S_PATH_CORRECTION,
        "the targets are IMPLEMENTATION.md, VERIFICATION.md and each task plan",
        r"`write_policy\.targets` lists IMPLEMENTATION\.md, "
        r"VERIFICATION\.md and each target's task plan",
        "lists",
    ),
    (
        "TS-9", S_PATH_CORRECTION,
        "this contract fixes the paths only",
        r"this contract fixes their paths only",
        "this contract fixes their paths only",
    ),
    (
        "TS-9", S_FEATURE_DOCS,
        "the targets are the plan documents and the amend_other_feature targets",
        r"`write_policy\.targets` lists IMPLEMENTATION\.md, VERIFICATION\.md "
        r"and each target's task plan, plus the `amend_other_feature` targets "
        r"after a request",
        "after a request",
    ),
    (
        "TS-9", S_FEATURE_DOCS,
        "an amend_other_feature target keeps its own action",
        r"an `amend_other_feature` target keeps its own action",
        "keeps its own action",
    ),
    (
        "TS-9", S_FEATURE_DOCS,
        "allowed_write_roots is empty",
        r"`allowed_write_roots` is empty",
        "`allowed_write_roots` is empty",
    ),
    (
        "TS-9", S_AGENT,
        "IMPLEMENTATION.md or VERIFICATION.md is edited directly",
        r"IMPLEMENTATION\.md or VERIFICATION\.md is edited directly",
        "edited directly",
    ),
    (
        "TS-9", S_AGENT,
        "only under a target whose entry permits writing",
        r"`write_policy\.targets` entry permits writing "
        r"\(`replace_own` or `replace_authorized`\)",
        "permits writing",
    ),
    (
        "TS-9", S_AGENT,
        "under a preserve target it is not written",
        r"under a `preserve` target it is not written",
        "`preserve`",
    ),
    (
        "TS-9", S_AGENT,
        "the planner returns status: blocked naming the path",
        r"the planner returns `status: blocked` naming the path",
        "`status: blocked`",
    ),
    (
        "TS-10", S_SECTION_4,
        "the targets are those of planner-contract.md, planning_inputs",
        r"`references/contracts/planner-contract\.md`, \"Additional input: "
        r"`planning_inputs`\", lists",
        "Additional input",
    ),
    (
        "TS-10", S_SECTION_4,
        "the targets include each existing task plan under tasks/",
        r"IMPLEMENTATION\.md, VERIFICATION\.md and THREAT-MODEL\.md, each "
        r"existing task plan under `tasks/`",
        "existing task plan under",
    ),
    (
        "TS-10", S_SECTION_4,
        "tasks/ is in allowed_write_roots",
        r"`tasks/` in `allowed_write_roots`",
        "`tasks/` in `allowed_write_roots`",
    ),
    (
        "TS-10", S_SECTION_4,
        "the TASK.md extend_only target stays at the minimal tier",
        r"at the `minimal` tier, the TASK\.md `extend_only` target",
        "the TASK.md `extend_only` target",
    ),
    (
        "TS-10", S_SECTION_4,
        "re-planning after a spec-change transition or a tier upgrade",
        r"re-planning after a spec-change transition or a tier upgrade",
        "re-planning after a spec-change transition or a tier upgrade",
    ),
    (
        "TS-10", S_SECTION_4,
        "each existing task plan is therefore a target",
        r"each existing task plan is therefore a target",
        "therefore a target",
    ),
    (
        "TS-10", S_PRE_DISPATCH,
        "the correction takes the target paths from planner-contract.md",
        r"`references/contracts/planner-contract\.md` this correction takes "
        r"the target paths",
        "this correction takes the target paths",
    ),
    (
        "TS-10", S_PRE_DISPATCH,
        "the action of each is the one chosen by the spec-writer-contract rule",
        r"the action of each is the one chosen by the spec-writer-contract "
        r"rule above",
        "the one chosen by the spec-writer-contract rule above",
    ),
    (
        "TS-10", S_PRE_DISPATCH,
        "an approved amend_other_feature target stays fixed",
        r"`amend_other_feature` target stays fixed as approved",
        "stays fixed as approved",
    ),
    (
        "TS-10", S_DISPATCH,
        "the dispatch carries the target paths of planner-contract.md",
        r"target paths of the `write_policy` of "
        r"`references/contracts/planner-contract\.md`",
        "target paths of",
    ),
    (
        "TS-10", S_DISPATCH,
        "each target carries the action chosen in Pre-dispatch",
        r"each carrying the action chosen in \*\*Pre-dispatch\.\*\*",
        "chosen in **Pre-dispatch.**",
    ),
    (
        "TS-10", S_DISPATCH,
        "tasks/ is in allowed_write_roots",
        r"`tasks/` in `allowed_write_roots`",
        "`tasks/` in `allowed_write_roots`",
    ),
    (
        "TS-10", S_FD_CHOOSE,
        "the correction takes the target paths from planner-contract.md",
        r"`references/contracts/planner-contract\.md` this correction takes "
        r"the target paths",
        "this correction takes the target paths",
    ),
    (
        "TS-10", S_FD_CHOOSE,
        "the action of each is the one chosen by the spec-writer-contract rule",
        r"the action of each is the one chosen by the spec-writer-contract "
        r"rule above",
        "the one chosen by the spec-writer-contract rule above",
    ),
    (
        "TS-10", S_FD_CHOOSE,
        "an approved amend_other_feature target stays fixed",
        r"`amend_other_feature` target stays fixed as approved",
        "stays fixed as approved",
    ),
    (
        "TS-10", S_FD_DISPATCH,
        "the dispatch carries the empty allowed_write_roots of the "
        "feature_docs_correction write_policy",
        r"the empty `allowed_write_roots` of the `write_policy` of "
        r"`references/contracts/planner-contract\.md`'s "
        r"`### feature_docs_correction \(dispatch-resolved value\)`",
        "the empty `allowed_write_roots`",
    ),
    (
        "TS-10", S_FD_DISPATCH,
        "each target carries the action chosen above",
        r"each target carrying the action chosen above",
        "chosen above",
    ),
    (
        "TS-10", S_FD_DISPATCH,
        "no root is added to allowed_write_roots",
        r"no root is added to `allowed_write_roots`",
        "no root is added to `allowed_write_roots`",
    ),
    (
        "TS-10", S_ROW,
        "the row keeps its original sentence",
        r"Overwrites the same-phase output the worker itself produced earlier\.",
        "Overwrites the same-phase output the worker itself produced earlier.",
    ),
    (
        "TS-10", S_ROW,
        "the row covers an implementation-planner dispatch of create-plan and "
        "cites the action rule",
        r"implementation-planner dispatch of create-plan.{0,300}"
        r"\"How the orchestrator chooses each target's action before "
        r"dispatch\"",
        "How the orchestrator chooses each target's action before dispatch",
    ),
    (
        "TS-10", S_ROW,
        "the orchestrator is the one that gave replace_own",
        r"planning artifact to which the orchestrator gave `replace_own`",
        "to which the orchestrator gave",
    ),
    (
        "TS-10", S_ROW,
        "rework-planner's recorded output is included",
        r"rework-planner's recorded output included",
        "rework-planner's recorded output included",
    ),
)


def _statements_for(scenario=None, slice_label=None):
    return [
        entry for entry in TASK0002_STATEMENTS
        if (scenario is None or entry[0] == scenario)
        and (slice_label is None or entry[1] == slice_label)
    ]


def _task0002_gaps(slices, statements=TASK0002_STATEMENTS):
    """(slice, label) of the statements whose pattern does not match."""
    return [
        (slice_label, label)
        for _scenario, slice_label, label, pattern, _token in statements
        if not re.search(pattern, _norm(slices[slice_label]), re.IGNORECASE)
    ]


def _action_table_rows(section_text):
    return len(_ACTION_ROW_RE.findall(section_text))


def _row_cells(row):
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


_FORGED_PLANNER_CONTRACT = (
    "# Planner contract\n\n"
    "## Additional input: `planning_inputs`\n\n"
    "```yaml\nplanning_inputs:\n  x: y\n```\n\n"
    "`write_policy` is also part of the input, in the common form.\n\n"
    "### Minimal-tier `TASK.md` append (SC-3)\n\n"
    "`write_policy` is also part of the input, here instead.\n\n"
    "### path_correction (dispatch-resolved value)\n\n"
    "- **write_policy**: on this dispatch `write_policy.targets` lists a.\n\n"
    "### feature_docs_correction (dispatch-resolved value)\n\n"
    "- **write_policy**: on this dispatch `write_policy.targets` lists b.\n\n"
    "## Question packet bundling rule\n\ntext\n"
)
_FORGED_CREATE_PLAN = (
    "## 4. Planner dispatch\n\n"
    "- `write_policy` for the artifacts it may write: a.\n\n"
    "## 5. Question loop\n\nx\n\n"
    f"## {SECTION_13_TITLE}\n\n"
    "**Pre-dispatch.** one.\n\n**Dispatch.** two.\n\n"
    f"### {FEATURE_DOCS_CORRECTION_TITLE}\n\n"
    "The orchestrator chooses the action of each entry.\n\n"
    "The dispatch is `Task(x)`.\n"
)
_FORGED_SPEC_WRITER = (
    f"### {WRITE_POLICY_ACTIONS_TITLE}\n\n"
    "| action | `expect_digest` | worker behaviour |\n|---|---|---|\n"
    "| `replace_own` | required | text. |\n"
)
_FORGED_AGENT = (
    f"## {AGENT_FEATURE_DOCS_TITLE}\n\n"
    "- **Kinds of target path.** Each target path is handled by its kind:\n"
    "  - The own feature's IMPLEMENTATION.md or VERIFICATION.md is edited\n"
    "    directly.\n"
    "  - Any other path is never written.\n"
)


class TestTask0002MatchersFireOnForgedText(unittest.TestCase):
    """TS-9 and TS-10 non-vacuity: each presence matcher fails on a forged
    copy that lacks its statement, and each absence matcher fires on a forged
    copy that carries the token."""

    @classmethod
    def setUpClass(cls):
        cls.slices = _load_task0002_slices()

    def test_there_are_ten_slices_and_each_one_is_listed_once(self):
        self.assertEqual(len(self.slices), 10)
        self.assertEqual(
            sorted(ALL_TASK0002_SLICES), sorted(self.slices),
        )

    def test_every_statement_names_a_known_slice(self):
        for _scenario, slice_label, label, _pattern, _token in TASK0002_STATEMENTS:
            with self.subTest(statement=label):
                self.assertIn(slice_label, self.slices)

    def test_each_statement_fails_on_its_slice_without_its_token(self):
        for _scenario, slice_label, label, pattern, token in TASK0002_STATEMENTS:
            with self.subTest(slice=slice_label, statement=label):
                flat = _norm(self.slices[slice_label])
                self.assertIn(
                    token.lower(), flat.lower(),
                    "the forged copy would equal the slice; the token must "
                    "be in the slice for this check to mean anything",
                )
                forged = _norm(
                    re.sub(re.escape(token), "", flat, flags=re.IGNORECASE)
                )
                self.assertNotEqual(forged, flat)
                self.assertIsNone(
                    re.search(pattern, forged, re.IGNORECASE),
                    f"statement still matches without {token!r}",
                )

    def test_a_statement_matches_only_in_the_slice_that_states_it(self):
        # The statement about the planning_inputs paragraph is not satisfied
        # by the text of another place.
        forged = dict(self.slices)
        forged[S_PLANNING_INPUTS] = self.slices[S_PATH_CORRECTION]
        gaps = _task0002_gaps(forged, _statements_for(slice_label=S_PLANNING_INPUTS))
        self.assertEqual(
            len(gaps), len(_statements_for(slice_label=S_PLANNING_INPUTS))
        )

    def test_each_absence_matcher_is_quiet_on_every_real_slice(self):
        for label, matcher, _injection in TASK0002_ABSENCE_MATCHERS:
            for slice_label, body in self.slices.items():
                with self.subTest(matcher=label, slice=slice_label):
                    self.assertFalse(matcher(body))

    def test_each_absence_matcher_fires_on_a_forged_slice(self):
        for label, matcher, injection in TASK0002_ABSENCE_MATCHERS:
            for slice_label, body in self.slices.items():
                with self.subTest(matcher=label, slice=slice_label):
                    self.assertTrue(matcher(body + injection))

    def test_the_fixed_action_matcher_fires_on_each_correction_bullet_form(self):
        for form in (
            "on this dispatch `write_policy.targets` has action `replace_own` "
            "for IMPLEMENTATION.md, VERIFICATION.md and each target's task plan",
            "the targets has\n  action `replace_own`",
            "Each plan document HAS ACTION `create`",
        ):
            with self.subTest(form=form):
                self.assertTrue(_fixes_a_plan_document_action(form))
        for quiet in (
            "the orchestrator chooses their actions (`replace_own`, or the "
            "outcome of the digest-mismatch branch)",
            "`TASK.md` is a write_policy target with action `extend_only`",
            "a task plan that has an action it must not take",
        ):
            with self.subTest(quiet=quiet):
                self.assertFalse(_fixes_a_plan_document_action(quiet))

    def test_the_do_not_apply_matcher_ignores_other_uses_of_apply(self):
        self.assertTrue(_says_actions_do_not_apply("these do not\napply here"))
        self.assertFalse(_says_actions_do_not_apply("the rule applies here"))
        self.assertFalse(_says_actions_do_not_apply("do not apply the rule"))

    def test_citation_matcher_fails_on_each_citing_slice_without_its_citation(self):
        for slice_label in OWNER_CITING_SLICES:
            with self.subTest(slice=slice_label):
                flat = _norm(self.slices[slice_label])
                self.assertTrue(_cites_action_choice_owner(flat))
                self.assertFalse(
                    _cites_action_choice_owner(
                        flat.replace(ACTION_CHOICE_PATH_CITATION, "")
                    )
                )
                self.assertFalse(
                    _cites_action_choice_owner(
                        flat.replace(ACTION_CHOICE_TITLE, "")
                    )
                )

    def test_the_planning_inputs_slice_ends_before_its_first_subsection(self):
        # The paragraph moved into the minimal-tier subsection is not the
        # planning_inputs paragraph any more.
        forged = _FORGED_PLANNER_CONTRACT.replace(
            "`write_policy` is also part of the input, in the common form.\n\n",
            "",
        )
        with self.assertRaises(AssertionError):
            _paragraph(
                _section_head(forged, PLANNING_INPUTS_TITLE, level=2),
                "`write_policy` is also part of the input",
            )

    def test_the_bullet_slices_stay_inside_their_own_subsection(self):
        for title in (PATH_CORRECTION_VALUE_TITLE, FEATURE_DOCS_VALUE_TITLE):
            with self.subTest(title=title):
                forged = _FORGED_PLANNER_CONTRACT.replace(
                    "- **write_policy**: on this dispatch `write_policy.targets` "
                    "lists a.\n\n", "", 1
                ).replace(
                    "- **write_policy**: on this dispatch `write_policy.targets` "
                    "lists b.\n\n", "", 1
                )
                with self.assertRaises(AssertionError):
                    _bullet(
                        _section(forged, title, level=3), "**write_policy**"
                    )

    def test_the_forged_documents_slice_when_each_place_is_present(self):
        slices = _task0002_slices(
            _FORGED_PLANNER_CONTRACT, _FORGED_CREATE_PLAN,
            _FORGED_SPEC_WRITER, _FORGED_AGENT,
        )
        self.assertEqual(len(slices), 10)
        self.assertIn("lists a.", slices[S_PATH_CORRECTION])
        self.assertIn("lists b.", slices[S_FEATURE_DOCS])
        self.assertIn("one.", slices[S_PRE_DISPATCH])
        self.assertNotIn("two.", slices[S_PRE_DISPATCH])
        self.assertIn("two.", slices[S_DISPATCH])
        self.assertIn("directly.", slices[S_AGENT])
        self.assertNotIn("Any other path", slices[S_AGENT])

    def test_the_slicer_rejects_a_document_that_lacks_a_place(self):
        for lacking in (
            ("## Else\n\ntext\n", _FORGED_CREATE_PLAN, _FORGED_SPEC_WRITER,
             _FORGED_AGENT),
            (_FORGED_PLANNER_CONTRACT, "## 4. Planner dispatch\n\ntext\n",
             _FORGED_SPEC_WRITER, _FORGED_AGENT),
            (_FORGED_PLANNER_CONTRACT, _FORGED_CREATE_PLAN,
             "### Else\n\ntext\n", _FORGED_AGENT),
            (_FORGED_PLANNER_CONTRACT, _FORGED_CREATE_PLAN,
             _FORGED_SPEC_WRITER, "## Else\n\ntext\n"),
        ):
            with self.subTest(lacking=lacking[0][:20] + lacking[1][:20]):
                with self.assertRaises(AssertionError):
                    _task0002_slices(*lacking)

    def test_the_nested_bullet_helper_stops_at_the_next_bullet(self):
        text = (
            "- outer\n  - first line\n    second line\n  - next bullet\n"
        )
        self.assertEqual(
            _nested_bullet(text, "first"), "  - first line\n    second line"
        )
        with self.assertRaises(AssertionError):
            _nested_bullet(text, "absent")

    def test_the_action_table_row_count_and_cells_detect_forged_tables(self):
        section = _section(
            _read(SPEC_WRITER_CONTRACT_PATH), WRITE_POLICY_ACTIONS_TITLE, level=3
        )
        self.assertEqual(_action_table_rows(section), 7)
        self.assertEqual(
            _action_table_rows(section + "| `extra_action` | required | x |\n"),
            8,
        )
        self.assertEqual(
            _action_table_rows(
                "\n".join(
                    line for line in section.splitlines()
                    if not line.startswith("| `preserve` |")
                )
            ),
            6,
        )
        row = self.slices[S_ROW]
        self.assertEqual(len(_row_cells(row)), 3)
        forged = row.replace("worker itself", "worker | itself")
        self.assertNotEqual(forged, row)
        self.assertEqual(len(_row_cells(forged)), 4)


class TestPlannerContractNamesPathsNotPlanDocumentActions(unittest.TestCase):
    """TS-9 (AC-1, AC-2, AC-5): the three places of planner-contract.md cite
    the action-choice owner, name target paths, and fix no plan-document
    action; the planner agent writes an own document only where the target
    permits it."""

    @classmethod
    def setUpClass(cls):
        cls.slices = _load_task0002_slices()

    def test_ts9_each_planner_contract_place_cites_the_action_choice_owner(self):
        for slice_label in PLANNER_CONTRACT_SLICES:
            with self.subTest(slice=slice_label):
                self.assertTrue(
                    _cites_action_choice_owner(self.slices[slice_label]),
                    f"{slice_label} lacks a citation of "
                    f"{ACTION_CHOICE_PATH_CITATION} / {ACTION_CHOICE_TITLE}",
                )

    def test_ts9_no_planner_contract_place_says_a_plan_document_has_an_action(self):
        for slice_label in PLANNER_CONTRACT_SLICES:
            with self.subTest(slice=slice_label):
                self.assertFalse(
                    _fixes_a_plan_document_action(self.slices[slice_label])
                )
                self.assertNotIn(
                    "has action `replace_own`", _norm(self.slices[slice_label])
                )

    def test_ts9_planning_inputs_lists_existing_task_plans_as_targets(self):
        statements = _statements_for("TS-9", S_PLANNING_INPUTS)
        self.assertTrue(statements)
        flat = _norm(self.slices[S_PLANNING_INPUTS])
        for _scenario, _slice, label, pattern, _token in statements:
            with self.subTest(statement=label):
                self.assertRegex(flat, f"(?i){pattern}")

    def test_ts9_correction_bullets_keep_their_targets_and_the_empty_roots(self):
        for slice_label in (S_PATH_CORRECTION, S_FEATURE_DOCS):
            statements = _statements_for("TS-9", slice_label)
            self.assertTrue(statements, slice_label)
            flat = _norm(self.slices[slice_label])
            for _scenario, _slice, label, pattern, _token in statements:
                with self.subTest(slice=slice_label, statement=label):
                    self.assertRegex(flat, f"(?i){pattern}")

    def test_ts9_the_agent_bullet_names_preserve_and_status_blocked(self):
        statements = _statements_for("TS-9", S_AGENT)
        self.assertTrue(statements)
        flat = _norm(self.slices[S_AGENT])
        for _scenario, _slice, label, pattern, _token in statements:
            with self.subTest(statement=label):
                self.assertRegex(flat, f"(?i){pattern}")

    def test_ts9_no_statement_is_left_unchecked(self):
        self.assertEqual(
            _task0002_gaps(self.slices, _statements_for("TS-9")), []
        )


class TestCreatePlanPassesTheChosenActions(unittest.TestCase):
    """TS-10 (AC-3, AC-4): create-plan-phase.md names the planner's targets,
    carries the actions chosen by the action-choice owner, and the replace_own
    row of the action table points at that owner."""

    @classmethod
    def setUpClass(cls):
        cls.slices = _load_task0002_slices()
        cls.spec_writer = _read(SPEC_WRITER_CONTRACT_PATH)

    def _assert_statements(self, slice_label):
        statements = _statements_for("TS-10", slice_label)
        self.assertTrue(statements, slice_label)
        flat = _norm(self.slices[slice_label])
        for _scenario, _slice, label, pattern, _token in statements:
            with self.subTest(slice=slice_label, statement=label):
                self.assertRegex(flat, f"(?i){pattern}")

    def test_ts10_section_4_names_each_existing_task_plan_as_a_target(self):
        self._assert_statements(S_SECTION_4)

    def test_ts10_section_13_pre_dispatch_takes_the_paths_and_cites_the_owner(self):
        self._assert_statements(S_PRE_DISPATCH)
        self.assertTrue(_cites_action_choice_owner(self.slices[S_PRE_DISPATCH]))

    def test_ts10_section_13_dispatch_carries_the_action_chosen_in_pre_dispatch(self):
        self._assert_statements(S_DISPATCH)

    def test_ts10_feature_docs_correction_chooses_by_the_owner(self):
        self._assert_statements(S_FD_CHOOSE)
        self.assertTrue(_cites_action_choice_owner(self.slices[S_FD_CHOOSE]))

    def test_ts10_feature_docs_dispatch_carries_the_empty_allowed_write_roots(self):
        self._assert_statements(S_FD_DISPATCH)

    def test_ts10_no_create_plan_place_names_rework_yaml_or_git_hash_object(self):
        for slice_label in CREATE_PLAN_SLICES:
            with self.subTest(slice=slice_label):
                body = self.slices[slice_label]
                self.assertFalse(_names_rework_yaml(body))
                self.assertFalse(_names_git_hash_object(body))
                self.assertEqual(_restatement_markers_in(body), [])
                self.assertFalse(_says_actions_do_not_apply(body))

    def test_ts10_the_replace_own_row_keeps_its_sentence_and_cites_the_owner(self):
        self._assert_statements(S_ROW)
        self.assertIn(ACTION_CHOICE_TITLE, _norm(self.slices[S_ROW]))

    def test_ts10_the_action_table_still_has_seven_rows_and_the_row_has_three_cells(self):
        section = _section(
            self.spec_writer, WRITE_POLICY_ACTIONS_TITLE, level=3
        )
        self.assertEqual(_action_table_rows(section), 7)
        self.assertEqual(len(_row_cells(self.slices[S_ROW])), 3)

    def test_ts10_no_statement_is_left_unchecked(self):
        self.assertEqual(
            _task0002_gaps(self.slices, _statements_for("TS-10")), []
        )


class TestNoTask0002PlaceRestatesTheOwner(unittest.TestCase):
    """NFR3: none of the ten places names `git hash-object`, a restatement
    marker, `phase-state/rework.yaml` or the last-entry rule, and none says a
    plan document has a given action."""

    @classmethod
    def setUpClass(cls):
        cls.slices = _load_task0002_slices()

    def test_absence_of_every_restatement_token_in_every_place(self):
        for label, matcher, _injection in TASK0002_ABSENCE_MATCHERS:
            for slice_label, body in self.slices.items():
                with self.subTest(matcher=label, slice=slice_label):
                    self.assertFalse(matcher(body))

    def test_the_four_documents_never_name_git_hash_object_as_a_whole(self):
        for path in (
            PLANNER_CONTRACT_PATH, CREATE_PLAN_PATH, SPEC_WRITER_CONTRACT_PATH,
            PLANNER_AGENT_PATH,
        ):
            with self.subTest(path=path.name):
                self.assertFalse(_names_git_hash_object(_read(path)))


# ---------------------------------------------------------------------------
# rework-replan-artifact-digest task0003 (FR3, FR7, NFR4; TS-11)
#
# In `## Final-path correction` of implementation-planner.md the write check
# ("Before writing anything, determine every file this dispatch will actually
# edit ...") is its own bullet labelled **Write check first.**, placed directly
# after the **Other plans.** bullet and directly before the **Shared bare
# name.** bullet. The **Path strings only.** bullet no longer carries it, so
# the first sentence and the first bullet of the section that hold
# `write_policy.targets` are the **Other plans.** ones.
#
# The section is cut out by its heading and split into its intro and its
# top-level `- ` bullets; matching is on whitespace-normalized text, so the
# document's hard line wrapping does not matter. Every presence and order
# matcher has a forged copy on which it fails, and every absence matcher has a
# forged copy on which it fires. Existing test methods and the helpers above
# stay unchanged.
# ---------------------------------------------------------------------------

FINAL_PATH_CORRECTION_TITLE = "Final-path correction"
FPC_PATH_STRINGS = "Path strings only."
FPC_OTHER_PLANS = "Other plans."
FPC_WRITE_CHECK = "Write check first."
FPC_SHARED_BARE_NAME = "Shared bare name."
FPC_WRITE_POLICY_TARGETS = "`write_policy.targets`"
FPC_PRESERVE = "`preserve`"

# The text of the **Write check first.** bullet after its label (AC-1).
FPC_WRITE_CHECK_TEXT = (
    "Before writing anything, determine every file this dispatch will "
    "actually edit and check each one's `write_policy.targets` action; if "
    "any file it must edit carries `preserve`, write nothing and return "
    "`status: blocked` naming that path."
)
# The text of the **Path strings only.** bullet after its label (AC-2).
FPC_PATH_STRINGS_TEXT = (
    "Replace the old path, and the bare old file name, in the target's task "
    "plan, IMPLEMENTATION.md and VERIFICATION.md. Change nothing else."
)
# The tokens the write check bullet states.
FPC_WRITE_CHECK_TOKENS = (
    "Before writing anything",
    "will actually edit",
    FPC_WRITE_POLICY_TARGETS,
    FPC_PRESERVE,
    "write nothing",
    "`status: blocked` naming that path",
)
# The labels of the section's bullets, in order, after the change.
FPC_EXPECTED_LABELS = (
    "Exception to the `### 2a.` pass.",
    "Path choice.",
    "Path form.",
    FPC_PATH_STRINGS,
    FPC_OTHER_PLANS,
    FPC_WRITE_CHECK,
    FPC_SHARED_BARE_NAME,
    "Patch shape.",
    "Entries and requirements.",
    "Canonical plan.",
    "References in tests.",
    "Re-planning pass.",
)

_FPC_LABEL_RE = re.compile(r"^\*\*(.+?)\*\*\s*(.*)$", re.DOTALL)


def _fpc_model(section_body):
    """[(label, text)] for the section: the intro as `(None, text)` first,
    then one `(label, text after the label)` per top-level `- ` bullet.
    Texts are whitespace-normalized. A bullet runs to the next line that
    starts with `- ` in column 0, so a nested list and the blank lines inside
    a bullet belong to it."""
    intro = []
    bullets = []
    for line in section_body.splitlines():
        if line.startswith("- "):
            bullets.append([line[2:]])
        elif bullets:
            bullets[-1].append(line)
        else:
            intro.append(line)
    model = [(None, _norm("\n".join(intro)))]
    for chunk in bullets:
        text = _norm("\n".join(chunk))
        match = _FPC_LABEL_RE.match(text)
        if match:
            model.append((match.group(1), match.group(2)))
        else:
            model.append((None, text))
    return model


def _fpc_labels(model):
    return [label for label, _text in model if label is not None]


def _fpc_text(model, label):
    """The text after `label`, or None when no bullet carries it."""
    for found, text in model:
        if found == label:
            return text
    return None


def _fpc_has_write_check(model):
    """Presence matcher: a bullet labelled **Write check first.** states every
    token of the write check."""
    text = _fpc_text(model, FPC_WRITE_CHECK)
    return text is not None and all(t in text for t in FPC_WRITE_CHECK_TOKENS)


def _fpc_write_check_is_placed_after_other_plans(model):
    """Order matcher: the write check bullet comes directly after the
    **Other plans.** bullet and directly before the **Shared bare name.**
    bullet."""
    labels = _fpc_labels(model)
    if (
        FPC_OTHER_PLANS not in labels
        or FPC_WRITE_CHECK not in labels
        or FPC_SHARED_BARE_NAME not in labels
    ):
        return False
    at = labels.index(FPC_WRITE_CHECK)
    return (
        labels.index(FPC_OTHER_PLANS) == at - 1
        and labels.index(FPC_SHARED_BARE_NAME) == at + 1
    )


def _fpc_path_strings_carries_the_write_check(model):
    """Absence matcher: fires when the **Path strings only.** bullet holds
    `write_policy.targets` or `preserve`."""
    text = _fpc_text(model, FPC_PATH_STRINGS)
    if text is None:
        return False
    return FPC_WRITE_POLICY_TARGETS in text or FPC_PRESERVE in text


def _fpc_targets_named_before_other_plans(model):
    """Absence matcher: fires when any text placed before the **Other
    plans.** bullet (the intro and the earlier bullets, labels included)
    holds `write_policy.targets`."""
    for label, text in model:
        if label == FPC_OTHER_PLANS:
            return False
        if FPC_WRITE_POLICY_TARGETS in text or (
            label is not None and FPC_WRITE_POLICY_TARGETS in label
        ):
            return True
    return False


def _fpc_with_text(model, label, text):
    """A copy of `model` whose bullet `label` carries `text`."""
    return [(l, text if l == label else t) for l, t in model]


def _load_fpc_model():
    return _fpc_model(
        _section(_read(PLANNER_AGENT_PATH), FINAL_PATH_CORRECTION_TITLE, level=2)
    )


class TestFinalPathCorrectionMatchersFireOnForgedText(unittest.TestCase):
    """Each matcher of the write check placement has a forged copy of the
    real section on which it fails (presence, order) or fires (absence)."""

    @classmethod
    def setUpClass(cls):
        cls.model = _load_fpc_model()

    def test_the_section_model_has_an_intro_and_twelve_bullets(self):
        self.assertIsNone(self.model[0][0])
        self.assertEqual(len(self.model), 13)

    def test_presence_matcher_fails_without_the_write_check_bullet(self):
        forged = [(l, t) for l, t in self.model if l != FPC_WRITE_CHECK]
        self.assertTrue(_fpc_has_write_check(self.model))
        self.assertFalse(_fpc_has_write_check(forged))

    def test_presence_matcher_fails_when_one_token_is_missing(self):
        for token in FPC_WRITE_CHECK_TOKENS:
            with self.subTest(token=token):
                forged = _fpc_with_text(
                    self.model,
                    FPC_WRITE_CHECK,
                    _fpc_text(self.model, FPC_WRITE_CHECK).replace(token, ""),
                )
                self.assertFalse(_fpc_has_write_check(forged))

    def test_presence_matcher_fails_when_the_text_stands_under_another_label(self):
        forged = [
            (FPC_PATH_STRINGS if l == FPC_WRITE_CHECK else l, t)
            for l, t in self.model
        ]
        self.assertFalse(_fpc_has_write_check(forged))

    def test_order_matcher_fails_when_the_bullet_stands_before_other_plans(self):
        self.assertTrue(_fpc_write_check_is_placed_after_other_plans(self.model))
        rest = [m for m in self.model if m[0] != FPC_WRITE_CHECK]
        check = [m for m in self.model if m[0] == FPC_WRITE_CHECK]
        at = [m[0] for m in rest].index(FPC_OTHER_PLANS)
        forged = rest[:at] + check + rest[at:]
        self.assertEqual(len(forged), len(self.model))
        self.assertFalse(_fpc_write_check_is_placed_after_other_plans(forged))

    def test_order_matcher_fails_when_the_bullet_stands_after_shared_bare_name(self):
        rest = [m for m in self.model if m[0] != FPC_WRITE_CHECK]
        check = [m for m in self.model if m[0] == FPC_WRITE_CHECK]
        at = [m[0] for m in rest].index(FPC_SHARED_BARE_NAME)
        forged = rest[: at + 1] + check + rest[at + 1:]
        self.assertFalse(_fpc_write_check_is_placed_after_other_plans(forged))

    def test_order_matcher_fails_without_the_write_check_bullet(self):
        forged = [(l, t) for l, t in self.model if l != FPC_WRITE_CHECK]
        self.assertFalse(_fpc_write_check_is_placed_after_other_plans(forged))

    def test_absence_matcher_fires_when_path_strings_holds_the_write_check(self):
        self.assertFalse(_fpc_path_strings_carries_the_write_check(self.model))
        for tail in (
            " Check each file's `write_policy.targets` action.",
            " A file that carries `preserve` is never edited.",
            " " + FPC_WRITE_CHECK_TEXT,
        ):
            with self.subTest(tail=tail):
                forged = _fpc_with_text(
                    self.model,
                    FPC_PATH_STRINGS,
                    _fpc_text(self.model, FPC_PATH_STRINGS) + tail,
                )
                self.assertTrue(_fpc_path_strings_carries_the_write_check(forged))

    def test_absence_matcher_fires_when_a_text_before_other_plans_names_targets(self):
        self.assertFalse(_fpc_targets_named_before_other_plans(self.model))
        forged_intro = [
            (l, t + " See `write_policy.targets`." if l is None else t)
            for l, t in self.model
        ]
        self.assertTrue(_fpc_targets_named_before_other_plans(forged_intro))
        forged_path = _fpc_with_text(
            self.model,
            FPC_PATH_STRINGS,
            _fpc_text(self.model, FPC_PATH_STRINGS) + " " + FPC_WRITE_CHECK_TEXT,
        )
        self.assertTrue(_fpc_targets_named_before_other_plans(forged_path))

    def test_absence_matcher_stays_quiet_for_targets_in_and_after_other_plans(self):
        # `write_policy.targets` is named by the Other plans bullet and by
        # the write check bullet; neither is "before" the Other plans bullet.
        self.assertIn(
            FPC_WRITE_POLICY_TARGETS, _fpc_text(self.model, FPC_OTHER_PLANS)
        )
        self.assertFalse(_fpc_targets_named_before_other_plans(self.model))


class TestFinalPathCorrectionPlacesTheWriteCheckAfterOtherPlans(unittest.TestCase):
    """AC-1 and AC-2 of task0003: the real section of the planner agent."""

    @classmethod
    def setUpClass(cls):
        cls.model = _load_fpc_model()

    def test_ac1_the_section_has_a_write_check_first_bullet(self):
        self.assertTrue(_fpc_has_write_check(self.model))

    def test_ac1_the_write_check_text_is_the_sentence_word_for_word(self):
        self.assertEqual(
            _fpc_text(self.model, FPC_WRITE_CHECK), FPC_WRITE_CHECK_TEXT
        )

    def test_ac1_the_write_check_bullet_follows_other_plans_and_precedes_shared_bare_name(self):
        self.assertTrue(_fpc_write_check_is_placed_after_other_plans(self.model))

    def test_ac2_the_path_strings_bullet_is_the_two_sentences_only(self):
        self.assertEqual(
            _fpc_text(self.model, FPC_PATH_STRINGS), FPC_PATH_STRINGS_TEXT
        )

    def test_ac2_the_path_strings_bullet_names_neither_targets_nor_preserve(self):
        self.assertFalse(_fpc_path_strings_carries_the_write_check(self.model))

    def test_ac2_no_text_before_other_plans_names_write_policy_targets(self):
        self.assertFalse(_fpc_targets_named_before_other_plans(self.model))

    def test_ac2_the_bullets_keep_their_labels_and_order(self):
        self.assertEqual(tuple(_fpc_labels(self.model)), FPC_EXPECTED_LABELS)

    def test_ac2_the_write_check_is_stated_once_in_the_section(self):
        count = sum(
            text.count("Before writing anything") for _label, text in self.model
        )
        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
