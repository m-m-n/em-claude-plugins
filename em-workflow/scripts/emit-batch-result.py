#!/usr/bin/env python3
r"""Batch structured result emitter (em-workflow plugin, feature
emit-batch-result-script).

Turns one JSON input document into the eight-line structured result that ends
a batch turn of a develop run. This module owns the result's layout, quoting
and escaping, and the checks that keep a result well-formed.
`references/batch-terminal-line.md` owns how the model chooses the input
values; this module reads no document at run time.

Command line:
    python3 emit-batch-result.py INPUT_JSON_PATH

Input document: one JSON object with exactly the keys stop_point, step,
detail, resume_conditions, feature, branch and pr_url, each given once. Every
value is a string.

Output layout: on success stdout carries exactly eight lines and nothing
else, written as UTF-8 with every line ended by one LF, whatever the locale.
The lines come in this fixed key order: state, step, reason, detail, feature,
branch, pr_url, resume_conditions. Each line is the key, a colon, one space,
and the value in double quotes. An empty value is an empty pair of double
quotes; no key is omitted. The values of step, detail, feature, branch,
pr_url and resume_conditions come from the input document. state and reason
are derived from stop_point: the stop points of the Stop point coverage table
give state stopped and that row's reason code, completed gives state
completed, and once-boundary, wait, launch and wake give state phase_done;
those five give reason none.

Quoting and escaping: every value is escaped in one pass from left to right,
and a character the rule has written is never processed again. A backslash
becomes two backslashes, a double quote becomes a backslash and a double
quote, CR becomes \r, LF becomes \n and TAB becomes \t. Any other code point
in U+0000-U+001F, U+007F-U+009F, U+2028, U+2029, U+FFFE or U+FFFF becomes a
backslash, the letter u and exactly four hexadecimal digits written in
lower-case, such as \u2028 for U+2028. Every other character, non-BMP
characters included, is written unchanged.

detail: before escaping, each CR, LF and TAB becomes one space, runs of
spaces become one space, and the spaces at both ends are removed. For the
stop points wait, launch and wake the detail then starts with a fixed lead,
"implement phase <point> turn: the run is in the middle of the phase",
followed by " | " and the normalized text when that text is not empty. For
every other stop point an empty normalized text becomes the fixed text
"(no detail recorded)". resume_conditions is escaped but never normalized.

Exit codes: 0 when the result was printed. 1 when the input breaks one of the
rules (a) to (l), or on an unexpected internal error; stdout is empty and
stderr is exactly one line,
    emit-batch-result: rule (<letter>) <field>: <description>
where <description> is fixed text. The line never holds an input value, a key
name taken from the input, or the input path. The 64 KiB rule (l) is always
reported as "rule (l) output", and an internal error is reported the same
way, so a caller that gives up on that line fails closed. 2 when the argument
count is not one; stdout is empty and stderr is one line beginning "usage: ".
No other exit status is used.

Rules, checked in this order; the first violation found is the only one
reported, and within one rule the fields are taken in the order stop_point,
step, detail, resume_conditions, feature, branch, pr_url:
  (a) the document cannot be read, is not UTF-8 JSON, or is not an object;
  (b) the key set differs, a key is given twice, a value is not a string, or
      a value holds an unpaired surrogate;
  (c) stop_point is outside the vocabulary;
  (d) step is neither one of the seven workflow step ids nor no-step;
  (e) step breaks the fixed step of the stop point;
  (f) feature is neither empty nor a slug (^[a-z0-9][a-z0-9-]*$);
  (g) branch or pr_url holds a line terminator or a terminal-control code
      point;
  (h) the normalized detail holds a line terminator or a terminal-control
      code point;
  (i) resume_conditions holds a terminal-control code point other than CR,
      LF and TAB;
  (j) a stopped result has an empty or white-space-only resume_conditions, or
      a result that is not stopped has a non-empty one;
  (k) wait, launch or wake comes with a non-empty pr_url;
  (l) the whole output, line ends included and measured as UTF-8, is larger
      than 64 KiB (65536 bytes).
Terminal-control code points are U+0000-U+001F and U+007F-U+009F; line
terminators are CR, LF, U+2028 and U+2029.

The module imports only the standard library, creates and changes no file,
runs no other program and opens no network connection.
"""

import json
import re
import sys

PROGRAM = "emit-batch-result"
USAGE = "usage: emit-batch-result.py INPUT_JSON_PATH"
SIZE_BOUND = 65536

INPUT_KEYS = (
    "stop_point",
    "step",
    "detail",
    "resume_conditions",
    "feature",
    "branch",
    "pr_url",
)
OUTPUT_KEYS = (
    "state",
    "step",
    "reason",
    "detail",
    "feature",
    "branch",
    "pr_url",
    "resume_conditions",
)

# The stop points of the `## Stop point coverage` table of
# references/batch-terminal-line.md, each with its reason code. A test binds
# this copy to that table.
STOP_REASONS = {
    "stop-condition-2": "step_stuck",
    "stop-condition-3": "step_needs_intervention",
    "stop-condition-4": "workflow_yaml_unparseable",
    "stop-condition-6": "git_setup_aborted",
    "fail-closed-abort": "gate_fail_closed",
    "policy-option-unavailable": "gate_option_unavailable",
    "command-refusal": "gate_fail_closed",
    "implement-second-failure": "implement_task_failed",
    "verify-rework-cap": "verify_rework_cap_reached",
    "step-c-abort": "completion_aborted",
    "step-a-abort": "feature_resolution_aborted",
    "docs-commit-conflict": "docs_commit_conflict_aborted",
    "no-work-required": "no_work_required",
    "git-binding-changed": "git_binding_changed",
    "unmapped-terminating-stop": "unmapped_stop",
}

# The values outside the table: (state, reason).
NON_STOP_POINTS = {
    "completed": ("completed", "none"),
    "once-boundary": ("phase_done", "none"),
    "wait": ("phase_done", "none"),
    "launch": ("phase_done", "none"),
    "wake": ("phase_done", "none"),
}

STEP_IDS = (
    "create-spec",
    "design",
    "create-plan",
    "implement",
    "review",
    "verify",
    "retrospect",
)
NO_STEP = "no-step"

FIXED_STEP = {
    "completed": "retrospect",
    "wait": "implement",
    "launch": "implement",
    "wake": "implement",
    "verify-rework-cap": "verify",
    "stop-condition-6": NO_STEP,
    "step-a-abort": NO_STEP,
    "step-c-abort": NO_STEP,
}

LEADS = {
    point: "implement phase %s turn: the run is in the middle of the phase" % point
    for point in ("wait", "launch", "wake")
}
LEAD_DELIMITER = " | "
PLACEHOLDER = "(no detail recorded)"

FEATURE_SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
SURROGATE = re.compile(r"[\ud800-\udfff]")
# Terminal-control code points and line terminators (rules g, h).
TERMINAL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
# Terminal-control code points other than CR, LF and TAB (rule i).
TERMINAL_EXCEPT_CR_LF_TAB = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
# Every character is a Unicode white-space character (rule j).
ALL_WHITE_SPACE = re.compile(
    r"[\t\n\x0b\x0c\r \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]*"
)
SPACE_RUN = re.compile(" {2,}")


def _build_escapes():
    table = {
        cp: "\\u%04x" % cp
        for cp in (
            *range(0x00, 0x20),
            *range(0x7F, 0xA0),
            0x2028,
            0x2029,
            0xFFFE,
            0xFFFF,
        )
    }
    table.update(
        {
            0x5C: "\\\\",
            0x22: '\\"',
            0x0D: "\\r",
            0x0A: "\\n",
            0x09: "\\t",
        }
    )
    return table


ESCAPES = _build_escapes()


class Violation(Exception):
    """One broken rule: the rule letter, the field, and fixed text."""

    def __init__(self, letter, field, description):
        super().__init__(letter, field, description)
        self.letter = letter
        self.field = field
        self.description = description

    def line(self):
        return "%s: rule (%s) %s: %s\n" % (
            PROGRAM,
            self.letter,
            self.field,
            self.description,
        )


INTERNAL_ERROR = Violation(
    "l", "output", "unexpected internal error; no result was written"
)


class _Object(dict):
    """A parsed JSON object that remembers whether a key was given twice."""

    duplicate = False


def _object(pairs):
    obj = _Object()
    for key, value in pairs:
        if key in obj:
            obj.duplicate = True
        obj[key] = value
    return obj


def load_document(path):
    """Rules (a) and (b): the parsed input document."""
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError:
        raise Violation("a", "input", "the input document cannot be read") from None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Violation("a", "input", "the input document is not UTF-8") from None
    try:
        data = json.loads(text, object_pairs_hook=_object)
    except (ValueError, RecursionError):
        raise Violation("a", "input", "the input document is not valid JSON") from None
    if not isinstance(data, _Object):
        raise Violation("a", "input", "the input document is not a JSON object")

    if data.duplicate or set(data) != set(INPUT_KEYS):
        raise Violation(
            "b", "input", "the input document must hold exactly the seven keys, each once"
        )
    for key in INPUT_KEYS:
        value = data[key]
        if not isinstance(value, str):
            raise Violation("b", key, "the value is not a string")
        if SURROGATE.search(value):
            raise Violation("b", key, "the value holds an unpaired surrogate")
    return data


def normalize_detail(text):
    text = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return SPACE_RUN.sub(" ", text).strip(" ")


def build_values(data):
    """Rules (c) to (k): the eight output values, unescaped."""
    stop_point = data["stop_point"]
    if stop_point in STOP_REASONS:
        state, reason = "stopped", STOP_REASONS[stop_point]
    elif stop_point in NON_STOP_POINTS:
        state, reason = NON_STOP_POINTS[stop_point]
    else:
        raise Violation("c", "stop_point", "the stop point is not in the vocabulary")

    step = data["step"]
    if step != NO_STEP and step not in STEP_IDS:
        raise Violation("d", "step", "the step is not a step id or no-step")
    fixed = FIXED_STEP.get(stop_point)
    if fixed is not None and step != fixed:
        raise Violation("e", "step", "the step is not the fixed step of the stop point")

    feature = data["feature"]
    if feature and not FEATURE_SLUG.fullmatch(feature):
        raise Violation("f", "feature", "the feature is neither empty nor a slug")

    for field in ("branch", "pr_url"):
        if TERMINAL.search(data[field]):
            raise Violation(
                "g",
                field,
                "the value holds a line terminator or a terminal-control code point",
            )

    detail = normalize_detail(data["detail"])
    if TERMINAL.search(detail):
        raise Violation(
            "h",
            "detail",
            "the normalized detail holds a line terminator or a terminal-control code point",
        )

    resume_conditions = data["resume_conditions"]
    if TERMINAL_EXCEPT_CR_LF_TAB.search(resume_conditions):
        raise Violation(
            "i",
            "resume_conditions",
            "the value holds a terminal-control code point other than CR, LF and TAB",
        )

    if state == "stopped":
        if ALL_WHITE_SPACE.fullmatch(resume_conditions):
            raise Violation(
                "j",
                "resume_conditions",
                "a stopped result needs a resume_conditions that is not blank",
            )
    elif resume_conditions:
        raise Violation(
            "j",
            "resume_conditions",
            "a result that is not stopped needs an empty resume_conditions",
        )

    if stop_point in LEADS and data["pr_url"]:
        raise Violation(
            "k", "pr_url", "a non-terminal turn takes an empty pr_url"
        )

    if stop_point in LEADS:
        detail = LEADS[stop_point] + (LEAD_DELIMITER + detail if detail else "")
    elif not detail:
        detail = PLACEHOLDER

    return {
        "state": state,
        "step": step,
        "reason": reason,
        "detail": detail,
        "feature": feature,
        "branch": data["branch"],
        "pr_url": data["pr_url"],
        "resume_conditions": resume_conditions,
    }


def render(values):
    """Rule (l): the escaped eight lines as UTF-8 bytes."""
    lines = [
        '%s: "%s"\n' % (key, values[key].translate(ESCAPES)) for key in OUTPUT_KEYS
    ]
    out = "".join(lines).encode("utf-8")
    if len(out) > SIZE_BOUND:
        raise Violation("l", "output", "the result is larger than 64 KiB")
    return out


def write_stdout(out):
    # A file object of its own, so a failed write leaves nothing buffered in
    # sys.stdout for the interpreter to flush (and fail on) at exit.
    with open(sys.stdout.fileno(), "wb", closefd=False) as handle:
        handle.write(out)


def main(argv):
    if len(argv) != 2:
        sys.stderr.write(USAGE + "\n")
        return 2
    try:
        out = render(build_values(load_document(argv[1])))
        write_stdout(out)
    except Violation as violation:
        sys.stderr.write(violation.line())
        return 1
    except Exception:
        sys.stderr.write(INTERNAL_ERROR.line())
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
