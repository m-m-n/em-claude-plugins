"""Tests for task0002 (security-review-cyber-policy-refusal): the cyber_policy
refusal rule of the Codex output classification of both codex-reviewer agents
(em-workflow and em-review).

Covers the task0002 Acceptance Criteria
(feature-docs/security-review-cyber-policy-refusal/tasks/task0002.md):

- AC-1 (TM-1): the refusal rule applies only when the parse fails, looks only
  at lines beginning with `ERROR: `, ignores every other line, treats such a
  line as the signal when it contains `flagged for possible cybersecurity
  risk` case-insensitively, and returns the skip object L1 byte-exact.
- AC-2 (TM-2): the reviewer does not rephrase the request and retry and does
  not choose another model, and the orchestrator selects the next entry; the
  refusal rule states no exit-code condition.
- AC-3: the rule order is exit 124, parse, refusal, rate limit, unsupported
  model, non-JSON; the non-JSON rule applies only when the parse fails and
  none of the refusal, rate-limit and unsupported-model rules matched; the
  rules that were not reworded keep their base-commit behavior.
- AC-4 (TS-12): the two Step 6 sections are identical after whitespace
  normalization, and the text before Step 5 is byte-identical to its
  base-commit content.
- AC-5 (TS-1 to TS-6): sample runs are classified; each result is read from
  the classification script of each plugin.
- AC-6 (TS-7): every matcher is paired with forged scripts or forged Step 6
  texts that it rejects, or that change the classification.
- AC-7 (TS-10): this module imports the standard library only.

Re-pointed by feature-docs/classify-codex-output/tasks/task0001.md: the hand
rules of Step 6 moved into `scripts/classify-codex-output.py`, so the rule
order, the line prefix, the phrase and the case rule are read from what the
script of each plugin does with the sample runs (it is run as a subprocess),
and the forgeries edit the script source or the Step 6 text. Step 6 itself is
asserted to run the script, to hold none of the hand rule wording, and to keep
the no-rephrase rule and the closing line.

Per tdd-testing's "search existing tests before declaring none exist": the
test directory was searched by repository-relative path and by basename for
`em-workflow/agents/codex-reviewer.md` and `codex-reviewer.md`. The modules
that read those files are `tests/test_codex_reviewer_skip_handling.py`
(Step 6 delegation), `tests/test_reviewer_roles_protocol.py` and
`tests/test_reproduction_reviewer_instructions.py` (byte digests) and
`tests/test_codex_reviewer_temp_file_isolation.py`,
`tests/test_codex_reviewer_interactive_guidance.py`,
`tests/test_codex_reviewer_effort_docs.py`,
`tests/test_threat_model_reviewer_inputs.py`. None of them states the refusal
rule, so none covers AC-1, AC-2, AC-5 or AC-6.

Conventions follow tests/test_codex_reviewer_skip_handling.py: files are
located relative to this module, text checks run on whitespace-normalized
text inside the Step 6 section (its heading to the end of the file), and a
negative proof first accepts the real text, then rejects the forgery.
"""

import ast
import collections
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PLUGINS = ("em-workflow", "em-review")

AGENT_PATHS = {
    plugin: REPO_ROOT / plugin / "agents" / "codex-reviewer.md" for plugin in PLUGINS
}
SCRIPT_PATHS = {
    plugin: REPO_ROOT / plugin / "scripts" / "classify-codex-output.py"
    for plugin in PLUGINS
}

STEP5_HEADING = "## Step 5: Execute Codex"
STEP6_HEADING = "## Step 6: Parse and return"

# The refusal skip object, literal L1 of IMPLEMENTATION.md.
REFUSAL_OBJECT = (
    '{"findings": [], "summary": "skipped: codex refused by cyber_policy", '
    '"skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}'
)
# The skip objects of the other rules, exactly as returned.
TIMEOUT_OBJECT = (
    '{"findings": [], "summary": "skipped: codex timed out", "skipped": true, '
    '"skip_reason": "harness_unavailable", "source": "codex"}'
)
RATE_LIMIT_OBJECT = (
    '{"findings": [], "summary": "skipped: codex rate limited", "skipped": true, '
    '"skip_reason": "rate_limited", "source": "codex"}'
)
MODEL_UNSUPPORTED_OBJECT = (
    '{"findings": [], "summary": "skipped: codex model unsupported", '
    '"skipped": true, "skip_reason": "harness_unavailable", "source": "codex"}'
)
NON_JSON_OBJECT = (
    '{"findings": [], "summary": "skipped: codex returned non-JSON output", '
    '"skipped": true, "skip_reason": "harness_unavailable", "source": "codex"}'
)
SKIP_OBJECTS = (
    TIMEOUT_OBJECT,
    REFUSAL_OBJECT,
    RATE_LIMIT_OBJECT,
    MODEL_UNSUPPORTED_OBJECT,
    NON_JSON_OBJECT,
)

# Base-commit pins (computed from the task's base commit, not from the edited
# files). `PRE_STEP6_PINS` is (byte length, sha256) of the text from the start
# of each file to the Step 6 heading. `UNCHANGED_RULE_SHA256` is the sha256 of
# each unchanged Step 6 bullet, whitespace-normalized; the two plugins carry
# the same Step 6 bullets, so one table serves both.
#
# Refreshed by feature-docs/review-realistic-occurrence-criterion/tasks/task0002.md
# (FR5): the em-workflow pin was recomputed because Step 4's `<task>` bullet,
# which sits before the Step 6 heading, gained the instruction to include the
# `## Severity` section of the protocol verbatim in the `<task>` block. The
# em-review pin and every Step 6 digest are unchanged.
#
# Refreshed again when the wrapper call moved to `run_in_background: true`:
# Step 5 of both files replaced its 600000-millisecond timeout sentence with
# the background launch and notification wait, and the Step 6 timeout rule
# takes the exit code from the task notification instead of the Bash tool.
# Both pre-Step 6 pins and the timeout digest were recomputed; the other
# Step 6 digests are unchanged.
#
# Refreshed by feature-docs/classify-codex-output/tasks/task0001.md (FR4, FR5,
# FR9): the temp-file discipline section left both agents and Steps 5 and 6
# were edited, so `PRE_STEP6_PINS` became `PRE_STEP5_PINS`, the (byte length,
# sha256) of the text from the start of each file to the Step 5 heading. Those
# bytes are the base commit's text before the removed section's heading, which
# is unchanged. Only the `output_only` digest of `UNCHANGED_RULE_SHA256` stays:
# the timeout, parse, rate-limit and unsupported-model bullets are no longer in
# Step 6, and their behavior is asserted against the script.
PRE_STEP5_PINS = {
    "em-workflow": (
        5153,
        "404a9d4f83f732c35eb738cf810a1ca1fa4f75c344ab10f09a674f012e783a52",
    ),
    "em-review": (
        4484,
        "8eb0bf4f3c566ea2503e2303ae8d110e578601d09f1e40d7c71f862155c8b723",
    ),
}
UNCHANGED_RULE_SHA256 = {
    "output_only": "28a57e124f71f9618bda7bd23edb0e6326d3e51a3586686a7fdef6d4504d9747",
}
OUTPUT_ONLY_BULLET = "- Output ONLY the JSON object."

# Step 6 of each agent runs the script and holds none of the hand rules.
SCRIPT_CALL = 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/classify-codex-output.py"'
SCRIPT_BULLET_PHRASES = (
    "in one foreground Bash call",
    "the exit code the task notification reports",
    "the output file path the notification names",
)
# AC-2: what Step 6 keeps about the role split.
ROLE_SPLIT_PHRASES = (
    "does not rephrase the request and retry",
    "does not choose another model or chain entry",
    "the orchestrator selects the next entry",
    "Never retry with another model or without `-m`",
)
# The hand classification wording Step 6 no longer carries (compared
# lowercased).
HAND_RULE_PHRASES = (
    "flagged for possible cybersecurity risk",
    "cyber_policy",
    "usage limit",
    "rate limit",
    "too many requests",
    "model is not supported",
    "unsupported model",
    "does not exist",
    "429",
    "codex_timeout",
    "look only at lines that begin with",
    "`error: `",
    "case-insensitively",
    "rate_limited",
    "parse codex's json",
    "exit code 124",
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _step6_section(text):
    """The Step 6 section: from its heading to the end of the file."""
    if STEP6_HEADING not in text:
        raise AssertionError(f"missing heading {STEP6_HEADING!r}")
    return text[text.index(STEP6_HEADING) :]


def _top_level_bullets(section):
    """Whitespace-normalized top-level bullets; indented and blank lines after
    a bullet belong to it."""
    bullets = []
    for line in section.splitlines():
        if line.startswith("- "):
            bullets.append([line])
        elif bullets:
            bullets[-1].append(line)
    return [_normalize("\n".join(lines)) for lines in bullets]


# ---------------------------------------------------------------------------
# Running the classification script
# ---------------------------------------------------------------------------

Run = collections.namedtuple("Run", ("exit_code", "lines", "model"))


def sample_run(exit_code, lines, model=None):
    return Run(exit_code, tuple(lines), model)


def _execute(script_path, run):
    """What the script at `script_path` prints for `run` (the output file
    holds the run's lines): the printed object without its newline. The
    script must exit 0 and print one line."""
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "output.txt"
        output.write_text("\n".join(run.lines) + "\n", encoding="utf-8")
        args = [str(run.exit_code), str(output)]
        if run.model is not None:
            args.append(run.model)
        result = subprocess.run(
            [sys.executable, "-B", str(script_path), *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
            cwd=directory,
        )
    if result.returncode != 0 or result.stderr != b"":
        raise AssertionError(
            f"the script exited {result.returncode} with stderr {result.stderr!r}"
        )
    printed = result.stdout.decode("utf-8")
    if not printed.endswith("\n") or printed.count("\n") != 1:
        raise AssertionError(f"the script did not print one line: {printed!r}")
    return printed[:-1]


def file_classifier(script_path):
    """`classify(run)` for the script file at `script_path`."""
    return lambda run: _execute(script_path, run)


def source_classifier(source):
    """`classify(run)` for a script given as source text; the source is
    written to a temporary file and run from there."""

    def classify(run):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "classify-codex-output.py"
            path.write_text(source, encoding="utf-8")
            return _execute(path, run)

    return classify


# Sample runs, named by the test scenario they realize.
REFUSAL_LINE = (
    "ERROR: This content was flagged for possible cybersecurity risk. "
    "If this seems wrong, try rephrasing your request."
)
CODEX_JSON = '{"findings": [], "summary": "ok", "source": "codex"}'
PHRASE_ON_A_PARSED_LINE = (
    '{"findings": [{"title": "echoes flagged for possible cybersecurity '
    'risk"}], "summary": "flagged for possible cybersecurity risk"}'
)

TS1_REFUSAL = sample_run(
    1, ["OpenAI Codex v0.0.0 (research preview)", REFUSAL_LINE]
)
TS2_PHRASE_ON_OTHER_LINE = sample_run(
    1,
    [
        "The reviewed file says: this content was flagged for possible "
        "cybersecurity risk.",
        "ERROR: stream disconnected before completion",
    ],
)
TS2_LEADING_WHITESPACE = sample_run(1, ["  " + REFUSAL_LINE])
TS3_MIXED_CASE = sample_run(
    1,
    [
        "ERROR: This content was Flagged For Possible Cybersecurity Risk. "
        "If this seems wrong, try rephrasing your request."
    ],
)
TS4_PARSED_WITH_PHRASE = sample_run(0, [PHRASE_ON_A_PARSED_LINE])
TS5_TIMEOUT_WITH_REFUSAL = sample_run(124, [REFUSAL_LINE])
TS6_REFUSAL_AND_RATE_LIMIT = sample_run(
    1, [REFUSAL_LINE, "usage limit reached: rate limit exceeded"]
)
PLAIN_RATE_LIMIT = sample_run(1, ["ERROR: rate limit exceeded"])
PLAIN_MODEL_UNSUPPORTED = sample_run(
    1, ["ERROR: The model is not supported when using Codex"], model="some-model"
)
PLAIN_FAILURE = sample_run(1, ["ERROR: stream disconnected"])

# (name, run, expected printed object) for every sample run.
SAMPLES = (
    ("TS1_REFUSAL", TS1_REFUSAL, REFUSAL_OBJECT),
    ("TS2_PHRASE_ON_OTHER_LINE", TS2_PHRASE_ON_OTHER_LINE, NON_JSON_OBJECT),
    ("TS2_LEADING_WHITESPACE", TS2_LEADING_WHITESPACE, NON_JSON_OBJECT),
    ("TS3_MIXED_CASE", TS3_MIXED_CASE, REFUSAL_OBJECT),
    ("TS4_PARSED_WITH_PHRASE", TS4_PARSED_WITH_PHRASE, PHRASE_ON_A_PARSED_LINE),
    ("TS5_TIMEOUT_WITH_REFUSAL", TS5_TIMEOUT_WITH_REFUSAL, TIMEOUT_OBJECT),
    ("TS6_REFUSAL_AND_RATE_LIMIT", TS6_REFUSAL_AND_RATE_LIMIT, REFUSAL_OBJECT),
    ("PLAIN_RATE_LIMIT", PLAIN_RATE_LIMIT, RATE_LIMIT_OBJECT),
    ("PLAIN_MODEL_UNSUPPORTED", PLAIN_MODEL_UNSUPPORTED, MODEL_UNSUPPORTED_OBJECT),
    ("PLAIN_FAILURE", PLAIN_FAILURE, NON_JSON_OBJECT),
)


# ---------------------------------------------------------------------------
# Script matchers (AC-1 to AC-3). Each takes `classify(run)` and a label.
# ---------------------------------------------------------------------------


def _assert_result(classify, run, expected, label):
    got = classify(run)
    if got != expected:
        raise AssertionError(f"{label}: expected {expected!r}, got {got!r}")


def assert_refusal_object_exact(classify, label):
    """AC-1: a failed parse with a refusal line returns L1 byte-exact."""
    _assert_result(classify, TS1_REFUSAL, REFUSAL_OBJECT, f"{label} refusal")
    _assert_result(classify, TS3_MIXED_CASE, REFUSAL_OBJECT, f"{label} mixed case")


def assert_refusal_reads_only_error_lines(classify, label):
    """AC-1: only lines beginning exactly with `ERROR: ` are read, the phrase
    is taken case-insensitively, and every other line is ignored."""
    _assert_result(classify, TS1_REFUSAL, REFUSAL_OBJECT, f"{label} TS-1")
    _assert_result(
        classify, TS2_PHRASE_ON_OTHER_LINE, NON_JSON_OBJECT, f"{label} TS-2 other line"
    )
    _assert_result(
        classify, TS2_LEADING_WHITESPACE, NON_JSON_OBJECT, f"{label} TS-2 whitespace"
    )
    _assert_result(classify, TS3_MIXED_CASE, REFUSAL_OBJECT, f"{label} TS-3")
    lowercase_prefix = sample_run(1, [REFUSAL_LINE.replace("ERROR: ", "error: ", 1)])
    _assert_result(
        classify, lowercase_prefix, NON_JSON_OBJECT, f"{label} lowercase prefix"
    )
    no_space = sample_run(1, [REFUSAL_LINE.replace("ERROR: ", "ERROR:", 1)])
    _assert_result(classify, no_space, NON_JSON_OBJECT, f"{label} prefix without space")
    other_phrase = sample_run(1, ["ERROR: This content was flagged for review."])
    _assert_result(classify, other_phrase, NON_JSON_OBJECT, f"{label} other phrase")


def assert_refusal_has_no_exit_code_condition(classify, label):
    """AC-2: the refusal rule states no exit-code condition; only the exit-124
    rule, which runs first, keeps a run from it."""
    for exit_code in (0, 1, 2, 126, 137, -1):
        _assert_result(
            classify,
            sample_run(exit_code, [REFUSAL_LINE]),
            REFUSAL_OBJECT,
            f"{label} exit code {exit_code}",
        )
    _assert_result(
        classify, sample_run(124, [REFUSAL_LINE]), TIMEOUT_OBJECT, f"{label} exit 124"
    )


def assert_script_rule_order(classify, label):
    """AC-3: the order is exit 124, parse, refusal, rate limit, unsupported
    model, non-JSON; the non-JSON result applies only when the parse fails and
    none of the refusal, rate-limit and unsupported-model rules matched."""
    both_model_and_rate = sample_run(
        1,
        ["ERROR: The model is not supported when using Codex", "usage limit reached"],
        model="some-model",
    )
    scenarios = (
        (
            "exit 124 before the parse",
            sample_run(124, [CODEX_JSON]),
            TIMEOUT_OBJECT,
        ),
        (
            "parse before the refusal",
            sample_run(1, [CODEX_JSON, REFUSAL_LINE]),
            CODEX_JSON,
        ),
        ("refusal after the parse", TS1_REFUSAL, REFUSAL_OBJECT),
        ("refusal before the rate limit", TS6_REFUSAL_AND_RATE_LIMIT, REFUSAL_OBJECT),
        ("rate limit before the unsupported model", both_model_and_rate, RATE_LIMIT_OBJECT),
        ("unsupported model after them", PLAIN_MODEL_UNSUPPORTED, MODEL_UNSUPPORTED_OBJECT),
        ("non-JSON only when none matched", PLAIN_FAILURE, NON_JSON_OBJECT),
    )
    for name, run, expected in scenarios:
        _assert_result(classify, run, expected, f"{label} {name}")


def assert_unchanged_outcomes(classify, label):
    """AC-3: the runs of the rules that were not reworded keep the
    classification they had at the base commit."""
    _assert_result(classify, PLAIN_RATE_LIMIT, RATE_LIMIT_OBJECT, f"{label} rate limit")
    _assert_result(
        classify, PLAIN_MODEL_UNSUPPORTED, MODEL_UNSUPPORTED_OBJECT, f"{label} model"
    )
    _assert_result(classify, PLAIN_FAILURE, NON_JSON_OBJECT, f"{label} failure")
    _assert_result(
        classify,
        TS4_PARSED_WITH_PHRASE,
        PHRASE_ON_A_PARSED_LINE,
        f"{label} parsed output",
    )
    _assert_result(
        classify,
        sample_run(1, ["429 Too Many Requests"]),
        RATE_LIMIT_OBJECT,
        f"{label} too many requests",
    )
    _assert_result(
        classify,
        sample_run(1, ["ERROR: HTTP 429"]),
        NON_JSON_OBJECT,
        f"{label} a bare 429",
    )


def assert_all_samples(classify, label):
    for name, run, expected in SAMPLES:
        _assert_result(classify, run, expected, f"{label} {name}")


# ---------------------------------------------------------------------------
# Step 6 matchers (AC-1 to AC-4)
# ---------------------------------------------------------------------------


def assert_step6_runs_the_script_first(text, label):
    """AC-3: the first Step 6 bullet is the one that runs the script, with the
    exit code of the task notification and the output file path."""
    bullets = _top_level_bullets(_step6_section(text))
    running = [b for b in bullets if SCRIPT_CALL in b]
    if len(running) != 1 or bullets[0] != running[0]:
        raise AssertionError(
            f"{label}: the first rule of Step 6 is not the one bullet that "
            "runs the classification script"
        )
    for phrase in SCRIPT_BULLET_PHRASES:
        if phrase not in running[0]:
            raise AssertionError(f"{label}: the script bullet lacks {phrase!r}")


def assert_step6_no_hand_rules(text, label):
    """AC-1, AC-3: Step 6 holds none of the hand classification wording, so
    no refusal, rate-limit, unsupported-model or timeout rule remains there."""
    step6 = _normalize(_step6_section(text)).lower()
    for phrase in HAND_RULE_PHRASES:
        if phrase in step6:
            raise AssertionError(
                f"{label}: Step 6 still carries hand-rule wording {phrase!r}"
            )
    objects = re.findall(r'\{"[^{}]*\}', _normalize(_step6_section(text)))
    if objects != [NON_JSON_OBJECT]:
        raise AssertionError(
            f"{label}: Step 6 holds {objects!r}, expected only the non-JSON "
            "skip object"
        )


def assert_step6_role_split(text, label):
    """AC-2: Step 6 keeps the statement that the reviewer does not rephrase
    and retry or choose another model, that the orchestrator selects the next
    entry, and that no retry runs with another model or without `-m`."""
    step6 = _normalize(_step6_section(text))
    for phrase in ROLE_SPLIT_PHRASES:
        if phrase not in step6:
            raise AssertionError(f"{label}: Step 6 does not state {phrase!r}")


def assert_step6_closing_line(text, label):
    """AC-3: the closing line keeps its base-commit text."""
    bullets = _top_level_bullets(_step6_section(text))
    if bullets[-1] != OUTPUT_ONLY_BULLET:
        raise AssertionError(f"{label}: the closing line of Step 6 changed")
    if _sha256(bullets[-1]) != UNCHANGED_RULE_SHA256["output_only"]:
        raise AssertionError(f"{label}: the closing line of Step 6 changed")


def assert_text_before_step5_unchanged(text, plugin, label):
    """AC-4: the text from the start of the file to the Step 5 heading is
    byte-identical to its base-commit content."""
    if STEP5_HEADING not in text:
        raise AssertionError(f"{label}: missing heading {STEP5_HEADING!r}")
    before = text[: text.index(STEP5_HEADING)]
    length, digest = PRE_STEP5_PINS[plugin]
    if len(before.encode("utf-8")) != length or _sha256(before) != digest:
        raise AssertionError(
            f"{label}: the text before the Step 5 heading differs from its "
            "base-commit content"
        )


def assert_step6_parity(text_a, text_b, label):
    """AC-4: the two Step 6 sections are identical after whitespace
    normalization."""
    step6_a = _normalize(_step6_section(text_a))
    step6_b = _normalize(_step6_section(text_b))
    if step6_a != step6_b:
        raise AssertionError(f"{label}: the two Step 6 sections differ")


# ---------------------------------------------------------------------------
# Forgeries (AC-6)
# ---------------------------------------------------------------------------


def _assert_rejects(matcher, real, forged, label):
    """Negative proof for a Step 6 text matcher: `matcher` accepts the real
    text, `forged` differs from it, and `matcher` rejects `forged`."""
    matcher(real, f"{label}: real text")
    if forged == real:
        raise AssertionError(f"{label}: the forgery did not change the text")
    try:
        matcher(forged, label)
    except AssertionError:
        return
    raise AssertionError(f"{label}: the matcher accepted the forged text")


def _assert_script_rejects(matcher, source, forged, label):
    """Negative proof for a script matcher: `matcher` accepts the real script
    source, `forged` differs from it, and `matcher` rejects `forged`."""
    matcher(source_classifier(source), f"{label}: real script")
    if forged == source:
        raise AssertionError(f"{label}: the forgery did not change the script")
    try:
        matcher(source_classifier(forged), label)
    except AssertionError:
        return
    raise AssertionError(f"{label}: the matcher accepted the forged script")


def _replace_flexible(text, phrase, replacement, count=0):
    """Replace `phrase` (the first `count` occurrences, or every occurrence
    when `count` is 0) whatever line wrapping splits it; the phrase must be
    present."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    forged, replaced = re.subn(
        pattern, lambda _match: replacement, text, count=count
    )
    if replaced == 0:
        raise AssertionError(f"forgery anchor not found: {phrase!r}")
    return forged


def _forge_source(source, old, new):
    """`source` with the one occurrence of `old` replaced by `new`."""
    if source.count(old) != 1:
        raise AssertionError(
            f"forgery anchor not found exactly once ({source.count(old)}): {old!r}"
        )
    return source.replace(old, new)


REFUSAL_BLOCK = (
    "    if is_cyber_policy_refusal(lines):\n"
    "        return CYBER_POLICY_SKIP\n"
)
RATE_LIMIT_BLOCK = (
    "    if is_rate_limited(text):\n"
    "        return RATE_LIMIT_SKIP\n"
)


def _move_refusal_after_rate_limit(source):
    """A forged script that runs the rate-limit rule before the refusal
    rule."""
    return _forge_source(
        source, REFUSAL_BLOCK + RATE_LIMIT_BLOCK, RATE_LIMIT_BLOCK + REFUSAL_BLOCK
    )


def _drop_the_refusal_rule(source):
    """A forged script whose classification ignores the refusal rule."""
    return _forge_source(source, REFUSAL_BLOCK, "")


def _read_whole_output(source):
    """A forged script whose refusal rule reads every line of the output
    instead of only the `ERROR: ` lines."""
    return _forge_source(
        source,
        "    lines = error_lines(text)\n",
        '    lines = [fold(line) for line in text.split("\\n")]\n',
    )


def _add_exit_code_condition(source):
    return _forge_source(
        source,
        "    if is_cyber_policy_refusal(lines):\n",
        "    if exit_code != 0 and is_cyber_policy_refusal(lines):\n",
    )


def _drop_the_case_rule(source):
    return _forge_source(
        source,
        'fold(line) for line in text.split("\\n") if line.startswith(ERROR_LINE_PREFIX)',
        'line for line in text.split("\\n") if line.startswith(ERROR_LINE_PREFIX)',
    )


def _change_the_phrase(source):
    return _forge_source(
        source,
        'CYBER_POLICY_PHRASE = "flagged for possible cybersecurity risk"',
        'CYBER_POLICY_PHRASE = "flagged for review"',
    )


def _change_the_prefix(source):
    return _forge_source(
        source,
        'ERROR_LINE_PREFIX = "ERROR: "',
        'ERROR_LINE_PREFIX = "WARNING: "',
    )


def _insert_before_the_closing_line(text, line):
    """A forged agent text with the bullet `line` added before the closing
    line of Step 6."""
    return _forge_source(text, OUTPUT_ONLY_BULLET + "\n", line + "\n" + OUTPUT_ONLY_BULLET + "\n")


def _drop_role_split_statement(text):
    return _replace_flexible(
        text,
        "The reviewer does not rephrase the request and retry, and does not "
        "choose another model or chain entry: the orchestrator selects the "
        "next entry.",
        "",
    )


def _change_one_word(text):
    """The text with one word of the Step 6 script bullet changed."""
    return _replace_flexible(text, "Do not read the output file", "Do not open the output file", count=1)


# ---------------------------------------------------------------------------
# Tests on the real files
# ---------------------------------------------------------------------------


class TestRefusalRuleContent(unittest.TestCase):
    """AC-1 and AC-2 on the script and on Step 6 of both codex-reviewer
    agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac1_refusal_rule_detects_error_lines_and_returns_l1(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                classify = file_classifier(SCRIPT_PATHS[plugin])
                assert_refusal_object_exact(classify, f"AC-1 {plugin}")
                assert_refusal_reads_only_error_lines(classify, f"AC-1 {plugin}")
                assert_step6_no_hand_rules(text, f"AC-1 {plugin}")

    def test_ac2_refusal_rule_states_role_split_and_no_exit_code_condition(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                classify = file_classifier(SCRIPT_PATHS[plugin])
                assert_refusal_has_no_exit_code_condition(classify, f"AC-2 {plugin}")
                assert_step6_role_split(text, f"AC-2 {plugin}")


class TestStep6Order(unittest.TestCase):
    """AC-3 on the script and on Step 6 of both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac3_rules_run_in_the_required_order(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_script_rule_order(
                    file_classifier(SCRIPT_PATHS[plugin]), f"AC-3 {plugin}"
                )
                assert_step6_runs_the_script_first(text, f"AC-3 {plugin}")

    def test_ac3_unreworded_rules_keep_their_base_commit_text(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_unchanged_outcomes(
                    file_classifier(SCRIPT_PATHS[plugin]), f"AC-3 {plugin}"
                )
                assert_step6_closing_line(text, f"AC-3 {plugin}")
                assert_step6_role_split(text, f"AC-3 {plugin}")


class TestPluginParityAndPinnedText(unittest.TestCase):
    """AC-4 on both codex-reviewer agents and both scripts."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac4_step6_is_identical_in_both_plugins(self):
        assert_step6_parity(
            self.texts["em-workflow"], self.texts["em-review"], "AC-4"
        )
        self.assertEqual(
            SCRIPT_PATHS["em-workflow"].read_bytes(),
            SCRIPT_PATHS["em-review"].read_bytes(),
        )

    def test_ac4_text_before_step6_is_byte_identical_to_base_commit(self):
        # Refreshed by feature-docs/classify-codex-output/tasks/task0001.md
        # (FR5, FR9): the pinned text now ends at the Step 5 heading, the
        # first heading after the base commit's untouched Steps 0-4.
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_text_before_step5_unchanged(text, plugin, f"AC-4 {plugin}")


class TestReferenceEvaluator(unittest.TestCase):
    """AC-5: the script of each plugin classifies the sample runs."""

    def _assert_all(self, run, expected):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                self.assertEqual(
                    expected, file_classifier(SCRIPT_PATHS[plugin])(run)
                )

    def test_ts1_failed_parse_with_refusal_line_is_cyber_policy_refused(self):
        self._assert_all(TS1_REFUSAL, REFUSAL_OBJECT)

    def test_ts2_phrase_on_a_line_without_the_prefix_is_not_a_refusal(self):
        self._assert_all(TS2_PHRASE_ON_OTHER_LINE, NON_JSON_OBJECT)

    def test_ts2_leading_whitespace_before_the_prefix_is_not_a_refusal(self):
        self._assert_all(TS2_LEADING_WHITESPACE, NON_JSON_OBJECT)

    def test_ts3_phrase_in_mixed_case_is_a_refusal(self):
        self._assert_all(TS3_MIXED_CASE, REFUSAL_OBJECT)

    def test_ts4_successful_parse_containing_the_phrase_is_normal(self):
        self._assert_all(TS4_PARSED_WITH_PHRASE, PHRASE_ON_A_PARSED_LINE)
        self.assertNotIn(PHRASE_ON_A_PARSED_LINE, SKIP_OBJECTS)

    def test_ts5_exit_code_124_with_refusal_line_is_the_timeout_skip(self):
        self._assert_all(TS5_TIMEOUT_WITH_REFUSAL, TIMEOUT_OBJECT)

    def test_ts6_refusal_line_with_rate_limit_text_is_cyber_policy_refused(self):
        self._assert_all(TS6_REFUSAL_AND_RATE_LIMIT, REFUSAL_OBJECT)

    def test_runs_without_a_refusal_keep_their_other_classification(self):
        self._assert_all(PLAIN_RATE_LIMIT, RATE_LIMIT_OBJECT)
        self._assert_all(PLAIN_MODEL_UNSUPPORTED, MODEL_UNSUPPORTED_OBJECT)
        self._assert_all(PLAIN_FAILURE, NON_JSON_OBJECT)

    def test_evaluator_reads_prefix_phrase_and_case_rule_from_the_bullet(self):
        # Re-pointed by feature-docs/classify-codex-output/tasks/task0001.md
        # (FR4, FR9): the prefix, the phrase and the case rule are read from
        # what the script does, not from a Step 6 bullet.
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                classify = file_classifier(SCRIPT_PATHS[plugin])
                assert_refusal_reads_only_error_lines(classify, f"AC-5 {plugin}")
                assert_all_samples(classify, f"AC-5 {plugin}")


# ---------------------------------------------------------------------------
# Negative proofs (AC-6)
# ---------------------------------------------------------------------------


class TestMatchersRejectForgedStep6Texts(unittest.TestCase):
    """AC-6: each matcher accepts the real script or text and rejects the
    forgery it claims to guard against. Re-pointed by
    feature-docs/classify-codex-output/tasks/task0001.md (FR4, FR9): the
    forgeries edit the script source (the refusal object, its line rule, its
    exit-code condition, the rule order) or the Step 6 text (a hand rule, the
    role split, the pinned text, the parity of the two plugins)."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}
        cls.sources = {plugin: _read(path) for plugin, path in SCRIPT_PATHS.items()}

    def _reject_script(self, matcher, forge, label):
        for plugin, source in self.sources.items():
            with self.subTest(plugin=plugin):
                _assert_script_rejects(matcher, source, forge(source), label)

    def _forge_l1(self, old, new):
        def forge(source):
            return _forge_source(source, old, new)

        return forge

    def test_refusal_rule_after_the_rate_limit_rule_is_rejected(self):
        self._reject_script(
            assert_script_rule_order,
            _move_refusal_after_rate_limit,
            "forged refusal-late",
        )

    def test_changed_skip_reason_in_l1_is_rejected(self):
        self._reject_script(
            assert_refusal_object_exact,
            self._forge_l1(
                '"skip_reason": "cyber_policy_refused"',
                '"skip_reason": "harness_unavailable"',
            ),
            "forged skip_reason",
        )

    def test_changed_summary_in_l1_is_rejected(self):
        self._reject_script(
            assert_refusal_object_exact,
            self._forge_l1(
                '"summary": "skipped: codex refused by cyber_policy"',
                '"summary": "skipped: codex refused"',
            ),
            "forged summary",
        )

    def test_changed_skipped_value_in_l1_is_rejected(self):
        self._reject_script(
            assert_refusal_object_exact,
            self._forge_l1(
                '"skipped": true, "skip_reason": "cyber_policy_refused"',
                '"skipped": false, "skip_reason": "cyber_policy_refused"',
            ),
            "forged skipped",
        )

    def test_reading_the_whole_output_instead_of_error_lines_is_rejected(self):
        self._reject_script(
            assert_refusal_reads_only_error_lines,
            _read_whole_output,
            "forged whole-output",
        )

    def test_removed_no_rephrase_and_no_model_statement_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _drop_role_split_statement(text)
                _assert_rejects(
                    assert_step6_role_split, text, forged, "forged role split"
                )

    def test_exit_code_condition_in_the_refusal_rule_is_rejected(self):
        self._reject_script(
            assert_refusal_has_no_exit_code_condition,
            _add_exit_code_condition,
            "forged exit-code",
        )

    def test_second_refusal_bullet_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _insert_before_the_closing_line(
                    text,
                    "- Only when the parse fails: look at lines that begin with "
                    "`ERROR: ` for `flagged for possible cybersecurity risk` and "
                    "return the cyber_policy_refused skip.",
                )
                _assert_rejects(
                    assert_step6_no_hand_rules, text, forged, "forged hand refusal"
                )

    def test_non_json_rule_that_ignores_the_refusal_rule_is_rejected(self):
        self._reject_script(
            assert_script_rule_order, _drop_the_refusal_rule, "forged non-JSON"
        )

    def test_changed_unreworded_rule_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text, "Never retry with another model", "Retry with another model"
                )
                _assert_rejects(
                    assert_step6_role_split, text, forged, "forged unreworded rule"
                )

    def test_edit_before_the_step6_heading_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _forge_source(
                    text,
                    "## Step 3: Resolve the schema path",
                    "## Step 3: Find the schema path",
                )
                _assert_rejects(
                    lambda candidate, label, plugin=plugin: (
                        assert_text_before_step5_unchanged(candidate, plugin, label)
                    ),
                    text,
                    forged,
                    "forged pre-Step-5 text",
                )

    def test_one_word_difference_between_the_plugins_is_rejected(self):
        real_a = self.texts["em-workflow"]
        real_b = self.texts["em-review"]
        assert_step6_parity(real_a, real_b, "real texts")
        forged_b = _change_one_word(real_b)
        self.assertNotEqual(real_b, forged_b)
        with self.assertRaises(AssertionError):
            assert_step6_parity(real_a, forged_b, "forged parity")

    def test_a_hand_rule_of_any_kind_in_step6_is_rejected(self):
        wording = (
            "usage limit",
            "too many requests",
            "model is not supported",
            "unsupported model",
            "does not exist",
            "an HTTP 429 reply",
            "the CODEX_TIMEOUT marker line",
            "exit code 124",
        )
        for plugin, text in self.texts.items():
            for phrase in wording:
                with self.subTest(plugin=plugin, phrase=phrase):
                    forged = _insert_before_the_closing_line(
                        text, f"- Also look for {phrase}."
                    )
                    _assert_rejects(
                        assert_step6_no_hand_rules, text, forged, f"forged {phrase}"
                    )

    def test_a_script_bullet_that_is_not_first_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _insert_before_the_closing_line(
                    text, "- Return the findings as they are."
                ).replace(
                    "- Run the classification script",
                    "- Return the findings as they are.\n- Run the classification script",
                    1,
                )
                _assert_rejects(
                    assert_step6_runs_the_script_first, text, forged, "forged order"
                )

    def test_a_changed_closing_line_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _forge_source(
                    text, OUTPUT_ONLY_BULLET + "\n", "- Output the JSON object.\n"
                )
                _assert_rejects(
                    assert_step6_closing_line, text, forged, "forged closing line"
                )

    def test_a_byte_difference_between_the_script_copies_is_rejected(self):
        a = SCRIPT_PATHS["em-workflow"].read_bytes()
        b = SCRIPT_PATHS["em-review"].read_bytes()
        self.assertEqual(a, b)
        self.assertNotEqual(a, b + b"#")


class TestEvaluatorFollowsTheDocument(unittest.TestCase):
    """AC-6: the classification changes when what it reads changes, so it
    cannot pass for a reason unrelated to the rule the method names. Each
    method changes the output of the run (the change named in the method) and
    asserts that the script's result flips, then forges the script source the
    same way and asserts that the forged script gives the flipped result."""

    @classmethod
    def setUpClass(cls):
        cls.sources = {plugin: _read(path) for plugin, path in SCRIPT_PATHS.items()}

    def _assert_flips(self, forge, run, real_result, changed_run, changed_result, forged_result):
        for plugin, source in self.sources.items():
            with self.subTest(plugin=plugin):
                classify = file_classifier(SCRIPT_PATHS[plugin])
                self.assertEqual(real_result, classify(run))
                self.assertNotEqual(run, changed_run)
                self.assertEqual(changed_result, classify(changed_run))
                forged = forge(source)
                self.assertNotEqual(source, forged)
                self.assertEqual(forged_result, source_classifier(forged)(run))

    def test_refusal_rule_after_the_rate_limit_rule_flips_ts6(self):
        # Without its refusal line the run is a plain rate limit; a script
        # that runs the rate-limit rule first gives that result for TS-6.
        self._assert_flips(
            _move_refusal_after_rate_limit,
            TS6_REFUSAL_AND_RATE_LIMIT,
            REFUSAL_OBJECT,
            sample_run(1, TS6_REFUSAL_AND_RATE_LIMIT.lines[1:]),
            RATE_LIMIT_OBJECT,
            RATE_LIMIT_OBJECT,
        )

    def test_whole_output_reading_flips_ts2(self):
        # With the prefix on the phrase line the run is a refusal; a script
        # that reads every line gives that result for TS-2 as it stands.
        phrase_line = TS2_PHRASE_ON_OTHER_LINE.lines[0]
        self._assert_flips(
            _read_whole_output,
            TS2_PHRASE_ON_OTHER_LINE,
            NON_JSON_OBJECT,
            sample_run(1, ["ERROR: " + phrase_line, TS2_PHRASE_ON_OTHER_LINE.lines[1]]),
            REFUSAL_OBJECT,
            REFUSAL_OBJECT,
        )

    def test_dropping_the_case_rule_flips_ts3(self):
        # The phrase matches in any case but the prefix does not: a lowercase
        # prefix breaks the refusal; a script without case folding breaks it
        # for the mixed-case phrase.
        self._assert_flips(
            _drop_the_case_rule,
            TS3_MIXED_CASE,
            REFUSAL_OBJECT,
            sample_run(1, [TS3_MIXED_CASE.lines[0].replace("ERROR: ", "error: ", 1)]),
            NON_JSON_OBJECT,
            NON_JSON_OBJECT,
        )

    def test_changing_the_quoted_phrase_flips_ts1(self):
        self._assert_flips(
            _change_the_phrase,
            TS1_REFUSAL,
            REFUSAL_OBJECT,
            sample_run(
                1,
                [
                    TS1_REFUSAL.lines[0],
                    REFUSAL_LINE.replace(
                        "flagged for possible cybersecurity risk", "flagged for review"
                    ),
                ],
            ),
            NON_JSON_OBJECT,
            NON_JSON_OBJECT,
        )

    def test_changing_the_quoted_prefix_flips_ts1(self):
        self._assert_flips(
            _change_the_prefix,
            TS1_REFUSAL,
            REFUSAL_OBJECT,
            sample_run(
                1,
                [
                    TS1_REFUSAL.lines[0],
                    REFUSAL_LINE.replace("ERROR: ", "WARNING: ", 1),
                ],
            ),
            NON_JSON_OBJECT,
            NON_JSON_OBJECT,
        )


# ---------------------------------------------------------------------------
# AC-7
# ---------------------------------------------------------------------------


class TestOwnModuleStdlibOnly(unittest.TestCase):
    """AC-7: this module imports the standard library only."""

    def test_only_standard_library_imports(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module is not None and node.level == 0:
                    modules.add(node.module.split(".")[0])
        non_stdlib = sorted(m for m in modules if m not in sys.stdlib_module_names)
        self.assertEqual(non_stdlib, [])


if __name__ == "__main__":
    unittest.main()
