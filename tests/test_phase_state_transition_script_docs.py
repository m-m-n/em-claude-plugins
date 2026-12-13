"""Doc tests for task0004 (workflow-transition-script): the three documents
that cite the transition script and the phase-state upsert script.

Covers task0004 Acceptance Criteria
(feature-docs/workflow-transition-script/tasks/task0004.md), TS-22, TS-23
and TS-24:

- AC-1 (TS-22): `em-workflow/references/phase-state.md`'s "ID uniqueness and
  idempotency" section keeps every existing rule, names
  `phase-state.py upsert` as the means the orchestrator applies them with,
  the record file and `protocol_error`, and states that the script
  validates the candidate with `validate-worker-output.py --kind
  phase-state` before writing.
- AC-2 (TS-22): "Phase-state exit-4 recovery" is a numbered capture-first
  sequence of at least five steps ending in an abort-and-report step, and
  carries no "post-refresh HEAD" wording.
- AC-3 (TS-22, FR5): the `em-workflow/skills/develop/SKILL.md` exit-4
  paragraph cites `workflow-transition.py` for the implement-phase commit
  sites, names the route-back exclusion as `--on-exit4 stop`, gives the
  remaining sites' recovery as capture, refresh, re-derive and one retry
  with the captured tip, keeps the stop that rules out an unbounded retry,
  and leaves no refresh-only recovery wording.
- AC-4 (TS-23, FR10): `em-workflow/references/workflow-schema.md`'s
  `routeback_failed_journal_line` Writer paragraph names
  `scripts/workflow-transition.py --op routeback` and still says other
  scripts, hooks and worker patches never write the record; every other
  paragraph of the section equals its base_commit text, pinned below as
  fixed samples. That the diff of the document touches no line outside the
  Writer paragraph is confirmed once by inspecting the task's diff against
  base_commit and is recorded in the task's test record (a static test
  cannot read git history).
- AC-5 (TS-24, TM-8, NFR3, NFR4): the record file is written with the Write
  tool outside the integration worktree and only its path is passed; every
  script invocation line in the edited regions uses the `python3` form and
  gets neither `ask` nor `deny` from `destructive-guard.py` and
  `interpreter-mismatch-guard.py` with `CLAUDE_BATCH` set.

The `BASE_*` constants are verbatim copies of the regions at base_commit,
captured from that revision, never reconstructed. Each is used twice: as the
text the unchanged parts must still equal, and as the negative proof that
the new-wording matchers fail on the pre-change text.

This module reads the three documents and runs the two guard scripts as
child processes. It imports only the standard library and does not import
from, and is not imported by, any other test module.
"""

import ast
import json
import os
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent / "em-workflow"
PHASE_STATE_PATH = PLUGIN_ROOT / "references" / "phase-state.md"
DEVELOP_SKILL_PATH = PLUGIN_ROOT / "skills" / "develop" / "SKILL.md"
WORKFLOW_SCHEMA_PATH = PLUGIN_ROOT / "references" / "workflow-schema.md"
DESTRUCTIVE_GUARD_PATH = PLUGIN_ROOT / "hooks" / "destructive-guard.py"
INTERPRETER_GUARD_PATH = PLUGIN_ROOT / "hooks" / "interpreter-mismatch-guard.py"
GUARD_PATHS = {
    "destructive-guard.py": DESTRUCTIVE_GUARD_PATH,
    "interpreter-mismatch-guard.py": INTERPRETER_GUARD_PATH,
}

IDEMPOTENCY_START = "\n## ID uniqueness and idempotency\n"
IDEMPOTENCY_END = "\n### worker_runs[].status transitions\n"
RECOVERY_START = "\n### Phase-state exit-4 recovery\n"
RECOVERY_END = "\n### Artifact-commit exit-4 recovery\n"
SKILL_EXIT4_LABEL = "**exit-4 リカバリ**（"
SCHEMA_SECTION_START = "\n## `routeback_failed_journal_line`\n"
SCHEMA_SECTION_END = "\n## `tasks.{T}.notes` marker\n"

# Concrete sample values used to expand the placeholders of an invocation
# line before it is run through the guards.
SAMPLE_ROOT = "/home/user"
SAMPLE_FEATURE = "some-feature"
SAMPLE_INTEGRATION_WT = (
    f"{SAMPLE_ROOT}/.claude/worktrees/em-workflow/{SAMPLE_FEATURE}/integration"
)
SAMPLE_PLUGIN_ROOT = (
    f"{SAMPLE_ROOT}/.claude/plugins/cache/em-claude-plugins/em-workflow/1.2.3"
)
SAMPLE_PLACEHOLDERS = {
    "{phase_state_script}": f"{SAMPLE_PLUGIN_ROOT}/scripts/phase-state.py",
    "{transition_script}": f"{SAMPLE_PLUGIN_ROOT}/scripts/workflow-transition.py",
    "{phase_state_file}": (
        f"{SAMPLE_INTEGRATION_WT}/feature-docs/{SAMPLE_FEATURE}"
        "/phase-state/create-spec.yaml"
    ),
    "{record_file}": f"{SAMPLE_ROOT}/.cache/em-workflow/record-0001.json",
}

# ---------------------------------------------------------------------------
# Base-revision samples (verbatim, from base_commit).
# ---------------------------------------------------------------------------

BASE_IDEMPOTENCY_SECTION = (
    '## ID uniqueness and idempotency\n'
    '\n'
    '`packet_id` / `request_id` / `patch_id` are unique within a feature.\n'
    'Re-appearance of an ID is a **re-statement of the same entity**: if the new\n'
    'content matches, it is a no-op; if it diverges, it is a **protocol error**.\n'
    '\n'
    '- `answers` is a map keyed by `question_id`. **Re-answering the same\n'
    '  question is a protocol error, not an overwrite** — a changed answer\n'
    '  requires a new question ID with `supersedes` pointing at the original.\n'
    '- Appending to `artifacts` / `patches`: same ID + matching content → no-op;\n'
    '  same ID + diverging content → protocol error.\n'
    '- `worker_runs` follows the same rule, **except that two things may\n'
    '  change**: its `status` field, along the transitions below, and the\n'
    '  one-time addition of `self_write_set` (absent, then written once; a\n'
    '  second write with a different value is a protocol error). Any other\n'
    '  field differing is a protocol error.\n'
    '- `spec_change` is **not** subject to this content-invariance rule: each\n'
    "  occurrence of rework's spec-change transition replaces the record wholesale\n"
    '  (see the `spec_change` row above), which is expected overwrite behavior,\n'
    '  not a protocol error.\n'
    "- `classification` has no per-entry ID; each entry's identity is its\n"
    '  **position** in the list — the Nth classification-gate pass writes the\n'
    '  Nth entry. A repeated write of the same pass (e.g. a retried phase-state\n'
    '  commit after the Phase-state exit-4 recovery below) is a **re-statement\n'
    '  of the same entity**, on the same terms as an ID-keyed record above:\n'
    '  writing the Nth entry again with matching content is a no-op; writing it\n'
    '  with diverging content is a **protocol error**. Because a resumed run\n'
    '  never re-runs a gate pass whose entry is already recorded, it appends no\n'
    "  further entry for that pass — a resumed run's `classification` list ends\n"
    "  identical, in length and content, to an uninterrupted run's."
)

BASE_PHASE_STATE_RECOVERY = (
    '### Phase-state exit-4 recovery\n'
    '\n'
    'Applies whenever the commit being retried is a phase-state write only (no\n'
    'worker artifact is at stake).\n'
    '\n'
    '1. `git -C {integration worktree} reset --hard em-workflow/{feature}/integration` to refresh to the latest tip.\n'
    '2. Re-read the latest phase-state.\n'
    '3. Upsert the packet / answer / worker_run / artifact / patch that was\n'
    '   being written into the **re-read** phase-state, following the ID\n'
    '   uniqueness and idempotency rules above — never overwrite the whole\n'
    '   re-read phase-state with the in-memory (stale) copy.\n'
    '4. `resolved_input_cache` takes the **freshly re-read** value, never the\n'
    '   in-memory one — an exit 4 means an external commit landed, which may\n'
    '   have changed the candidates. This refresh is itself re-resolution\n'
    '   trigger (3) above, so re-resolve before the next dispatch.\n'
    '5. Update `base_revision` to the post-refresh HEAD.\n'
    '6. Retry `commit-docs.sh` once.\n'
    '7. If the retry also returns exit 4, abort the phase and report to the\n'
    '   user, including the answer object that would otherwise be lost.\n'
    '\n'
    'An answer received from `AskUserQuestion` MUST be written to phase-state\n'
    'immediately, before the next worker dispatch — otherwise a session\n'
    'interruption between the two loses the answer.'
)

BASE_SKILL_EXIT4_PARAGRAPH = (
    '**exit-4 リカバリ**（commit-docs.sh の全呼び出し箇所で共通 — Step B のこの\n'
    'ドキュメントコミット、および下記の verify / retrospect フェーズのコミットを\n'
    '含む。ただし `em-workflow/references/implement-phase.md` Step I.2.c の\n'
    'route-back コミットは対象外 — 同ドキュメントが到達不能性の証明と非ゼロ\n'
    '終了時の terminal を定義済み）: 戻り値 4（stale worktree — 並行する merge-task.sh がこの worktree の\n'
    '直近の refresh より後にブランチ ref を進めた）を受けたら、\n'
    '`git -C {integration worktree の絶対パス} reset --hard\n'
    'em-workflow/{feature}/integration` で最新 tip に refresh し、直前に書こう\n'
    'とした状態遷移（status 更新やドキュメント内容）を最新ツリーの上に\n'
    're-derive して書き直し、`commit-docs.sh` を 1 回だけ再試行する。2 回目も\n'
    'exit 4 ならそこでフェーズを中断し、状況をユーザーに報告する（無限リトライ\n'
    'しない）。'
)

# workflow-schema.md, the `routeback_failed_journal_line` section's paragraphs.
BASE_HEADING = (
    '## `routeback_failed_journal_line`'
)
BASE_INTRO = (
    '`routeback_failed_journal_line` is the route-back reset confirmation record:\n'
    "an optional key of a task's own `tasks.{T}` mapping that identifies the\n"
    'exact journal `failed` event a route-back reset returned to `pending`. The\n'
    'key is absent by default.'
)
BASE_TARGET_FILE = (
    '**Target file.**\n'
    '`{project_root}/.claude/worktrees/em-workflow/{feature}/journal.jsonl`.'
)
BASE_VALUE = (
    "**Value.** The 1-based physical line, in the target file, of the task's last\n"
    '`failed` event at reset time.'
)
BASE_LINE_COUNTING = (
    '**Line counting.** Lines are delimited by LF only; a CR is never a\n'
    'delimiter. Line N is the N-th LF-terminated segment, counted from 1. A final\n'
    'non-empty segment with no terminating LF counts as one more line. Blank\n'
    'lines, malformed lines, lines with an unknown event and lines with an\n'
    'invalid task id are all counted.'
)
BASE_CANONICAL_FORM = (
    '**Canonical form.** An unquoted decimal integer of ASCII digits whose first\n'
    'digit is 1-9. Every reader treats a value that is absent, `null` or not in\n'
    'canonical form as no record.'
)
BASE_WRITER = (
    "**Writer.** The orchestrator is the sole writer, inside Step I.2.c's\n"
    'route-back write set. A reset task with no journal event gets no record.\n'
    'Scripts, hooks and worker patches never write it.'
)
BASE_LIFECYCLE = (
    '**Lifecycle.** It is not rewritten by the I.2.a launch-state commit, I.2.b\n'
    'step 3, a retry or a terminal-status write. It is overwritten only by a\n'
    'later route-back of the same task. Nothing clears it. A re-planning\n'
    '`replace_all` copies it verbatim for carried task ids\n'
    '(`references/workflow-patch.md`).'
)
BASE_READERS = (
    '**Readers.** `scripts/queue-state.py` and `queue_stop_guard.py` read it,\n'
    'through `hooks/queue_state_core.py`. `references/implement-phase.md` owns how\n'
    "the orchestrator uses the script's output and is not restated here."
)
BASE_FAILED_ENTRY_RESTORATION = (
    '**Failed-entry restoration.** The restoration of\n'
    "`skills/develop/SKILL.md`'s `## Step A.6: failed からの入口` is the one other\n"
    "write site of this record, and it is the orchestrator's as well. It writes the\n"
    "same record, the line of the task's last `failed` journal event, under the\n"
    'Value, Line counting and Canonical form rules above, when that line is not\n'
    'null. This paragraph is the one exception to the **Writer** and **Lifecycle**\n'
    'statements above, which are stated for the route-back write set; it changes\n'
    'neither.'
)


# ---------------------------------------------------------------------------
# Helpers.
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _flat(text):
    """Collapse every whitespace run to one space."""
    return re.sub(r"\s+", " ", text).strip()


def _norm(text):
    """Whitespace-normalized text with the whitespace next to any non-ASCII
    character dropped, so a needle survives the documents' hard line wrapping
    inside Japanese text."""
    return re.sub(r"\s*([^\x00-\x7f])\s*", r"\1", _flat(text))


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _slice(text, start_marker, end_marker):
    _require(text.count(start_marker) == 1, "expected one %r" % start_marker)
    start = text.index(start_marker) + 1
    _require(end_marker in text[start:], "end marker %r not found" % end_marker)
    return text[start : text.index(end_marker, start) + 1]


def _holds_all(text, needles, what):
    flat = _norm(text)
    for needle in needles:
        _require(_norm(needle) in flat, "%s lacks %r" % (what, needle))


def _holds_none(text, needles, what):
    flat = _norm(text)
    for needle in needles:
        _require(_norm(needle) not in flat, "%s still holds %r" % (what, needle))


def _without(text, needle):
    """TEXT with the first occurrence of NEEDLE removed, looked up in the
    whitespace-normalized form (the returned text is normalized too)."""
    flat = _norm(text)
    target = _norm(needle)
    _require(target in flat, "sample lacks %r, so it cannot be removed" % needle)
    return flat.replace(target, "", 1)


def idempotency_section(text):
    return _slice(text, IDEMPOTENCY_START, IDEMPOTENCY_END)


def recovery_section(text):
    return _slice(text, RECOVERY_START, RECOVERY_END)


def skill_exit4_paragraph(text):
    _require(text.count(SKILL_EXIT4_LABEL) == 1, "expected one exit-4 paragraph")
    start = text.index(SKILL_EXIT4_LABEL)
    end = text.find("\n\n", start)
    return text[start : end if end != -1 else len(text)]


def schema_section(text):
    return _slice(text, SCHEMA_SECTION_START, SCHEMA_SECTION_END)


def _paragraphs(text):
    """Raw paragraphs (blank-line separated, surrounding line breaks
    removed)."""
    return [
        block.strip("\n")
        for block in re.split(r"\n\s*\n", text)
        if block.strip()
    ]


_STEP_RE = re.compile(r"^(\d+)\. (.*)$")


def _steps(section):
    """[(number, flattened step text), ...] for the top-level `N. ...` items
    of SECTION, each with its indented continuation lines."""
    steps = []
    current = None
    for line in section.splitlines():
        match = _STEP_RE.match(line)
        if match:
            current = [int(match.group(1)), match.group(2)]
            steps.append(current)
        elif current is not None and line.startswith((" ", "\t")) and line.strip():
            current[1] += " " + line.strip()
        else:
            current = None
    return [(number, _flat(text)) for number, text in steps]


# ---------------------------------------------------------------------------
# AC-1: the idempotency section cites `phase-state.py upsert`.
# ---------------------------------------------------------------------------

IDEMPOTENCY_NEEDLES = (
    "applies the rules below by running `phase-state.py upsert`",
    "python3 {phase_state_script} upsert --file {phase_state_file} "
    "--record {record_file}",
    "`{record_file}` is a JSON document that the orchestrator writes with the "
    "Write tool outside the integration worktree",
    "is a `protocol_error`",
    "or `protocol_error`, the protocol error this section defines",
    "Before writing, the script validates the candidate phase-state with "
    "`validate-worker-output.py --kind phase-state`",
)


def _rule_units(base_section):
    """The retained rules of BASE_SECTION: the intro paragraph and every
    top-level bullet with its continuation lines."""
    body = base_section.split("\n", 1)[1].strip("\n")
    intro, _, rest = body.partition("\n\n")
    units = [intro]
    current = None
    for line in rest.split("\n"):
        if line.startswith("- "):
            if current:
                units.append("\n".join(current))
            current = [line]
        elif current is not None and line.startswith("  "):
            current.append(line)
        elif not line.strip():
            if current:
                units.append("\n".join(current))
            current = None
    if current:
        units.append("\n".join(current))
    return units


def check_idempotency_cites_upsert(section):
    _holds_all(section, IDEMPOTENCY_NEEDLES, "the idempotency section")


def check_existing_rules_kept(section, base_section=None):
    base_section = BASE_IDEMPOTENCY_SECTION if base_section is None else base_section
    flat = _flat(section)
    for unit in _rule_units(base_section):
        _require(
            _flat(unit) in flat,
            "the idempotency section lost the rule %r" % _flat(unit)[:70],
        )


OUTPUT_DIGEST_NEEDLES = (
    "`output_digest` may be added once, from absent or null to a value",
    "only in the same upsert that moves the run from `dispatched` to a "
    "returned status",
    "after that it never changes",
)


def check_output_digest_rule(section):
    _holds_all(section, OUTPUT_DIGEST_NEEDLES, "the idempotency section")


class TestIdempotencySectionCitesUpsert(unittest.TestCase):
    """AC-1 (TS-22)."""

    @classmethod
    def setUpClass(cls):
        cls.section = idempotency_section(_read(PHASE_STATE_PATH))

    def test_ac1_the_section_names_the_upsert_script_the_record_file_and_the_validation(self):
        check_idempotency_cites_upsert(self.section)

    def test_ac1_every_existing_rule_is_kept(self):
        check_existing_rules_kept(self.section)

    def test_ac1_the_output_digest_may_be_added_once_on_the_returned_upsert(self):
        check_output_digest_rule(self.section)

    def test_ac1_proof_each_missing_output_digest_clause_fails(self):
        for needle in OUTPUT_DIGEST_NEEDLES:
            with self.subTest(needle=needle):
                forged = _without(self.section, needle)
                with self.assertRaises(AssertionError):
                    check_output_digest_rule(forged)

    def test_ac1_the_script_validates_with_the_phase_state_kind_before_writing(self):
        flat = _flat(self.section)
        self.assertIn("validate-worker-output.py --kind phase-state", flat)
        self.assertLess(
            flat.index("Before writing, the script validates"),
            flat.index("validate-worker-output.py --kind phase-state"),
        )

    # -- negative proofs ------------------------------------------------

    def test_ac1_proof_the_base_section_holds_none_of_the_new_wording(self):
        flat = _norm(BASE_IDEMPOTENCY_SECTION)
        for needle in IDEMPOTENCY_NEEDLES:
            with self.subTest(needle=needle):
                self.assertNotIn(_norm(needle), flat)
        with self.assertRaises(AssertionError):
            check_idempotency_cites_upsert(BASE_IDEMPOTENCY_SECTION)

    def test_ac1_proof_each_missing_new_element_fails(self):
        for needle in IDEMPOTENCY_NEEDLES:
            with self.subTest(needle=needle):
                forged = _without(self.section, needle)
                with self.assertRaises(AssertionError):
                    check_idempotency_cites_upsert(forged)

    def test_ac1_proof_the_base_section_passes_the_retention_check(self):
        self.assertEqual(len(_rule_units(BASE_IDEMPOTENCY_SECTION)), 6)
        check_existing_rules_kept(BASE_IDEMPOTENCY_SECTION)

    def test_ac1_proof_each_dropped_rule_fails_the_retention_check(self):
        for unit in _rule_units(BASE_IDEMPOTENCY_SECTION):
            with self.subTest(rule=unit[:50]):
                forged = self.section.replace(unit, "")
                self.assertNotEqual(forged, self.section)
                with self.assertRaises(AssertionError):
                    check_existing_rules_kept(forged)


# ---------------------------------------------------------------------------
# AC-2: the phase-state exit-4 recovery is capture-first.
# ---------------------------------------------------------------------------

RECOVERY_BRANCH = "em-workflow/{feature}/integration"


def check_recovery_is_capture_first(section):
    steps = _steps(section)
    _require(len(steps) >= 5, "expected at least five numbered steps")
    _require(
        [number for number, _ in steps] == list(range(1, len(steps) + 1)),
        "the steps are not numbered 1..n in order",
    )

    def position(predicate, what):
        found = [i for i, (_, text) in enumerate(steps) if predicate(text)]
        _require(found, "no step %s" % what)
        return found[0]

    capture = position(
        lambda t: "rev-parse " + RECOVERY_BRANCH in t and "branch ref" in t,
        "captures the tip from the branch ref",
    )
    refresh = position(
        lambda t: "reset --hard " + RECOVERY_BRANCH in t and "branch name" in t,
        "refreshes the worktree by the branch name",
    )
    upsert = position(
        lambda t: "`phase-state.py upsert`" in t and "re-read" in t,
        "re-applies the records through the upsert script",
    )
    base_revision = position(
        lambda t: "`base_revision`" in t and "captured tip" in t,
        "sets base_revision to the captured tip",
    )
    retry = position(
        lambda t: "`commit-docs.sh` once" in t
        and "the captured tip as the third argument" in t,
        "retries commit-docs.sh once with the captured tip",
    )
    abort = position(
        lambda t: "exit 4" in t
        and "`protocol_error`" in t
        and "abort the phase" in t
        and "report to the user" in t,
        "aborts and reports on a second exit 4 or a protocol_error",
    )
    _require(
        capture < refresh < upsert < base_revision < retry < abort,
        "the steps are not in capture, refresh, upsert, base_revision, retry, "
        "abort order",
    )
    _require(abort == len(steps) - 1, "the abort step is not the last step")
    _require(
        "post-refresh" not in section.lower(),
        "the section still carries post-refresh wording",
    )


class TestPhaseStateExit4RecoveryIsCaptureFirst(unittest.TestCase):
    """AC-2 (TS-22)."""

    @classmethod
    def setUpClass(cls):
        cls.section = recovery_section(_read(PHASE_STATE_PATH))

    def test_ac2_the_recovery_is_a_numbered_capture_first_sequence(self):
        check_recovery_is_capture_first(self.section)

    def test_ac2_the_section_has_at_least_five_numbered_steps(self):
        self.assertGreaterEqual(len(_steps(self.section)), 5)

    def test_ac2_no_step_reads_head_as_the_tip(self):
        for number, text in _steps(self.section):
            with self.subTest(step=number):
                self.assertNotIn("post-refresh", text.lower())
                self.assertNotRegex(text, r"base_revision`? to the .*HEAD")

    def test_ac2_the_resolved_input_cache_step_is_kept(self):
        flat = _flat(self.section)
        self.assertIn("`resolved_input_cache` takes the **freshly re-read** value", flat)
        self.assertIn("re-resolution trigger (3) above", flat)

    # -- negative proofs ------------------------------------------------

    def test_ac2_proof_the_base_recovery_fails_the_matcher(self):
        with self.assertRaises(AssertionError):
            check_recovery_is_capture_first(BASE_PHASE_STATE_RECOVERY)

    def test_ac2_proof_the_base_recovery_carries_the_post_refresh_wording(self):
        self.assertIn("post-refresh HEAD", BASE_PHASE_STATE_RECOVERY)

    def test_ac2_proof_a_refresh_before_the_capture_fails(self):
        steps = _steps(self.section)
        forged_lines = []
        for number, text in steps:
            forged_lines.append("%d. %s" % (number, text))
        swapped = list(forged_lines)
        swapped[0], swapped[1] = (
            "1. " + steps[1][1],
            "2. " + steps[0][1],
        )
        with self.assertRaises(AssertionError):
            check_recovery_is_capture_first("\n".join(swapped))

    def test_ac2_proof_a_section_with_fewer_than_five_steps_fails(self):
        forged = "\n".join(
            "%d. %s" % (number, text) for number, text in _steps(self.section)[:4]
        )
        with self.assertRaises(AssertionError):
            check_recovery_is_capture_first(forged)

    def test_ac2_proof_reintroduced_post_refresh_wording_fails(self):
        with self.assertRaises(AssertionError):
            check_recovery_is_capture_first(
                self.section + "\nUpdate `base_revision` to the post-refresh HEAD.\n"
            )


# ---------------------------------------------------------------------------
# AC-3: the develop SKILL.md exit-4 paragraph.
# ---------------------------------------------------------------------------

SKILL_EXIT4_NEEDLES = (
    "implement フェーズのコミット箇所は `workflow-transition.py` の op として実行し",
    "同スクリプトがこの段落と同じ順序の有界のリカバリを自分で行う",
    "`--on-exit4 stop`",
    "route-back コミットは対象外",
    "到達不能性の証明",
    "でブランチ ref から tip を capture し直す",
    "capture した SHA ではなくブランチ名を指定して",
    "最新ツリーの上に re-derive して書き直す",
    "capture した tip を第 3 引数にして",
    "`commit-docs.sh` を 1 回だけ再試行する。2 回目も exit 4 ならそこでフェーズを中断し、"
    "状況をユーザーに報告する（無限リトライしない）。",
)
# The order the recovery is stated in: capture, refresh, re-derive, retry.
SKILL_EXIT4_ORDER = (
    "rev-parse em-workflow/{feature}/integration",
    "reset --hard em-workflow/{feature}/integration",
    "re-derive して書き直す",
    "第 3 引数にして",
    "1 回だけ再試行する",
)
SKILL_EXIT4_ABSENT = (
    # The refresh-only recovery of the base revision.
    "最新 tip に refresh し、直前に書こう",
    # The pre-carve-out phrase task0001 (exit4-recovery-scope) removed.
    "含む）: 戻り値 4",
)


def check_skill_exit4(paragraph):
    _require(
        paragraph.startswith(SKILL_EXIT4_LABEL), "the paragraph does not start at its label"
    )
    _require("\n\n" not in paragraph, "the exit-4 recovery is not one paragraph")
    _holds_all(paragraph, SKILL_EXIT4_NEEDLES, "the exit-4 paragraph")
    flat = _norm(paragraph)
    positions = []
    for needle in SKILL_EXIT4_ORDER:
        _require(_norm(needle) in flat, "the exit-4 paragraph lacks %r" % needle)
        positions.append(flat.index(_norm(needle)))
    _require(
        positions == sorted(positions) and len(set(positions)) == len(positions),
        "the exit-4 paragraph is not in capture, refresh, re-derive, retry order",
    )
    _holds_none(paragraph, SKILL_EXIT4_ABSENT, "the exit-4 paragraph")


class TestSkillExit4ParagraphCitesTheTransitionScript(unittest.TestCase):
    """AC-3 (TS-22, FR5)."""

    @classmethod
    def setUpClass(cls):
        cls.paragraph = skill_exit4_paragraph(_read(DEVELOP_SKILL_PATH))

    def test_ac3_the_paragraph_cites_the_script_the_exclusion_and_the_capture_first_order(self):
        check_skill_exit4(self.paragraph)

    def test_ac3_the_paragraph_still_ends_with_the_unbounded_retry_stop(self):
        self.assertTrue(self.paragraph.rstrip().endswith("しない）。"))
        self.assertIn("無限リトライ\nしない", self.paragraph)

    def test_ac3_the_retry_sentence_is_one_unbroken_raw_line(self):
        self.assertIn(
            "`commit-docs.sh` を 1 回だけ再試行する。2 回目も", self.paragraph
        )

    # -- negative proofs ------------------------------------------------

    def test_ac3_proof_the_base_paragraph_fails_the_matcher(self):
        with self.assertRaises(AssertionError):
            check_skill_exit4(BASE_SKILL_EXIT4_PARAGRAPH)

    def test_ac3_proof_the_base_paragraph_is_a_refresh_only_recovery(self):
        flat = _norm(BASE_SKILL_EXIT4_PARAGRAPH)
        self.assertIn(_norm(SKILL_EXIT4_ABSENT[0]), flat)
        self.assertNotIn("rev-parse", flat)

    def test_ac3_proof_each_missing_element_fails(self):
        for needle in SKILL_EXIT4_NEEDLES:
            with self.subTest(needle=needle):
                forged = _without(self.paragraph, needle)
                forged = SKILL_EXIT4_LABEL + forged
                with self.assertRaises(AssertionError):
                    check_skill_exit4(forged)

    def test_ac3_proof_a_refresh_before_the_capture_fails(self):
        flat = self.paragraph
        capture = "rev-parse"
        refresh = "reset --hard"
        forged = flat.replace(capture, "@@", 1).replace(refresh, capture, 1).replace(
            "@@", refresh, 1
        )
        self.assertNotEqual(forged, flat)
        with self.assertRaises(AssertionError):
            check_skill_exit4(forged)

    def test_ac3_proof_reintroduced_refresh_only_wording_fails(self):
        forged = self.paragraph.replace(
            "最新 tip に refresh する", "最新 tip に refresh し、直前に書こう", 1
        )
        self.assertNotEqual(forged, self.paragraph)
        with self.assertRaises(AssertionError):
            check_skill_exit4(forged)

    def test_ac3_proof_a_blank_line_inside_the_paragraph_fails(self):
        with self.assertRaises(AssertionError):
            check_skill_exit4(self.paragraph.replace("。\n", "。\n\n", 1))


# ---------------------------------------------------------------------------
# AC-4: workflow-schema.md, the routeback_failed_journal_line Writer paragraph.
# ---------------------------------------------------------------------------

# The labels of the section's paragraphs, in order, and the unchanged ones'
# base_commit text.
UNCHANGED_PARAGRAPHS = (
    ("heading", BASE_HEADING),
    ("intro", BASE_INTRO),
    ("**Target file.**", BASE_TARGET_FILE),
    ("**Value.**", BASE_VALUE),
    ("**Line counting.**", BASE_LINE_COUNTING),
    ("**Canonical form.**", BASE_CANONICAL_FORM),
    ("**Lifecycle.**", BASE_LIFECYCLE),
    ("**Readers.**", BASE_READERS),
    ("**Failed-entry restoration.**", BASE_FAILED_ENTRY_RESTORATION),
)
SECTION_PARAGRAPH_ORDER = (
    "heading",
    "intro",
    "**Target file.**",
    "**Value.**",
    "**Line counting.**",
    "**Canonical form.**",
    "**Writer.**",
    "**Lifecycle.**",
    "**Readers.**",
    "**Failed-entry restoration.**",
)
WRITER_NEEDLES = (
    "**Writer.** The orchestrator is the sole writer, inside Step I.2.c's "
    "route-back write set, and it writes the record through "
    "`scripts/workflow-transition.py --op routeback`.",
    "A reset task with no journal event gets no record.",
    "Other scripts, hooks and worker patches never write it.",
)


def _paragraph_label(paragraph, index):
    if index == 0:
        return "heading"
    if index == 1:
        return "intro"
    for label in ("**Target file.**", "**Value.**", "**Line counting.**",
                  "**Canonical form.**", "**Writer.**", "**Lifecycle.**",
                  "**Readers.**", "**Failed-entry restoration.**"):
        if paragraph.startswith(label):
            return label
    return "?"


def check_writer_paragraph(section):
    paragraphs = _paragraphs(section)
    writers = [p for p in paragraphs if p.startswith("**Writer.**")]
    _require(len(writers) == 1, "expected exactly one Writer paragraph")
    _holds_all(writers[0], WRITER_NEEDLES, "the Writer paragraph")
    _holds_none(
        writers[0],
        ("Scripts, hooks and worker patches never write it",),
        "the Writer paragraph",
    )


def check_other_paragraphs_unchanged(section):
    paragraphs = _paragraphs(section)
    labels = [_paragraph_label(p, i) for i, p in enumerate(paragraphs)]
    _require(
        tuple(labels) == SECTION_PARAGRAPH_ORDER,
        "the section's paragraphs are %r, expected %r"
        % (labels, SECTION_PARAGRAPH_ORDER),
    )
    by_label = dict(zip(labels, paragraphs))
    for label, base in UNCHANGED_PARAGRAPHS:
        _require(
            by_label[label] == base,
            "the %s paragraph differs from its base_commit text" % label,
        )


class TestWorkflowSchemaWriterParagraph(unittest.TestCase):
    """AC-4 (TS-23, FR10)."""

    @classmethod
    def setUpClass(cls):
        cls.section = schema_section(_read(WORKFLOW_SCHEMA_PATH))

    def test_ac4_the_writer_paragraph_names_the_routeback_op_and_keeps_the_negations(self):
        check_writer_paragraph(self.section)

    def test_ac4_every_other_paragraph_equals_its_base_commit_text(self):
        check_other_paragraphs_unchanged(self.section)

    def test_ac4_the_section_has_exactly_the_ten_paragraphs(self):
        self.assertEqual(len(_paragraphs(self.section)), 10)

    # -- negative proofs ------------------------------------------------

    def test_ac4_proof_the_base_writer_paragraph_fails_the_matcher(self):
        forged = self.section.replace(
            _paragraphs(self.section)[6], BASE_WRITER
        )
        self.assertNotEqual(forged, self.section)
        with self.assertRaises(AssertionError):
            check_writer_paragraph(forged)

    def test_ac4_proof_each_missing_writer_element_fails(self):
        writer = _paragraphs(self.section)[6]
        for needle in WRITER_NEEDLES:
            with self.subTest(needle=needle):
                forged = self.section.replace(writer, _without(writer, needle))
                self.assertNotEqual(forged, self.section)
                with self.assertRaises(AssertionError):
                    check_writer_paragraph(forged)

    def test_ac4_proof_the_base_section_passes_the_unchanged_check(self):
        base = "\n\n".join(
            (
                BASE_HEADING,
                BASE_INTRO,
                BASE_TARGET_FILE,
                BASE_VALUE,
                BASE_LINE_COUNTING,
                BASE_CANONICAL_FORM,
                BASE_WRITER,
                BASE_LIFECYCLE,
                BASE_READERS,
                BASE_FAILED_ENTRY_RESTORATION,
            )
        )
        check_other_paragraphs_unchanged(base)

    def test_ac4_proof_an_edit_to_each_unchanged_paragraph_fails(self):
        for label, base in UNCHANGED_PARAGRAPHS:
            with self.subTest(paragraph=label):
                forged = self.section.replace(base, base + " ", 1)
                self.assertNotEqual(forged, self.section)
                with self.assertRaises(AssertionError):
                    check_other_paragraphs_unchanged(forged)

    def test_ac4_proof_an_extra_paragraph_fails(self):
        with self.assertRaises(AssertionError):
            check_other_paragraphs_unchanged(self.section + "\n\nAn added paragraph.\n")


# ---------------------------------------------------------------------------
# AC-5: untrusted text and the guards.
# ---------------------------------------------------------------------------

_FENCE_RE = re.compile(r"```[a-zA-Z0-9]*\n(.*?)```", re.DOTALL)
_CODE_SPAN_RE = re.compile(r"`([^`\n]+(?:\n[^`\n]+)*)`")
_SCRIPT_PLACEHOLDER_RE = re.compile(r"\{\w*_script\}")
_INTERPRETER_START_RE = re.compile(r"(?:python3?|bash|sh)\s")


def _candidates(text):
    """Every fenced-block line and inline code span of TEXT, each flattened
    to one line."""
    found = []
    masked = text
    for match in _FENCE_RE.finditer(text):
        for line in match.group(1).split("\n"):
            if line.strip() and not line.strip().startswith("#"):
                found.append(line.strip())
        masked = (
            masked[: match.start()]
            + " " * len(match.group(0))
            + masked[match.end() :]
        )
    for match in _CODE_SPAN_RE.finditer(masked):
        found.append(_flat(match.group(1)))
    return found


def invocation_lines(text):
    """The candidates that run a script: one that carries a script
    placeholder, or starts with an interpreter word."""
    return [
        candidate
        for candidate in _candidates(text)
        if (_SCRIPT_PLACEHOLDER_RE.search(candidate) and " " in candidate)
        or _INTERPRETER_START_RE.match(candidate)
    ]


def check_python3_form(lines):
    for line in lines:
        _require(
            line.startswith("python3 "),
            "the invocation line %r is not in the python3 form" % line,
        )


def expand_invocation(line):
    expanded = line
    for placeholder, value in SAMPLE_PLACEHOLDERS.items():
        expanded = expanded.replace(placeholder, shlex.quote(value))
    _require(
        not re.search(r"\{\w+\}", expanded),
        "a placeholder remains in %r" % expanded,
    )
    return expanded


def _guard_verdict(guard_path, command, batch):
    """'allow', 'deny', 'ask', '(silent)' or '(exit N)' for COMMAND. The
    guard runs as a child process with CLAUDE_BATCH removed from its
    environment, or set to 1 when BATCH is true; this module's own
    environment is never changed."""
    env = dict(os.environ)
    env.pop("CLAUDE_BATCH", None)
    if batch:
        env["CLAUDE_BATCH"] = "1"
    proc = subprocess.run(
        [sys.executable, str(guard_path)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        capture_output=True,
        text=True,
        env=env,
    )
    if proc.returncode != 0:
        return "(exit %d)" % proc.returncode
    if not proc.stdout.strip():
        return "(silent)"
    return json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"]


def check_guards_pass(command):
    for name, path in GUARD_PATHS.items():
        for batch in (False, True):
            verdict = _guard_verdict(path, command, batch)
            _require(
                verdict not in ("deny", "ask") and not verdict.startswith("(exit"),
                "%s (CLAUDE_BATCH %s) answered %s for %r"
                % (name, "set" if batch else "removed", verdict, command),
            )


UNTRUSTED_TEXT_NEEDLES = (
    "writes with the Write tool outside the integration worktree",
    "The command line carries only its path, never an answer, report text or "
    "entry text",
)


def edited_regions(phase_state_text, skill_text):
    return (
        ("phase-state.md idempotency section", idempotency_section(phase_state_text)),
        ("phase-state.md exit-4 recovery", recovery_section(phase_state_text)),
        ("SKILL.md exit-4 paragraph", skill_exit4_paragraph(skill_text)),
    )


class TestUntrustedTextAndGuards(unittest.TestCase):
    """AC-5 (TS-24, TM-8, NFR3, NFR4)."""

    @classmethod
    def setUpClass(cls):
        cls.phase_state_text = _read(PHASE_STATE_PATH)
        cls.skill_text = _read(DEVELOP_SKILL_PATH)
        cls.regions = edited_regions(cls.phase_state_text, cls.skill_text)

    def test_ac5_the_record_file_is_written_outside_the_worktree_and_only_its_path_is_passed(self):
        section = idempotency_section(self.phase_state_text)
        _holds_all(
            section,
            (
                "writes with the Write tool outside the integration worktree",
                "The command line carries only its path, never an answer, report "
                "text or entry text",
            ),
            "the idempotency section",
        )

    def test_ac5_the_edited_regions_carry_at_least_one_invocation_line(self):
        found = [
            line
            for _, region in self.regions[:2]
            for line in invocation_lines(region)
        ]
        self.assertIn(
            "python3 {phase_state_script} upsert --file {phase_state_file} "
            "--record {record_file}",
            found,
        )

    def test_ac5_every_invocation_line_uses_the_python3_form(self):
        for name, region in self.regions:
            with self.subTest(region=name):
                check_python3_form(invocation_lines(region))

    def test_ac5_every_invocation_line_gets_neither_ask_nor_deny_from_either_guard(self):
        for name, region in self.regions:
            for line in invocation_lines(region):
                with self.subTest(region=name, line=line):
                    check_guards_pass(expand_invocation(line))

    def test_ac5_no_command_line_in_the_regions_names_an_answer_or_report_text(self):
        for name, region in self.regions:
            for line in invocation_lines(region):
                with self.subTest(region=name, line=line):
                    self.assertNotRegex(
                        line,
                        r"(?i)answer|notes|rejection|report",
                    )

    # -- negative proofs ------------------------------------------------

    def test_ac5_proof_the_base_idempotency_section_has_no_untrusted_text_statement(self):
        with self.assertRaises(AssertionError):
            _holds_all(
                BASE_IDEMPOTENCY_SECTION,
                UNTRUSTED_TEXT_NEEDLES,
                "the base idempotency section",
            )

    def test_ac5_proof_a_line_without_the_python3_form_fails(self):
        for forged in (
            "{phase_state_script} upsert --file {phase_state_file} --record {record_file}",
            "bash {phase_state_script} upsert --file {phase_state_file} --record {record_file}",
            "sh {transition_script} --op start",
        ):
            with self.subTest(line=forged):
                self.assertEqual(invocation_lines("`%s`" % forged), [forged])
                with self.assertRaises(AssertionError):
                    check_python3_form([forged])

    def test_ac5_proof_the_extractor_reads_fenced_lines_and_inline_spans(self):
        text = (
            "Run `python3 {transition_script} --op start` or:\n"
            "```bash\npython3 {phase_state_script} upsert --file F --record J\n```\n"
        )
        self.assertEqual(
            invocation_lines(text),
            [
                "python3 {phase_state_script} upsert --file F --record J",
                "python3 {transition_script} --op start",
            ],
        )

    def test_ac5_proof_a_placeholder_left_on_the_line_fails_the_expansion(self):
        with self.assertRaises(AssertionError):
            expand_invocation("python3 {phase_state_script} upsert --file {unknown_value}")

    def test_ac5_proof_a_shell_run_python_file_is_denied_by_the_interpreter_guard(self):
        # A repository .py script run through a shell: the verdict the
        # interpreter-mismatch guard exists to return, so the check above
        # is not vacuous.
        command = "bash %s --help" % (PLUGIN_ROOT / "scripts" / "cleanup-task.py")
        self.assertEqual(
            _guard_verdict(INTERPRETER_GUARD_PATH, command, True), "deny"
        )
        with self.assertRaises(AssertionError):
            check_guards_pass(command)

    def test_ac5_proof_a_forced_branch_delete_is_stopped_by_the_destructive_guard(self):
        command = "git branch -D em-workflow/some-feature/task0001"
        self.assertIn(
            _guard_verdict(DESTRUCTIVE_GUARD_PATH, command, False), ("deny", "ask")
        )
        with self.assertRaises(AssertionError):
            check_guards_pass(command)


# ---------------------------------------------------------------------------
# This module.
# ---------------------------------------------------------------------------


class TestOwnModule(unittest.TestCase):
    def test_imports_are_all_standard_library(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                imported.add((node.module or "").split(".")[0])
        self.assertEqual(sorted(imported - set(sys.stdlib_module_names)), [])

    def test_the_documents_exist(self):
        for path in (PHASE_STATE_PATH, DEVELOP_SKILL_PATH, WORKFLOW_SCHEMA_PATH):
            self.assertTrue(path.is_file(), path)


if __name__ == "__main__":
    unittest.main()
