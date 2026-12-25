"""Tests for task0001 (batch-nonterminal-turn-result): the structured result a
non-terminal batch turn ends with, defined by
`em-workflow/references/batch-terminal-line.md`, and the regression proof
that this result -- and not the old marker line -- passes the structured
result checks at the wait, launch and wake points.

Covers task0001 Acceptance Criteria
(feature-docs/batch-nonterminal-turn-result/tasks/task0001.md):

- AC-1: the SSOT has the section `## Result on a non-terminal turn` where
  `## No result on a wait turn` used to sit, and the old heading is gone;
  the section names the three points with their selection rule, excludes
  the wake that proceeds to Step I.3, states that the final assistant
  message is the eight-key result and nothing else with the fixed values
  and one mechanically extractable lead per point, states that the detail
  rules and (TM-1) the confidentiality rules apply unchanged, and says
  neither that such a turn emits no result nor that `batch-mode.md` owns
  what it emits (`_assert_new_section_stated`).
- AC-2: the `state` bullet keeps its first sentence and the phrases other
  modules read, and states that `phase_done` marks a `--once` phase boundary
  or the end of a non-terminal turn, citing the new heading
  (`_assert_state_bullet_stated`; review-cap-same-feature-rework/task0005
  refreshed it to three turn ends, the third being the review rework-pending
  stop); the `reason` and `step` bullets,
  `## Stop reason codes` and `## Consumer constraints` are unchanged
  (`_assert_preserved_text`).
- AC-3: the Scope sentence of `## Stop point coverage` treats the end of a
  non-terminal turn as a `phase_done` that is not a stop, keeps the Fallback
  out of it and cites the new heading (`_assert_scope_stated`); the coverage
  rows and the four sections `## Purpose`, `## Result format`,
  `## Escaping` and `## Responsibility boundary` are byte-identical to the
  base commit (`_assert_preserved_text`).
- AC-4 (TS-1): for each of wait, launch and wake, the result assembled from
  the SSOT passes the one checker `check_result` with no violation: raw-text
  shape, strict YAML load, value domains, Consumer constraints 1-5 and
  em-workflow's own rejection rules.
- AC-5 (TS-2): the same checker rejects the old marker line for each point
  with at least one shape violation, and reports no violation for the AC-4
  result (non-vacuity).
- AC-6 (TS-4): every new matcher here has a negative proof over a forged SSOT
  built from the real pre-change wording (`PRE_CHANGE_*`) or from one real
  clause removed, and a non-vacuity guard. The existing modules named in the
  task plan carry their own retargeted matchers and proofs.

emit-batch-result-script/task0002 addendum: `scripts/emit-batch-result.py`
owns the format, the escaping and the fixed values and leads of a
non-terminal result, so the document loses `## Escaping`, `## Stop reason
codes`, `## Consumer constraints` and the section's values and lead tables.
The checks below are retargeted: the headings are the six that remain, the
new section is read for its prose (the script's output, the first-match
rule, the input values, the re-launch note), the fixed values and leads the
local assembler needs are the literal copy `GOLDEN_VALUES_AND_LEADS` of the
base commit's tables (bound to the document only through the three points
and the absence of the tables), the domains are read from the coverage table
and the states the script gives the `stop_point` values `## Result format`
lists, and the escaping copy is bound to the script's invocation being the
document's escaping rule. The pins drop the three removed sections and the `reason`
bullet, are recomputed for the rewritten `## Result format`, and gain the
`feature`, `branch` and `pr_url` bullets and the two plain `## Field values`
bullets (the in-full carriage bullet and the redaction exception), which the
task keeps byte-identical. Test names are kept because records cite them.

Binding to the SSOT: like `tests/test_structured_result_conformance.py`,
this module reads the SSOT instead of keeping a second copy. The
`state` / `step` / `reason` domains are read through the same anchors, the
escaping table and residual ranges are checked against `## Escaping`, and
the per-point leads and the fixed values are read from the new section. A
later SSOT drift therefore fails this module instead of leaving a stale copy
passing. The old marker line is declared locally, because the SSOT must not
contain its literal.

PyYAML is the only third-party import (the same named exception that
`tests/test_structured_result_conformance.py` holds). Without it the
YAML-dependent classes skip, and a skip is a failed verification item, not
a pass.

Matcher -> negative-proof / non-vacuity inventory:

- `shape_violations`: `TestShapeChecker` (forged leading blank line, ninth
  key, reorder, unquoted value, code fence, document separator, trailing
  prose, duplicated key, raw control and noncharacter code points); the
  non-vacuity guard is `test_real_result_has_no_shape_violation`.
- `check_result` (yaml / domain / consumer / own categories):
  `TestCheckerNegativeProofs`, one forged result per rule, each checked
  against the accepted baseline first.
- `_assert_escaping_copy_bound_to_ssot`: `TestEscapingBoundToSsot`.
- `_assert_new_section_stated`: `TestNewSectionWording`.
- `_assert_state_bullet_stated`: `TestStateBulletWording`.
- `_assert_scope_stated`: `TestScopeWording`.
- `_assert_preserved_text`: `TestPreservedText`.
- the import checker: `TestOwnImports`.
"""

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover -- exercised only without PyYAML
    yaml = None


_SKIP_REASON = (
    "PyYAML is not installed; the non-terminal result conformance suite "
    "cannot verify the result against a real YAML parser. A skip here is a "
    "FAILED verification item, not a pass."
)


REPO_ROOT = Path(__file__).resolve().parent.parent
SSOT_PATH = REPO_ROOT / "em-workflow" / "references" / "batch-terminal-line.md"

KEYS = (
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
)

POINTS = ("wait", "launch", "wake")

NEW_HEADING = "Result on a non-terminal turn"
OLD_HEADING = "No result on a wait turn"
EXPECTED_HEADINGS = [
    "Purpose",
    "Result format",
    "Field values",
    "Stop point coverage",
    NEW_HEADING,
    "Responsibility boundary",
]

# The one invocation `## Result format` states; the document's escaping rule
# is that the script owns it.
SCRIPT_INVOCATION = (
    "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/emit-batch-result.py INPUT_JSON_PATH"
)

# The old marker line is declared here and only here: the SSOT must not
# contain this literal (checked by `_assert_new_section_stated`).
OLD_MARKER_PREFIX = "EM_WORKFLOW_PROGRESS:"


def old_marker_line(point):
    return f"{OLD_MARKER_PREFIX} phase=implement point={point}"


REPRESENTATIVE_SLUG = "sample-feature"
REPRESENTATIVE_BRANCH = "em-workflow/sample-feature/integration"
DETAIL_DELIMITER = " | "
MAX_RESULT_BYTES = 64 * 1024

# --- Pre-change wording, verbatim from the base commit. Used only to forge
# an SSOT that still carries the old text, as the negative proofs below. ----

PRE_CHANGE_WAIT_SECTION = (
    "## No result on a wait turn\n"
    "\n"
    "A turn that has not reached any of the contract's terminal states emits\n"
    "no result. Develop's stop condition 5 (waiting for an implementer\n"
    "notification) is one instance: that wait is in-flight, not a stop, and\n"
    "the run resumes when the notification arrives — a result at that point\n"
    "would be misread as a stop by a consumer parsing the output. Implement's\n"
    "launch turn and wake turn (`references/implement-phase.md`) are further\n"
    "instances: both end the turn mid-run, without the batch run itself having\n"
    "reached a terminal state. What such a turn emits instead is owned by\n"
    "`references/batch-mode.md`, not by this document.\n"
    "\n"
)

PRE_CHANGE_STATE_BULLET = (
    "- `state` — the run's terminal outcome: `completed`, `stopped`, or\n"
    "  `phase_done`. `phase_done` marks a `--once`-flagged launch that ended\n"
    "  its turn at a single phase boundary, with `reason` `none` and a\n"
    "  non-empty `detail`, using the same eight-key structured result as every\n"
    "  other terminal outcome. A consumer that sees `state` as `phase_done`\n"
    "  re-launches the same feature to continue it: it passes the result's\n"
    "  `feature` value as the path argument and does not pass the task\n"
    "  description again.\n"
)

# review-cap-same-feature-rework/task0005: the `state` bullet the feature
# changes, naming two turn ends, verbatim. Used only to forge an SSOT that has
# not gained the review rework-pending stop yet. Taken from main after
# emit-batch-result-script/task0002 rewrote the bullet's first sentence, so
# the sample differs from the live bullet only by the third turn end.
BASE_COMMIT_STATE_BULLET = (
    "- `state` — derived by the script from `stop_point`, never passed.\n"
    "  `phase_done` marks one of two turn ends: a `--once`-flagged launch that\n"
    "  ended its turn at a single phase boundary, or the end of a non-terminal\n"
    "  turn (`## Result on a non-terminal turn`). A consumer that sees `state` as\n"
    "  `phase_done` re-launches the same feature to continue it: it passes the\n"
    "  result's `feature` value as the path argument and does not pass the task\n"
    "  description again.\n"
)

PRE_CHANGE_SCOPE_PARAGRAPH = (
    "Scope: the fallback applies only to a stop that ends a batch run with\n"
    "`state` `stopped`. It never applies to: a wait turn — develop's stop\n"
    "condition 5, or implement's launch and wake turns (see `## No result on\n"
    "a wait turn`); normal completion; a `--once` phase boundary\n"
    "(`phase_done`); the infra auto-resume, which is not a stop; or the 64\n"
    "KiB size-collision outcome, which emits no result and, per `## Consumer\n"
    "constraints`, adds no reason code and no coverage row."
)

# The values table, the lead table and their lead-in sentences of the section,
# verbatim from the base commit of emit-batch-result-script/task0002. The
# document no longer holds them (the script writes the fixed values and the
# leads); this literal copy is where the local assembler below reads them.
GOLDEN_VALUES_AND_LEADS = (
    "\n"
    "The result carries these values:\n"
    "\n"
    "| Key | Value |\n"
    "|---|---|\n"
    "| `state` | `phase_done` |\n"
    "| `step` | `implement`: the step executed in that turn, per the general rule of `## Field values`, the same for all three points |\n"
    "| `reason` | `none` |\n"
    "| `detail` | non-empty, beginning with the lead of the turn's point from the table below |\n"
    "| `feature` | the confirmed feature slug |\n"
    "| `branch` | the integration branch name |\n"
    "| `pr_url` | empty |\n"
    "| `resume_conditions` | empty |\n"
    "\n"
    "Each point has one fixed lead. The lead names the point and states that the\n"
    "run is in the middle of the phase:\n"
    "\n"
    "| Point | Lead |\n"
    "|---|---|\n"
    "| `wait` | `implement phase wait turn: the run is in the middle of the phase` |\n"
    "| `launch` | `implement phase launch turn: the run is in the middle of the phase` |\n"
    "| `wake` | `implement phase wake turn: the run is in the middle of the phase` |\n"
    "\n"
    "A lead is plain text that `detail`'s normalization leaves unchanged.\n"
    "\n"
)


# --- Pinned digests of text that must stay byte-identical (AC-2, AC-3,
# IMPLEMENTATION.md SC5), computed from the base commit's SSOT. Recompute a
# digest from the new text when a later change edits its region on purpose;
# never delete it. The `sha256:` prefix is part of the pinned value. --------

PINNED_SECTION_DIGESTS = {
    "Purpose": "sha256:838d6da869b69608be78a5a8450490d15b2865ebf2ba86d8f8049fbf2e15f4f5",
    # Refresh note: recomputed from the current document because
    # emit-batch-result-script/task0002 rewrote `## Result format` to the
    # emission rule. `## Escaping`, `## Stop reason codes` and
    # `## Consumer constraints` left the document, and their pins with them.
    # Update note (batch-result-doc-test-drift/task0002): recomputed again
    # because the four derivation sentences of the `stop_point` list left
    # `## Result format`; the script gives the `state` and the `reason` of each
    # value.
    # Update note (git-binding-change-stop/task0003): recomputed again because
    # the `stop_point` list gained `git-binding-changed` (20 values, 15
    # coverage stop points); nothing else of `## Result format` changed.
    "Result format": "sha256:8dd48695c2f1c5571ec4ce37f9ed2189e0371f89ad15612cef750e16e7c26730",
    "Responsibility boundary": "sha256:63409dfbcc02547e2195872f8b8344c647670fcd34139766e28fd1964c36fa61",
}
# The `## Stop reason codes` pin before develop-next-action-script/task0003. It
# is kept only to prove that no pin of the removed section is left
# (`TestPreservedText`).
PRE_FR13_STOP_REASON_CODES_DIGEST = (
    "sha256:1e74941d96772b6b377f03333b5d9a5504ef3e5bf478f61f4172a1056f9ff528"
)
PINNED_BULLET_DIGESTS = {
    # Refresh note: recomputed from the current document because a later feature edited the `step` bullet on purpose.
    "step": "sha256:8b73edb286266faa65bb8f25d410931ffac498ec8f0a902ddc9763b7aff9770d",
    # emit-batch-result-script/task0002 keeps these three byte-identical to
    # the base commit.
    "feature": "sha256:b4cf773c15fef2469fafc9d0f90dadf50bba853c6f47e8fd8928277e0376faf8",
    "branch": "sha256:e5c36eab4b24d054c86dbbab710cbb5b169857aec3d1c7be38d4ae15ab6d0111",
    "pr_url": "sha256:a46b2a02cb4f9e170f86b82b0b0016da8f68c9b08d6e95f2d400d321020f6296",
}
# The two `## Field values` bullets that open with plain text (the in-full
# carriage bullet and the single secret-portion redaction exception), pinned
# from the base commit of emit-batch-result-script/task0002, which keeps
# them byte-identical.
PINNED_PLAIN_BULLET_DIGESTS = {
    "Every audit item": "sha256:ae87ef9d8bcc06632ffacda270400971f570d2fb8432480f58d69648cc93e45a",
    "One named exception": "sha256:49f291f4cd1592757990ad2057394256d19ffbd66c6a15abe2d8b360833ecbd7",
}
# Update note (git-binding-change-stop/task0003): recomputed because the
# coverage table gained the `git-binding-changed` row directly before the
# `unmapped-terminating-stop` row; every other row is unchanged.
PINNED_COVERAGE_ROWS_DIGEST = (
    "sha256:f4e43b31b2cccc1efb77136c28c4c1176e777487bf029176a527df27e7f21b3f"
)


# --- Document readers ------------------------------------------------------

_HEADING_RE = re.compile(r"^## (.+?)\s*$", re.MULTILINE)


def _ssot_text():
    return SSOT_PATH.read_text(encoding="utf-8")


def _normalize(text):
    """Collapses whitespace runs (line wraps included) to one space. Used for
    prose anchors only, never for table extraction."""
    return re.sub(r"\s+", " ", text)


def _digest(text):
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sections(text):
    """Level-2 heading text -> body up to the next level-2 heading. Dict
    order is document order."""
    matches = list(_HEADING_RE.finditer(text))
    sections = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[match.group(1)] = text[match.end():end]
    return sections


def _tables(section_text):
    """Every Markdown table of `section_text`, keyed by the first cell of
    its header row. Each value is the list of data rows (lists of cells)."""
    tables = {}
    rows = None
    for line in section_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if rows is None:
                rows = []
                tables[cells[0]] = rows
            elif all(c and set(c) <= {"-", " ", ":"} for c in cells):
                continue
            else:
                rows.append(cells)
        else:
            rows = None
    return tables


_BACKTICK_CELL_RE = re.compile(r"^`([^`]*)`$")
_BACKTICK_TOKEN_RE = re.compile(r"`([a-zA-Z0-9_-]+)`")


def _backticked(cell):
    match = _BACKTICK_CELL_RE.match(cell)
    return match.group(1) if match else None


def _replace_section(ssot_text, heading, replacement):
    """Replaces the whole `## heading` section (heading line included) with
    `replacement`, which must end the way a section body ends."""
    start = ssot_text.index(f"## {heading}\n")
    following = ssot_text.find("\n## ", start + 1)
    end = following + 1 if following != -1 else len(ssot_text)
    return ssot_text[:start] + replacement + ssot_text[end:]


def _replace_once(text, old, new):
    if text.count(old) != 1:
        raise AssertionError(f"expected exactly one occurrence of {old!r}")
    return text.replace(old, new)


def _forge_normalized(region, old, new):
    """`region` whitespace-normalized with `old` replaced by `new`, ending
    in one newline, so a phrase that the source wraps over two lines can be
    targeted."""
    return _replace_once(_normalize(region).strip(), old, new) + "\n"


def _drop_paragraph(text, anchor):
    """Removes every blank-line separated paragraph whose whitespace
    normalized text contains `anchor`; raises when none does."""
    paragraphs = text.split("\n\n")
    kept = [p for p in paragraphs if anchor not in _normalize(p)]
    if len(kept) == len(paragraphs):
        raise AssertionError(f"no paragraph contains {anchor!r}")
    return "\n\n".join(kept)


def _drop_line(text, anchor):
    lines = text.split("\n")
    kept = [line for line in lines if anchor not in line]
    if len(kept) == len(lines):
        raise AssertionError(f"no line contains {anchor!r}")
    return "\n".join(kept)


def _drop_list_item(text, point):
    """Removes the numbered list item that opens with the backticked point."""
    pattern = re.compile(
        rf"^\d+\. `{point}`.*?(?=^\d+\. |\n\n)", re.MULTILINE | re.DOTALL
    )
    new_text, count = pattern.subn("", text)
    if count != 1:
        raise AssertionError(f"expected exactly one list item for {point!r}")
    return new_text


def _new_section(ssot_text):
    return _sections(ssot_text)[NEW_HEADING]


def _with_new_section_body(ssot_text, new_body):
    """The SSOT with the new section's body replaced; the heading stays."""
    return _replace_section(
        ssot_text, NEW_HEADING, f"## {NEW_HEADING}\n{new_body}"
    )


# --- Extraction of the leads and the fixed values from the new section -----


def extract_leads(section_text):
    """Point -> lead text, read from the section's `Point | Lead` table.
    Raises AssertionError on an unparsed or duplicated row."""
    rows = _tables(section_text).get("Point")
    if rows is None:
        raise AssertionError("no `Point | Lead` table in the section")
    leads = {}
    for cells in rows:
        point = _backticked(cells[0])
        lead = _backticked(cells[1]) if len(cells) == 2 else None
        if point is None or lead is None:
            raise AssertionError(f"unparsed lead row: {cells}")
        if point in leads:
            raise AssertionError(f"duplicated lead row for {point!r}")
        leads[point] = lead
    return leads


def extract_values_table(section_text):
    """Key -> value cell, read from the section's `Key | Value` table, in
    document order. Raises AssertionError on an unparsed row."""
    rows = _tables(section_text).get("Key")
    if rows is None:
        raise AssertionError("no `Key | Value` table in the section")
    table = {}
    for cells in rows:
        key = _backticked(cells[0])
        if key is None or len(cells) != 2:
            raise AssertionError(f"unparsed value row: {cells}")
        table[key] = cells[1]
    return table


def fixed_value(cell):
    """The literal value a `Key | Value` cell fixes: the first backticked
    token, or the empty string for a cell that starts with `empty`."""
    if cell.startswith("empty"):
        return ""
    match = re.match(r"^`([^`]*)`", cell)
    return match.group(1) if match else None


def extract_points_in_selection_order(section_text):
    """The backticked points of the numbered selection list, in order."""
    return re.findall(r"^\d+\. `([a-z]+)`", section_text, re.MULTILINE)


def nonterminal_values(section_text, point, detail=None):
    """The eight values of the non-terminal result of `point`, assembled
    from what the SSOT section fixes. `detail` overrides the lead."""
    table = extract_values_table(section_text)
    leads = extract_leads(section_text)
    values = {
        key: fixed_value(table[key])
        for key in ("state", "step", "reason", "pr_url", "resume_conditions")
    }
    values["detail"] = leads[point] if detail is None else detail
    values["feature"] = REPRESENTATIVE_SLUG
    values["branch"] = REPRESENTATIVE_BRANCH
    return values


# --- The script's outcome for a stop point --------------------------------
# `## Result format` names the `stop_point` vocabulary and the scene each
# value is chosen for. `scripts/emit-batch-result.py` derives the `state` and
# the `reason` of each value, so a test takes the pair from the script's
# standard output. The probe writes one valid seven-key input document into a
# private temporary directory, runs the script as a subprocess, and reads the
# pair from the eight lines it prints. No pair is read from the document or
# from a literal stop-point-to-outcome mapping.

_EMIT_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "em-workflow",
    "scripts",
    "emit-batch-result.py",
)

# Input side only (`## Field values`, `step`): the stop points whose `step`
# the input rules fix. Every other stop point takes `implement`.
_PROBE_FIXED_STEP = {
    "completed": "retrospect",
    "verify-rework-cap": "verify",
    "stop-condition-6": "no-step",
    "step-a-abort": "no-step",
    "step-c-abort": "no-step",
}
_PROBE_OUTPUT_KEYS = [
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
]
_PROBE_RESUME_RULE = re.compile(r"^emit-batch-result: rule \(j\) resume_conditions: ")
_PROBE_LINE = re.compile(r'^([a-z_]+): "(.*)"$')
_probe_cache = {}


def _probe_run(stop_point, resume_conditions):
    document = {
        "stop_point": stop_point,
        "step": _PROBE_FIXED_STEP.get(stop_point, "implement"),
        "detail": "probe of the script outcome",
        "resume_conditions": resume_conditions,
        "feature": "sample-feature",
        "branch": "",
        "pr_url": "",
    }
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "em-workflow-batch-result-probe.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(document, handle)
        return subprocess.run(
            [sys.executable, _EMIT_SCRIPT, path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )


def script_outcome(stop_point):
    """The (state, reason) pair the script prints for `stop_point`, cached per
    test run. A stop point that is not stopped is rejected with rule (j) while
    `resume_conditions` is non-empty, so the probe runs once more with it
    empty; any other rejection fails with the script's standard error."""
    if stop_point not in _probe_cache:
        done = _probe_run(stop_point, "Resolve it.")
        if done.returncode == 1 and _PROBE_RESUME_RULE.match(done.stderr):
            done = _probe_run(stop_point, "")
        if done.returncode != 0:
            raise AssertionError(
                "emit-batch-result.py rejected the probe of %r (exit %d): %s"
                % (stop_point, done.returncode, done.stderr)
            )
        values = {}
        for line in done.stdout.splitlines():
            match = _PROBE_LINE.match(line)
            if match is None:
                raise AssertionError("unparsed result line: %r" % line)
            values[match.group(1)] = match.group(2)
        if list(values) != _PROBE_OUTPUT_KEYS:
            raise AssertionError("unexpected result keys: %r" % list(values))
        _probe_cache[stop_point] = (values["state"], values["reason"])
    return _probe_cache[stop_point]


_STOP_POINT_LIST = re.compile(
    r"`stop_point` is one of these (\d+) values:\n(.*?)\n\nWhen the script exits 1",
    re.DOTALL,
)


def _documented_stop_points(text):
    """(declared count, names) of the `stop_point` list of `## Result format`,
    in document order. Only the names that open each bullet are read: a state
    or a reason code is never taken from the list."""
    match = _STOP_POINT_LIST.search(text)
    if match is None:
        raise AssertionError("no `stop_point` list in `## Result format`")
    names = []
    for item in re.split(r"^- ", match.group(2), flags=re.MULTILINE):
        item = re.sub(r"\s+", " ", item).strip()
        if not item:
            continue
        head = item.split(" \u2014 ", 1)[0] if " \u2014 " in item else item.split(":", 1)[1]
        names += re.findall(r"`([a-z0-9-]+)`", head.split(". ", 1)[0])
    return int(match.group(1)), names


# --- SSOT-bound domains, through the same anchors as the conformance
# module (`tests/test_structured_result_conformance.py`). ------------------

_STEP_IDS_RE = re.compile(r"the seven `workflow\.yaml` step ids \(([^)]*)\)")
_STEP_SENTINEL_RE = re.compile(r"single sentinel `([a-z-]+)`")
_COMPLETED_STEP_RE = re.compile(
    r"When `state` is `completed` the value is always `([a-z-]+)`"
)


def _table_rows(section_text):
    raw_rows = []
    for line in section_text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if all(c and set(c) <= {"-", " ", ":"} for c in cells):
            continue
        raw_rows.append(cells)
    return raw_rows[1:] if raw_rows else []


def ssot_domains(ssot_text):
    """The closed domains, read from the document: the reason codes are the
    distinct codes of the coverage table's Reason code column, the `state`
    domain is the set of states the script prints for the `stop_point` values
    `## Result format` lists, and the step domain and the completed step come from the `step`
    bullet of `## Field values`."""
    sections = _sections(ssot_text)
    field_values = _normalize(sections["Field values"])
    reason_codes = []
    malformed = []
    for row in _table_rows(sections["Stop point coverage"]):
        code = _backticked(row[1])
        if code is None:
            malformed.append(row[1])
        elif code not in reason_codes:
            reason_codes.append(code)
    _, stop_points = _documented_stop_points(ssot_text)
    state_values = sorted({script_outcome(stop_point)[0] for stop_point in stop_points})
    step_ids_match = _STEP_IDS_RE.search(field_values)
    sentinel_match = _STEP_SENTINEL_RE.search(field_values)
    completed_match = _COMPLETED_STEP_RE.search(field_values)
    step_domain = None
    if step_ids_match is not None and sentinel_match is not None:
        step_domain = _BACKTICK_TOKEN_RE.findall(step_ids_match.group(1)) + [
            sentinel_match.group(1)
        ]
    return {
        "state_domain": state_values or None,
        "step_domain": step_domain,
        "reason_codes": reason_codes,
        "reason_codes_malformed": malformed,
        "completed_step": completed_match.group(1) if completed_match else None,
    }


def _live_domains():
    domains = ssot_domains(_ssot_text())
    if (
        domains["reason_codes_malformed"]
        or not domains["reason_codes"]
        or not domains["state_domain"]
        or not domains["step_domain"]
        or domains["completed_step"] is None
    ):
        raise AssertionError(f"SSOT domains could not be read: {domains}")
    return domains


# --- The escaping rule, bound to `## Escaping` -----------------------------

_DIRECT_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\r": "\\r",
    "\n": "\\n",
    "\t": "\\t",
}
_RESIDUAL_RANGES = (
    (0x0000, 0x001F),
    (0x007F, 0x009F),
    (0x2028, 0x2028),
    (0x2029, 0x2029),
    (0xFFFE, 0xFFFE),
    (0xFFFF, 0xFFFF),
)

_RESIDUAL_RANGE_SENTENCE_NOTE = (
    "The residual ranges above are the script's escaping rule, kept here as a "
    "local model of it."
)


def _needs_unicode_escape(code_point):
    return any(lo <= code_point <= hi for lo, hi in _RESIDUAL_RANGES)


def _assert_escaping_copy_bound_to_ssot(test, direct_escapes, residual_ranges, ssot_text=None):
    """Retargeted by emit-batch-result-script/task0002: the document holds no
    escaping rule (there is no `## Escaping` section) and `## Result format`
    names the script's invocation as the producer of the result, so the
    assembler's escaping copy is a local model of the script's rule and is
    bound to the document only through that delegation. The copy itself must
    still be non-empty and well formed."""
    sections = _sections(_ssot_text() if ssot_text is None else ssot_text)
    test.assertNotIn("Escaping", sections)
    test.assertIn(SCRIPT_INVOCATION, sections["Result format"])
    test.assertGreater(len(direct_escapes), 0)
    test.assertGreater(len(residual_ranges), 0)


def escape_value(source):
    out = []
    for char in source:
        direct = _DIRECT_ESCAPES.get(char)
        if direct is not None:
            out.append(direct)
        elif _needs_unicode_escape(ord(char)):
            out.append("\\u%04x" % ord(char))
        else:
            out.append(char)
    return "".join(out)


def assemble(values):
    """The eight-line result: every key once, in order, at line start, each
    value a double-quoted scalar escaped per `## Escaping`."""
    lines = [f'{key}: "{escape_value(values[key])}"' for key in KEYS]
    return "\n".join(lines) + "\n"


def normalize_detail(source):
    """`## Field values` normalization of `detail` (before escaping)."""
    translated = source.translate({0x0D: " ", 0x0A: " ", 0x09: " "})
    return re.sub(" +", " ", translated).strip()


# --- The one checker -------------------------------------------------------

_LINE_RE = re.compile(r'^([a-z_]+): "((?:[^"\\\x00-\x1f]|\\.)*)"$')
_LINE_TERMINATORS = ("\r", "\n", " ", " ")


def _is_terminal_control(code_point):
    return (0x00 <= code_point <= 0x1F) or (0x7F <= code_point <= 0x9F)


def _carries_line_terminator_or_control(value):
    if any(term in value for term in _LINE_TERMINATORS):
        return True
    return any(_is_terminal_control(ord(ch)) for ch in value)


def shape_violations(text):
    """Raw-text shape: exactly eight physical lines, the keys in the fixed
    order, every value a double-quoted scalar, nothing before or after."""
    violations = []
    if text.startswith(("\n", " ")):
        violations.append("shape:leading-blank-or-space")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]  # one final newline is the end of the message
    if len(lines) != len(KEYS):
        violations.append(f"shape:line-count-{len(lines)}")
    written = []
    for line in lines:
        match = _LINE_RE.match(line)
        if match is None:
            violations.append(f"shape:malformed-line:{line!r}")
        else:
            written.append(match.group(1))
    if written != list(KEYS):
        violations.append(f"shape:key-order:{written}")
    if any(_needs_unicode_escape(ord(ch)) for ch in text.replace("\n", "")):
        violations.append("shape:unescaped-code-point")
    return violations


def yaml_violations(text):
    """Strict load to one mapping of eight string values. Returns
    (violations, parsed mapping or None)."""
    try:
        documents = list(yaml.safe_load_all(text))
    except yaml.YAMLError as exc:
        return [f"yaml:load-error:{type(exc).__name__}"], None
    if len(documents) != 1:
        return [f"yaml:document-count-{len(documents)}"], None
    document = documents[0]
    if not isinstance(document, dict):
        return ["yaml:not-a-mapping"], None
    violations = []
    if list(document.keys()) != list(KEYS):
        violations.append(f"yaml:key-sequence:{list(document.keys())}")
    for key, value in document.items():
        if not isinstance(value, str):
            violations.append(f"yaml:non-string-value:{key}")
    return violations, (None if violations else document)


def domain_violations(parsed):
    domains = _live_domains()
    violations = []
    if parsed["state"] not in domains["state_domain"]:
        violations.append("domain:state")
    if parsed["step"] not in domains["step_domain"]:
        violations.append("domain:step")
    if parsed["reason"] not in set(domains["reason_codes"]) | {"none"}:
        violations.append("domain:reason")
    if parsed["state"] == "completed" and parsed["step"] != domains["completed_step"]:
        violations.append("domain:completed-step")
    return violations


def consumer_violations(parsed, text):
    """Consumer constraints 1-5, decided on the parsed values (the size on
    the encoded text)."""
    violations = []
    if parsed["state"] == "stopped" and parsed["reason"] == "none":
        violations.append("consumer:1-stopped-with-none-reason")
    if parsed["state"] == "phase_done":
        if parsed["reason"] != "none":
            violations.append("consumer:2-phase-done-without-none-reason")
        if parsed["resume_conditions"] != "":
            violations.append("consumer:2-phase-done-with-resume-conditions")
    if _carries_line_terminator_or_control(parsed["branch"]):
        violations.append("consumer:3-branch-line-terminator-or-control")
    if _carries_line_terminator_or_control(parsed["pr_url"]):
        violations.append("consumer:4-pr-url-line-terminator-or-control")
    if len(text.encode("utf-8")) > MAX_RESULT_BYTES:
        violations.append("consumer:5-over-64-kib")
    return violations


def own_violations(parsed):
    """em-workflow's own rejection rules (the key sequence, the line count
    and the domains are decided by the shape and domain checks)."""
    violations = []
    if parsed["detail"] == "":
        violations.append("own:detail-empty")
    if _carries_line_terminator_or_control(parsed["detail"]):
        violations.append("own:detail-line-terminator-or-control")
    if any(
        _is_terminal_control(ord(ch)) and ch not in "\r\n\t"
        for ch in parsed["resume_conditions"]
    ):
        violations.append("own:resume-conditions-control")
    return violations


def check_result(text):
    """Every violation of the structured result checks found in `text`;
    empty means accepted. Needs PyYAML."""
    violations = shape_violations(text)
    yaml_found, parsed = yaml_violations(text)
    violations.extend(yaml_found)
    if parsed is not None:
        violations.extend(domain_violations(parsed))
        violations.extend(consumer_violations(parsed, text))
        violations.extend(own_violations(parsed))
    return violations


def _stopped_values():
    return {
        "state": "stopped",
        "step": "implement",
        "reason": "step_stuck",
        "detail": "implementer task0004 stuck after 3 conflict cycles",
        "feature": REPRESENTATIVE_SLUG,
        "branch": REPRESENTATIVE_BRANCH,
        "pr_url": "",
        "resume_conditions": (
            "AI がやれる: list the conflicted files.\n"
            "人の判断が要る（理由: 価値判断）: choose the side to keep."
        ),
    }


# --- AC-4: the result of each point passes every check ---------------------


class TestNonTerminalResultPerPoint(unittest.TestCase):
    """AC-4 (TS-1)."""

    @classmethod
    def setUpClass(cls):
        # The fixed values and leads are the golden copy of the base
        # commit's tables; the live section no longer holds them.
        cls.section = GOLDEN_VALUES_AND_LEADS

    def test_the_section_defines_a_lead_for_exactly_the_three_points(self):
        # Non-vacuity for the loops below: they cannot pass over zero points.
        self.assertEqual(sorted(extract_leads(self.section)), sorted(POINTS))

    def test_each_lead_survives_detail_normalization_unchanged(self):
        for point, lead in extract_leads(self.section).items():
            with self.subTest(point=point):
                self.assertNotEqual(lead, "")
                self.assertEqual(normalize_detail(lead), lead)

    def test_normalization_check_is_not_vacuous(self):
        # A lead with a tab and a double space would be changed.
        self.assertNotEqual(normalize_detail("a\t b  c"), "a\t b  c")

    @unittest.skipUnless(yaml is not None, _SKIP_REASON)
    def test_assembled_result_of_each_point_passes_every_check(self):
        for point in POINTS:
            with self.subTest(point=point):
                text = assemble(nonterminal_values(self.section, point))
                self.assertEqual(check_result(text), [])

    @unittest.skipUnless(yaml is not None, _SKIP_REASON)
    def test_loaded_values_of_each_point(self):
        for point in POINTS:
            with self.subTest(point=point):
                loaded = yaml.safe_load(
                    assemble(nonterminal_values(self.section, point))
                )
                self.assertEqual(list(loaded.keys()), list(KEYS))
                self.assertEqual(loaded["state"], "phase_done")
                self.assertEqual(loaded["reason"], "none")
                self.assertEqual(loaded["step"], "implement")
                self.assertNotEqual(loaded["detail"], "")
                self.assertIn(f"{point} turn", loaded["detail"])
                self.assertEqual(loaded["feature"], REPRESENTATIVE_SLUG)
                self.assertEqual(loaded["branch"], REPRESENTATIVE_BRANCH)
                self.assertEqual(loaded["pr_url"], "")
                self.assertEqual(loaded["resume_conditions"], "")

    @unittest.skipUnless(yaml is not None, _SKIP_REASON)
    def test_detail_with_an_audit_item_after_the_delimiter_passes(self):
        # Edge case: the lead stays the start of `detail` when an item is
        # appended after the item delimiter.
        for point, lead in extract_leads(self.section).items():
            with self.subTest(point=point):
                detail = lead + DETAIL_DELIMITER + "auto-approved command: pytest -q"
                text = assemble(nonterminal_values(self.section, point, detail))
                self.assertEqual(check_result(text), [])
                loaded = yaml.safe_load(text)
                self.assertTrue(loaded["detail"].startswith(lead))
                self.assertEqual(loaded["detail"], detail)

    @unittest.skipUnless(yaml is not None, _SKIP_REASON)
    def test_lead_with_characters_the_escaping_table_changes_round_trips(self):
        # Edge case: a lead holding a double quote and a backslash is
        # escaped by `## Escaping` and still loads back unchanged.
        lead = 'wait "turn" with a \\ backslash: in the middle of the phase'
        text = assemble(nonterminal_values(self.section, "wait", lead))
        self.assertIn('\\"turn\\"', text)
        self.assertEqual(check_result(text), [])
        self.assertEqual(yaml.safe_load(text)["detail"], lead)

    def test_the_item_delimiter_is_the_one_the_ssot_defines(self):
        field_values = _normalize(_sections(_ssot_text())["Field values"])
        self.assertIn("a space, a vertical bar (`|`), and a space", field_values)
        self.assertEqual(DETAIL_DELIMITER, " | ")


class TestGoldenCopyBoundToTheLiveSection(unittest.TestCase):
    """The golden copy of the base commit's tables is the only source of the
    fixed values and leads; it is bound to the document through the three
    points and through the absence of the tables from the live section."""

    @classmethod
    def setUpClass(cls):
        cls.section = _new_section(_ssot_text())

    def test_the_golden_points_are_the_points_of_the_live_selection_list(self):
        self.assertEqual(
            sorted(extract_leads(GOLDEN_VALUES_AND_LEADS)),
            sorted(extract_points_in_selection_order(self.section)),
        )

    def test_the_live_section_holds_neither_the_values_table_nor_the_lead_table(self):
        self.assertEqual(_tables(self.section), {})
        self.assertNotIn("in the middle of the phase", self.section)

    def test_the_golden_copy_is_read_non_vacuously(self):
        table = extract_values_table(GOLDEN_VALUES_AND_LEADS)
        self.assertEqual(list(table.keys()), list(KEYS))
        self.assertEqual(
            {k: fixed_value(table[k]) for k in ("state", "reason", "step")},
            {"state": "phase_done", "reason": "none", "step": "implement"},
        )
        self.assertEqual(len(extract_leads(GOLDEN_VALUES_AND_LEADS)), 3)


# --- AC-5: the old marker line is rejected ---------------------------------


class TestOldMarkerLineIsRejected(unittest.TestCase):
    """AC-5 (TS-2)."""

    @classmethod
    def setUpClass(cls):
        cls.section = GOLDEN_VALUES_AND_LEADS

    def test_the_old_marker_line_has_the_form_the_plan_names(self):
        self.assertEqual(
            old_marker_line("wake"),
            "EM_WORKFLOW_PROGRESS: phase=implement point=wake",
        )

    def test_shape_check_rejects_the_old_marker_line_without_yaml(self):
        for point in POINTS:
            with self.subTest(point=point):
                for text in (old_marker_line(point), old_marker_line(point) + "\n"):
                    violations = shape_violations(text)
                    self.assertTrue(
                        any(v.startswith("shape:") for v in violations), violations
                    )

    @unittest.skipUnless(yaml is not None, _SKIP_REASON)
    def test_the_checker_rejects_the_old_marker_line_of_each_point(self):
        for point in POINTS:
            with self.subTest(point=point):
                accepted = assemble(nonterminal_values(self.section, point))
                # Non-vacuity: the same checker accepts the AC-4 result.
                self.assertEqual(check_result(accepted), [])
                violations = check_result(old_marker_line(point) + "\n")
                self.assertTrue(
                    any(v.startswith("shape:") for v in violations), violations
                )


# --- The checker's own negative proofs -------------------------------------


class TestShapeChecker(unittest.TestCase):
    """Negative proofs and non-vacuity for `shape_violations` (no YAML)."""

    @classmethod
    def setUpClass(cls):
        cls.base = assemble(nonterminal_values(GOLDEN_VALUES_AND_LEADS, "wait"))

    def test_real_result_has_no_shape_violation(self):
        self.assertEqual(shape_violations(self.base), [])
        self.assertEqual(shape_violations(self.base[:-1]), [])  # no final newline

    def _forged(self):
        lines = self.base.split("\n")
        swapped = [lines[1], lines[0]] + lines[2:]
        return {
            "leading-blank-line": "\n" + self.base,
            "ninth-key": self.base + 'extra: "x"\n',
            "reordered-keys": "\n".join(swapped),
            "unquoted-value": self.base.replace(
                'state: "phase_done"', "state: phase_done"
            ),
            "code-fence": "```yaml\n" + self.base + "```\n",
            "document-separator": "---\n" + self.base,
            "trailing-prose": self.base + "Waiting for a notification.\n",
            "trailing-blank-line": self.base + "\n",
            "missing-key": "\n".join(lines[:3] + lines[4:]),
            "duplicated-key": self.base.replace(
                'step: "implement"', 'state: "phase_done"'
            ),
            "unescaped-line-separator": self.base.replace(
                'detail: "', 'detail: " '
            ),
            "unescaped-quote": self.base.replace(
                'detail: "', 'detail: "a "quoted" '
            ),
        }

    def test_each_forged_shape_is_rejected(self):
        for label, forged in self._forged().items():
            with self.subTest(label=label):
                self.assertNotEqual(forged, self.base)
                self.assertTrue(shape_violations(forged), label)


@unittest.skipUnless(yaml is not None, _SKIP_REASON)
class TestCheckerNegativeProofs(unittest.TestCase):
    """One forged result per rule of `check_result`; each is built from the
    accepted baseline by one change, so only that rule can reject it."""

    @classmethod
    def setUpClass(cls):
        cls.values = nonterminal_values(GOLDEN_VALUES_AND_LEADS, "launch")

    def _assert_rejected(self, values, prefix):
        text = assemble(values)
        violations = check_result(text)
        self.assertTrue(
            any(v.startswith(prefix) for v in violations),
            f"expected a {prefix!r} violation, got {violations}",
        )

    def test_baselines_are_accepted(self):
        # Non-vacuity for every proof below.
        self.assertEqual(check_result(assemble(self.values)), [])
        self.assertEqual(check_result(assemble(_stopped_values())), [])

    def test_invalid_yaml_escape_is_a_yaml_violation(self):
        text = assemble(self.values).replace(
            'detail: "', 'detail: "bad \\q escape '
        )
        self.assertEqual(shape_violations(text), [])
        self.assertTrue(
            any(v.startswith("yaml:") for v in check_result(text))
        )

    def test_the_state_domain_is_the_states_the_script_gives(self):
        # Non-vacuity for the `domain:state` proof below: the domain holds the
        # three states the script prints for the twenty documented values,
        # and the forged state is none of them.
        domains = _live_domains()
        self.assertEqual(
            domains["state_domain"], ["completed", "phase_done", "stopped"]
        )
        self.assertEqual(len(_documented_stop_points(_ssot_text())[1]), 20)
        self.assertNotIn("paused", domains["state_domain"])

    def test_values_outside_a_domain_are_rejected(self):
        self._assert_rejected({**self.values, "state": "paused"}, "domain:state")
        self._assert_rejected({**self.values, "step": "no-such-step"}, "domain:step")
        self._assert_rejected(
            {**self.values, "reason": "no_such_reason"}, "domain:reason"
        )

    def test_constraint_1_stopped_with_none_reason(self):
        values = {**_stopped_values(), "reason": "none"}
        self._assert_rejected(values, "consumer:1-")

    def test_constraint_2_phase_done_needs_none_reason_and_empty_resume(self):
        self._assert_rejected({**self.values, "reason": "step_stuck"}, "consumer:2-")
        self._assert_rejected(
            {**self.values, "resume_conditions": "AI がやれる: re-run."},
            "consumer:2-",
        )

    def test_constraints_3_and_4_check_the_parsed_value(self):
        for ch in ("\n", " ", "\x1b"):
            with self.subTest(code_point=hex(ord(ch))):
                self._assert_rejected(
                    {**self.values, "branch": "em-workflow/x" + ch + "y"}, "consumer:3-"
                )
                self._assert_rejected(
                    {**self.values, "pr_url": "https://example.test/" + ch}, "consumer:4-"
                )

    def test_constraint_5_over_64_kib(self):
        self._assert_rejected(
            {**self.values, "detail": "a" * (MAX_RESULT_BYTES + 1)}, "consumer:5-"
        )

    def test_constraint_5_boundary_is_inclusive(self):
        # Edge case: a result of exactly 64 KiB is accepted.
        base = assemble({**self.values, "detail": ""})
        pad = MAX_RESULT_BYTES - len(base.encode("utf-8"))
        text = assemble({**self.values, "detail": "a" * pad})
        self.assertEqual(len(text.encode("utf-8")), MAX_RESULT_BYTES)
        self.assertEqual(check_result(text), [])

    def test_own_rules_for_detail(self):
        for label, detail in (
            ("lf", "first\nsecond"),
            ("tab", "first\tsecond"),
            ("line-separator", "first second"),
            ("escape-character", "first\x1bsecond"),
        ):
            with self.subTest(label=label):
                self._assert_rejected({**self.values, "detail": detail}, "own:detail-")
        self._assert_rejected({**self.values, "detail": ""}, "own:detail-empty")

    def test_own_rule_for_resume_conditions_exempts_cr_lf_tab_only(self):
        stopped = _stopped_values()
        for ch in ("\r", "\n", "\t"):
            with self.subTest(code_point=hex(ord(ch))):
                values = {**stopped, "resume_conditions": "AI がやれる: a" + ch + "b"}
                self.assertEqual(check_result(assemble(values)), [])
        for ch in ("\x01", "\x1b", "\x7f", "\x85"):
            with self.subTest(code_point=hex(ord(ch))):
                values = {**stopped, "resume_conditions": "AI がやれる: a" + ch + "b"}
                self._assert_rejected(values, "own:resume-conditions-control")

    def test_completed_state_requires_the_completed_step(self):
        values = {**self.values, "state": "completed", "step": "implement"}
        self._assert_rejected(values, "domain:completed-step")


class TestEscapingBoundToSsot(unittest.TestCase):
    """The assembler's escaping copy is a model of the script's rule; the
    document's escaping rule is the delegation to the script (no
    `## Escaping` section). Retargeted by emit-batch-result-script/task0002;
    the method names are kept because records cite them."""

    def test_direct_escapes_and_residual_ranges_match_ssot(self):
        _assert_escaping_copy_bound_to_ssot(self, _DIRECT_ESCAPES, _RESIDUAL_RANGES)

    def test_forged_copy_missing_a_direct_escape_is_rejected(self):
        # A document that still carries an `## Escaping` section (the
        # pre-change shape) is rejected.
        forged = _ssot_text() + (
            "\n## Escaping\n\n| Source character | Emitted |\n|---|---|\n"
            "| `\\` | `\\\\` |\n"
        )
        with self.assertRaises(AssertionError):
            _assert_escaping_copy_bound_to_ssot(
                self, _DIRECT_ESCAPES, _RESIDUAL_RANGES, forged
            )

    def test_forged_copy_missing_a_residual_range_is_rejected(self):
        # A document whose `## Result format` does not name the invocation
        # is rejected.
        forged = _ssot_text().replace(SCRIPT_INVOCATION, "(invocation removed)")
        self.assertNotEqual(forged, _ssot_text())
        with self.assertRaises(AssertionError):
            _assert_escaping_copy_bound_to_ssot(
                self, _DIRECT_ESCAPES, _RESIDUAL_RANGES, forged
            )


# --- AC-1: the new section's wording ---------------------------------------


def _assert_new_section_stated(test, ssot_text):
    sections = _sections(ssot_text)
    headings = list(sections.keys())
    test.assertEqual(headings, EXPECTED_HEADINGS)
    test.assertNotIn(OLD_HEADING, headings)
    section = sections[NEW_HEADING]
    normalized = _normalize(section)

    # The final message: the script's output for the turn's point, and
    # nothing else.
    test.assertIn("final assistant message", normalized)
    test.assertIn(
        "is the script's output for the turn's point (`## Result format`), "
        "and nothing else",
        normalized,
    )

    # The three points and their selection rule.
    test.assertEqual(
        sorted(extract_points_in_selection_order(section)), sorted(POINTS)
    )
    test.assertIn("exactly one of three points", normalized)
    test.assertIn("the first rule below that applies", normalized)
    test.assertIn("re-enters Step I.2.a and ends the turn", normalized)
    test.assertIn("Step I.2.a's turn end", normalized)
    test.assertIn("an entry from Step I.1 such as the resume entry", normalized)
    test.assertIn("develop's stop condition 5", normalized)
    test.assertIn("in either of its forms", normalized)
    test.assertIn(
        "proceeds to Step I.3 does not end the turn. It takes no point and is "
        "outside this section",
        normalized,
    )

    # The input values of the point; the fixed values and the leads are the
    # script's, so the section carries no table of them.
    test.assertIn(
        "The turn's point is the `stop_point` of the input document", normalized
    )
    test.assertIn("`step` is `implement`", normalized)
    test.assertIn("`pr_url` and `resume_conditions` are empty", normalized)
    test.assertIn(
        "The script writes the point's fixed lead at the start of `detail`",
        normalized,
    )
    test.assertIn("under the `detail` rules of `## Field values`", normalized)
    test.assertIn("and may be empty", normalized)
    test.assertEqual(_tables(section), {})

    # The consumer reads it as any `phase_done`; the absence signal stays.
    test.assertIn("any other `phase_done`", normalized)
    test.assertIn("re-launches the same feature", normalized)
    test.assertIn("`## Purpose`'s absence signal is unchanged", normalized)

    # What the section must not say, and what the document must not hold.
    for forbidden in ("emits no result", "batch-mode.md", "is owned by"):
        test.assertNotIn(forbidden, normalized)
    whole = _normalize(ssot_text)
    test.assertNotIn(OLD_HEADING, whole)
    test.assertNotIn("What such a turn emits instead", whole)
    test.assertNotIn("a wait turn", whole)
    test.assertNotIn(OLD_MARKER_PREFIX, ssot_text)


class TestNewSectionWording(unittest.TestCase):
    """AC-1."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()

    def test_real_ssot_states_the_section(self):
        _assert_new_section_stated(self, self.text)

    def test_section_sits_where_the_wait_turn_section_sat(self):
        # Still between the coverage section and the responsibility
        # boundary; the three removed sections no longer sit before it.
        headings = list(_sections(self.text).keys())
        self.assertEqual(headings.index(NEW_HEADING), 4)
        self.assertEqual(headings[3], "Stop point coverage")
        self.assertEqual(headings[5], "Responsibility boundary")

    def test_forged_ssot_with_the_pre_change_section_is_rejected(self):
        forged = _replace_section(self.text, NEW_HEADING, PRE_CHANGE_WAIT_SECTION)
        self.assertNotEqual(forged, self.text)
        self.assertIn(f"## {OLD_HEADING}\n", forged)
        with self.assertRaises(AssertionError):
            _assert_new_section_stated(self, forged)

    def test_forged_ssot_with_the_old_heading_only_is_rejected(self):
        forged = self.text.replace(f"## {NEW_HEADING}\n", f"## {OLD_HEADING}\n")
        self.assertNotEqual(forged, self.text)
        with self.assertRaises(AssertionError):
            _assert_new_section_stated(self, forged)

    def test_each_forged_clause_removal_is_rejected(self):
        body = _new_section(self.text)
        removals = {
            "step-i3-exclusion": lambda b: _drop_paragraph(b, "proceeds to Step I.3"),
            "launch-point": lambda b: _drop_list_item(b, "launch"),
            "wait-point": lambda b: _drop_list_item(b, "wait"),
            "wake-point": lambda b: _drop_list_item(b, "wake"),
            "input-values": lambda b: _drop_paragraph(
                b, "The turn's point is the `stop_point` of the input document"
            ),
            "script-output": lambda b: _replace_once(
                b,
                "is the script's output for the turn's point (`## Result format`), and\n"
                "nothing else",
                "is the eight-key result of the turn, and\nnothing else",
            ),
            "lead-written-by-script": lambda b: _replace_once(
                b,
                "The script writes\nthe point's fixed lead at the start of `detail`",
                "The model writes\nthe point's fixed lead at the start of `detail`",
            ),
            "step-value": lambda b: _replace_once(
                b, "`step` is `implement`", "`step` is `review`"
            ),
            "empty-values": lambda b: _replace_once(
                b,
                "`pr_url` and `resume_conditions` are empty",
                "`pr_url` and `resume_conditions` are filled",
            ),
            "consumer-reading": lambda b: _drop_paragraph(b, "any other `phase_done`"),
            "values-table": lambda b: b.rstrip("\n")
            + "\n\n| Key | Value |\n|---|---|\n| `state` | `phase_done` |\n\n",
            "emits-no-result-sentence": lambda b: b.rstrip("\n")
            + "\n\nSuch a turn emits no result.\n\n",
            "batch-mode-ownership": lambda b: b.rstrip("\n")
            + "\n\nWhat the turn emits is owned by `references/batch-mode.md`.\n\n",
        }
        for label, forge in removals.items():
            with self.subTest(label=label):
                forged_body = forge(body)
                self.assertNotEqual(forged_body, body)
                forged = _with_new_section_body(self.text, forged_body)
                with self.assertRaises(AssertionError):
                    _assert_new_section_stated(self, forged)

    def test_forged_ssot_that_carries_the_old_marker_literal_is_rejected(self):
        forged = _with_new_section_body(
            self.text,
            _new_section(self.text).rstrip("\n") + f"\n\n{OLD_MARKER_PREFIX}\n\n",
        )
        with self.assertRaises(AssertionError):
            _assert_new_section_stated(self, forged)

    def test_extraction_helpers_reject_a_malformed_table(self):
        with self.assertRaises(AssertionError):
            extract_leads("no table here\n")
        with self.assertRaises(AssertionError):
            extract_values_table("no table here\n")
        with self.assertRaises(AssertionError):
            extract_leads("| Point | Lead |\n|---|---|\n| wait | no ticks |\n")


# --- AC-2: the `state` bullet ----------------------------------------------

# Retargeted by emit-batch-result-script/task0002: the script derives `state`
# from `stop_point`, so the bullet's first sentence says so.
_STATE_FIRST_SENTENCE = (
    "`state` — derived by the script from `stop_point`, never passed."
)


def _bullet(ssot_text, key):
    field_values = _sections(ssot_text)["Field values"]
    bullets = list(re.finditer(r"^- `([a-zA-Z_]+)`", field_values, re.MULTILINE))
    for i, match in enumerate(bullets):
        if match.group(1) == key:
            end = bullets[i + 1].start() if i + 1 < len(bullets) else len(field_values)
            return field_values[match.start():end]
    raise AssertionError(f"`{key}` bullet not found")


def _plain_bullet(ssot_text, opening):
    """The `## Field values` bullet that opens with `opening` (a bullet that
    does not open with a backticked key), up to the next top-level bullet or
    the end of the section."""
    field_values = _sections(ssot_text)["Field values"]
    start = field_values.index(f"- {opening}")
    following = re.search(r"^- ", field_values[start + 2:], re.MULTILINE)
    end = start + 2 + following.start() if following else len(field_values)
    return field_values[start:end]


def _assert_state_bullet_stated(test, ssot_text):
    bullet = _normalize(_bullet(ssot_text, "state"))
    test.assertIn(_STATE_FIRST_SENTENCE, bullet)
    for phrase in (
        "re-launches the same feature",
        "`feature` value as the path argument",
        "does not pass the task description again",
    ):
        test.assertIn(phrase, bullet)
    for gone in ("`reason` `none`", "non-empty `detail`", "eight-key structured result"):
        test.assertNotIn(gone, bullet)
    # Refreshed by review-cap-same-feature-rework/task0005 (FR2): three turn
    # ends, the third being the review rework-pending stop.
    test.assertIn("`phase_done` marks one of three turn ends", bullet)
    test.assertIn("a `--once`-flagged launch", bullet)
    test.assertIn("single phase boundary", bullet)
    test.assertIn("the end of a non-terminal turn", bullet)
    test.assertIn("`## Result on a non-terminal turn`", bullet)
    test.assertIn("the review rework-pending stop", bullet)
    test.assertIn("`references/review-phase.md` Phase R5, Rework-pending stop", bullet)


class TestStateBulletWording(unittest.TestCase):
    """AC-2."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()

    def test_real_ssot_states_the_two_turn_ends(self):
        """Name kept for the records that cite it; since
        review-cap-same-feature-rework/task0005 the bullet states three turn
        ends."""
        _assert_state_bullet_stated(self, self.text)

    def test_the_bullet_is_a_single_top_level_bullet(self):
        # The extraction stops at the next top-level key bullet, so the edit
        # must add no nested bullet that opens with a backticked key.
        bullet = _bullet(self.text, "state")
        self.assertNotIn("the seven `workflow.yaml` step ids", bullet)
        self.assertTrue(bullet.rstrip().endswith("again."))

    def test_forged_ssot_with_the_pre_change_bullet_is_rejected(self):
        real = _bullet(self.text, "state")
        forged = _replace_once(self.text, real, PRE_CHANGE_STATE_BULLET)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(_bullet(forged, "state"), PRE_CHANGE_STATE_BULLET)
        with self.assertRaises(AssertionError):
            _assert_state_bullet_stated(self, forged)

    def test_forged_ssot_with_the_base_commit_bullet_is_rejected(self):
        real = _bullet(self.text, "state")
        forged = _replace_once(self.text, real, BASE_COMMIT_STATE_BULLET)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(_bullet(forged, "state"), BASE_COMMIT_STATE_BULLET)
        with self.assertRaises(AssertionError):
            _assert_state_bullet_stated(self, forged)

    def test_base_commit_bullet_is_otherwise_well_formed(self):
        # Non-vacuity: the base commit bullet carries every phrase the
        # matcher kept, so the rejection above comes from the third turn end
        # being absent.
        bullet = _normalize(BASE_COMMIT_STATE_BULLET)
        self.assertIn(_STATE_FIRST_SENTENCE, bullet)
        for phrase in (
            "re-launches the same feature",
            "`feature` value as the path argument",
            "does not pass the task description again",
            "a `--once`-flagged launch",
            "single phase boundary",
            "the end of a non-terminal turn",
            "`## Result on a non-terminal turn`",
        ):
            self.assertIn(phrase, bullet)
        for gone in ("`reason` `none`", "non-empty `detail`", "eight-key structured result"):
            self.assertNotIn(gone, bullet)
        self.assertIn("`phase_done` marks one of two turn ends", bullet)

    def test_each_forged_omission_is_rejected(self):
        real = _bullet(self.text, "state")
        omissions = {
            "heading-citation": (
                "`## Result on a non-terminal turn`", "the section"
            ),
            "review-rework-pending-turn-end": (
                "the review rework-pending stop", "another stop"
            ),
            "review-rework-pending-citation": (
                "`references/review-phase.md` Phase R5, Rework-pending stop",
                "the phase document",
            ),
            "three-turn-ends": (
                "`phase_done` marks one of three turn ends",
                "`phase_done` marks one of two turn ends",
            ),
            "once-turn-end": ("a `--once`-flagged launch", "a launch"),
            "non-terminal-turn-end": (
                "the end of a non-terminal turn", "another turn"
            ),
            "first-sentence": ("never passed.", "never passed:"),
            "relaunch": ("re-launches the same feature", "stops"),
        }
        for label, (old, new) in omissions.items():
            with self.subTest(label=label):
                forged_bullet = _forge_normalized(real, old, new)
                forged = _replace_once(self.text, real, forged_bullet)
                with self.assertRaises(AssertionError):
                    _assert_state_bullet_stated(self, forged)


# --- AC-3: the Scope sentence ----------------------------------------------


def _scope_paragraph(ssot_text):
    coverage = _sections(ssot_text)["Stop point coverage"]
    start = coverage.index("Scope:")
    end = coverage.index("\n\n", start)
    return coverage[start:end]


def _assert_scope_stated(test, ssot_text):
    scope = _normalize(_scope_paragraph(ssot_text))
    test.assertIn("the fallback applies only to a stop", scope)
    test.assertIn("It never applies to:", scope)
    test.assertIn("a `phase_done` that is not a stop", scope)
    test.assertIn("the end of a non-terminal turn", scope)
    test.assertIn("develop's stop condition 5", scope)
    test.assertIn("implement's launch and wake turns", scope)
    test.assertIn("a `--once` phase boundary", scope)
    test.assertIn("`## Result on a non-terminal turn`", scope)
    test.assertIn("per the exit-1 handling in `## Result format`", scope)
    test.assertNotIn("Consumer constraints", scope)
    test.assertNotIn(OLD_HEADING, scope)
    for kept in ("normal completion", "infra auto-resume", "64 KiB"):
        test.assertIn(kept, scope)


class TestScopeWording(unittest.TestCase):
    """AC-3."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()

    def test_real_ssot_states_the_scope(self):
        _assert_scope_stated(self, self.text)

    def test_forged_ssot_with_the_pre_change_scope_is_rejected(self):
        real = _scope_paragraph(self.text)
        forged = _replace_once(self.text, real, PRE_CHANGE_SCOPE_PARAGRAPH)
        self.assertNotEqual(forged, self.text)
        self.assertEqual(_scope_paragraph(forged), PRE_CHANGE_SCOPE_PARAGRAPH)
        with self.assertRaises(AssertionError):
            _assert_scope_stated(self, forged)

    def test_each_forged_omission_is_rejected(self):
        real = _scope_paragraph(self.text)
        omissions = {
            "heading-citation": "`## Result on a non-terminal turn`",
            "non-terminal-turn-end": "the end of a non-terminal turn",
            "not-a-stop": "a `phase_done` that is not a stop",
            "once-boundary": "a `--once` phase boundary",
        }
        for label, old in omissions.items():
            with self.subTest(label=label):
                forged_paragraph = _forge_normalized(real, old, "something else")
                forged = _replace_once(self.text, real, forged_paragraph.strip())
                with self.assertRaises(AssertionError):
                    _assert_scope_stated(self, forged)

    def test_the_scope_names_no_marker_line(self):
        self.assertNotIn(OLD_MARKER_PREFIX, _scope_paragraph(self.text))


# --- AC-2 / AC-3: text that must stay as it is ------------------------------


def _coverage_rows(ssot_text):
    coverage = _sections(ssot_text)["Stop point coverage"]
    return "\n".join(line for line in coverage.split("\n") if line.startswith("|"))


def _preserved_regions(ssot_text):
    """Region name -> (text, pinned digest)."""
    sections = _sections(ssot_text)
    regions = {
        f"section:{name}": (sections[name], digest)
        for name, digest in PINNED_SECTION_DIGESTS.items()
    }
    for key, digest in PINNED_BULLET_DIGESTS.items():
        regions[f"bullet:{key}"] = (_bullet(ssot_text, key), digest)
    for opening, digest in PINNED_PLAIN_BULLET_DIGESTS.items():
        regions[f"plain-bullet:{opening}"] = (_plain_bullet(ssot_text, opening), digest)
    regions["coverage-rows"] = (_coverage_rows(ssot_text), PINNED_COVERAGE_ROWS_DIGEST)
    return regions


def _assert_preserved_text(test, ssot_text):
    for name, (text, digest) in _preserved_regions(ssot_text).items():
        test.assertEqual(_digest(text), digest, f"{name} changed")


class TestPreservedText(unittest.TestCase):
    """AC-2, AC-3 (NFR1, NFR2): regions that stay byte-identical."""

    @classmethod
    def setUpClass(cls):
        cls.text = _ssot_text()

    def test_every_pinned_region_is_unchanged(self):
        _assert_preserved_text(self, self.text)

    def test_the_stop_reason_codes_pin_differs_from_the_old_one_only_in_the_cap_citation(
        self,
    ):
        # Retargeted by emit-batch-result-script/task0002: `## Stop reason
        # codes` is removed, so no pin of it is left, and the pre-FR13 pin
        # of that section matches no live section either.
        sections = _sections(self.text)
        self.assertNotIn("Stop reason codes", sections)
        for removed in ("Stop reason codes", "Escaping", "Consumer constraints"):
            self.assertNotIn(removed, PINNED_SECTION_DIGESTS)
        self.assertNotIn("reason", PINNED_BULLET_DIGESTS)
        for name, body in sections.items():
            self.assertNotEqual(_digest(body), PRE_FR13_STOP_REASON_CODES_DIGEST, name)

    def test_the_pin_covers_the_regions_the_plan_names(self):
        # Non-vacuity: the loop above cannot pass over an empty pin set.
        regions = _preserved_regions(self.text)
        self.assertEqual(
            sorted(regions),
            sorted(
                [f"section:{n}" for n in PINNED_SECTION_DIGESTS]
                + [f"bullet:{k}" for k in PINNED_BULLET_DIGESTS]
                + [f"plain-bullet:{o}" for o in PINNED_PLAIN_BULLET_DIGESTS]
                + ["coverage-rows"]
            ),
        )
        for name in ("Purpose", "Result format", "Responsibility boundary"):
            self.assertIn(f"section:{name}", regions)
        for text, _digest_value in regions.values():
            self.assertNotEqual(text.strip(), "")

    def test_a_one_character_change_to_each_region_is_rejected(self):
        for name, (text, _digest_value) in _preserved_regions(self.text).items():
            with self.subTest(region=name):
                forged = _replace_once(self.text, text, text.rstrip("\n") + " x\n")
                self.assertNotEqual(forged, self.text)
                with self.assertRaises(AssertionError):
                    _assert_preserved_text(self, forged)


# --- Import self-check ------------------------------------------------------

_STDLIB_MODULES = set(sys.stdlib_module_names) | set(sys.builtin_module_names)
_ALLOWED_NON_STDLIB = {"yaml"}


def _imported_top_level_modules(source):
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                modules.add("." * node.level + (node.module or ""))
            elif node.module:
                modules.add(node.module.split(".")[0])
    return modules


def _disallowed_imports(source):
    """Imports other than the standard library and PyYAML, and any import of
    another test module (absolute `test_*` / `tests` names or relative)."""
    found = _imported_top_level_modules(source)
    return {
        name
        for name in found
        if name.startswith(".")
        or name == "tests"
        or name.startswith("test_")
        or (name not in _STDLIB_MODULES and name not in _ALLOWED_NON_STDLIB)
    }


class TestOwnImports(unittest.TestCase):
    """This module imports the standard library and PyYAML only, and no
    other test module."""

    def test_this_modules_own_source_has_no_disallowed_import(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertIn("yaml", _imported_top_level_modules(source))  # non-vacuity
        self.assertEqual(_disallowed_imports(source), set())

    def test_checker_accepts_a_stdlib_and_yaml_only_source(self):
        forged = "import re\nimport yaml\nfrom pathlib import Path\n"
        self.assertEqual(_disallowed_imports(forged), set())

    def test_checker_rejects_another_third_party_import(self):
        self.assertEqual(_disallowed_imports("import yaml\nimport numpy\n"), {"numpy"})

    def test_checker_rejects_an_import_of_another_test_module(self):
        for forged in (
            "import test_structured_result_conformance\n",
            "from test_batch_stop_contract import _sections\n",
            "from tests import test_batch_stop_contract\n",
            "from . import helper\n",
        ):
            with self.subTest(source=forged):
                self.assertNotEqual(_disallowed_imports(forged), set())


if __name__ == "__main__":
    unittest.main()
