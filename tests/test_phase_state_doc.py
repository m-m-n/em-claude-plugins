"""Tests for task0003: phase-state contract document
(em-workflow/references/phase-state.md).

Covers task0003 Acceptance Criteria
(feature-docs/agent-separation/tasks/task0003.md):

- AC-1: phase-state.md exists and documents every schema field in
  design-input.md 5.6 with its permitted values.
- AC-2: the document defines the permitted worker_runs[].status
  transitions with discarded_stale as terminal, and the active_request_id
  retention exception.
- AC-3: the document defines both exit-4 recovery procedures as distinct
  numbered sequences and states that the discarded_stale record must be
  committed before re-dispatch, with the staging reason.
- AC-4: the document states the consecutive artifact-commit retry limit of
  one with the counter's value at each point.
- AC-5: the document contains the resume decision table covering every
  top-level status, including the dispatching split on a discarded_stale
  active run.
- AC-6: the document contains the legacy-compatibility table, the
  project.design_system backfill procedure with its Step B placement and
  rationale, and the unknown-schema_version abort rule.
- AC-7: the document defines resolved_input_cache including
  generation_digest invalidation, the three re-resolution triggers, the
  reset conditions and the discovery caps with mode-specific handling.

This is a documentation task (Test Notes: "Verified structurally"), so
these are structural/textual checks over the reference markdown -- and, for
AC-1, a parse of design-input.md 5.6's own schema block, so the check stays
tied to the normative source rather than to hand-picked field names.
Follows the pattern established by
tests/test_review_implement_develop_lock_contracts.py (task0007) and
tests/test_planner_designer_worktree_docs.py (task0005).

Extended for task0020 (review round1 rework, findings as13 / as23; see
feature-docs/agent-separation/tasks/task0020.md):

- AC-1: the discovery rules name every exclusion root the design defines.
- AC-2: the discovery rules name the directory-enumeration extension
  allowlist and state that filtering happens during enumeration, before
  files count toward either limit.
- AC-3: the existing file-count/size cap and its interactive/unattended
  behaviours remain unchanged -- covered by the pre-existing
  TestResolvedInputCache.test_discovery_caps_with_mode_specific_handling_present.
- AC-4: the document defines where a backfill's discovery result is
  persisted, covering the resolved paths, their digests, the generation
  digest and the truncation flag.
- AC-5: the document states that an ordinary resume reuses the persisted
  backfill discovery rather than repeating the search, stated in the
  backfill section itself (not only the general cache section).

The exclusion-root and extension-allowlist test data (below) is derived by
parsing design-input.md's own "design system 候補の探索" sentence, so the
assertions track the normative source rather than a hand-copied duplicate
(Test Notes for task0020).

Extended for task0026 (review round2 rework, finding bs4-backfill-cross-product;
see feature-docs/agent-separation/tasks/task0026.md):

- AC-1: the backfill procedure no longer contains a step that returns to
  its own earlier question on detecting a cross-product inconsistency.
- AC-2: the backfill names `references/contracts/designer-contract.md` and
  its `project.design_system.kind` × token-existence table as where both
  abort rows are handled.
- AC-3: the document states that the ordinary cross-product check runs at
  the next step entry (`design` or `create-plan`) rather than inside the
  backfill.
- AC-4: both abort rows and their distinct outcomes (reclassification gate
  vs. abort-and-wait) are traceable from the backfill section without the
  section restating the owning table's rows (no duplicated markdown table
  syntax).
- AC-5 (unchanged statements) is covered by the pre-existing
  `test_backfill_section_present_with_step_b_placement`,
  `test_backfill_placement_rationale_is_stated`, and
  `test_backfill_interrupted_answer_loss_is_stated` below, which continue
  to pass unmodified.

Extended for task0002 (create-plan-status-conflict, FR7; see
feature-docs/create-plan-status-conflict/tasks/task0002.md):

- AC-4: the `project.design_system backfill` section no longer asserts the
  pre-dispatch `in_progress` update as unconditional for its target steps,
  and points at `skills/develop/SKILL.md` Step B as the owner of the
  create-plan exemption.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"
DESIGN_INPUT_PATH = REPO_ROOT / "feature-docs" / "agent-separation" / "design-input.md"

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NUMBERED_STEP_RE = re.compile(r"^(\d+)\.\s+(.*)$")


def _read(path):
    return path.read_text(encoding="utf-8")


def _extract_section(text, start_heading, end_heading):
    start = text.index(start_heading)
    end = text.index(end_heading, start)
    return text[start:end]


def _extract_first_yaml_block(text):
    match = re.search(r"```yaml\n(.*?)\n```", text, re.DOTALL)
    if not match:
        raise AssertionError("expected a ```yaml fenced block in the given text")
    return match.group(1)


def _schema_keys(yaml_block):
    """YAML mapping keys (before ':') that look like identifiers -- i.e.
    schema field names, as opposed to example IDs/paths used as
    illustrative values (`create-plan-q0001:`,
    `requirement.fr4.tbd-resolution:`, `src/design-system/tokens.ts:` are
    excluded by the identifier shape: hyphens/dots/slashes don't match)."""
    keys = set()
    for line in yaml_block.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            stripped = stripped[2:].strip()
        if ":" not in stripped:
            continue
        key = stripped.split(":", 1)[0].strip()
        if _IDENT_RE.match(key):
            keys.add(key)
    return keys


def _enum_tokens(yaml_block):
    """Pipe-separated identifier tokens found in inline `#` comments -- the
    enum lists such as `# initialized | dispatching | ...`."""
    tokens = set()
    for line in yaml_block.splitlines():
        if "#" not in line:
            continue
        comment = line.split("#", 1)[1]
        if "|" not in comment:
            continue
        for part in comment.split("|"):
            part = part.strip()
            if _IDENT_RE.match(part):
                tokens.add(part)
    return tokens


def _design_discovery_exclusions_and_extensions(design_text):
    """(exclusion_roots, extensions) as parsed from design-input.md's
    "design system 候補の探索" sentence -- the normative source for
    NFR9's exclusion list and directory-enumeration extension allowlist.

    The sentence reads (line ~239):
      `node_modules/`, `vendor/`, `.git/`, `.claude/worktrees/`,
      `.gitignore` ... `` 対象拡張子（`.yaml` / `.yml` / ... / `.kt`）... ``

    Both groups are backticked identifiers, so extraction is a matter of
    locating the two anchor phrases and pulling the backtick tokens out of
    each -- no field names are hand-copied here.
    """
    marker = "対象は除外する。"
    idx = design_text.index(marker)
    line_start = design_text.rfind("\n", 0, idx) + 1
    exclusion_line = design_text[line_start:idx]
    exclusions = re.findall(r"`([^`]+)`", exclusion_line)

    ext_start = design_text.index("対象拡張子（", idx)
    ext_end = design_text.index("）のファイルだけを列挙する", ext_start)
    ext_block = design_text[ext_start:ext_end]
    extensions = re.findall(r"`([^`]+)`", ext_block)
    return exclusions, extensions


def _numbered_steps(text):
    """[(step_number:int, step_text:str), ...] for top-level `N. ...`
    markdown list items appearing in `text`, in document order."""
    steps = []
    for line in text.splitlines():
        match = _NUMBERED_STEP_RE.match(line.strip())
        if match:
            steps.append((int(match.group(1)), match.group(2)))
    return steps


class TestPhaseStateDocExistsAndRendersSchemaFaithfully(unittest.TestCase):
    """AC-1: phase-state.md exists and documents every schema field in
    design-input.md 5.6 with its permitted values."""

    @classmethod
    def setUpClass(cls):
        cls.design_text = _read(DESIGN_INPUT_PATH)
        section = _extract_section(cls.design_text, "### 5.6 phase-state", "#### 5.6.1")
        cls.yaml_block = _extract_first_yaml_block(section)

    def test_phase_state_doc_exists(self):
        self.assertTrue(
            PHASE_STATE_PATH.exists(), f"expected {PHASE_STATE_PATH} to exist"
        )

    def test_every_schema_key_from_design_input_5_6_appears(self):
        text = _read(PHASE_STATE_PATH)
        keys = _schema_keys(self.yaml_block)
        self.assertGreater(len(keys), 20, "sanity: parser found a plausible key set")
        missing = sorted(k for k in keys if k not in text)
        self.assertEqual(
            missing, [], f"schema keys from design-input.md 5.6 missing: {missing}"
        )

    def test_every_enum_token_from_design_input_5_6_appears(self):
        text = _read(PHASE_STATE_PATH)
        tokens = _enum_tokens(self.yaml_block)
        self.assertGreater(len(tokens), 10, "sanity: parser found a plausible enum set")
        missing = sorted(t for t in tokens if t not in text)
        self.assertEqual(
            missing, [], f"enum values from design-input.md 5.6 missing: {missing}"
        )


class TestValidationDetectsMissingSchemaCoverage(unittest.TestCase):
    """Proof the checks above fail meaningfully (tdd-testing discipline: a
    test that can never fail is not a test)."""

    def test_schema_key_parser_flags_a_missing_key(self):
        yaml_block = "foo_field: bar\nbaz_field: qux\n"
        keys = _schema_keys(yaml_block)
        self.assertEqual(keys, {"foo_field", "baz_field"})
        missing = sorted(k for k in keys if k not in "only baz_field is present here")
        self.assertEqual(missing, ["foo_field"])

    def test_schema_key_parser_excludes_example_ids_and_paths(self):
        yaml_block = (
            "packets:\n"
            "  create-plan-q0001:\n"
            "    status: answered\n"
            "digests:\n"
            "  src/design-system/tokens.ts: sha256:...\n"
        )
        keys = _schema_keys(yaml_block)
        self.assertNotIn("create-plan-q0001", keys)
        self.assertNotIn("src/design-system/tokens.ts", keys)
        self.assertIn("status", keys)
        self.assertIn("digests", keys)

    def test_enum_token_parser_flags_a_missing_token(self):
        yaml_block = "status: x  # alpha | beta | gamma\n"
        tokens = _enum_tokens(yaml_block)
        self.assertEqual(tokens, {"alpha", "beta", "gamma"})
        missing = sorted(t for t in tokens if t not in "only alpha and beta appear")
        self.assertEqual(missing, ["gamma"])


class TestWorkerRunStatusTransitions(unittest.TestCase):
    """AC-2: permitted worker_runs[].status transitions with
    discarded_stale as terminal, and the active_request_id retention
    exception."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)

    def test_transition_table_lists_worker_return_transitions(self):
        for status in (
            "needs_user_input",
            "completed",
            "blocked",
            "invalid_input",
            "stale_input",
            "failed",
        ):
            self.assertIn(status, self.text)
        self.assertIn("dispatched", self.text)

    def test_discarded_stale_is_stated_as_terminal(self):
        idx = self.text.index("### worker_runs[].status transitions")
        end = self.text.index("### active_request_id lifecycle")
        section = self.text[idx:end]
        self.assertIn("discarded_stale", section)
        self.assertIn("terminal", section.lower())

    def test_active_request_id_retention_exception_present(self):
        self.assertIn("active_request_id", self.text)
        idx = self.text.index("### active_request_id lifecycle")
        section = self.text[idx : idx + 1500]
        self.assertIn("discarded_stale", section)
        self.assertIn("keeps", section.lower())


class TestExit4RecoveryProcedures(unittest.TestCase):
    """AC-3: both exit-4 recovery procedures as distinct numbered
    sequences; the discarded_stale record must be committed before
    re-dispatch, with the staging reason stated."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)

    def test_both_recovery_procedures_present_as_distinct_sections(self):
        self.assertIn("### Phase-state exit-4 recovery", self.text)
        self.assertIn("### Artifact-commit exit-4 recovery", self.text)
        phase_idx = self.text.index("### Phase-state exit-4 recovery")
        artifact_idx = self.text.index("### Artifact-commit exit-4 recovery")
        self.assertLess(phase_idx, artifact_idx)

    def test_phase_state_recovery_is_a_numbered_sequence(self):
        idx = self.text.index("### Phase-state exit-4 recovery")
        end = self.text.index("### Artifact-commit exit-4 recovery")
        steps = _numbered_steps(self.text[idx:end])
        numbers = [n for n, _ in steps]
        self.assertGreaterEqual(len(numbers), 5, "expected a multi-step sequence")
        self.assertEqual(numbers, sorted(numbers))

    def test_phase_state_recovery_is_capture_first(self):
        # workflow-transition-script/task0004 (FR9): the recovery captures the
        # tip from the branch ref before it refreshes by branch name, sets
        # `base_revision` to the captured tip, and retries commit-docs.sh once
        # with it. No "post-refresh HEAD" wording remains.
        # workflow-transition-script/task0009 (TS-40): the capture and the
        # refresh are one `integration-refresh.py` invocation whose document's
        # `tip` is the captured tip; the section holds no `git rev-parse` and
        # no `git reset --hard` of its own.
        idx = self.text.index("### Phase-state exit-4 recovery")
        end = self.text.index("### Artifact-commit exit-4 recovery")
        section = " ".join(self.text[idx:end].split())
        invoke = section.index(
            "`python3 {refresh_script} --feature {feature} --project-root "
            "{project_root}`"
        )
        stop = section.index(
            "it is the same terminal as a `protocol_error` in step 7: do not "
            "run the retry commit"
        )
        base_revision = section.index("Update `base_revision` to the captured tip")
        retry = section.index(
            "Retry `commit-docs.sh` once, with the captured tip as the third argument"
        )
        self.assertLess(invoke, stop)
        self.assertLess(stop, base_revision)
        self.assertLess(base_revision, retry)
        self.assertIn("the `tip` of step 1's document", section)
        self.assertNotIn("post-refresh", section.lower())
        self.assertNotIn("rev-parse", section)
        self.assertNotRegex(section, r"reset\s+--hard")

    def test_phase_state_recovery_reapplies_records_through_the_upsert_script(self):
        idx = self.text.index("### Phase-state exit-4 recovery")
        end = self.text.index("### Artifact-commit exit-4 recovery")
        section = " ".join(self.text[idx:end].split())
        self.assertEqual(section.count("`phase-state.py upsert`"), 1)
        last_step = section.index("7. If the retry also returns exit 4")
        self.assertIn("`protocol_error`", section[last_step:])
        self.assertIn("abort the phase", section[last_step:])

    def test_idempotency_rules_are_applied_through_the_upsert_script(self):
        start = self.text.index("## ID uniqueness and idempotency")
        end = self.text.index("### worker_runs[].status transitions")
        section = self.text[start:end]
        self.assertIn("`phase-state.py upsert`", section)
        self.assertIn(
            "`validate-worker-output.py --kind phase-state`", section.replace("\n", " ")
        )
        # The rules stay this section's own: every rule bullet is still there.
        for bullet in (
            "- `answers` is a map keyed by `question_id`.",
            "- Appending to `artifacts` / `patches`:",
            "- `worker_runs` follows the same rule",
            "- `spec_change` is **not** subject",
            "- `classification` has no per-entry ID",
        ):
            self.assertIn(bullet, section)

    def test_artifact_commit_recovery_orders_record_before_redispatch(self):
        idx = self.text.index("### Artifact-commit exit-4 recovery")
        end = self.text.index("### Consecutive retry limit")
        section = self.text[idx:end]
        steps = _numbered_steps(section)
        self.assertGreaterEqual(len(steps), 5, "expected a multi-step sequence")

        record_step = next(
            (n for n, t in steps if "discarded_stale" in t and "stale_redispatch_count" in t),
            None,
        )
        redispatch_step = next(
            (n for n, t in steps if "re-dispatch" in t.lower() and "request_id" in t),
            None,
        )
        self.assertIsNotNone(record_step, "no step records discarded_stale + counter")
        self.assertIsNotNone(redispatch_step, "no step re-dispatches under a new request_id")
        self.assertLess(
            record_step,
            redispatch_step,
            "the discarded_stale record must be committed before re-dispatch",
        )

    def test_staging_reason_for_the_ordering_is_stated(self):
        idx = self.text.index("### Artifact-commit exit-4 recovery")
        end = self.text.index("### Consecutive retry limit")
        section = self.text[idx:end]
        self.assertIn("MUST NOT be reordered", section)
        self.assertIn("stages entire directories", section)


class TestConsecutiveRetryLimit(unittest.TestCase):
    """AC-4: the consecutive artifact-commit retry limit of one, with the
    counter's value at each point."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        idx = cls.text.index("### Consecutive retry limit")
        end = cls.text.index("## Resume decision table")
        cls.section = cls.text[idx:end]

    def test_states_the_cap_is_one_consecutive_occurrence(self):
        self.assertIn("one", self.section.lower())
        self.assertIn("stale_redispatch_count", self.section)

    def test_counter_value_at_each_point_is_stated(self):
        section = self.section
        self.assertIn("Phase start", section)
        self.assertIn("First exit 4", section)
        self.assertIn("Second exit 4", section)
        self.assertIn("After a successful artifact commit", section)
        # values 0 (start), 1 (first exit 4, persisted), failed (second
        # exit 4), 0 (after success) must all be present as table cells.
        self.assertIn("`0`", section)
        self.assertIn("`1`", section)
        self.assertIn("failed", section.lower())


class TestResumeDecisionTable(unittest.TestCase):
    """AC-5: resume decision table covering every top-level status,
    including the dispatching split on a discarded_stale active run."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        idx = cls.text.index("## Resume decision table")
        end = cls.text.index("## Size management")
        cls.section = cls.text[idx:end]

    def test_every_top_level_status_is_covered(self):
        section = self.section
        for status in (
            "initialized",
            "dispatching",
            "awaiting_answers",
            "applying_patch",
            "completed",
        ):
            self.assertIn(f"`{status}`", section, f"status {status!r} not covered")

    def test_dispatching_splits_on_discarded_stale_active_run(self):
        section = self.section
        self.assertIn("discarded_stale", section)
        # two distinct `dispatching` rows: one naming discarded_stale, one not.
        dispatching_lines = [
            line for line in section.splitlines() if line.strip().startswith("| `dispatching`")
        ]
        self.assertGreaterEqual(len(dispatching_lines), 2)
        self.assertTrue(any("discarded_stale" in line for line in dispatching_lines))
        self.assertTrue(any("discarded_stale" not in line for line in dispatching_lines))

    def test_workflow_yaml_wins_when_ahead(self):
        self.assertIn("workflow.yaml", self.section)
        self.assertIn("wins", self.section.lower())


class TestLegacyCompatibility(unittest.TestCase):
    """AC-6: legacy-compatibility table, project.design_system backfill
    procedure with its Step B placement and rationale, and the
    unknown-schema_version abort rule."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        idx = cls.text.index("## Legacy feature compatibility")
        cls.section = cls.text[idx:]

    def test_legacy_compatibility_table_covers_upstream_states(self):
        section = self.section
        self.assertIn("create-spec", section)
        self.assertIn("create-plan", section)
        self.assertIn("completed", section)
        self.assertIn("in_progress", section)
        self.assertIn("pending", section)
        self.assertIn("preserve_and_reuse", section)

    def test_backfill_section_present_with_step_b_placement(self):
        self.assertIn("### project.design_system backfill", self.section)
        idx = self.section.index("### project.design_system backfill")
        backfill_section = self.section[idx:]
        self.assertIn("Step B", backfill_section)
        steps = _numbered_steps(backfill_section)
        numbers = [n for n, _ in steps if n <= 4]
        self.assertGreaterEqual(len(numbers), 4, "expected the 4-step Step B placement sequence")

    def test_backfill_placement_rationale_is_stated(self):
        idx = self.section.index("### project.design_system backfill")
        backfill_section = self.section[idx:]
        self.assertIn("Why not set", backfill_section)
        self.assertIn("in_progress", backfill_section)

    def test_backfill_interrupted_answer_loss_is_stated(self):
        idx = self.section.index("### project.design_system backfill")
        backfill_section = self.section[idx:]
        self.assertIn("Interrupted backfill", backfill_section)
        self.assertIn("lost", backfill_section.lower())

    def test_unknown_schema_version_abort_rule_is_stated(self):
        self.assertIn("schema_version", self.section)
        idx = self.section.index("Unknown `schema_version`")
        surrounding = self.section[idx : idx + 400]
        self.assertIn("abort", surrounding.lower())


class TestResolvedInputCache(unittest.TestCase):
    """AC-7: resolved_input_cache including generation_digest
    invalidation, the three re-resolution triggers, the reset conditions
    and the discovery caps with mode-specific handling."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        idx = cls.text.index("### resolved_input_cache")
        end = cls.text.index("## Update, commit, and exit-4 recovery")
        cls.section = cls.text[idx:end]

    def test_generation_digest_is_the_invalidation_signal_not_head(self):
        section = self.section
        self.assertIn("generation_digest", section)
        self.assertIn("HEAD", section)

    def test_three_re_resolution_triggers_present(self):
        section = self.section
        idx = section.index("Re-resolution triggers")
        triggers_section = section[idx : idx + 1200]
        steps = _numbered_steps(triggers_section)
        self.assertEqual(len(steps), 3, f"expected exactly 3 triggers, got {steps}")

    def test_reset_conditions_present(self):
        section = self.section
        self.assertIn("generation", section)
        self.assertIn("empty map", section.lower())
        self.assertIn("initialized", section)

    def test_discovery_caps_with_mode_specific_handling_present(self):
        section = self.section
        self.assertIn("500", section)
        self.assertIn("5 MB", section)
        self.assertIn("truncated", section)
        self.assertIn("interactive", section)
        self.assertIn("batch", section)
        interactive_idx = section.index("interactive")
        batch_idx = section.index("| batch")
        self.assertLess(interactive_idx, batch_idx)


class TestDiscoveryExclusionsAndExtensionAllowlistParsing(unittest.TestCase):
    """Proof the design-input.md parser used below works, and can fail
    meaningfully (tdd-testing discipline: a test that can never fail is
    not a test)."""

    def test_parser_extracts_the_known_exclusion_roots_and_extensions(self):
        design_text = (
            "候補探索は `node_modules/`、`vendor/`、`.git/`、"
            "`.claude/worktrees/`、`.gitignore` 対象は除外する。"
            "対象拡張子（`.yaml` / `.yml` / `.kt`）のファイルだけを列挙する。"
        )
        exclusions, extensions = _design_discovery_exclusions_and_extensions(design_text)
        self.assertEqual(
            exclusions, ["node_modules/", "vendor/", ".git/", ".claude/worktrees/", ".gitignore"]
        )
        self.assertEqual(extensions, [".yaml", ".yml", ".kt"])

    def test_parser_flags_a_missing_exclusion_root(self):
        exclusions, _ = _design_discovery_exclusions_and_extensions(
            "候補探索は `node_modules/`、`.git/` 対象は除外する。"
            "対象拡張子（`.yaml`）のファイルだけを列挙する。"
        )
        missing = sorted(e for e in exclusions if e not in "only node_modules/ is present here")
        self.assertEqual(missing, [".git/"])


class TestDiscoveryExclusionsAndExtensionAllowlist(unittest.TestCase):
    """AC-1: the discovery rules name every exclusion root the design
    defines.
    AC-2: the discovery rules name the directory-enumeration extension
    allowlist and state that filtering happens during enumeration, before
    files count toward either limit."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        design_text = _read(DESIGN_INPUT_PATH)
        cls.exclusions, cls.extensions = _design_discovery_exclusions_and_extensions(design_text)
        idx = cls.text.index("### resolved_input_cache")
        end = cls.text.index("## Update, commit, and exit-4 recovery")
        cls.section = cls.text[idx:end]

    def test_parser_found_a_plausible_exclusion_and_extension_set(self):
        self.assertGreaterEqual(len(self.exclusions), 4)
        self.assertGreaterEqual(len(self.extensions), 5)

    def test_every_exclusion_root_from_design_input_appears(self):
        missing = sorted(e for e in self.exclusions if e not in self.section)
        self.assertEqual(
            missing, [], f"exclusion roots from design-input.md missing from phase-state.md: {missing}"
        )

    def test_every_extension_from_design_input_appears(self):
        missing = sorted(e for e in self.extensions if e not in self.section)
        self.assertEqual(
            missing, [], f"extensions from design-input.md missing from phase-state.md: {missing}"
        )

    def test_filtering_before_caps_is_stated_during_enumeration(self):
        section = self.section
        self.assertIn("enumeration", section.lower())
        caps_idx = section.index("Discovery caps")
        # the exclusion/extension rule must be stated ahead of the caps
        # table, and must itself say filtering precedes the count.
        enumeration_idx = section.lower().index("enumeration")
        self.assertLess(enumeration_idx, caps_idx)
        self.assertIn("never counts toward", section.lower())


class TestBackfillDiscoveryPersistence(unittest.TestCase):
    """AC-4: the document defines where a backfill's discovery result is
    persisted, covering the resolved paths, their digests, the generation
    digest and the truncation flag.
    AC-5: the document states that an ordinary resume reuses the persisted
    backfill discovery rather than repeating the search -- stated in the
    backfill section itself, not only the general resolved_input_cache
    section."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        idx = cls.text.index("### project.design_system backfill")
        cls.backfill_section = cls.text[idx:]

    def test_backfill_discovery_persistence_subsection_present(self):
        self.assertIn("Backfill discovery persistence", self.backfill_section)

    def test_persisted_fields_cover_paths_digests_generation_digest_and_truncation(self):
        idx = self.backfill_section.index("Backfill discovery persistence")
        sub = self.backfill_section[idx : idx + 1500]
        self.assertIn("paths", sub)
        self.assertIn("digests", sub)
        self.assertIn("generation_digest", sub)
        self.assertIn("truncated", sub)

    def test_ordinary_resume_reuses_persisted_discovery_without_repeating_search(self):
        idx = self.backfill_section.index("Backfill discovery persistence")
        sub = self.backfill_section[idx : idx + 1500]
        self.assertIn("resume", sub.lower())
        self.assertIn("reuse", sub.lower())
        self.assertIn("re-dispatching the analyst", sub)

    def test_interrupted_answer_loss_is_scoped_to_the_answer_not_discovery(self):
        # Keep the pre-existing "answer lost on resume" trade-off intact,
        # but make explicit that it is about the answer, not the discovery
        # result (task0020 design note).
        idx = self.backfill_section.index("Interrupted backfill")
        sub = self.backfill_section[idx : idx + 900]
        self.assertIn("lost", sub.lower())
        self.assertIn("discovery result", sub.lower())


class TestBackfillStepBExemptionCitation(unittest.TestCase):
    """task0002 AC-4 (feature-docs/create-plan-status-conflict/tasks/
    task0002.md): the backfill section no longer states the pre-dispatch
    `in_progress` update as applying unconditionally to its target steps
    (design, create-plan), and points at `skills/develop/SKILL.md` Step B as
    the owner of the create-plan exemption -- without restating that
    exemption's rationale text (single ownership).

    The negative assertion is scoped to the backfill placement section
    (before "**Backfill procedure:**", which is a separate subsection) so an
    unrelated legitimate occurrence of the phrase elsewhere in the document
    cannot make it vacuously pass."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        idx = cls.text.index("### project.design_system backfill")
        end = cls.text.index("**Backfill procedure:**")
        cls.section = cls.text[idx:end]

    def test_unconditional_in_progress_update_phrasing_is_gone(self):
        self.assertNotIn(
            "proceed to set the step `in_progress` and execute the phase as normal",
            self.section,
        )

    def test_points_at_step_b_owner_for_the_create_plan_exemption(self):
        self.assertIn("skills/develop/SKILL.md", self.section)
        self.assertIn("Step B", self.section)
        self.assertIn("create-plan", self.section)
        self.assertIn("exempt", self.section.lower())

    def test_does_not_restate_the_exemption_rationale(self):
        # The rationale ("why") lives in skills/develop/SKILL.md Step B, not
        # here -- this section may point at it but must not reproduce the
        # reasoning text itself.
        self.assertNotIn("replace-all-not-permitted", self.section)
        self.assertNotIn("replace_all", self.section)


class TestBackfillCrossProductDelegation(unittest.TestCase):
    """task0026, finding bs4-backfill-cross-product.

    AC-1: the backfill no longer contains a step that returns to its own
    earlier question on detecting an inconsistency.
    AC-2: the backfill names the owning contract's cross-product table as
    where both abort rows are handled.
    AC-3: the document states that the ordinary cross-product check runs at
    the next step entry rather than inside the backfill.
    AC-4: both abort rows and their distinct outcomes are traceable from the
    backfill section without restating the table.
    """

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        idx = cls.text.index("**Backfill procedure:**")
        end = cls.text.index("**Unknown `schema_version`**")
        cls.section = cls.text[idx:end]

    def test_no_step_loops_back_to_an_earlier_question(self):
        # This is the exact wording the looping step used to carry; its
        # absence is the observable proof the loop was removed.
        self.assertNotIn("return to step 2", self.section)
        self.assertIn("never returns to", self.section)

    def test_owning_contract_cross_product_table_is_named(self):
        self.assertIn("references/contracts/designer-contract.md", self.section)
        self.assertIn("project.design_system.kind", self.section)
        self.assertIn("token-existence table", self.section)

    def test_ordinary_check_runs_at_next_step_entry_not_inside_backfill(self):
        self.assertIn("next step entry", self.section)
        self.assertIn("not inside", self.section.lower())
        self.assertIn("references/phases/create-plan-phase.md", self.section)

    def test_both_abort_outcomes_traceable_without_restating_the_table(self):
        self.assertIn("reclassification gate", self.section)
        self.assertIn("aborts dispatch", self.section.lower())
        self.assertIn("waits for the user", self.section.lower())
        # Guard against a second copy of the owning table: no duplicated
        # markdown table syntax (the actual row-by-row conditions) inside
        # the backfill section.
        self.assertNotIn("|", self.section)
        self.assertNotIn("tokens.html` present", self.section)


class TestClassificationAuditRecord(unittest.TestCase):
    """task0005 (goal-vs-spec-divergence): classification audit record in
    the phase-state schema (feature-docs/goal-vs-spec-divergence/tasks/
    task0005.md).

    AC-1: the schema listing shows the classification audit record under
    `phase: rework`, as a sibling of `spec_change`, in the same style as the
    existing entries.
    AC-2: all five fields are defined with their value vocabularies --
    `classifier`, `verdict`, `evidence_ids`, `decision`, `reason`.
    AC-3: `evidence_ids` must be non-empty for a `spec_gap` verdict, and
    `reason` is mandatory whenever `decision` is `stop`.
    AC-4: a record is written for every gate pass, explicitly including
    passes that stop and passes where the gate was inapplicable.
    AC-5: the record appears in the every-top-level-field table with a
    one-line meaning.
    AC-6: the document does not restate the classification rule itself; it
    cites `references/question-resolution.md`, and the record's
    idempotency behaviour is stated via the document's existing
    `spec_change` replace-wholesale exemption, not a new invention.
    """

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)

        # Schema example block: from the `classification:` entry inside the
        # fenced ```yaml schema block down to the closing fence -- scoped
        # narrowly so generic tokens (`stop`, `proceed`, `reason`) that
        # occur elsewhere in the document can't satisfy these assertions.
        schema_start = cls.text.index("## Schema")
        fence_end = cls.text.index("\n```\n", schema_start)
        cls.schema_block = cls.text[schema_start:fence_end]
        record_idx = cls.schema_block.index("classification:")
        cls.record_block = cls.schema_block[record_idx:]

        # Field-table row: the single line starting with the field's own
        # cell marker.
        table_idx = cls.text.index("| `classification` |")
        line_end = cls.text.index("\n", table_idx)
        cls.table_row = cls.text[table_idx:line_end]

        # Idempotency bullet in "## ID uniqueness and idempotency".
        idem_idx = cls.text.index("## ID uniqueness and idempotency")
        idem_end = cls.text.index("### worker_runs[].status transitions")
        cls.idempotency_section = cls.text[idem_idx:idem_end]

    def test_record_present_as_sibling_of_spec_change_in_schema_block(self):
        self.assertIn("spec_change:", self.schema_block)
        self.assertIn("classification:", self.schema_block)
        spec_change_idx = self.schema_block.index("spec_change:")
        classification_idx = self.schema_block.index("classification:")
        self.assertLess(
            spec_change_idx,
            classification_idx,
            "classification record must follow spec_change as its sibling",
        )
        self.assertIn("phase: rework", self.record_block.split("\n")[0])

    def test_all_five_fields_defined_with_value_vocabularies(self):
        block = self.record_block
        self.assertIn("classifier", block)
        self.assertIn("codex", block)
        self.assertIn("claude", block)
        self.assertIn("verdict", block)
        self.assertIn("goal_not_met", block)
        self.assertIn("spec_gap", block)
        self.assertIn("not_applicable", block)
        self.assertIn("evidence_ids", block)
        self.assertIn("decision", block)
        self.assertIn("proceed", block)
        self.assertIn("stop", block)
        self.assertIn("reason", block)

    def test_evidence_ids_non_empty_requirement_for_spec_gap_is_stated(self):
        self.assertIn("non-empty", self.table_row)
        self.assertIn("spec_gap", self.table_row)

    def test_reason_mandatory_when_decision_is_stop_is_stated(self):
        self.assertIn("mandatory", self.table_row)
        self.assertIn("decision: stop", self.table_row)

    def test_one_record_per_gate_pass_including_stop_and_inapplicable(self):
        # Scoped to the classification table row itself -- per the task's
        # Test Notes edge case, this must not be satisfiable by the general
        # statement elsewhere in the document about recording answers.
        row = self.table_row
        self.assertIn("one record per pass", row)
        self.assertIn("stop", row)
        self.assertIn("inapplicable", row)

    def test_record_appears_in_every_top_level_field_table(self):
        self.assertIn("| `classification` |", self.text)
        self.assertIn("classifier", self.table_row)
        self.assertIn("verdict", self.table_row)
        self.assertIn("evidence_ids", self.table_row)
        self.assertIn("decision", self.table_row)
        self.assertIn("reason", self.table_row)

    def test_cites_question_resolution_doc_instead_of_restating_the_rule(self):
        self.assertIn("references/question-resolution.md", self.table_row)

    def test_classification_never_shares_the_spec_change_wholesale_exemption(self):
        # task0029 (goal-vs-spec-divergence) AC-3: classification leaves
        # the wholesale-replacement exemption (it is now an append-only
        # list, never rewritten or removed) -- this supersedes the
        # pre-task0029 test_idempotency_uses_the_spec_change_replace_
        # wholesale_exemption, which pinned exactly the reading this task
        # removes. The retention half (spec_change's own exemption, which
        # this task does not touch) stays asserted below.
        #
        # Extended for task0005 (rework-contract-drift; feature-docs/
        # rework-contract-drift/tasks/task0005.md) AC-5: the idempotency
        # section now also carries classification's own (distinct) replay
        # rule, so "classification never appears in the section at all" is
        # no longer the right negative proof -- narrowed to what the
        # original test actually protected: spec_change's own
        # wholesale-replacement bullet never absorbs classification.
        section = self.idempotency_section
        self.assertIn("spec_change", section)
        self.assertIn("wholesale", section)
        self.assertIn("not a protocol error", section)
        spec_change_bullet_start = section.index("`spec_change` is **not**")
        spec_change_bullet_end = section.index("\n- `classification`", spec_change_bullet_start)
        spec_change_bullet = section[spec_change_bullet_start:spec_change_bullet_end]
        self.assertNotIn("classification", spec_change_bullet)

    def test_classification_row_states_append_semantics_not_wholesale_replacement(self):
        # task0029 AC-3: the field-table row's own wholesale-replacement
        # sentence is gone, replaced by an append statement.
        row = self.table_row
        self.assertIn("list", row.lower())
        self.assertIn("append", row.lower())
        self.assertIn("never rewritten or removed", row)
        self.assertNotIn("replaces the record wholesale", row)
        self.assertNotIn("the same exemption `spec_change` uses", row)

    def test_classification_schema_example_is_a_yaml_list(self):
        # task0029 AC-3: the schema example itself shows `classification`
        # as a `-`-prefixed list entry, not a bare mapping.
        self.assertIn("classification:", self.schema_block)
        idx = self.schema_block.index("classification:")
        after = self.schema_block[idx : idx + 200]
        self.assertIn("\n  - classifier:", after)


class TestClassificationAuditRecordNegativeProof(unittest.TestCase):
    """Proof the checks above fail meaningfully against a synthetic sample
    lacking the record (tdd-testing discipline: a test that can never fail
    is not a test)."""

    def test_missing_field_is_detected_in_a_synthetic_block(self):
        block = "classification:\n  classifier: codex\n  verdict: goal_not_met\n"
        for token in ("evidence_ids", "decision", "reason", "spec_gap"):
            self.assertNotIn(token, block)

    def test_missing_row_is_detected_when_field_table_lacks_the_entry(self):
        text_without_row = "| `spec_change` | ... |\n"
        self.assertNotIn("| `classification` |", text_without_row)

    def test_missing_citation_is_detected(self):
        row_without_citation = "| `classification` | some fields, no citation |"
        self.assertNotIn("references/question-resolution.md", row_without_citation)

    def test_missing_idempotency_statement_is_detected(self):
        section_without_statement = "## ID uniqueness and idempotency\nsome unrelated text\n"
        self.assertNotIn("wholesale", section_without_statement)


class TestSpecChangeFlagPairSchemaBlock(unittest.TestCase):
    """task0022 (goal-vs-spec-divergence, review round 3, finding
    consumed-flag-split; feature-docs/goal-vs-spec-divergence/tasks/
    task0022.md), AC-1 (NFR1): the `spec_change` schema example block
    shows both flags, `replan_authorized` immediately alongside the
    pre-existing `consumed`, so the two are visibly a pair rather than an
    unrelated addition elsewhere in the record.

    The row-level content assertions (writer / judgement / spend-point /
    "neither flag read for the other's judgement" / wholesale-replacement
    coverage) live in tests/test_spec_change_replan_authorization.py
    (TestPhaseStateDefinesBothFlagsInOnePlace), the dedicated cross-
    document module for this task's two-flag rule -- not duplicated here."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        schema_start = cls.text.index("## Schema")
        fence_end = cls.text.index("\n```\n", schema_start)
        schema_block = cls.text[schema_start:fence_end]
        spec_change_idx = schema_block.index("spec_change:")
        classification_idx = schema_block.index("classification:")
        cls.record_block = schema_block[spec_change_idx:classification_idx]

    def test_replan_authorized_present_alongside_consumed(self):
        self.assertIn("consumed:", self.record_block)
        self.assertIn("replan_authorized:", self.record_block)
        consumed_idx = self.record_block.index("consumed:")
        replan_idx = self.record_block.index("replan_authorized:")
        self.assertLess(
            consumed_idx,
            replan_idx,
            "replan_authorized must follow consumed within the spec_change record",
        )

    def test_replan_authorized_still_scoped_to_the_spec_change_record(self):
        # Non-vacuity: the slice must not have accidentally run past
        # spec_change into the classification record's own fields.
        self.assertNotIn("classifier:", self.record_block)


def _retired_spec_change_origin_field_name():
    """The pre-rename `spec_change` origin field name -- the single field
    `origin_kind` / `origin_id` replaced. Built from parts at run time per
    the "Retired-identifier absence scan" contract (IMPLEMENTATION.md
    Shared Components, feature-docs/rework-contract-drift/
    IMPLEMENTATION.md): this module's own absence assertions below, and
    their negative-proof samples, must never carry the name as a
    contiguous literal in this file's own source, or a repository-wide
    scan for the retired name would match this scanner itself."""
    return "_".join(["finding", "stable", "id"])


class TestSpecChangeOriginPairSchemaBlock(unittest.TestCase):
    """task0029 (goal-vs-spec-divergence) AC-5 (FR6): the `spec_change`
    schema example block shows `origin_kind` / `origin_id` in place of the
    retired single-field origin identifier (see
    `_retired_spec_change_origin_field_name` above). The row-level
    citation of `references/rework-task-synthesis.md` for the pair's
    meaning lives in tests/test_spec_change_replan_authorization.py
    (TestOriginPairAcceptsReviewAndVerify), the dedicated cross-document
    module for this task's validator-facing checks -- not duplicated
    here (same split TestSpecChangeFlagPairSchemaBlock above already
    established for task0022's flag pair).

    Extended for task0005 (rework-contract-drift; feature-docs/
    rework-contract-drift/tasks/task0005.md) AC-7: the absence assertion
    below carried the retired name as a contiguous literal in this
    module's own source -- rebuilt here so the scan never matches
    itself, per the Retired-identifier absence scan contract, keeping the
    same negative proof."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PHASE_STATE_PATH)
        schema_start = cls.text.index("## Schema")
        fence_end = cls.text.index("\n```\n", schema_start)
        schema_block = cls.text[schema_start:fence_end]
        spec_change_idx = schema_block.index("spec_change:")
        classification_idx = schema_block.index("classification:")
        cls.record_block = schema_block[spec_change_idx:classification_idx]

    def test_origin_kind_and_origin_id_present_in_order(self):
        self.assertIn("origin_kind:", self.record_block)
        self.assertIn("origin_id:", self.record_block)
        self.assertLess(
            self.record_block.index("origin_kind:"),
            self.record_block.index("origin_id:"),
        )

    def test_retired_origin_field_name_is_gone_from_the_schema_example(self):
        self.assertNotIn(_retired_spec_change_origin_field_name(), self.record_block)

    def test_non_vacuity_a_synthetic_pre_rename_block_would_still_carry_it(self):
        retired_name = _retired_spec_change_origin_field_name()
        pre_rename_block = f"spec_change:\n  {retired_name}: abc123\n"
        self.assertIn(retired_name, pre_rename_block)


if __name__ == "__main__":
    unittest.main()
