#!/usr/bin/env python3
"""Tier tool (em-workflow plugin): the deterministic tier evaluator, and the
subcommands that run the fixed-procedure parts of develop's tier
decision and tier upgrade around it (feature-docs/tier-verify-retrospect-scripts,
task0001; FR1, FR2, FR5, FR6, NFR1 to NFR4, NFR6; it replaces the evaluator's
former stand-alone script of feature-docs/tier-decision-staged-jev).

No part of this file performs model inference (NFR6), starts a process, opens
a network connection or runs git. The orchestrator makes the judgement-skill
and pre-survey calls and hands their raw output files here.

Usage (long options only, `--option value` or `--option=value`):

  tier.py request --description FILE
                  [--first-reading FILE --pre-survey FILE] [--rules PATH]
  tier.py decide --description-status N [--description-output FILE]
                 --pre-survey-status N [--pre-survey-output FILE]
                 [--final-status N --final-output FILE] [--rules PATH]
  tier.py record --feature-dir DIR [--decision FILE]
  tier.py leave-direct --feature-dir DIR
  tier.py upgrade --workflow FILE --trigger review|verify --origin-id ID
                  --recorded-at-commit SHA
  tier.py upgrade-complete --feature-dir DIR

Every success prints exactly one line holding one JSON object and exits 0.
Every failure prints nothing on stdout and exactly one line on stderr: a fixed
error code, optionally followed by a colon, a space and one option or field
name -- never an input value, an input path or file text (NFR4). An argument
error exits 2; every other failure exits 1. Nothing is written on a failure
(NFR3). Error codes: argument-error, workflow-unreadable, workflow-invalid,
tier-invalid, tier-not-upgraded, tier-not-direct, decision-invalid,
decision-not-decided, record-invalid, forbidden-content, guard-unavailable,
write-failed, rules-invalid, input-unusable and internal-error.

request: prints the request of one judgement call, built from the rule table's
`question_set` and the task description file. With the raw output files of the
first call and of the pre-survey it is the request of the final call, whose
`state` carries both objects as well. A file `decide` would not accept as
usable, and an unreadable or blank description, is `input-unusable`; a rule
table without a complete `question_set` is `rules-invalid`.

decide: from the raw output of the `description_only` judgement call, of the
pre-survey and, on the second call, of the `description_plus_code` judgement
call, it returns `outcome` (`no_work`, `need_final_call` or `decided`) with
`tier`, `decided_by`, `reason`, `jev_available`, `codex_available`, `bases`,
`pre_survey_estimate` and `decided_at`. It writes no file and exits 0 for any
content of the output files. A trailing `[exited with code N]` line of an output
file is dropped before the file is read. A judgement call is usable when its
status is 0, its output is a JSON object and its `answers` member is an object
with exactly one object member (that member is the call's score object); the
pre-survey is usable when its status is 0, its output is a JSON object holding
every field and fact field the rule table names. A usable pre-survey whose
`work_still_required` is the boolean false gives `no_work`; both first calls
usable and no final call gives `need_final_call`; anything else gives
`decided` through the evaluator below. The final call is accepted only when the
first call would have returned `need_final_call`. `observed_at` is the output
file's modification time and `decided_at` the decision time, both RFC 3339 with
the system timezone's offset.

record: returns the existing `phase-state/tier.yaml` (schema_version 1 or 2)
unchanged and writes nothing; without one, a `no_work` decision writes
nothing, and a `decided` decision (the stdout of `decide`) is written as a
schema_version 2 record after the doc-redaction check of
`hooks/doc-redaction-guard.py` (a hit gives `forbidden-content` and the field).
The existing record is opened through the feature directory's descriptor, one
component at a time and without following a symbolic link; it is the current
feature's own regular file, its `feature` names the current feature, it is read
through the common module `bounded_yaml.py` (the limits of every feature-docs
YAML read: at most 8 MiB, 64 levels and 100,000 nodes with every alias
occurrence counted; a recursive alias and a merge key are refused) and it stays
within the record's own expansion limits (nodes, string characters and nesting)
-- anything else is `record-invalid`. The text of a record about to be written
is checked by that same function before the doc-redaction check and before
anything is written; a refusal is `decision-invalid`, without a field name, and
nothing is created.

leave-direct: changes `tier` of the existing `phase-state/tier.yaml` from
`direct` to `minimal` and keeps every other member. The record is read as
`record` reads it; an absent record or another tier is `tier-not-direct`.

upgrade: from `workflow.yaml` and the trigger, it returns the ordered
write_set of a one-step tier upgrade (`minimal` to `reduced`, `reduced` to
`full`; an empty write_set for `full` or no tier) and writes nothing.
`workflow.yaml` is read through the common module; a document it refuses is
`workflow-unreadable`.

upgrade-complete: writes `phase-state/tier-upgrade.yaml` for the tier now
recorded in `workflow.yaml`, taking the one-step predecessor as `from_tier`.
`workflow.yaml` is opened through the feature directory's descriptor without
following a symbolic link and read through the common module; a link, a file of
another type, an absent file or a document the module refuses is
`workflow-unreadable`.

The common module is loaded by path from this file's own directory, at the
first read of a feature-docs YAML file and at most once per process, with
bytecode writing off for the load. When it is absent, raises on load or lacks a
name this file uses, every such read fails with its own failure code and
nothing is written: there is no fallback to another loader.

Evaluator part. The rest of this docstring describes the carried-over
evaluator: the functions and constants from `_load_rules` to `_finite_safe`
below. It turns one already-collected score object plus the two tool
availability booleans into one of the four run tiers -- `full` / `reduced` /
`minimal` / `direct` -- with zero model inference (NFR1).

Input of the evaluator's `decide(payload, rules)` function:
    {
      "jev_available": true,
      "codex_available": true,
      "final_score": {
        "probabilities": {"0": 0.09, "1": 0.90, "2": 0.01, "3": 0.00},
        "expectation_clear": 0.6,
        "confidence": 0.75
      }
    }
  `final_score` is the reading to decide from: the final call's, or the first
  call's when `codex_available` is false. It is required when `jev_available`
  is true and ignored otherwise. `expectation_clear`
  and `confidence` are recorded verbatim but never used as a threshold
  member -- the tier is decided from `probabilities` alone.

  An input carrying the legacy `readings` member (the two-reading payload
  from the predecessor feature) is rejected as invalid input: tier `full`,
  whatever else it carries. No compatibility shim is added for it.

Output of that function:
    {
      "tier": "minimal",
      "decided_by": "threshold_rows:minimal",
      "reason": "...",
      "observed": {"jev_available": true, "codex_available": true,
                   "final_score": {...}}
    }
  No non-finite value (NaN / Infinity / -Infinity) can appear anywhere in
  the bytes the subcommands write -- a downstream strict JSON parser must be
  able to decode every byte this script writes.

Decision order (IMPLEMENTATION.md SC-1):
  (0) input shape: not an object, legacy `readings` present, or a flag
      missing/non-boolean gives full as invalid input.
  (1) `jev_available` false gives full via the `jev_unusable` fallback.
  (2) `final_score.probabilities` is validated: buckets `"0"`-`"3"` all
      present and no other key, each a finite real number in [0, 1], and
      the four-bucket sum within `probability_sum_tolerance` of 1 -- a
      failure gives full with the offending bucket or the computed sum in
      the reason. The difference from 1 is compared with the tolerance on
      exact decimal values (each number taken at its shortest round-trip
      decimal text, the digits it was written with), so a difference equal
      to the tolerance passes and any larger difference fails.
  (3) `threshold_rows` are evaluated top-down; the first row whose declared
      members all match wins.

Row interpretation is data-driven: a threshold row is read for the
threshold members it declares -- not for its `id` -- and the evaluator
carries no numeric default for any of them (NFR1). A row declaring no
threshold member at all is the only unconditional fallthrough. A row
declaring at least one member always has its declared comparisons
evaluated. A row declaring a member the evaluator does not know,
a member with no numeric floor in the rule table, or a non-finite floor (NaN, +Infinity or -Infinity) on a row the
evaluator reaches, is a rule-table defect. So is a
`probability_sum_tolerance` that is missing, non-numeric, non-finite or
negative (zero is valid). Every rule-table defect gives full immediately
with a reason naming the member, rather than falling through to the next
row. A row the evaluator never reaches is never inspected.

`decided_by` vocabulary (IMPLEMENTATION.md SC-3): `threshold_rows:` followed
by the row's id when a threshold row decided the tier;
`fallback_matrix:jev_unusable` for the named fallback;
`fallback_matrix:malformed_input` for every other case (invalid input,
legacy input, rule-table defects, and failed probability validation) --
consumers rely on only the `threshold_rows:` prefix distinction and never
depend on the exact text of the malformed-input value.
The predecessor feature's two-reading disagreement fallback no longer
exists: with only one reading, there is nothing left to disagree with.

PyYAML is a runtime dependency of the em-workflow plugin (IMPLEMENTATION.md
Technology Stack), used here to parse references/tier-rules.yaml and, through
the common module, the files the subcommands read, in safe-load mode only. It
is NOT a test
dependency -- tests load this module via importlib and call its functions
directly, the same technique tests/test_check_plugin_invariants.py already
uses for check-plugin-invariants.py, rather than importing yaml themselves
(NFR7).
"""

import collections
import contextlib
import datetime
import decimal
import importlib.util
import json
import math
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

import yaml

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_RULES_PATH = SCRIPT_DIR.parent / "references" / "tier-rules.yaml"

# The tier that removes nothing -- the fail-safe default for every
# unresolved condition on the decision path (fail-safe, never fail-open).
SAFEST_TIER = "full"

# The single decided_by value used for every fallback that is NOT the
# named availability fallback below (SC-3): invalid input shape,
# legacy `readings` input, rule-table defects, and failed probability
# validation all funnel into this one value. No consumer depends on its
# exact text.
DECIDED_BY_MALFORMED = "fallback_matrix:malformed_input"
DECIDED_BY_JEV_UNUSABLE = "fallback_matrix:jev_unusable"

# Fields every threshold row carries that are NOT a threshold member -- the
# row's own bookkeeping, not something to compare an observation against.
# Any OTHER key on a row is a declared threshold member, recognized or not.
ROW_METADATA_KEYS = frozenset({"id", "order", "tier", "description"})

# The bucket keys a final score's `probabilities` map must carry -- exactly
# these four, no more, no fewer.
BUCKET_KEYS = ("0", "1", "2", "3")

# The fixed correspondence between a recognized threshold-member key (as it
# appears in a rules-table row) and the bucket(s) of `probabilities` it
# sums. This vocabulary itself is not a threshold numeric literal (NFR1) --
# it is the structural knowledge of which bucket(s) a given member name
# refers to; the FLOOR each member is compared against is always read from
# the row, never from a default supplied here.
THRESHOLD_MEMBERS = {
    "bucket3_floor": {
        "buckets": ("3",),
        "label": "probabilities['3']",
    },
    "bucket0_floor": {
        "buckets": ("0",),
        "label": "probabilities['0']",
    },
    "bucket0_1_sum_floor": {
        "buckets": ("0", "1"),
        "label": "probabilities['0']+probabilities['1']",
    },
}


def _load_rules(rules_path):
    """Parse the rule table at `rules_path`. Raises on I/O or YAML errors --
    callers are responsible for converting that into a fail-safe result."""
    with open(rules_path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _safest_result(reason, decided_by, observed):
    return {
        "tier": SAFEST_TIER,
        "decided_by": decided_by,
        "reason": reason,
        "observed": observed,
    }


def _numeric(value):
    """Return `value` if it is a real number (bool excluded, since bool is a
    subclass of int in Python and `True >= 0.80` is not a meaningful
    probability comparison), else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def _is_non_finite(number):
    """True when `number` (a real number, as `_numeric` returns it) is NaN
    or +/-Infinity. An int is always finite; testing it with math.isfinite
    would try to convert a huge one to float and raise."""
    return isinstance(number, float) and not math.isfinite(number)


# Exact decimal arithmetic for the four-bucket sum check: the widest
# precision and exponent range the decimal module offers, so adding and
# subtracting never rounds. Comparisons are exact in any context.
_EXACT_DECIMAL = decimal.Context(
    prec=decimal.MAX_PREC, Emax=decimal.MAX_EMAX, Emin=decimal.MIN_EMIN
)


def _exact_decimal(number):
    """The exact decimal value of a finite real number as it was written:
    a float is taken at its shortest round-trip decimal text (repr), an int
    as itself. Binary floating point never enters the arithmetic."""
    if isinstance(number, float):
        return decimal.Decimal(repr(number))
    return decimal.Decimal(number)


def _validate_probabilities(final_score, tolerance):
    """Validate one final score's `probabilities` map (SC-1 step 3).

    Returns (ok, values, reason). `values` is a bucket-key -> float mapping
    when `ok` is True, else None. `reason` is empty when `ok` is True."""
    if not isinstance(final_score, dict):
        return False, None, "missing or non-object 'final_score'"

    probabilities = final_score.get("probabilities")
    if not isinstance(probabilities, dict):
        return False, None, "missing or non-object 'probabilities' in final_score"

    present = set(probabilities.keys())
    missing = [key for key in BUCKET_KEYS if key not in present]
    if missing:
        return (
            False,
            None,
            f"final_score.probabilities is missing bucket '{missing[0]}'",
        )

    extra = sorted(key for key in present if key not in BUCKET_KEYS)
    if extra:
        return (
            False,
            None,
            f"final_score.probabilities has an unexpected bucket key '{extra[0]}'",
        )

    values = {}
    for bucket in BUCKET_KEYS:
        numeric = _numeric(probabilities.get(bucket))
        if numeric is None:
            return (
                False,
                None,
                f"final_score.probabilities['{bucket}'] is not a number",
            )
        value = float(numeric)
        if not math.isfinite(value) or value < 0.0 or value > 1.0:
            return (
                False,
                None,
                f"final_score.probabilities['{bucket}']={value!r} is non-finite "
                "or outside the closed unit interval [0, 1]",
            )
        values[bucket] = value

    if tolerance is None:
        return (
            False,
            None,
            "rule table is missing a numeric 'probability_sum_tolerance'",
        )

    if _is_non_finite(tolerance) or tolerance < 0:
        return (
            False,
            None,
            "rule table 'probability_sum_tolerance' is non-finite or "
            f"negative ({tolerance!r})",
        )

    total = decimal.Decimal(0)
    for bucket in BUCKET_KEYS:
        total = _EXACT_DECIMAL.add(total, _exact_decimal(values[bucket]))
    diff = _EXACT_DECIMAL.abs(_EXACT_DECIMAL.subtract(total, 1))
    if diff > _exact_decimal(tolerance):
        return (
            False,
            None,
            f"final_score.probabilities sum to {format(total, 'f')}, which "
            "differs from 1 by more than the rule table's "
            f"probability_sum_tolerance ({tolerance})",
        )

    return True, values, ""


def evaluate_row(row, values):
    """Evaluate one threshold row against already-validated bucket
    `values`, purely from the threshold members the row itself declares.

    Returns one of:
      ("match", reason)   -- the row's tier is the decision.
      ("no_match", None)  -- continue to the next row.
      ("defect", reason)  -- the row declares a member the evaluator does
                             not know, or one with no numeric floor, or a non-finite floor, in the rule
                             table; the caller must stop and return
                             SAFEST_TIER immediately, naming the member,
                             rather than falling through.
    """
    declared_keys = [key for key in row if key not in ROW_METADATA_KEYS]
    if not declared_keys:
        # The only row shape that may be returned without a comparison.
        return ("match", "unconditional row: no threshold member declared")

    comparisons = []
    for member_key in declared_keys:
        spec = THRESHOLD_MEMBERS.get(member_key)
        if spec is None:
            # An unrecognized (e.g. renamed) threshold member. A later row
            # may remove more than this one, so falling through would be
            # fail-open.
            return (
                "defect",
                f"threshold row {row.get('id', '?')!r} declares an unknown "
                f"member {member_key!r}",
            )

        floor = _numeric(row.get(member_key))
        if floor is None:
            row_id = row.get("id", "?")
            return (
                "defect",
                f"threshold row {row_id!r} is missing a numeric value for "
                f"{member_key!r}",
            )
        if _is_non_finite(floor):
            row_id = row.get("id", "?")
            return (
                "defect",
                f"threshold row {row_id!r} has a non-finite value for "
                f"{member_key!r}",
            )

        value = sum(values[bucket] for bucket in spec["buckets"])
        comparisons.append((spec["label"], value, floor))
        if value < floor:
            return ("no_match", None)

    reason = " and ".join(
        f"{label}={value} >= {floor}" for label, value, floor in comparisons
    )
    return ("match", reason)


def evaluate_thresholds(rules, values):
    """Evaluate `threshold_rows` from `rules` against validated bucket
    `values`, in file order; the first row whose declared members all
    match wins.

    Returns (tier, row_id, reason, ok). `ok` is False when the rule table
    itself is defective (an unknown member, a member with no floor, a matched row
    with no usable `id`, no threshold_rows to evaluate at all, or no row
    matched and no fallthrough row exists) -- `tier` and `row_id` are then
    None and `reason` names the defect. `row_id` is the matched row's `id`
    (the vocabulary `decided_by` is built from); `tier` is the matched
    row's `tier` value, falling back to its `id` when `tier` is absent --
    the two may legitimately differ (a row's `id` need not equal its
    `tier`).
    """
    threshold_rows = rules.get("threshold_rows") if isinstance(rules, dict) else None
    if not isinstance(threshold_rows, list) or not threshold_rows:
        return (None, None, "rule table has no threshold_rows to evaluate", False)

    for row in threshold_rows:
        if not isinstance(row, dict):
            continue
        outcome, reason = evaluate_row(row, values)
        if outcome == "defect":
            return (None, None, reason, False)
        if outcome == "match":
            row_id = row.get("id")
            tier = row.get("tier", row_id)
            if not isinstance(tier, str) or not tier:
                return (
                    None,
                    None,
                    f"threshold row {row_id!r} declares no usable tier",
                    False,
                )
            if not isinstance(row_id, str) or not row_id:
                return (
                    None,
                    None,
                    f"threshold row (tier={tier!r}) declares no usable 'id'",
                    False,
                )
            return (tier, row_id, reason, True)
        # "no_match": fall through to the next row.

    return (
        None,
        None,
        "no threshold row matched and no fallthrough row exists",
        False,
    )


def _build_observed(jev_available, codex_available, final_score):
    return {
        "jev_available": jev_available,
        "codex_available": codex_available,
        "final_score": final_score,
    }


def decide(payload, rules):
    """Pure decision function: one input mapping + the parsed rule table in,
    one output mapping out. Never raises for a malformed/incomplete
    `payload` -- always resolves to a result mapping."""
    if not isinstance(payload, dict):
        return _safest_result(
            "input was not a JSON object", DECIDED_BY_MALFORMED, payload
        )

    if "readings" in payload:
        # D4: the legacy two-reading payload is rejected, not translated.
        return _safest_result(
            "legacy 'readings' input (two-reading payload) is not accepted; "
            "provide a single 'final_score' instead",
            DECIDED_BY_MALFORMED,
            payload,
        )

    jev_available = payload.get("jev_available")
    if not isinstance(jev_available, bool):
        return _safest_result(
            "missing or non-boolean 'jev_available'",
            DECIDED_BY_MALFORMED,
            payload,
        )

    codex_available = payload.get("codex_available")
    if not isinstance(codex_available, bool):
        return _safest_result(
            "missing or non-boolean 'codex_available'",
            DECIDED_BY_MALFORMED,
            payload,
        )

    final_score = payload.get("final_score")
    observed = _build_observed(jev_available, codex_available, final_score)

    if not jev_available:
        return _safest_result(
            "judgement skill unusable (non-zero Jev exit status or "
            "explicitly reported unavailable)",
            DECIDED_BY_JEV_UNUSABLE,
            observed,
        )

    tolerance = None
    if isinstance(rules, dict):
        tolerance = _numeric(rules.get("probability_sum_tolerance"))

    ok, values, reason = _validate_probabilities(final_score, tolerance)
    if not ok:
        return _safest_result(reason, DECIDED_BY_MALFORMED, observed)

    tier, row_id, row_reason, row_ok = evaluate_thresholds(rules, values)
    if not row_ok:
        return _safest_result(row_reason, DECIDED_BY_MALFORMED, observed)

    return {
        "tier": tier,
        "decided_by": f"threshold_rows:{row_id}",
        "reason": row_reason,
        "observed": observed,
    }


def _finite_safe(value):
    """Recursively replace non-finite floats (NaN / Infinity / -Infinity)
    with their string representation, so the JSON encoding of `value` never
    carries a bare non-finite token -- a downstream strict JSON parser must
    be able to decode every byte this script writes."""
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    if isinstance(value, dict):
        return {key: _finite_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_finite_safe(item) for item in value]
    return value


# ---------------------------------------------------------------------------
# Subcommand part: argument handling, the four subcommands and the failure
# surface (IMPLEMENTATION.md SC-1 to SC-4, SC-7 to SC-9). Everything above
# this banner is the evaluator part.
# ---------------------------------------------------------------------------

EXIT_FAILURE = 1
EXIT_ARGUMENT = 2

ERR_ARGUMENT = "argument-error"
ERR_WORKFLOW_UNREADABLE = "workflow-unreadable"
ERR_WORKFLOW_INVALID = "workflow-invalid"
ERR_TIER_INVALID = "tier-invalid"
ERR_TIER_NOT_UPGRADED = "tier-not-upgraded"
ERR_TIER_NOT_DIRECT = "tier-not-direct"
ERR_DECISION_INVALID = "decision-invalid"
ERR_DECISION_NOT_DECIDED = "decision-not-decided"
ERR_RECORD_INVALID = "record-invalid"
ERR_FORBIDDEN_CONTENT = "forbidden-content"
ERR_GUARD_UNAVAILABLE = "guard-unavailable"
ERR_WRITE_FAILED = "write-failed"
ERR_RULES_INVALID = "rules-invalid"
ERR_INPUT_UNUSABLE = "input-unusable"
ERR_INTERNAL = "internal-error"

# The tiers `workflow.yaml` can be upgraded between.
TIERS = ("minimal", "reduced", "full")
TIER_DIRECT = "direct"
# The tiers a decision and a tier record can hold.
RECORD_TIERS = (TIER_DIRECT,) + TIERS
# The tier an upgrade leads to, by the current tier; `full` has none.
UPGRADE_TARGET = {"minimal": "reduced", "reduced": "full"}
# The tier an upgrade came from, by the tier it ended in.
UPGRADE_SOURCE = {"reduced": "minimal", "full": "reduced"}
BASES = ("description_only", "description_plus_code")
TRIGGERS = ("review", "verify")
UPGRADE_REASONS = {
    "review": "Tier upgrade triggered by a critical finding in the review step.",
    "verify": "Tier upgrade triggered by a failed verify step.",
}

OUTCOME_NO_WORK = "no_work"
OUTCOME_NEED_FINAL_CALL = "need_final_call"
OUTCOME_DECIDED = "decided"

THRESHOLD_DECIDED_BY_PREFIX = "threshold_rows:"
PHASE_STATE_DIR = "phase-state"
TIER_RECORD_NAME = "tier.yaml"
SPEC_CHANGE_FILE = os.path.join(PHASE_STATE_DIR, "rework.yaml")
TIER_RECORD_FILE = os.path.join(PHASE_STATE_DIR, TIER_RECORD_NAME)
UPGRADE_RECORD_FILE = os.path.join(PHASE_STATE_DIR, "tier-upgrade.yaml")
WORKFLOW_FILE = "workflow.yaml"

# Expansion limits of an existing tier record (SC-2). The record is walked once
# with every reference to a shared (aliased) value counted as a separate
# occurrence; the walk stops at the first limit exceeded. A node is each
# mapping, list and scalar, a mapping key included; the characters are summed
# over every string, keys included; the root mapping is the first level of
# nesting and each nested mapping or list adds one.
RECORD_MAX_NODES = 10000
RECORD_MAX_CHARACTERS = 1000000
RECORD_MAX_DEPTH = 32

STATUS_RE = re.compile(r"[0-9]+")
ID_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
COMMIT_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
HARNESS_EXIT_LINE_RE = re.compile(r"\[exited with code [0-9]+\]")

# Wide enough that no emitted YAML scalar is folded over several lines.
YAML_WIDTH = 1 << 30

Call = collections.namedtuple("Call", "usable score observed_at")
Survey = collections.namedtuple("Survey", "usable estimate")


class Failure(Exception):
    """A failure with a fixed code and, at most, one option or field name.
    The name is always a constant of this file, never input text."""

    def __init__(self, code, name=None):
        super().__init__(code)
        self.code = code
        self.name = name
        self.exit_status = EXIT_ARGUMENT if code == ERR_ARGUMENT else EXIT_FAILURE


def parse_arguments(argv, required, optional=()):
    """Long options only, each at most once, as `--name value` or
    `--name=value`. Returns {name: value}, the name without its dashes.
    Nothing typed on the command line is ever echoed: an unknown option or a
    positional argument is a bare argument error."""
    known = set(required) | set(optional)
    values = {}
    index = 0
    while index < len(argv):
        token = argv[index]
        if not token.startswith("--"):
            raise Failure(ERR_ARGUMENT)
        name, equals, inline = token[2:].partition("=")
        if name not in known:
            raise Failure(ERR_ARGUMENT)
        option = "--" + name
        if name in values:
            raise Failure(ERR_ARGUMENT, option)
        if equals:
            values[name] = inline
            index += 1
        else:
            if index + 1 >= len(argv):
                raise Failure(ERR_ARGUMENT, option)
            values[name] = argv[index + 1]
            index += 2
    for name in required:
        if name not in values:
            raise Failure(ERR_ARGUMENT, "--" + name)
    return values


def _timestamp(epoch=None):
    """RFC 3339 with the offset of the system timezone; the current time
    when `epoch` is not given."""
    zone = datetime.timezone.utc
    if epoch is None:
        moment = datetime.datetime.now(zone)
    else:
        moment = datetime.datetime.fromtimestamp(epoch, zone)
    return moment.astimezone().isoformat(timespec="seconds")


def _json_default(value):
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    raise TypeError("not JSON serializable")


def _render(result):
    """One line of strict JSON: no non-finite token can reach it."""
    return json.dumps(_finite_safe(result), allow_nan=False, default=_json_default)


class _NoAliasDumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def _dump_yaml(mapping):
    return yaml.dump(
        mapping,
        Dumper=_NoAliasDumper,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=YAML_WIDTH,
    )


def _default_file_mode():
    umask = os.umask(0)
    os.umask(umask)
    return 0o666 & ~umask


def _write_atomic(path, text):
    """Write `text` to `path` through a temporary file of the same directory
    renamed over the target; the temporary file is removed on failure."""
    # The target's directory (phase-state) is opened without following a
    # symbolic link, and the temporary file is created and renamed relative to
    # that directory descriptor, so a link cannot redirect the write.
    directory = os.path.dirname(path)
    parent, name = os.path.split(directory)
    leaf = os.path.basename(path)
    temporary = None
    parent_fd = None
    dir_fd = None
    try:
        os.makedirs(parent, exist_ok=True)
        parent_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.mkdir(name, dir_fd=parent_fd)
        except FileExistsError:
            pass
        dir_fd = os.open(
            name,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
            dir_fd=parent_fd,
        )
        temporary = ".tier-" + os.urandom(8).hex() + ".tmp"
        handle = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=dir_fd,
        )
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.chmod(temporary, _default_file_mode(), dir_fd=dir_fd)
        os.replace(temporary, leaf, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    except OSError:
        if temporary is not None and dir_fd is not None:
            try:
                os.unlink(temporary, dir_fd=dir_fd)
            except OSError:
                pass
        raise Failure(ERR_WRITE_FAILED)
    finally:
        for descriptor in (dir_fd, parent_fd):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass


def _feature_directory(value):
    """(absolute directory, feature name = its last segment)."""
    if not value:
        raise Failure(ERR_ARGUMENT, "--feature-dir")
    directory = os.path.abspath(value)
    feature = os.path.basename(directory)
    if not feature:
        raise Failure(ERR_ARGUMENT, "--feature-dir")
    # A feature directory reached through a symbolic link (itself or any
    # parent) could redirect the workflow.yaml read and the phase-state write
    # to another feature's directory; refuse it.
    if os.path.realpath(directory) != directory:
        raise Failure(ERR_ARGUMENT, "--feature-dir")
    return directory, feature


# --- the common YAML module (yaml-load-expansion-limits) ----------------------

BOUNDED_YAML_FILE = "bounded_yaml.py"
# What this file uses of the common module; one missing is an unusable module.
BOUNDED_YAML_NAMES = (
    "MAX_BYTES",
    "MAX_DEPTH",
    "MAX_NODES",
    "BoundedYamlError",
    "read_limited",
    "compose_limited",
    "load_limited",
)
# The outcome of the one load of the common module: [] before it, then [module]
# or [None] when it could not be used.
_bounded_yaml_slot = []


def _load_bounded_yaml():
    """The common module, loaded by path from this file's own directory and
    from nowhere else; bytecode writing is off for the load only. None when it
    is absent, raises on load or lacks a name of BOUNDED_YAML_NAMES."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(
            "bounded_yaml", SCRIPT_DIR / BOUNDED_YAML_FILE
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not all(hasattr(module, name) for name in BOUNDED_YAML_NAMES):
            return None
        return module
    except (Exception, SystemExit):
        return None
    finally:
        sys.dont_write_bytecode = saved


def _bounded_yaml(code):
    """The common module, loaded on first use; an unusable module is the
    failure `code`."""
    if not _bounded_yaml_slot:
        _bounded_yaml_slot.append(_load_bounded_yaml())
    if _bounded_yaml_slot[0] is None:
        raise Failure(code)
    return _bounded_yaml_slot[0]


def _read_limited(stream, code):
    """The bytes of an open binary stream, at most the common byte limit; a
    refusal or a read failure is the failure `code`."""
    module = _bounded_yaml(code)
    try:
        return module.read_limited(stream)
    except (Exception, SystemExit):
        raise Failure(code)


def _load_limited(source, code):
    """The object of the single YAML document in `source` (bytes or text)
    after every check of the common module; a refusal is the failure `code`
    and nothing is constructed from a refused document."""
    module = _bounded_yaml(code)
    try:
        return module.load_limited(source)
    except (Exception, SystemExit):
        raise Failure(code)


def _load_yaml_mapping(path, code):
    """The mapping a YAML file holds, read through the common module; any
    failure is the given code."""
    try:
        stream = open(path, "rb")
    except OSError:
        raise Failure(code)
    with stream:
        raw = _read_limited(stream, code)
    loaded = _load_limited(raw, code)
    if not isinstance(loaded, dict):
        raise Failure(code)
    return loaded


# --- feature files read without following a link (SC-11) --------------------


def _open_component(stack, name, parent_fd=None, directory=False):
    """A descriptor for `name` (relative to the directory descriptor
    `parent_fd`, or a path when there is none), opened once without following
    a symbolic link and without blocking on a named pipe; it is closed with
    `stack`. None when `name` is absent. Any other open failure (a link, a file
    of another type where a directory is required) is an OSError. When a
    regular file is wanted (`directory` false) the descriptor's own status is
    checked before it is returned, so the type is that of the file actually
    opened and a named pipe is never read."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    if directory:
        flags |= os.O_DIRECTORY
    try:
        descriptor = os.open(name, flags, dir_fd=parent_fd)
    except FileNotFoundError:
        return None
    stack.callback(os.close, descriptor)
    if not directory and not stat.S_ISREG(os.fstat(descriptor).st_mode):
        raise OSError("not a regular file")
    return descriptor


def _read_descriptor(descriptor, code):
    """The bytes of an open regular file, read from the descriptor through the
    common byte limit; any failure is the given code."""
    try:
        stream = os.fdopen(descriptor, "rb", closefd=False)
    except OSError:
        raise Failure(code)
    with stream:
        return _read_limited(stream, code)


def _load_yaml_document(descriptor, code):
    """The YAML document of an open regular file, read from the descriptor
    through the common module; any failure is the given code."""
    return _load_limited(_read_descriptor(descriptor, code), code)


# --- decide -----------------------------------------------------------------


def _status_is_zero(text, option):
    """Whether a non-negative decimal integer given as text is zero."""
    if not STATUS_RE.fullmatch(text):
        raise Failure(ERR_ARGUMENT, option)
    return not text.strip("0")


def _drop_harness_line(text):
    """`text` without its last non-empty line when that line is the harness's
    `[exited with code N]` line."""
    body = text.rstrip()
    cut = body.rfind("\n") + 1
    if HARNESS_EXIT_LINE_RE.fullmatch(body[cut:].strip()):
        return body[:cut]
    return text


def _read_output(status_is_zero, path):
    """(trimmed text, modification time) of a call's output file; (None, None)
    when the call's status is non-zero, no file is given or it cannot be read
    as text."""
    if not status_is_zero or path is None:
        return None, None
    try:
        with open(path, "rb") as stream:
            raw = stream.read()
            modified = os.fstat(stream.fileno()).st_mtime
        return _drop_harness_line(raw.decode("utf-8")), modified
    except (OSError, ValueError):
        return None, None


def _parse_object(text):
    if text is None:
        return None
    try:
        parsed = json.loads(text)
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


def _read_judgement(status_is_zero, path):
    """The judgement call's usability, score object and observation time."""
    text, modified = _read_output(status_is_zero, path)
    parsed = _parse_object(text)
    answers = parsed.get("answers") if parsed is not None else None
    if not isinstance(answers, dict) or len(answers) != 1:
        return Call(False, None, None)
    (score,) = answers.values()
    if not isinstance(score, dict):
        return Call(False, None, None)
    return Call(True, score, _timestamp(modified))


def _pre_survey_names(rules):
    """The field and fact-field names the rule table requires of a pre-survey
    object; None when the table does not name them."""
    schema = rules.get("codex_output_schema") if isinstance(rules, dict) else None
    if not isinstance(schema, dict):
        return None
    fields = schema.get("fields")
    fact_fields = schema.get("fact_fields")
    if not isinstance(fields, list) or not isinstance(fact_fields, dict):
        return None
    names = list(fields) + list(fact_fields)
    if not names or not all(isinstance(name, str) for name in names):
        return None
    return names


def _read_pre_survey(status_is_zero, path, rules):
    names = _pre_survey_names(rules)
    text, _ = _read_output(status_is_zero, path)
    parsed = _parse_object(text)
    if names is None or parsed is None or not all(name in parsed for name in names):
        return Survey(False, None)
    return Survey(True, parsed)


def _question(rules):
    """The model name and the one question of the rule table's
    `question_set`."""
    question_set = rules.get("question_set") if isinstance(rules, dict) else None
    if not isinstance(question_set, dict):
        raise Failure(ERR_RULES_INVALID)
    descriptions = question_set.get("bucket_descriptions")
    if not isinstance(descriptions, dict):
        raise Failure(ERR_RULES_INVALID)
    model = question_set.get("model")
    instructions = question_set.get("instructions")
    criteria = [descriptions.get(bucket) for bucket in ("0", "1", "2", "3")]
    if not all(
        isinstance(text, str) and text.strip()
        for text in (model, instructions, *criteria)
    ):
        raise Failure(ERR_RULES_INVALID)
    return model, {
        "type": "score",
        "instructions": instructions,
        "criteria": criteria,
    }


def _read_description(path):
    try:
        with open(path, "rb") as stream:
            text = stream.read().decode("utf-8")
    except (OSError, ValueError):
        text = ""
    if not text.strip():
        raise Failure(ERR_INPUT_UNUSABLE, "--description")
    return text


def command_request(argv):
    options = parse_arguments(
        argv,
        required=("description",),
        optional=("first-reading", "pre-survey", "rules"),
    )
    final_names = ("first-reading", "pre-survey")
    final = any(name in options for name in final_names)
    if final:
        for name in final_names:
            if name not in options:
                raise Failure(ERR_ARGUMENT, "--" + name)
    try:
        rules = _load_rules(options.get("rules", str(DEFAULT_RULES_PATH)))
    except Exception:
        raise Failure(ERR_RULES_INVALID) from None
    model, question = _question(rules)
    state = {"task_description": _read_description(options["description"])}
    if final:
        if not _read_judgement(True, options["first-reading"]).usable:
            raise Failure(ERR_INPUT_UNUSABLE, "--first-reading")
        pre_survey = _read_pre_survey(True, options["pre-survey"], rules)
        if not pre_survey.usable:
            raise Failure(ERR_INPUT_UNUSABLE, "--pre-survey")
        text, _ = _read_output(True, options["first-reading"])
        state["first_reading"] = _parse_object(text)
        state["code_survey"] = pre_survey.estimate
    return {"model": model, "state": state, "questions": {"change_size": question}}


def _basis_entries(calls):
    return [
        {"basis": basis, "score": call.score, "observed_at": call.observed_at}
        for basis, call in zip(BASES, calls)
        if call is not None and call.usable
    ]


def command_decide(argv):
    options = parse_arguments(
        argv,
        required=("description-status", "pre-survey-status"),
        optional=(
            "description-output",
            "pre-survey-output",
            "final-status",
            "final-output",
            "rules",
        ),
    )
    description_zero = _status_is_zero(
        options["description-status"], "--description-status"
    )
    pre_survey_zero = _status_is_zero(
        options["pre-survey-status"], "--pre-survey-status"
    )
    final_given = "final-status" in options or "final-output" in options
    final_zero = False
    if final_given:
        for name in ("final-status", "final-output"):
            if name not in options:
                raise Failure(ERR_ARGUMENT, "--" + name)
        final_zero = _status_is_zero(options["final-status"], "--final-status")

    rules_path = options.get("rules", str(DEFAULT_RULES_PATH))
    try:
        rules = _load_rules(rules_path)
        rules_loaded = True
    except Exception:
        rules = None
        rules_loaded = False

    description = _read_judgement(description_zero, options.get("description-output"))
    pre_survey = _read_pre_survey(
        pre_survey_zero, options.get("pre-survey-output"), rules
    )
    no_work = pre_survey.usable and pre_survey.estimate.get("work_still_required") is False
    first_calls_usable = description.usable and pre_survey.usable

    final = None
    if final_given:
        if no_work or not first_calls_usable:
            raise Failure(ERR_ARGUMENT, "--final-status")
        final = _read_judgement(final_zero, options.get("final-output"))

    jev_available = description.usable and (final is None or final.usable)
    result = {
        "outcome": OUTCOME_DECIDED,
        "tier": None,
        "decided_by": None,
        "reason": None,
        "jev_available": jev_available,
        "codex_available": pre_survey.usable,
        "bases": _basis_entries((description, final)),
        "pre_survey_estimate": pre_survey.estimate,
        "decided_at": None,
    }
    if no_work:
        result["outcome"] = OUTCOME_NO_WORK
        return result
    if first_calls_usable and final is None:
        result["outcome"] = OUTCOME_NEED_FINAL_CALL
        return result

    # Without a usable pre-survey there is no final call: the first reading
    # is the one the threshold rows are evaluated on.
    reading = final if pre_survey.usable else description
    final_score = reading.score if reading is not None and reading.usable else None
    payload = {
        "jev_available": jev_available,
        "codex_available": pre_survey.usable,
        "final_score": final_score,
    }
    if not rules_loaded:
        decision = _safest_result(
            "could not load the rule table",
            DECIDED_BY_MALFORMED,
            _build_observed(jev_available, pre_survey.usable, final_score),
        )
    else:
        try:
            decision = decide(payload, rules)
        except Exception:
            decision = _safest_result(
                "unexpected error while deciding", DECIDED_BY_MALFORMED, None
            )
    for name in ("tier", "decided_by", "reason"):
        result[name] = decision[name]
    result["decided_at"] = _timestamp()
    return result


# --- record -----------------------------------------------------------------


# Marks the end of a container in the walk of `_check_record_limits`.
_LEAVE = object()


def _check_record_limits(record, code):
    """Walk the loaded record once and refuse it as soon as a limit is
    exceeded: RECORD_MAX_NODES nodes, RECORD_MAX_CHARACTERS string characters
    and RECORD_MAX_DEPTH levels. Every reference to a shared value is counted
    as a separate occurrence, so a record that expands far beyond its size is
    refused before anything is rendered from it. A container that holds itself
    again on the current path (a recursive alias) is refused. A refusal is the
    failure `code`."""
    nodes = 0
    characters = 0
    on_path = set()
    pending = [(record, 1)]
    while pending:
        value, depth = pending.pop()
        if value is _LEAVE:
            # The container left; `depth` carries its identity in this entry.
            on_path.discard(depth)
            continue
        nodes += 1
        if nodes > RECORD_MAX_NODES:
            raise Failure(code)
        if isinstance(value, (str, bytes)):
            characters += len(value)
            if characters > RECORD_MAX_CHARACTERS:
                raise Failure(code)
        elif isinstance(value, (dict, list, tuple, set, frozenset)):
            if depth > RECORD_MAX_DEPTH or id(value) in on_path:
                raise Failure(code)
            if isinstance(value, dict):
                children = [item for pair in value.items() for item in pair]
            else:
                children = list(value)
            if nodes + len(children) > RECORD_MAX_NODES:
                raise Failure(code)
            on_path.add(id(value))
            pending.append((_LEAVE, id(value)))
            pending.extend((child, depth + 1) for child in reversed(children))


def _checked_record(source, feature, code):
    """The tier record in `source` (bytes or text), after every check a record
    passes: the common module's limits and checks, the record's own expansion
    limits, a schema_version 1 or 2 mapping with a known tier, a `feature` that
    is the current feature's name, and a form `_render` accepts. Any refusal is
    the failure `code`, without a name. The one function of both the read of an
    existing record and the check of the text about to be written."""
    record = _load_limited(source, code)
    _check_record_limits(record, code)
    if not isinstance(record, dict):
        raise Failure(code)
    version = record.get("schema_version")
    tier = record.get("tier")
    if type(version) is not int or version not in (1, 2):
        raise Failure(code)
    if not isinstance(tier, str) or tier not in RECORD_TIERS:
        raise Failure(code)
    recorded_feature = record.get("feature")
    if not isinstance(recorded_feature, str) or recorded_feature != feature:
        raise Failure(code)
    try:
        _render(record)
    except (TypeError, ValueError, RecursionError):
        raise Failure(code)
    return record


def _read_existing_record(directory, feature):
    """The existing tier record of the feature directory, unchanged, or None
    when there is none (no feature directory, no `phase-state`, or no
    `tier.yaml` in a real `phase-state`). The record is reached by opening the
    feature directory, then `phase-state`, then `tier.yaml`, each relative to
    its parent's descriptor and without following a link. A `phase-state` or
    `tier.yaml` that is a link or of another type, or a record `_checked_record`
    refuses (outside the common or the record limits, not a schema_version 1
    or 2 mapping with a known tier, or whose `feature` is not the current
    feature's name), is an invalid record."""
    with contextlib.ExitStack() as stack:
        try:
            try:
                feature_fd = _open_component(stack, directory, directory=True)
            except NotADirectoryError:
                feature_fd = None
            if feature_fd is None:
                return None
            phase_fd = _open_component(
                stack, PHASE_STATE_DIR, feature_fd, directory=True
            )
            if phase_fd is None:
                return None
            record_fd = _open_component(stack, TIER_RECORD_NAME, phase_fd)
            if record_fd is None:
                return None
        except OSError:
            raise Failure(ERR_RECORD_INVALID)
        raw = _read_descriptor(record_fd, ERR_RECORD_INVALID)
    return _checked_record(raw, feature, ERR_RECORD_INVALID)


def _read_decision(path):
    try:
        with open(path, encoding="utf-8") as stream:
            decision = json.load(stream)
    except Exception:
        raise Failure(ERR_DECISION_INVALID, "--decision")
    if not isinstance(decision, dict):
        raise Failure(ERR_DECISION_INVALID, "--decision")
    return decision


def _require(decision, name, accepted):
    if name not in decision or not accepted(decision[name]):
        raise Failure(ERR_DECISION_INVALID, name)
    return decision[name]


def _is_basis_entry(entry):
    return (
        isinstance(entry, dict)
        and entry.get("basis") in BASES
        and isinstance(entry.get("score"), dict)
        and isinstance(entry.get("observed_at"), str)
    )


def _validate_decided(decision):
    """The members of a `decided` decision, after the SC-1 shape check."""
    tier = _require(decision, "tier", lambda v: isinstance(v, str) and v in RECORD_TIERS)
    decided_by = _require(decision, "decided_by", lambda v: isinstance(v, str) and v)
    reason = _require(decision, "reason", lambda v: isinstance(v, str))
    bases = _require(
        decision,
        "bases",
        lambda v: isinstance(v, list) and all(_is_basis_entry(e) for e in v),
    )
    estimate = _require(
        decision, "pre_survey_estimate", lambda v: v is None or isinstance(v, dict)
    )
    decided_at = _require(decision, "decided_at", lambda v: isinstance(v, str))
    return tier, decided_by, reason, bases, estimate, decided_at


def _load_guard():
    """The doc-redaction guard, loaded by path from the plugin's hooks
    directory beside this file's own directory and from nowhere else;
    bytecode writing is off for the load only. None when it cannot be loaded."""
    path = SCRIPT_DIR.parent / "hooks" / "doc-redaction-guard.py"
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("doc_redaction_guard", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module if callable(getattr(module, "findings", None)) else None
    except (Exception, SystemExit):
        return None
    finally:
        sys.dont_write_bytecode = saved


def _refuse_forbidden_content(checks):
    """Run the guard's detection over each (field name, text); the first hit
    is `forbidden-content` with that field name. A guard that cannot be loaded
    or run refuses too (fail closed)."""
    guard = _load_guard()
    if guard is None:
        raise Failure(ERR_GUARD_UNAVAILABLE)
    for name, text in checks:
        try:
            found = guard.findings(text)
        except Exception:
            raise Failure(ERR_GUARD_UNAVAILABLE)
        if found:
            raise Failure(ERR_FORBIDDEN_CONTENT, name)


def command_record(argv):
    options = parse_arguments(argv, required=("feature-dir",), optional=("decision",))
    directory, feature = _feature_directory(options["feature-dir"])
    target = os.path.join(directory, TIER_RECORD_FILE)
    nothing = {"written": False, "tier": None, "record": None}

    record = _read_existing_record(directory, feature)
    if record is not None:
        return {"written": False, "tier": record["tier"], "record": record}
    if "decision" not in options:
        return nothing

    decision = _read_decision(options["decision"])
    outcome = _require(
        decision,
        "outcome",
        lambda v: v in (OUTCOME_NO_WORK, OUTCOME_NEED_FINAL_CALL, OUTCOME_DECIDED),
    )
    if outcome == OUTCOME_NO_WORK:
        return nothing
    if outcome == OUTCOME_NEED_FINAL_CALL:
        raise Failure(ERR_DECISION_NOT_DECIDED)
    tier, decided_by, reason, bases, estimate, decided_at = _validate_decided(decision)

    record = {"schema_version": 2, "feature": feature, "tier": tier, "bases": bases}
    if estimate is not None:
        record["pre_survey_estimate"] = estimate
    record["decided_at"] = decided_at
    if not decided_by.startswith(THRESHOLD_DECIDED_BY_PREFIX):
        record["fallback_reason"] = f"{decided_by}: {reason}"

    text = _dump_yaml(record)
    # The text about to be written must read back through the very function the
    # next call reads it with: nothing is written that a later read would
    # refuse.
    read_back = _checked_record(text, feature, ERR_DECISION_INVALID)
    if read_back != record or _dump_yaml(read_back) != text:
        raise Failure(ERR_DECISION_INVALID)
    checks =[(key, _dump_yaml({key: value})) for key, value in record.items()]
    if "fallback_reason" not in record:
        checks.append(("reason", reason))
    checks.append(("record", text))
    _refuse_forbidden_content(checks)

    _write_atomic(target, text)
    return {"written": True, "tier": tier, "record": record}


# --- leave-direct -----------------------------------------------------------


def command_leave_direct(argv):
    options = parse_arguments(argv, required=("feature-dir",))
    directory, feature = _feature_directory(options["feature-dir"])
    record = _read_existing_record(directory, feature)
    if record is None or record["tier"] != TIER_DIRECT:
        raise Failure(ERR_TIER_NOT_DIRECT)
    record["tier"] = "minimal"
    _write_atomic(os.path.join(directory, TIER_RECORD_FILE), _dump_yaml(record))
    return {"written": True, "tier": record["tier"], "record": record}


# --- upgrade ----------------------------------------------------------------


def _read_workflow(path):
    return _load_yaml_mapping(path, ERR_WORKFLOW_UNREADABLE)


def _workflow_steps(workflow, step_ids):
    """The `workflow` entries of the given ids, by id; a missing entry is a
    workflow-invalid failure naming that step."""
    entries = workflow.get("workflow")
    if not isinstance(entries, list):
        raise Failure(ERR_WORKFLOW_INVALID, "workflow")
    by_id = {}
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("id"), str):
            by_id.setdefault(entry["id"], entry)
    for step_id in step_ids:
        if step_id not in by_id:
            raise Failure(ERR_WORKFLOW_INVALID, step_id)
    return by_id


def _status_entry(step_id, status):
    return {"key": f"workflow.{step_id}.status", "value": status}


def command_upgrade(argv):
    options = parse_arguments(
        argv,
        required=("workflow", "trigger", "origin-id", "recorded-at-commit"),
    )
    trigger = options["trigger"]
    if trigger not in TRIGGERS:
        raise Failure(ERR_ARGUMENT, "--trigger")
    if not ID_TOKEN_RE.fullmatch(options["origin-id"]):
        raise Failure(ERR_ARGUMENT, "--origin-id")
    if not COMMIT_RE.fullmatch(options["recorded-at-commit"]):
        raise Failure(ERR_ARGUMENT, "--recorded-at-commit")

    workflow = _read_workflow(options["workflow"])
    if "tier" not in workflow:
        return {"from_tier": None, "to_tier": None, "write_set": []}
    from_tier = workflow["tier"]
    if not isinstance(from_tier, str) or from_tier not in TIERS:
        raise Failure(ERR_TIER_INVALID)
    to_tier = UPGRADE_TARGET.get(from_tier)
    if to_tier is None:
        return {"from_tier": from_tier, "to_tier": None, "write_set": []}

    if from_tier == "minimal":
        steps = _workflow_steps(workflow, ("create-spec", "create-plan"))
        status_entries = [
            _status_entry("create-spec", "needs_update"),
            _status_entry("create-plan", "needs_update"),
        ]
    else:
        steps = _workflow_steps(workflow, ("create-spec", "design", "create-plan"))
        status_entries = [_status_entry("create-spec", "needs_update")]
        if steps["design"].get("status") == "skipped":
            status_entries.append(_status_entry("design", "pending"))
        status_entries.append(_status_entry("create-plan", "needs_update"))

    spec_change = {
        "reason": UPGRADE_REASONS[trigger],
        "origin_kind": trigger,
        "origin_id": options["origin-id"],
        "recorded_at_commit": options["recorded-at-commit"],
        "consumed": False,
        "replan_authorized": True,
    }
    write_set = [
        {
            "file": SPEC_CHANGE_FILE,
            "entries": [{"key": "spec_change", "value": spec_change}],
        },
        {
            "file": WORKFLOW_FILE,
            "entries": [{"key": "tier", "value": to_tier}] + status_entries,
        },
    ]
    return {"from_tier": from_tier, "to_tier": to_tier, "write_set": write_set}


# --- upgrade-complete -------------------------------------------------------


def _read_feature_workflow(directory):
    """The mapping of the feature directory's own `workflow.yaml`, opened
    through the directory's descriptor without following a link. An absent
    file, a link, a file of another type or unreadable content is a workflow
    read failure."""
    with contextlib.ExitStack() as stack:
        try:
            feature_fd = _open_component(stack, directory, directory=True)
            if feature_fd is None:
                raise Failure(ERR_WORKFLOW_UNREADABLE)
            workflow_fd = _open_component(stack, WORKFLOW_FILE, feature_fd)
            if workflow_fd is None:
                raise Failure(ERR_WORKFLOW_UNREADABLE)
        except OSError:
            raise Failure(ERR_WORKFLOW_UNREADABLE)
        workflow = _load_yaml_document(workflow_fd, ERR_WORKFLOW_UNREADABLE)
    if not isinstance(workflow, dict):
        raise Failure(ERR_WORKFLOW_UNREADABLE)
    return workflow


def command_upgrade_complete(argv):
    options = parse_arguments(argv, required=("feature-dir",))
    directory, feature = _feature_directory(options["feature-dir"])
    workflow = _read_feature_workflow(directory)
    to_tier = workflow.get("tier")
    if not isinstance(to_tier, str) or to_tier not in UPGRADE_SOURCE:
        raise Failure(ERR_TIER_NOT_UPGRADED)

    record = {
        "schema_version": 1,
        "feature": feature,
        "from_tier": UPGRADE_SOURCE[to_tier],
        "to_tier": to_tier,
        "regenerated_at": _timestamp(),
        "consumed": False,
    }
    _write_atomic(os.path.join(directory, UPGRADE_RECORD_FILE), _dump_yaml(record))
    return {"written": True, "record": record}


# --- entry point ------------------------------------------------------------

COMMANDS = {
    "request": command_request,
    "decide": command_decide,
    "record": command_record,
    "leave-direct": command_leave_direct,
    "upgrade": command_upgrade,
    "upgrade-complete": command_upgrade_complete,
}


def _report_failure(failure):
    suffix = f": {failure.name}" if failure.name else ""
    sys.stderr.write(f"{failure.code}{suffix}\n")
    return failure.exit_status


def main(argv):
    try:
        if len(argv) < 2 or argv[1] not in COMMANDS:
            raise Failure(ERR_ARGUMENT)
        output = _render(COMMANDS[argv[1]](argv[2:]))
    except Failure as failure:
        return _report_failure(failure)
    except Exception:
        return _report_failure(Failure(ERR_INTERNAL))
    sys.stdout.write(output + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
