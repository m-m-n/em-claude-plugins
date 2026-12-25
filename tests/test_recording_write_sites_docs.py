"""Document tests for worker-scope-verify-script task0011.

The recording write of a worker return -- the `phase_state_write` records that
`scripts/worker-return.py` returns -- is stored by one `phase-state.py
upsert-many` call. The call, its records document and the handling of a failed
recording write are owned by `references/phase-state.md`; create-plan section 8
and the design step of `skills/develop/SKILL.md` each write the records as the
`records` member of one document, run one `upsert-many` call, and cite the
failed-recording-write rule instead of stating their own.

Covers task0011's Acceptance Criteria
(feature-docs/worker-scope-verify-script/tasks/task0011.md):

- AC-5 (TS-24): each of the two sites stores `phase_state_write` with exactly
  one `upsert-many` call and cites the rule "Failed recording write" of
  `references/phase-state.md`; neither site holds a per-record upsert of the
  recording.
- AC-6 (TS-16): `references/phase-state.md` documents the `upsert-many`
  invocation, its records document, its three results and the single
  replacement, and states the failed-recording-write rule once.

Method: slice by heading, list item, bullet or paragraph; compare tokens on
whitespace-removed text so that a line wrap never matters (Japanese text wraps
without spaces). Never full-document equality and never a line-break position.
Every absence assertion is paired with a forged-text case on which its matcher
fires. Standard library only; the module reads documents and never runs a
script.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_ROOT = REPO_ROOT / "em-workflow"

PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"
CREATE_PLAN_PATH = PLUGIN_ROOT / "references" / "phases" / "create-plan-phase.md"
DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"

UPSERT_MANY = "phase-state.py upsert-many"
RULE_LABEL = "Failed recording write"
RULE_LABEL_MARKUP = "**Failed recording write.**"
PHASE_STATE_REFERENCE = "references/phase-state.md"
ADOPTION_LABEL = "**Adoption of an interrupted planner's plan.**"
ADOPTION_END = "**Resume after the planner's self-writes.**"
UPSERT_MANY_INVOCATION = (
    "python3 {phase_state_script} upsert-many --file {phase_state_file} "
    "--records {records_file}"
)
UPSERT_INVOCATION = (
    "python3 {phase_state_script} upsert --file {phase_state_file} --record {record_file}"
)

# `phase-state.py upsert` that is not `phase-state.py upsert-many`: the
# per-record upsert of the recording that neither site may hold any more.
PER_RECORD_UPSERT_RE = re.compile(r"phase-state\.py\s+upsert(?![-\w])")

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


# ---------------------------------------------------------------------------
# Helpers (document slicing and matchers)
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalize: any run of whitespace becomes one space."""
    return " ".join(text.split())


def _squash(text):
    """Remove all whitespace and lowercase, so a token comparison is immune to
    where a document wraps a line."""
    return "".join(text.split()).lower()


def _has(text, token):
    return _squash(token) in _squash(text)


def _count(text, token):
    return _squash(text).count(_squash(token))


def _pos(text, token):
    return _squash(text).find(_squash(token))


def _in_order(text, tokens):
    """True when every token occurs and the first positions ascend."""
    positions = [_pos(text, t) for t in tokens]
    return -1 not in positions and positions == sorted(set(positions))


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


def _fenced_lines(text):
    lines = []
    in_fence = False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence and line.strip():
            lines.append(line.strip())
    return lines


def _holds_per_record_upsert(text):
    """True when `text` runs `phase-state.py upsert` (not `upsert-many`)."""
    return PER_RECORD_UPSERT_RE.search(_norm(text)) is not None


def _adoption_part(text):
    """The adoption part of create-plan section 3, up to the paragraph that
    follows it; empty when either is absent."""
    start = text.find(ADOPTION_LABEL)
    end = text.find(ADOPTION_END)
    return text[start:end] if 0 <= start < end else ""


def _create_plan_calls_are_the_two_recordings(text):
    """True when `text` names the recording call twice, once in the adoption
    part and once in the section 8 outcome bullet, and runs no per-record
    upsert."""
    bullet = _bullet(_section(text, "8. Validation", 2), CP_OK_BULLET_START)
    return (
        _count(text, UPSERT_MANY) == 2
        and _count(_adoption_part(text), UPSERT_MANY) == 1
        and _count(bullet, UPSERT_MANY) == 1
        and not _holds_per_record_upsert(text)
    )


# ---------------------------------------------------------------------------
# Documents and slices (read once)
# ---------------------------------------------------------------------------

_PHASE_STATE = _read(PHASE_STATE_PATH)
_CREATE_PLAN = _read(CREATE_PLAN_PATH)
_DEVELOP = _read(DEVELOP_SKILL_PATH)

IDEMPOTENCY = _section(_PHASE_STATE, "ID uniqueness and idempotency", 2)
RULES_START = "- `answers` is a map keyed by `question_id`."
UPSERT_MANY_START = "The upsert-many command"


def _upsert_many_region(idempotency):
    """From the upsert-many command paragraph to the first rule bullet; empty
    when either is absent, so that each test fails on its own."""
    if UPSERT_MANY_START not in idempotency or RULES_START not in idempotency:
        return ""
    start = idempotency.index(UPSERT_MANY_START)
    end = idempotency.index(RULES_START)
    return idempotency[start:end] if start < end else ""


UPSERT_MANY_REGION = _upsert_many_region(IDEMPOTENCY)

CP_SECTION_8 = _section(_CREATE_PLAN, "8. Validation", 2)
CP_OK_BULLET_START = "- `ok` with both failure fields null"
CP_OK_BULLET = _bullet(CP_SECTION_8, CP_OK_BULLET_START)

DESIGN_BRANCH = _section(_DEVELOP, "design ステップ分岐", 3)
DESIGN_STEP_5 = _numbered_item(DESIGN_BRANCH, 5)


def _rule_paragraph(idempotency):
    paragraphs = [p for p in _paragraphs(idempotency) if _norm(p).startswith(RULE_LABEL_MARKUP)]
    return paragraphs[0] if len(paragraphs) == 1 else ""


RULE_PARAGRAPH = _rule_paragraph(IDEMPOTENCY)


# ---------------------------------------------------------------------------
# AC-6: references/phase-state.md documents upsert-many
# ---------------------------------------------------------------------------


class TestAC6ReferenceDocumentsUpsertMany(unittest.TestCase):
    """AC-6 (TS-16): the command, its records document, results and the single
    replacement."""

    def test_the_region_is_found(self):
        self.assertTrue(UPSERT_MANY_REGION, "the upsert-many paragraphs are missing")

    def test_the_invocation_is_one_fenced_python3_line(self):
        fenced = _fenced_lines(IDEMPOTENCY)
        self.assertEqual(fenced.count(UPSERT_MANY_INVOCATION), 1, fenced)

    def test_it_sits_beside_the_upsert_command_and_before_the_rules(self):
        self.assertTrue(
            _in_order(IDEMPOTENCY, (UPSERT_INVOCATION, UPSERT_MANY_INVOCATION, RULES_START))
        )

    def test_the_upsert_command_is_kept_as_it_was(self):
        for token in (
            "applies the rules below by running `phase-state.py upsert`",
            UPSERT_INVOCATION,
            "`{record_file}` is a JSON document that the orchestrator writes with the Write "
            "tool outside the integration worktree",
            "Before writing, the script validates the candidate phase-state with "
            "`validate-worker-output.py --kind phase-state`",
        ):
            with self.subTest(token=token):
                self.assertTrue(_has(IDEMPOTENCY, token), token)

    def test_the_records_file_is_written_outside_the_worktree_and_only_its_path_is_passed(self):
        sentence = _sentence_with(
            UPSERT_MANY_REGION, "`{records_file}`", "JSON document", "the orchestrator writes",
            "Write tool", "outside the integration worktree",
        )
        self.assertTrue(sentence)
        sentence = _sentence_with(UPSERT_MANY_REGION, "command line", "only its path")
        self.assertTrue(_has(sentence, "never entry text"), sentence)

    def test_the_records_document_is_an_object_with_one_non_empty_list_member(self):
        sentence = _sentence_with(UPSERT_MANY_REGION, "only member `records`", "non-empty list")
        self.assertTrue(_has(sentence, "object"), sentence)
        self.assertTrue(_has(sentence, "record document of the upsert command"), sentence)

    def test_any_other_shape_of_the_records_document_is_a_protocol_error(self):
        sentence = _sentence_with(UPSERT_MANY_REGION, "Any other shape", "`protocol_error`")
        self.assertTrue(sentence)

    def test_the_records_are_applied_in_list_order_to_one_candidate(self):
        sentence = _sentence_with(UPSERT_MANY_REGION, "in list order", "one in-memory candidate")
        for token in ("identity", "idempotency", "`worker_runs[].status`"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_the_final_candidate_is_validated_once(self):
        sentence = _sentence_with(UPSERT_MANY_REGION, "validates the final candidate once")
        self.assertTrue(sentence)

    def test_the_file_is_replaced_once_atomically_and_only_for_written(self):
        sentence = _sentence_with(UPSERT_MANY_REGION, "replaces the file once", "atomically")
        self.assertTrue(_has(sentence, "only when the result is `written`"), sentence)

    def test_the_three_results_are_named_with_their_meaning(self):
        sentence = _sentence_with(
            UPSERT_MANY_REGION, "`written`", "`noop`", "`protocol_error`", "exits 0"
        )
        self.assertTrue(_has(sentence, "re-states stored content"), sentence)
        self.assertTrue(_has(sentence, "at least one record changed the candidate"), sentence)

    def test_a_protocol_error_stores_no_record_and_leaves_the_file_untouched(self):
        sentence = _sentence_with(
            UPSERT_MANY_REGION, "A `protocol_error` leaves the file untouched", "no record of the list"
        )
        self.assertTrue(sentence)

    def test_a_non_zero_exit_leaves_the_file_untouched_with_the_upsert_exit_codes(self):
        sentence = _sentence_with(UPSERT_MANY_REGION, "non-zero exit", "untouched")
        self.assertTrue(_has(sentence, "exit 1 and exit 2"), sentence)
        self.assertTrue(_has(sentence, "upsert command"), sentence)

    def test_the_upsert_many_paragraphs_do_not_run_the_per_record_upsert(self):
        self.assertFalse(_holds_per_record_upsert(UPSERT_MANY_REGION))

    # -- forged-text controls ---------------------------------------------

    def test_probe_fires_when_the_invocation_line_is_absent(self):
        forged = "```bash\n" + UPSERT_INVOCATION + "\n```\n"
        self.assertEqual(_fenced_lines(forged).count(UPSERT_MANY_INVOCATION), 0)

    def test_probe_fires_on_a_paragraph_without_the_single_replacement(self):
        forged = "The script replaces the file after every record."
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "replaces the file once", "atomically")

    def test_probe_fires_on_a_region_that_runs_the_per_record_upsert(self):
        self.assertTrue(_holds_per_record_upsert("run `phase-state.py upsert` once for each record"))
        self.assertFalse(_holds_per_record_upsert("run `phase-state.py upsert-many` once"))


class TestAC6TheFailedRecordingWriteRuleIsStatedOnce(unittest.TestCase):
    """AC-6: `references/phase-state.md` owns the one handling of a failed
    recording write."""

    def test_exactly_one_paragraph_carries_the_rule_label(self):
        self.assertTrue(RULE_PARAGRAPH, "no single paragraph starts with the rule label")
        self.assertEqual(_PHASE_STATE.count(RULE_LABEL_MARKUP), 1)

    def test_the_rule_sits_in_the_idempotency_section_before_the_rules(self):
        self.assertTrue(
            _in_order(IDEMPOTENCY, (UPSERT_MANY_INVOCATION, RULE_LABEL_MARKUP, RULES_START))
        )

    def test_the_rule_names_both_failures_of_the_one_call(self):
        sentence = _sentence_with(RULE_PARAGRAPH, "`upsert-many` call", "`protocol_error`")
        for token in ("exits with a status other than 0", "untouched"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_the_rule_records_nothing_separately(self):
        sentence = _sentence_with(RULE_PARAGRAPH, "recorded separately")
        self.assertTrue(_has(sentence, "nothing of the run"), sentence)

    def test_the_run_stays_dispatched(self):
        sentence = _sentence_with(RULE_PARAGRAPH, "stays `dispatched`")
        self.assertTrue(sentence)

    def test_the_orchestrator_stops_the_phase_with_a_report_and_a_resume_follows_the_table(self):
        sentence = _sentence_with(RULE_PARAGRAPH, "orchestrator stops the phase", "report")
        self.assertTrue(_has(sentence, "Resume decision table"), sentence)

    def test_the_wording_of_the_rule_occurs_once_in_the_reference(self):
        self.assertEqual(_count(_PHASE_STATE, "recorded separately"), 1)
        self.assertEqual(_count(_PHASE_STATE, "stays `dispatched`"), 1)

    def test_the_rule_does_not_run_the_per_record_upsert(self):
        self.assertFalse(_holds_per_record_upsert(RULE_PARAGRAPH))

    def test_probe_fires_on_a_rule_that_does_not_stop_the_phase(self):
        forged = "The run stays `dispatched` and the orchestrator writes the records again."
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "orchestrator stops the phase", "report")


# ---------------------------------------------------------------------------
# AC-5: the two sites
# ---------------------------------------------------------------------------


class TestAC5CreatePlanSection8(unittest.TestCase):
    """AC-5 (TS-24): create-plan section 8 stores `phase_state_write` with one
    `upsert-many` call."""

    def test_the_outcome_bullet_is_found(self):
        self.assertTrue(CP_OK_BULLET)

    def test_the_bullet_runs_exactly_one_upsert_many_call(self):
        self.assertEqual(_count(CP_OK_BULLET, UPSERT_MANY), 1)
        sentence = _sentence_with(CP_OK_BULLET, "`phase_state_write`", UPSERT_MANY)
        self.assertTrue(_has(sentence, "one `phase-state.py upsert-many` call"), sentence)

    def test_the_whole_document_runs_the_two_recording_calls_and_no_per_record_upsert(self):
        self.assertTrue(_create_plan_calls_are_the_two_recordings(_CREATE_PLAN))

    def test_probe_fires_on_one_or_three_calls_and_on_a_per_record_upsert(self):
        forged = {
            "one call": _CREATE_PLAN.replace(
                _adoption_part(_CREATE_PLAN), ADOPTION_LABEL + "\n\n", 1
            ),
            "three calls": _CREATE_PLAN + "\nRun `phase-state.py upsert-many`.\n",
            "a per-record upsert": _CREATE_PLAN + "\nRun `phase-state.py upsert`.\n",
        }
        for name, text in forged.items():
            with self.subTest(forged=name):
                self.assertFalse(_create_plan_calls_are_the_two_recordings(text))

    def test_the_records_are_the_records_member_of_one_document_outside_the_worktree(self):
        sentence = _sentence_with(CP_OK_BULLET, "`phase_state_write`", "`records` member")
        for token in ("in order", "one document", "outside the worktree", "its file-writing tool"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_the_bullet_keeps_the_layer_5_write_shared_with_self_write_set(self):
        sentence = _sentence_with(CP_OK_BULLET, "`self_write_set`", "Layer 5 recording")
        self.assertTrue(_has(sentence, "same phase-state write"), sentence)
        self.assertTrue(_has(sentence, "references/artifact-digest.md"), sentence)

    def test_the_bullet_keeps_both_failure_fields_null_and_the_ok_verdict(self):
        sentence = _sentence_with(CP_OK_BULLET, "`ok`", "both failure fields", "null")
        self.assertTrue(_has(sentence, "orchestrator"), sentence)

    def test_the_failed_recording_write_is_handled_by_citing_the_reference_rule(self):
        sentence = _sentence_with(CP_OK_BULLET, "`protocol_error`", RULE_LABEL)
        for token in (PHASE_STATE_REFERENCE, "exit other than 0"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")
        self.assertEqual(_count(CP_SECTION_8, RULE_LABEL), 1)

    def test_the_rule_is_cited_and_not_restated(self):
        for token in ("recorded separately", "stays `dispatched`", "untouched"):
            with self.subTest(token=token):
                self.assertFalse(_has(CP_OK_BULLET, token), token)

    # -- forged-text controls ---------------------------------------------

    def test_probe_fires_on_the_pre_change_bullet(self):
        forged = (
            "- `ok` with both failure fields null: the orchestrator passes each\n"
            "  `phase_state_write` record to `phase-state.py upsert` in order, as the same\n"
            "  phase-state write that records layer 5.\n"
        )
        self.assertTrue(_holds_per_record_upsert(forged))
        self.assertEqual(_count(forged, UPSERT_MANY), 0)
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "`phase_state_write`", "`records` member")

    def test_probe_fires_on_a_bullet_that_does_not_cite_the_rule(self):
        forged = (
            "- `ok` with both failure fields null: the orchestrator stores the\n"
            "  `phase_state_write` records with one `phase-state.py upsert-many` call.\n"
        )
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "`protocol_error`", RULE_LABEL)

    def test_probe_fires_on_a_bullet_that_restates_the_rule(self):
        forged = "Nothing of the run is recorded separately and the file is untouched."
        self.assertTrue(_has(forged, "recorded separately"))


class TestAC5DesignStep5(unittest.TestCase):
    """AC-5 (TS-24): the design step stores `phase_state_write` with one
    `upsert-many` call."""

    def test_step_5_is_found(self):
        self.assertTrue(DESIGN_STEP_5)

    def test_step_5_runs_exactly_one_upsert_many_call(self):
        self.assertEqual(_count(DESIGN_STEP_5, UPSERT_MANY), 1)
        sentence = _sentence_with(DESIGN_STEP_5, "`ok`", "`phase_state_write`", UPSERT_MANY)
        for token in ("1 回", "順", "`phase-state/design.yaml`", "null"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_the_whole_skill_runs_the_call_once_and_no_per_record_upsert(self):
        self.assertEqual(_count(_DEVELOP, UPSERT_MANY), 1)
        self.assertFalse(_holds_per_record_upsert(_DEVELOP))

    def test_the_records_are_the_records_member_of_one_document_outside_the_worktree(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`phase_state_write`", "`records` メンバー")
        for token in ("1 つの文書", "worktree の外", "ファイル書き込みツール"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")

    def test_step_5_keeps_the_layer_5_write_shared_with_self_write_set(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`self_write_set`", "`artifacts`")
        self.assertTrue(_has(sentence, "同一の phase-state 書き込み"), sentence)

    def test_the_failed_recording_write_is_handled_by_citing_the_reference_rule(self):
        sentence = _sentence_with(DESIGN_STEP_5, "`protocol_error`", RULE_LABEL)
        for token in (PHASE_STATE_REFERENCE, "終了コード"):
            self.assertTrue(_has(sentence, token), f"{token!r} missing: {sentence}")
        self.assertEqual(_count(DESIGN_STEP_5, RULE_LABEL), 1)

    def test_the_rule_is_cited_and_not_restated(self):
        for token in ("recorded separately", "stays `dispatched`", "untouched", "書き込み境界", "書き直"):
            with self.subTest(token=token):
                self.assertFalse(_has(DESIGN_STEP_5, token), token)

    def test_step_5_keeps_the_status_commit_after_the_recording(self):
        # worker-scope-verify-script/task0020: the failure-field sentence names
        # `commit-docs.sh` (the commit of the run's move to `failed`) before the
        # recording, so the commit of the status is read after
        # `completed_at_commit`.
        self.assertTrue(
            _in_order(DESIGN_STEP_5, (UPSERT_MANY, "成果物", "`completed_at_commit`"))
        )
        after_status = DESIGN_STEP_5[DESIGN_STEP_5.index("`completed_at_commit`"):]
        self.assertTrue(_has(after_status, "commit-docs.sh"))

    # -- forged-text controls ---------------------------------------------

    def test_probe_fires_on_the_pre_change_step_5(self):
        forged = (
            "`phase_state_write` の各 record を順に `phase-state.py upsert` で "
            "`phase-state/design.yaml` に書き込む。"
            "`phase_state_write` の全 record を先に検証し、検証が通ってから 1 つの"
            "書き込み境界で続けて反映する。"
        )
        self.assertTrue(_holds_per_record_upsert(forged))
        self.assertEqual(_count(forged, UPSERT_MANY), 0)
        self.assertTrue(_has(forged, "書き込み境界"))
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "`phase_state_write`", "`records` メンバー")

    def test_probe_fires_on_a_step_that_does_not_cite_the_rule(self):
        forged = "`phase_state_write` を `phase-state.py upsert-many` で 1 回だけ書き込む。"
        with self.assertRaises(AssertionError):
            _sentence_with(forged, "`protocol_error`", RULE_LABEL)


class TestAC5BothSitesHandleTheFailureTheSameWay(unittest.TestCase):
    """AC-5: one rule, cited by both sites under the same name."""

    def test_both_sites_cite_the_label_the_reference_defines(self):
        self.assertTrue(_has(RULE_PARAGRAPH, RULE_LABEL))
        for name, site in (("create-plan section 8", CP_OK_BULLET), ("design step 5", DESIGN_STEP_5)):
            with self.subTest(site=name):
                self.assertEqual(_count(site, RULE_LABEL), 1)
                sentence = _sentence_with(site, RULE_LABEL)
                self.assertTrue(_has(sentence, PHASE_STATE_REFERENCE), sentence)

    def test_both_sites_name_the_two_failures_the_rule_covers(self):
        for name, site in (("create-plan section 8", CP_OK_BULLET), ("design step 5", DESIGN_STEP_5)):
            with self.subTest(site=name):
                sentence = _sentence_with(site, RULE_LABEL)
                self.assertTrue(_has(sentence, "`protocol_error`"), sentence)

    def test_neither_site_holds_a_per_record_upsert_of_the_recording(self):
        for name, site in (("create-plan section 8", CP_SECTION_8), ("design step 5", DESIGN_STEP_5)):
            with self.subTest(site=name):
                self.assertFalse(_holds_per_record_upsert(site))


if __name__ == "__main__":
    unittest.main()
