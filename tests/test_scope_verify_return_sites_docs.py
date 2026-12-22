"""Document tests for worker-scope-verify-script task0004.

The return sites of a worker dispatch -- the head of
`references/phases/create-plan-phase.md` (the scope-check bullets before
`## 1.`), its `## 8. Validation`, and steps 4 and 5 of the design step branch
of `skills/develop/SKILL.md` -- call `scripts/scope-verify.py` before the
dispatch and `scripts/worker-return.py` once on the return, and act on its
verdict. They cite the scripts by path and the shared procedure by section
name; they do not restate the scripts' token vocabularies.

Covers task0004's Acceptance Criteria
(feature-docs/worker-scope-verify-script/tasks/task0004.md; TS-16, the
return-site part):

- AC-1: create-plan lines 25-32 (the two scope-check bullets).
- AC-2: section 8's layer split.
- AC-3 (TM-1): section 8 and design step 5 each run one
  `scripts/worker-return.py` call and map its outcomes.
- AC-4 (TM-5): the input documents are written outside the worktree by the
  orchestrator, the post-return document only after the worker returned.
- AC-5: design step 4 runs `snapshot` before `Pre-dispatch verification`;
  step 5 keeps its recording, status and batch sentences; steps 1-3 and the
  numbering are unchanged.
- AC-6: the digest owner citations, Rule R1 citations, section 9 and the H2
  heading list are kept; `dispatch_digest_wiring` passes.
- AC-7 is the whole suite (not a test of its own).

Method: slice by heading, list item or paragraph; compare tokens on
whitespace-removed text so that a line wrap never matters (Japanese text
wraps without spaces). Never full-document equality and never a line-break
position. The module reads only `create-plan-phase.md` and
`skills/develop/SKILL.md` (and the invariant checker for AC-6); it never
reads `scope-verify.py` or `worker-return.py`. Every absence assertion is
paired with a forged-text case on which its matcher fires. Standard library
only.
"""

import hashlib
import importlib.util
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
CREATE_PLAN_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"
CHECKER_PATH = PLUGIN_ROOT / "scripts" / "check-plugin-invariants.py"

SCOPE_VERIFY = "scripts/scope-verify.py"
WORKER_RETURN = "scripts/worker-return.py"
CREATE_SPEC = "references/phases/create-spec-phase.md"
PLANNER_CONTRACT = "references/contracts/planner-contract.md"
ENVELOPE_PATH_TOKEN = "references/contracts/worker-envelope.md"
R1_TOKENS = (ENVELOPE_PATH_TOKEN, "Rule R1", "Recomputation and comparison timing")
OWNER_CITATION = "references/artifact-digest.md"
PHASE_STATE_UPSERT = "phase-state.py upsert"

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")

# The H2 headings of create-plan-phase.md, in order (D5: every one stays).
CREATE_PLAN_H2 = (
    "1. Purpose and ownership",
    "2. Preconditions",
    "2a. The single-task shape at the most-reducing tier",
    "3. Reconcile on entry",
    "4. Planner dispatch",
    "5. Question loop",
    "6. Packet normalization and Ask",
    "7. Planner completion output",
    "8. Validation",
    "9. Planning invariants — the validator-implemented subset, and human review for the rest",
    "10. Atomic patch application",
    "11. Completion or failure",
    "12. Declared change set derivation",
    "13. Final-path correction dispatch",
)

# sha256 of the whitespace-normalized text of design branch steps 1-3 and of
# the branch's introductory paragraph, computed from the base revision of this
# task (these parts stay unchanged).
DESIGN_STEP_SHA256 = {
    1: "eaba1c24874e52b79f9b65525b2dd383b5ffdd9c3fcbca9d8f67b70bb3851ef7",
    2: "fbba46fead90f17703ce913218167d111545c51e5bea90fe821c5a211b87aee0",
    3: "29207b61d213b843f48caa9175c650d7097fc2a843990ab401ec3c15d2082ae2",
}
DESIGN_INTRO_SHA256 = "e6211291266fdb888355962421d44a944f93a075867a3a385da9d34179009b64"


# ---------------------------------------------------------------------------
# Helpers (document slicing and matchers)
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalize: any run of whitespace becomes one space."""
    return " ".join(text.split())


def _squash(text):
    """Remove all whitespace, lowercase, so a token comparison is immune to
    where a document wraps a line."""
    return "".join(text.split()).lower()


def _has(text, token):
    return _squash(token) in _squash(text)


def _pos(text, token):
    """First position of `token` in the squashed text, or -1."""
    return _squash(text).find(_squash(token))


def _missing(text, tokens):
    return [t for t in tokens if not _has(text, t)]


def _headings(text):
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


def _section(text, title, level):
    """The body of the one level-`level` heading titled `title`, up to the
    next heading of the same or a higher level."""
    lines = text.splitlines()
    heads = _headings(text)
    hits = [(i, h) for i, h in enumerate(heads) if h[2] == title and h[1] == level]
    if len(hits) != 1:
        raise AssertionError(
            f"expected exactly one level-{level} heading {title!r}, found {len(hits)}"
        )
    pos, (start, lvl, _title) = hits[0]
    end = len(lines)
    for nxt_line, nxt_lvl, _nxt in heads[pos + 1:]:
        if nxt_lvl <= lvl:
            end = nxt_line
            break
    return "\n".join(lines[start + 1:end])


def _numbered_item(text, number):
    """The list item that starts with `<number>. ` at column 0, up to the next
    unindented non-blank line."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(rf"^{number}\.\s", line):
            start = i
            break
    if start is None:
        raise AssertionError(f"no list item numbered {number}")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if line.strip() and not line[0].isspace():
            end = j
            break
    return "\n".join(lines[start:end])


def _top_level_numbers(text):
    return [int(m.group(1)) for m in re.finditer(r"^(\d+)\.\s", text, re.M)]


def _paragraphs(text):
    return [b for b in re.split(r"\n\s*\n", text) if b.strip()]


def _paragraph_starting(text, start):
    hits = [p for p in _paragraphs(text) if _norm(p).startswith(_norm(start))]
    if len(hits) != 1:
        raise AssertionError(
            f"expected exactly one paragraph starting {start!r}, found {len(hits)}"
        )
    return hits[0]


def _sentences(text):
    """Sentences of the whitespace-normalized text (split on the Japanese
    full stop or on a period followed by a space)."""
    return [s for s in re.split(r"。|(?<=[.!?])\s+", _norm(text)) if s.strip()]


def _sentence_with(text, *tokens):
    """The first sentence that contains every one of `tokens`."""
    for sentence in _sentences(text):
        if all(_has(sentence, t) for t in tokens):
            return sentence
    raise AssertionError(f"no sentence contains all of {tokens!r}")


def _in_order(text, tokens):
    """True when every token occurs and the first positions ascend."""
    positions = [_pos(text, t) for t in tokens]
    return -1 not in positions and positions == sorted(set(positions))


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_checker():
    spec = importlib.util.spec_from_file_location(
        "_check_plugin_invariants_for_scope_verify_return_sites", CHECKER_PATH
    )
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


# ---------------------------------------------------------------------------
# Documents and slices (read once)
# ---------------------------------------------------------------------------

_DEVELOP = _read(DEVELOP_SKILL_PATH)
_CREATE_PLAN = _read(CREATE_PLAN_PATH)

HEAD_REGION = _CREATE_PLAN[: _CREATE_PLAN.index("## 1. Purpose and ownership")]
SCOPE_BULLET_START = "- The clean-worktree precondition"
DELTA_BULLET_START = "- **Minimal-tier scope-check delta**"


def _bullet(region, start):
    """The `- ` bullet beginning with `start`, through its continuation lines
    (up to the next bullet or blank line)."""
    lines = region.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(start):
            collected = [line]
            for follower in lines[i + 1:]:
                if not follower.strip() or follower.startswith("- "):
                    break
                collected.append(follower)
            return "\n".join(collected)
    raise AssertionError(f"no bullet starts with {start!r}")


SCOPE_BULLET = _bullet(HEAD_REGION, SCOPE_BULLET_START)
DELTA_BULLET = _bullet(HEAD_REGION, DELTA_BULLET_START)

CP_SECTION_4 = _section(_CREATE_PLAN, "4. Planner dispatch", 2)
CP_SECTION_8 = _section(_CREATE_PLAN, "8. Validation", 2)

LAYER_SPLIT_START = "The seven validation layers"
RETURN_TIME_START = (
    "The return-time order on the planner's result is one "
    "`scripts/worker-return.py` call."
)
FIXES_LABEL = "**Other-feature document fixes.**"

LAYER_SPLIT = _paragraph_starting(CP_SECTION_8, LAYER_SPLIT_START)
FIXES_PARAGRAPH = _paragraph_starting(CP_SECTION_8, FIXES_LABEL)


def _return_block(section_8):
    """The return-time paragraph and everything after it up to the
    other-feature fixes paragraph (the outcome list included); empty when
    either paragraph is absent, so that each test fails on its own rather than
    the import."""
    paragraphs = _paragraphs(section_8)
    first = [i for i, p in enumerate(paragraphs) if _norm(p).startswith(_norm(RETURN_TIME_START))]
    last = [i for i, p in enumerate(paragraphs) if _norm(p).startswith(FIXES_LABEL)]
    if len(first) != 1 or len(last) != 1 or last[0] <= first[0]:
        return ""
    return "\n\n".join(paragraphs[first[0]:last[0]])


RETURN_BLOCK = _return_block(CP_SECTION_8)

DESIGN_BRANCH = _section(_DEVELOP, "design ステップ分岐", 3)
DESIGN_STEP_4 = _numbered_item(DESIGN_BRANCH, 4)
DESIGN_STEP_5 = _numbered_item(DESIGN_BRANCH, 5)


# ---------------------------------------------------------------------------
# AC-1: create-plan lines 25-32
# ---------------------------------------------------------------------------

AC1_SCOPE_BULLET_TOKENS = (
    "references/phases/create-spec-phase.md",
    '("Scope verification")',
    SCOPE_VERIFY,
    "`snapshot`",
    "`compare`",
)
AC1_DELTA_TOKENS = (
    "`minimal` tier",
    "`TASK.md`",
    "`extend_only`",
    "snapshot",
    "`compare`",
    PLANNER_CONTRACT,
    "minimal-tier `TASK.md` append rule",
)
# Wording of the replaced orchestrator-side comparison.
AC1_REPLACED_WORDING = (
    "pre-dispatch snapshot keeps",
    "post-dispatch check applies",
    "full content",
)


class TestAC1CreatePlanScopeBullets(unittest.TestCase):
    """AC-1 (FR4, NFR1; TS-16): create-plan lines 25-32."""

    def test_ac1_the_two_bullets_are_found(self):
        self.assertTrue(SCOPE_BULLET.startswith(SCOPE_BULLET_START))
        self.assertTrue(DELTA_BULLET.startswith(DELTA_BULLET_START))

    def test_ac1_scope_bullet_cites_scope_verification_and_names_the_script(self):
        self.assertEqual(_missing(SCOPE_BULLET, AC1_SCOPE_BULLET_TOKENS), [])

    def test_ac1_scope_bullet_keeps_the_not_repeated_statement(self):
        self.assertTrue(_has(SCOPE_BULLET, "so it is not repeated in this document"))

    def test_ac1_delta_applies_the_append_rule_through_snapshot_and_compare(self):
        self.assertEqual(_missing(DELTA_BULLET, AC1_DELTA_TOKENS), [])
        self.assertTrue(
            _in_order(DELTA_BULLET, ("write-policy document", "`extend_only`", "`compare`"))
        )

    def test_ac1_orchestrator_compares_nothing_itself(self):
        self.assertTrue(_has(DELTA_BULLET, "the orchestrator compares nothing itself"))

    def test_ac4_the_orchestrator_writes_the_snapshot_document_and_keeps_its_digest(self):
        # TM-5: the snapshot result is the input of `compare`; the
        # orchestrator writes it outside the worktree with its file-writing
        # tool and keeps the `snapshot_digest` for the post-return document.
        sentence = _sentence_with(
            SCOPE_BULLET, "snapshot document", "outside the worktree", "`snapshot_digest`"
        )
        self.assertTrue(_has(sentence, "the same way"), sentence)
        self.assertTrue(_has(SCOPE_BULLET, "its file-writing tool"))

    def test_ac1_replaced_orchestrator_side_wording_is_gone(self):
        region = SCOPE_BULLET + "\n" + DELTA_BULLET
        for wording in AC1_REPLACED_WORDING:
            with self.subTest(wording=wording):
                self.assertFalse(_has(region, wording))

    # -- forged-text controls ---------------------------------------------

    def test_ac1_probe_fires_on_the_pre_change_delta_bullet(self):
        forged = (
            "- **Minimal-tier scope-check delta** on top of that shared "
            "procedure: at the `minimal` tier, the pre-dispatch snapshot keeps "
            "`TASK.md`'s full content, and the post-dispatch check applies "
            "`references/contracts/planner-contract.md`'s minimal-tier `TASK.md` "
            "append rule to it instead of requiring it to be unchanged."
        )
        self.assertTrue(
            [w for w in AC1_REPLACED_WORDING if _has(forged, w)],
        )
        self.assertNotEqual(_missing(forged, AC1_DELTA_TOKENS), [])
        self.assertFalse(_has(forged, "the orchestrator compares nothing itself"))

    def test_ac1_probe_fires_on_a_scope_bullet_without_the_script(self):
        forged = (
            '- The clean-worktree precondition and the post-dispatch scope '
            'comparison: `references/phases/create-spec-phase.md` ("Scope '
            'verification") — identical here, so it is not repeated in this '
            "document."
        )
        self.assertIn(SCOPE_VERIFY, _missing(forged, AC1_SCOPE_BULLET_TOKENS))


# ---------------------------------------------------------------------------
# AC-2: section 8's layer split
# ---------------------------------------------------------------------------


class TestAC2LayerSplit(unittest.TestCase):
    """AC-2 (FR6, NFR1; TS-16): create-plan section 8's layer split."""

    def test_ac2_validator_implements_layers_1_2_3_and_6(self):
        sentence = _sentence_with(
            LAYER_SPLIT,
            "scripts/validate-worker-output.py",
            "implements layers 1 (syntax), 2 (structure), 3 (revision) and 6 (cross-artifact)",
        )
        self.assertTrue(sentence)

    def test_ac2_layer_4_and_layer_5_calculation_run_in_scripts(self):
        sentence = _sentence_with(LAYER_SPLIT, "layer 4", SCOPE_VERIFY)
        for token in ("layer 5's `Calculation`", WORKER_RETURN):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_ac2_orchestrator_keeps_removal_the_write_and_layer_7(self):
        sentence = _sentence_with(LAYER_SPLIT, "layer 7")
        for token in (
            "violation removal",
            "the phase-state write",
            "orchestrator's own responsibility",
        ):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_ac2_layers_4_5_and_7_are_no_longer_all_left_to_the_orchestrator(self):
        self.assertFalse(
            _has(LAYER_SPLIT, "Layers 4 (scope verification), 5 (artifact verification)")
        )

    def test_ac2_the_split_keeps_the_seven_layer_citation(self):
        for token in (ENVELOPE_PATH_TOKEN, "design-input.md 5.11.2"):
            self.assertTrue(_has(LAYER_SPLIT, token), token)

    # -- forged-text controls ---------------------------------------------

    def test_ac2_probe_fires_on_the_pre_change_layer_split(self):
        forged = (
            "`scripts/validate-worker-output.py` implements layers 1 (syntax), 2 "
            "(structure), 3 (revision) and 6 (cross-artifact). Layers 4 (scope "
            "verification), 5 (artifact verification) and 7 (state-machine "
            "postconditions) are **deliberately not implemented in the script**; "
            "they are the orchestrator's own responsibility (Bash), run outside it."
        )
        self.assertTrue(
            _has(forged, "Layers 4 (scope verification), 5 (artifact verification)")
        )
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "layer 4", SCOPE_VERIFY)


# ---------------------------------------------------------------------------
# AC-3 and AC-4, section 8
# ---------------------------------------------------------------------------


class TestAC3AC4Section8ReturnCall(unittest.TestCase):
    """AC-3 (FR4, FR7, TM-1; TS-16) and AC-4 (TM-5): create-plan section 8."""

    def test_return_time_paragraph_is_one_worker_return_call(self):
        paragraph = _paragraph_starting(CP_SECTION_8, RETURN_TIME_START)
        self.assertTrue(paragraph)
        self.assertEqual(_squash(RETURN_BLOCK).count(_squash("runs `scripts/worker-return.py`")), 1)

    def test_ac3_the_call_cites_rule_r1_with_the_timing_paragraph(self):
        sentence = _sentence_with(RETURN_BLOCK, WORKER_RETURN, *R1_TOKENS)
        self.assertTrue(sentence)

    def test_ac3_validator_args_hold_the_canonical_invocation_except_digest_source(self):
        sentence = _sentence_with(
            RETURN_BLOCK, "`validator_args`", "section 9's canonical invocation",
            "except `--digest-source`",
        )
        self.assertTrue(sentence)

    def test_ac3_ok_with_null_failure_fields_upserts_every_record_in_order(self):
        sentence = _sentence_with(
            RETURN_BLOCK, "`ok`", "`phase_state_write`", PHASE_STATE_UPSERT, "in order"
        )
        self.assertTrue(_has(sentence, "both"), sentence)
        self.assertTrue(_has(sentence, "null"), sentence)

    def test_ac3_ok_records_share_the_layer_5_write_with_self_write_set(self):
        sentence = _sentence_with(RETURN_BLOCK, "`self_write_set`", "Layer 5 recording")
        self.assertTrue(_has(sentence, "same phase-state write"), sentence)
        self.assertTrue(_has(sentence, OWNER_CITATION), sentence)

    def test_ac3_stale_removes_violations_then_runs_stale_handling(self):
        sentence = _sentence_with(RETURN_BLOCK, "`stale`", "violations", "stale handling")
        self.assertTrue(
            _in_order(sentence, ("removes", "stale handling")), sentence
        )
        self.assertTrue(_has(sentence, CREATE_SPEC), sentence)

    def test_ac3_scope_violation_removes_violations_then_aborts(self):
        sentence = _sentence_with(RETURN_BLOCK, "`scope_violation`", "violations", "abort")
        self.assertTrue(_in_order(sentence, ("removes", "abort")), sentence)

    def test_ac3_a_failure_field_is_handled_like_any_failed_planner_result(self):
        sentence = _sentence_with(
            RETURN_BLOCK, "`validator_failure`", "`artifact_validation_failure`",
            "failed planner result",
        )
        self.assertTrue(sentence)

    def test_ac3_script_exit_2_stops_the_phase_and_reports(self):
        sentence = _sentence_with(RETURN_BLOCK, "exit 2")
        for token in ("stops", "reports"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_ac3_no_non_ok_result_is_adopted(self):
        sentence = _sentence_with(RETURN_BLOCK, "adopts no result")
        for token in ("`ok`", "`validator_failure`", "`artifact_validation_failure`"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_ac4_the_orchestrator_writes_both_input_documents_outside_the_worktree(self):
        sentence = _sentence_with(
            RETURN_BLOCK, "writes", "outside the worktree", "its file-writing tool"
        )
        for token in ("post-return document", "`worker-return.py` input document"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_ac4_the_post_return_document_is_written_only_after_the_return(self):
        sentence = _sentence_with(RETURN_BLOCK, "post-return document", "only after")
        self.assertTrue(_has(sentence, "returned"), sentence)

    def test_ac4_the_post_return_document_carries_the_kept_digest_and_the_lists(self):
        sentence = _sentence_with(RETURN_BLOCK, "post-return document", "`snapshot_digest`")
        for token in (
            "`written_artifacts`",
            "verbatim",
            "`payload.other_feature_doc_fixes`",
        ):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_the_current_digest_source_is_computed_exactly_as_at_dispatch(self):
        sentence = _sentence_with(RETURN_BLOCK, "digest_source", "exactly as at dispatch")
        self.assertTrue(_has(sentence, "orchestrator"), sentence)

    def test_order_input_documents_then_the_call_then_the_outcomes(self):
        self.assertTrue(
            _in_order(
                RETURN_BLOCK,
                (
                    "post-return document",
                    "runs `scripts/worker-return.py`",
                    "`phase_state_write`",
                    "`scope_violation`",
                ),
            )
        )

    def test_the_fixes_paragraph_follows_the_return_block(self):
        self.assertLess(
            _pos(CP_SECTION_8, RETURN_TIME_START), _pos(CP_SECTION_8, FIXES_LABEL)
        )

    def test_ac3_the_declared_fixes_are_checked_by_compare_and_recorded_in_the_same_write(self):
        sentence = _sentence_with(FIXES_PARAGRAPH, "`compare`")
        for token in ("post-return document", "declared fixes"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")
        recording = _sentence_with(
            FIXES_PARAGRAPH, "the same write that records layer 5", "`self_write_set`"
        )
        self.assertTrue(recording)

    def test_the_return_block_names_no_removed_orchestrator_step(self):
        for wording in (
            "completes the scope verification (layer 4)",
            "runs `scripts/self-write-digest.py`",
        ):
            with self.subTest(wording=wording):
                self.assertFalse(_has(RETURN_BLOCK, wording))

    # -- forged-text controls ---------------------------------------------

    def test_probe_fires_on_the_pre_change_return_time_paragraph(self):
        forged = (
            "The return-time order on the planner's result is this one. The "
            "orchestrator completes the scope verification (layer 4), recomputes "
            "the current digest_source from current state exactly as at dispatch, "
            "and runs `scripts/self-write-digest.py` (operation "
            "`identify_and_substitute`), as `references/contracts/worker-envelope.md`, "
            'Rule R1, "Recomputation and comparison timing" states.'
        )
        self.assertTrue(_has(forged, "completes the scope verification (layer 4)"))
        self.assertFalse(_has(forged, RETURN_TIME_START))
        with self.assertRaises(AssertionError):
            _sentence_with(forged, WORKER_RETURN, *R1_TOKENS)

    def test_probe_fires_on_an_outcome_list_without_the_abort_for_scope_violation(self):
        forged = "`scope_violation`: the orchestrator removes the violations."
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "`scope_violation`", "violations", "abort")

    def test_probe_fires_on_an_ok_sentence_that_skips_the_upsert(self):
        forged = "`ok`: the orchestrator records the `phase_state_write` records in order."
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "`ok`", "`phase_state_write`", PHASE_STATE_UPSERT, "in order")


# ---------------------------------------------------------------------------
# AC-3, AC-4 and AC-5: the design step branch
# ---------------------------------------------------------------------------

SNAPSHOT_SENTENCE_TOKENS = (
    "`snapshot`",
    "`snapshot_digest`",
    "create-spec-phase.md",
    "「Scope verification」",
)


class TestAC4AC5DesignStep4(unittest.TestCase):
    """AC-4 (TM-5) and AC-5 (TS-16): design step 4."""

    def test_ac5_step_4_runs_snapshot_before_pre_dispatch_verification(self):
        self.assertTrue(
            _in_order(
                DESIGN_STEP_4,
                (SCOPE_VERIFY, "`snapshot`", "Pre-dispatch verification",
                 'Task(subagent_type="em-workflow:designer")'),
            )
        )

    def test_ac4_step_4_writes_the_write_policy_document_outside_the_worktree(self):
        sentence = _sentence_with(DESIGN_STEP_4, "write-policy 文書", "`snapshot`")
        for token in ("オーケストレーター", "worktree の外", "ファイル書き込みツール"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_ac4_step_4_keeps_the_snapshot_digest_and_cites_the_procedure(self):
        sentence = _sentence_with(DESIGN_STEP_4, "`snapshot_digest`")
        self.assertEqual(_missing(sentence, SNAPSHOT_SENTENCE_TOKENS[2:]), [], sentence)
        self.assertTrue(_has(sentence, "保持"), sentence)

    def test_ac4_step_4_writes_the_snapshot_document_outside_the_worktree(self):
        # TM-5: the snapshot result is the input of `compare` in step 5.
        sentence = _sentence_with(
            DESIGN_STEP_4, "snapshot 文書", "worktree の外", "`snapshot_digest`"
        )
        self.assertTrue(_has(sentence, "保持"), sentence)

    def test_ac5_step_4_keeps_the_pre_dispatch_verification_citation(self):
        sentence = _sentence_with(DESIGN_STEP_4, "Pre-dispatch verification")
        self.assertTrue(_has(sentence, OWNER_CITATION), sentence)

    def test_ac5_step_4_keeps_the_mismatch_sentence(self):
        self.assertTrue(
            _has(DESIGN_STEP_4, "不一致なら dispatch しない。入力を stale として扱い、3 に戻って")
        )

    def test_ac5_step_4_keeps_the_dispatch_digest_inputs_sentence(self):
        sentence = _sentence_with(DESIGN_STEP_4, "dispatch_digest_inputs")
        for token in ("worker_runs", "phase-state/design.yaml", "references/phase-state.md"):
            self.assertTrue(_has(DESIGN_STEP_4, token), token)
        self.assertTrue(_has(DESIGN_STEP_4, "references/phase-state.md"), sentence)

    def test_ac5_a_refused_snapshot_means_no_dispatch(self):
        sentence = _sentence_with(DESIGN_STEP_4, "`snapshot`", "拒否")
        self.assertTrue(_has(sentence, "dispatch せず"), sentence)

    # -- forged-text control ------------------------------------------------

    def test_ac5_probe_fires_on_the_pre_change_step_4(self):
        forged = (
            "4. dispatch の直前（scope verification の事前スナップショット"
            "（`references/phases/create-spec-phase.md` の「Scope verification」）の"
            "後）に、`references/artifact-digest.md` の `Pre-dispatch verification` "
            "に従って照合する。"
        )
        self.assertFalse(_in_order(forged, (SCOPE_VERIFY, "`snapshot`", "Pre-dispatch verification")))


class TestAC3AC4AC5DesignStep5(unittest.TestCase):
    """AC-3 (TM-1), AC-4 (TM-5) and AC-5 (TS-16): design step 5."""

    # worker-scope-verify-script/task0021 (decision D4): the design step passes
    # `validator_args: null`, so `worker-return.py` runs no
    # `validate-worker-output.py` step for a designer result and no validator
    # layer judges it. The matchers below return the list of problems they
    # find, so that each absence assertion has a forged-text control on which
    # its matcher fires.
    NULL_NEGATIONS = (
        "にしない", "にせず", "としない", "とせず", "ではない", "ではなく",
        "でない", "でなく", "以外",
    )
    SECTION_8_VALIDATOR_ARGUMENTS = (
        "worker-result", "worker 名", "入力結果", "dispatch 時の入力文書",
    )
    VALIDATOR_LAYER_CLAIMS = ("共通の検証", "layer 1・2・3・6")
    NOT_RUN_WORDINGS = ("検証しない", "実行しない", "行わない")
    VALIDATOR_SCRIPT = "validate-worker-output.py"

    @classmethod
    def validator_args_problems(cls, step):
        """What is wrong with the sentences of `step` that name
        `validator_args`; an empty list when every one of them states `null`
        as the value, holds no negation of `null` and names no validator
        argument of create-plan section 8."""
        sentences = [s for s in _sentences(step) if _has(s, "`validator_args`")]
        if not sentences:
            return ["no sentence names `validator_args`"]
        problems = []
        for sentence in sentences:
            if not _has(sentence, "`null`"):
                problems.append(f"`null` is not stated: {sentence}")
            squashed = _squash(sentence)
            for negation in cls.NULL_NEGATIONS:
                if _squash("`null`" + negation) in squashed:
                    problems.append(f"`null` is negated ({negation}): {sentence}")
            for argument in cls.SECTION_8_VALIDATOR_ARGUMENTS:
                if _has(sentence, argument):
                    problems.append(f"names the validator argument {argument}: {sentence}")
        return problems

    @classmethod
    def validator_layer_claims(cls, step):
        """The wordings of `step` that state the design result passes the
        validator's layers."""
        return [claim for claim in cls.VALIDATOR_LAYER_CLAIMS if _has(step, claim)]

    @classmethod
    def validator_sentences_not_stating_not_run(cls, step):
        """The sentences of `step` that name `validate-worker-output.py`
        without stating that it is not run for the design step."""
        return [
            s
            for s in _sentences(step)
            if _has(s, cls.VALIDATOR_SCRIPT)
            and not (
                _has(s, "design step")
                and any(_has(s, wording) for wording in cls.NOT_RUN_WORDINGS)
            )
        ]

    # Wording of design step 5 before task0021.
    PRE_CHANGE_VALIDATOR_ARGS_SENTENCES = (
        "入力文書の `validator_args` には、`references/phases/create-plan-phase.md` の "
        "section 8 と同じ形で、worker-result（designer の結果）、designer（worker 名）、"
        "入力結果、dispatch 時の入力文書を設定する（`null` にしない）。"
        "これで design の結果も `validate-worker-output.py` の共通の検証"
        "（layer 1・2・3・6）を通る。"
    )

    def test_ac3_step_5_runs_one_worker_return_call(self):
        self.assertEqual(_squash(DESIGN_STEP_5).count(_squash(WORKER_RETURN)), 1)

    def test_ac3_the_call_cites_rule_r1_with_the_timing_paragraph(self):
        sentence = _sentence_with(DESIGN_STEP_5, *R1_TOKENS)
        self.assertTrue(_has(sentence, "ここでは繰り返さず"), sentence)
        self.assertTrue(_has(sentence, WORKER_RETURN), sentence)

    def test_ac3_validator_args_is_null(self):
        self.assertEqual(self.validator_args_problems(DESIGN_STEP_5), [])

    def test_ac3_step_5_does_not_state_the_design_result_passes_the_validator_layers(self):
        self.assertEqual(self.validator_layer_claims(DESIGN_STEP_5), [])

    def test_ac3_step_5_runs_no_validator_for_the_design_result(self):
        self.assertEqual(
            self.validator_sentences_not_stating_not_run(DESIGN_STEP_5), []
        )

    def test_ac3_ok_with_null_failure_fields_upserts_every_record_in_order(self):
        sentence = _sentence_with(
            DESIGN_STEP_5, "`ok`", "`phase_state_write`", PHASE_STATE_UPSERT
        )
        for token in ("順", "`phase-state/design.yaml`", "null"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_ac3_stale_removes_violations_then_runs_stale_handling(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`stale`", "除去", "stale handling")
        self.assertTrue(_in_order(sentence, ("除去", "stale handling")), sentence)
        self.assertTrue(_has(sentence, CREATE_SPEC), sentence)

    def test_ac3_scope_violation_removes_violations_then_aborts(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`scope_violation`", "除去", "中止")
        self.assertTrue(_in_order(sentence, ("除去", "中止")), sentence)

    def test_ac3_a_failure_field_follows_section_8(self):
        sentence = _sentence_with(
            DESIGN_STEP_5, "`validator_failure`", "create-plan-phase.md", "section 8"
        )
        self.assertTrue(_has(sentence, "`artifact_validation_failure`"), sentence)

    def test_ac3_script_exit_2_stops_and_reports(self):
        sentence = _sentence_with(DESIGN_STEP_5, "終了コード", "`2`")
        self.assertTrue(_has(sentence, "中止"), sentence)
        self.assertTrue(_has(sentence, "報告"), sentence)

    def test_ac3_no_non_ok_result_is_adopted(self):
        sentence = _sentence_with(DESIGN_STEP_5, "採用", "`ok`")
        self.assertTrue(_has(sentence, "`artifact_validation_failure`"), sentence)

    def test_ac4_the_orchestrator_writes_both_documents_outside_the_worktree(self):
        sentence = _sentence_with(DESIGN_STEP_5, "worktree の外", "ファイル書き込みツール")
        self.assertTrue(_has(sentence, "オーケストレーター") or _has(DESIGN_STEP_5, "オーケストレーターは"))

    def test_ac4_the_post_return_document_is_written_after_the_return(self):
        written = _sentence_with(DESIGN_STEP_5, "完了後の文書", "worktree の外")
        self.assertTrue(_has(written, "designer が返ってから"), written)
        sentence = _sentence_with(DESIGN_STEP_5, "完了後の文書", "`snapshot_digest`")
        for token in ("`written_artifacts`", "そのまま"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_ac5_records_keep_the_same_phase_state_write_and_both_token_files(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`self_write_set`", "`artifacts`")
        self.assertTrue(_has(sentence, "同一の phase-state 書き込み"), sentence)
        self.assertTrue(
            _has(DESIGN_STEP_5, "`tokens.yaml` と `tokens.html` は、両方とも書かれたら両方を記録する")
        )
        self.assertTrue(
            _has(
                DESIGN_STEP_5,
                "`written_artifacts` が空の run では、返却された status を記録する書き込みで",
            )
        )

    def test_ac5_step_5_keeps_the_layer_5_recording_citation_and_the_phase_state_file(self):
        flat = _norm(DESIGN_STEP_5)
        for token in (
            OWNER_CITATION,
            "Layer 5 recording",
            "`phase-state/design.yaml`",
            "`phase: design`",
            "references/phase-state.md",
        ):
            self.assertIn(token, flat)

    def test_ac5_step_5_keeps_the_status_commit_and_summary_sentences(self):
        for token in (
            "成果物（DESIGN.md / 更新された `design-system/` 配下 / mockup）を検証し",
            "design step の `status` と `completed_at_commit`（規則 R2）を設定して commit-docs.sh でコミットする",
            "`payload.design_summary`: decisions_count / open_items / tokens / mockups をレポートに反映",
        ):
            self.assertTrue(_has(DESIGN_STEP_5, token), token)
        # worker-scope-verify-script/task0020: the failure-field sentence names
        # `commit-docs.sh` before this recording, so the commit of the status
        # is read after `completed_at_commit`.
        self.assertTrue(
            _in_order(DESIGN_STEP_5, ("`phase_state_write`", "成果物", "`completed_at_commit`"))
        )
        after_status = DESIGN_STEP_5[DESIGN_STEP_5.index("`completed_at_commit`"):]
        self.assertTrue(_has(after_status, "commit-docs.sh"))

    def test_ac5_step_5_keeps_the_batch_clause(self):
        for token in (
            "batch: `${CLAUDE_PLUGIN_ROOT}/references/batch-mode.md` の出力抑制規律により、",
            "進捗のナラティブと `payload.design_summary` の結果サマリ本文はランニング出力に出さない。",
            "workflow.yaml への書き込み・commit-docs.sh でのコミット・ゲート解決・design step の status 遷移は対話時と変わらない）",
        ):
            self.assertTrue(_has(DESIGN_STEP_5, token), token)

    def test_step_5_no_longer_runs_the_orchestrator_side_steps(self):
        for wording in ("`scripts/self-write-digest.py`", "return-time recheck（再確認）を行い"):
            with self.subTest(wording=wording):
                self.assertFalse(_has(DESIGN_STEP_5, wording))

    # -- forged-text controls ---------------------------------------------

    def test_ac5_probe_fires_on_the_pre_change_step_5(self):
        forged = (
            "5. 完了後、scope verification（layer 4。`references/phases/create-spec-phase.md` "
            "の「Scope verification」）を行う。通ったら、オーケストレーターが現在の "
            "digest_source を dispatch 時と同じ手順で再計算し、"
            "`scripts/self-write-digest.py`（operation `identify_and_substitute`）を実行する。"
        )
        self.assertTrue(_has(forged, "`scripts/self-write-digest.py`"))
        self.assertEqual(_squash(forged).count(_squash(WORKER_RETURN)), 0)

    def test_ac3_probe_fires_on_a_step_without_the_scope_violation_abort(self):
        forged = "`scope_violation` なら、violations を除去する。"
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "`scope_violation`", "除去", "中止")

    def test_ac3_probe_fires_on_the_pre_change_validator_args_sentence(self):
        problems = self.validator_args_problems(self.PRE_CHANGE_VALIDATOR_ARGS_SENTENCES)
        joined = "\n".join(problems)
        self.assertIn("`null` is negated (にしない)", joined)
        for argument in self.SECTION_8_VALIDATOR_ARGUMENTS:
            self.assertIn(f"names the validator argument {argument}", joined)

    def test_ac3_probe_fires_on_a_validator_args_sentence_without_null(self):
        forged = "入力文書の `validator_args` には、dispatch 時の入力文書を設定する。"
        self.assertTrue(
            any("`null` is not stated" in p for p in self.validator_args_problems(forged))
        )

    def test_ac3_probe_fires_on_a_step_that_does_not_name_validator_args(self):
        forged = "入力文書を worktree の外へ書く。"
        self.assertEqual(
            self.validator_args_problems(forged), ["no sentence names `validator_args`"]
        )

    def test_ac3_probe_fires_on_every_negation_of_null(self):
        for negation in self.NULL_NEGATIONS:
            with self.subTest(negation=negation):
                forged = f"入力文書の `validator_args` は `null` {negation}。"
                self.assertTrue(
                    any(f"`null` is negated ({negation})" in p
                        for p in self.validator_args_problems(forged))
                )

    def test_ac3_probe_passes_a_validator_args_sentence_that_states_null(self):
        wrapped = (
            "入力文書の\n`validator_args` は\n`null` にする。"
            "design step は designer の結果を `validate-worker-output.py` で検証しない。"
        )
        self.assertEqual(self.validator_args_problems(wrapped), [])

    def test_ac3_probe_fires_on_the_pre_change_layer_claim(self):
        self.assertEqual(
            self.validator_layer_claims(self.PRE_CHANGE_VALIDATOR_ARGS_SENTENCES),
            list(self.VALIDATOR_LAYER_CLAIMS),
        )
        self.assertEqual(self.validator_layer_claims("layer 1・2・3・6 を通る。"), ["layer 1・2・3・6"])
        self.assertEqual(self.validator_layer_claims("共通の検証 を通る。"), ["共通の検証"])

    def test_ac3_probe_fires_on_a_validator_sentence_that_claims_a_run(self):
        flagged = self.validator_sentences_not_stating_not_run(
            self.PRE_CHANGE_VALIDATOR_ARGS_SENTENCES
        )
        self.assertEqual(len(flagged), 1, flagged)
        self.assertIn("共通の検証", flagged[0])
        # A sentence that names the script without a statement for the design
        # step is flagged as well.
        self.assertEqual(
            len(self.validator_sentences_not_stating_not_run(
                "`validate-worker-output.py` を実行しない。")),
            1,
        )
        self.assertEqual(
            len(self.validator_sentences_not_stating_not_run(
                "design step は `validate-worker-output.py` を実行する。")),
            1,
        )

    def test_ac3_probe_passes_a_validator_sentence_that_states_it_is_not_run(self):
        for wording in self.NOT_RUN_WORDINGS:
            with self.subTest(wording=wording):
                forged = f"design step は designer の結果を `validate-worker-output.py` で{wording}。"
                self.assertEqual(self.validator_sentences_not_stating_not_run(forged), [])


class TestAC5DesignBranchUnchangedParts(unittest.TestCase):
    """AC-5 (TS-16): steps 1-3, the introduction and the numbering."""

    def test_ac5_the_numbering_stays_1_to_5(self):
        self.assertEqual(_top_level_numbers(DESIGN_BRANCH), [1, 2, 3, 4, 5])

    def test_ac5_steps_1_to_3_are_unchanged(self):
        for number, expected in DESIGN_STEP_SHA256.items():
            with self.subTest(step=number):
                self.assertEqual(
                    _sha256(_norm(_numbered_item(DESIGN_BRANCH, number))), expected
                )

    def test_ac5_the_branch_introduction_is_unchanged(self):
        intro = DESIGN_BRANCH.split("\n1. ")[0]
        self.assertEqual(_sha256(_norm(intro)), DESIGN_INTRO_SHA256)

    def test_ac5_the_batch_clause_and_the_skipped_sentence_stay(self):
        self.assertTrue(_has(DESIGN_BRANCH, "`skipped` の design step は designer を dispatch しない"))
        self.assertTrue(_has(DESIGN_BRANCH, "batch-mode.md"))

    def test_ac5_numbering_probe_fires_on_a_sixth_step(self):
        self.assertEqual(
            _top_level_numbers("1. a\n2. b\n3. c\n4. d\n5. e\n6. f\n"), [1, 2, 3, 4, 5, 6]
        )


# ---------------------------------------------------------------------------
# AC-6: citations, section 9, headings and the invariant
# ---------------------------------------------------------------------------

GIT_HASH_OBJECT = "git hash-object"
GIO_TRASH = "gio trash"


def _names_forbidden_command(text):
    flat = _norm(text)
    return [c for c in (GIT_HASH_OBJECT, GIO_TRASH) if c in flat]


class TestAC6CitationsAndStructure(unittest.TestCase):
    """AC-6 (NFR1, NFR3; TS-16)."""

    def test_ac6_section_8_cites_the_digest_owner_and_layer_5_recording(self):
        flat = _norm(CP_SECTION_8)
        self.assertIn(OWNER_CITATION, flat)
        self.assertIn("Layer 5 recording", flat)

    def test_ac6_section_4_cites_the_digest_owner_and_pre_dispatch_verification(self):
        flat = _norm(CP_SECTION_4)
        self.assertIn(OWNER_CITATION, flat)
        self.assertIn("Pre-dispatch verification", flat)

    def test_ac6_design_branch_cites_the_digest_owner_with_both_procedures(self):
        flat = _norm(DESIGN_BRANCH)
        self.assertIn(OWNER_CITATION, flat)
        self.assertIn("Pre-dispatch verification", flat)
        self.assertIn("Layer 5 recording", flat)

    def test_ac6_section_8_and_design_step_5_cite_rule_r1(self):
        for label, text in (
            ("create-plan section 8", RETURN_BLOCK),
            ("design step 5", DESIGN_STEP_5),
        ):
            with self.subTest(site=label):
                self.assertEqual(_missing(text, R1_TOKENS), [])

    def test_ac6_create_plan_names_neither_git_hash_object_nor_gio_trash(self):
        self.assertEqual(_names_forbidden_command(_CREATE_PLAN), [])

    def test_ac6_forbidden_command_probe_fires_on_forged_text(self):
        self.assertEqual(
            _names_forbidden_command("run `git hash-object --` on the path"),
            [GIT_HASH_OBJECT],
        )
        self.assertEqual(_names_forbidden_command("move it with `gio trash --`"), [GIO_TRASH])

    def test_ac6_the_h2_heading_list_is_unchanged(self):
        h2 = tuple(title for _i, lvl, title in _headings(_CREATE_PLAN) if lvl == 2)
        self.assertEqual(h2, CREATE_PLAN_H2)

    def test_ac6_section_9_keeps_the_canonical_invocation_block(self):
        section_9 = _section(_CREATE_PLAN, CREATE_PLAN_H2[9], 2)
        self.assertIn("--digest-source {digest-source.json}", section_9)
        self.assertIn("--dry-run-apply", section_9)
        self.assertTrue(_has(section_9, "**Canonical validator invocation**"))

    def test_ac6_dispatch_digest_wiring_passes_on_the_real_repository(self):
        result = _load_checker().check_dispatch_digest_wiring(str(REPO_ROOT))
        self.assertEqual(result.name, "dispatch_digest_wiring")
        self.assertTrue(result.passed, result.offenders)


class TestSliceHelpers(unittest.TestCase):
    """The slicing helpers the assertions above rely on."""

    def test_numbered_item_stops_at_the_next_unindented_line(self):
        text = "1. a\n   cont\n2. b\n   more\n\ntrailing\n"
        self.assertEqual(_norm(_numbered_item(text, 1)), "1. a cont")
        self.assertEqual(_norm(_numbered_item(text, 2)), "2. b more")

    def test_section_requires_exactly_one_heading(self):
        with self.assertRaises(AssertionError):
            _section("# a\n\n## x\n\n## x\n", "x", 2)

    def test_sentence_with_requires_every_token_in_one_sentence(self):
        with self.assertRaises(AssertionError):
            _sentence_with("alpha is here. beta is there.", "alpha", "beta")

    def test_in_order_rejects_a_swapped_pair(self):
        self.assertFalse(_in_order("beta then alpha", ("alpha", "beta")))
        self.assertTrue(_in_order("alpha then beta", ("alpha", "beta")))

    def test_paragraph_starting_requires_exactly_one_paragraph(self):
        with self.assertRaises(AssertionError):
            _paragraph_starting("one\n\ntwo\n", "three")

    def test_bullet_stops_at_the_next_bullet(self):
        region = "- a first\n  cont\n- b second\n"
        self.assertEqual(_norm(_bullet(region, "- a")), "- a first cont")


if __name__ == "__main__":
    unittest.main()
