"""Tests for task0002 (security-review-cyber-policy-refusal): the cyber_policy
refusal rule in Step 6 of both codex-reviewer agents (em-workflow and
em-review).

Covers the task0002 Acceptance Criteria
(feature-docs/security-review-cyber-policy-refusal/tasks/task0002.md):

- AC-1 (TM-1): in both agents Step 6 has exactly one refusal-rule bullet that
  applies only when the parse fails, looks only at lines beginning with
  `ERROR: `, states that every other line is ignored, treats such a line as
  the signal when it contains `flagged for possible cybersecurity risk`
  case-insensitively, and returns the skip object L1 byte-exact.
- AC-2 (TM-2): that bullet states the reviewer does not rephrase and retry and
  does not choose another model, that the orchestrator selects the next entry,
  and that a forged line costs only a walk to the next chain entry; it states
  no exit-code condition.
- AC-3: Step 6 order is exit 124, parse, refusal, rate limit, unsupported
  model, non-JSON; the non-JSON bullet applies only when the parse fails and
  none of the refusal, rate-limit and unsupported-model rules matched; the
  rules that were not reworded keep their base-commit text.
- AC-4 (TS-12): the two Step 6 sections are identical after whitespace
  normalization, and the text before the Step 6 heading is byte-identical to
  its base-commit content.
- AC-5 (TS-1 to TS-6): a reference evaluator classifies sample runs. Its rule
  order, line prefix, phrase and case rule are read from the real Step 6 of
  each plugin.
- AC-6 (TS-7): every matcher and the evaluator are paired with forged Step 6
  texts that they reject or that change the classification.
- AC-7 (TS-10): this module imports the standard library only.

Per tdd-testing's "search existing tests before declaring none exist": the
test directory was searched by repository-relative path and by basename for
`em-workflow/agents/codex-reviewer.md` and `codex-reviewer.md`. The modules
that read those files are `tests/test_codex_reviewer_skip_handling.py`
(Step 6 order and objects), `tests/test_reviewer_roles_protocol.py` and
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
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PLUGINS = ("em-workflow", "em-review")

AGENT_PATHS = {
    plugin: REPO_ROOT / plugin / "agents" / "codex-reviewer.md" for plugin in PLUGINS
}

STEP6_HEADING = "## Step 6: Parse and return"

# The refusal skip object, literal L1 of IMPLEMENTATION.md.
REFUSAL_OBJECT = (
    '{"findings": [], "summary": "skipped: codex refused by cyber_policy", '
    '"skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}'
)
# The skip objects of the other Step 6 rules, exactly as returned.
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
# Anchor of the parse rule, the second rule of Step 6.
PARSE_ANCHOR = "parse Codex's JSON"

# The six rules of Step 6 in the required order, each with the text that
# locates it inside Step 6.
RULE_ORDER = ("timeout", "parse", "refusal", "rate_limited", "model", "non_json")
RULE_ANCHORS = {
    "timeout": TIMEOUT_OBJECT,
    "parse": PARSE_ANCHOR,
    "refusal": REFUSAL_OBJECT,
    "rate_limited": RATE_LIMIT_OBJECT,
    "model": MODEL_UNSUPPORTED_OBJECT,
    "non_json": NON_JSON_OBJECT,
}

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
PRE_STEP6_PINS = {
    "em-workflow": (
        9533,
        "344f534c3088917d12225853ab72ae5dbd122762362d09da168ad2e28d5a26d6",
    ),
    "em-review": (
        8808,
        "08129d5a870a951a3af4ad62f101589cd7726f49e31d39e98dc957f92a586a59",
    ),
}
UNCHANGED_RULE_SHA256 = {
    "timeout": "7e48d52a1070ad01e431327efa6c99d59fbac9f4f80b6a50f63d8d5750499ec3",
    "parse": "59eeb6adcd5cd321f1e27ae98a5b8c915fb73e5d0f7e725104088212734b1332",
    "rate_limited": "4ac2e50d6eb73cbac7dd87a546e19248eeeec7c7921c2c02ab9d33cddc70d17b",
    "model": "b094a9a0ff8903c1ca3cd2a6f4b17516fb8383d8cca1a6b951bc72acdc480fbf",
    "output_only": "28a57e124f71f9618bda7bd23edb0e6326d3e51a3586686a7fdef6d4504d9747",
}
OUTPUT_ONLY_BULLET = "- Output ONLY the JSON object."

# AC-1: what the refusal bullet states about detection.
REFUSAL_DETECTION_PHRASES = (
    "Look only at lines that begin with `ERROR: `",
    "every other line is ignored",
    "`flagged for possible cybersecurity risk`",
    "case-insensitively",
)
# AC-2: what the refusal bullet states about the role split and the forgery.
REFUSAL_ROLE_SPLIT_PHRASES = (
    "does not rephrase the request and retry",
    "does not choose another model",
    "the orchestrator selects the next entry",
    "can still forge the signal",
    "the chain walks to its next entry",
)
# AC-2: the bullet carries no exit-code condition (the exit-124 rule has
# already returned for that run).
EXIT_CODE_CONDITION_RE = re.compile(r"exit|124|wrapper", re.IGNORECASE)

# AC-3: the reworded non-JSON bullet opens with this condition.
NON_JSON_OPENING = (
    "- Only when the parse fails and none of the refusal, rate-limit and "
    "unsupported-model rules above matched"
)

# Signals of the rate-limit and unsupported-model rules, which the evaluator
# applies unchanged from the base-commit Step 6.
RATE_LIMIT_PHRASES = ("usage limit", "rate limit", "too many requests")
MODEL_UNSUPPORTED_PHRASES = ("model is not supported", "unsupported model")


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


def _position(step6_normalized, needle, label):
    """Index of `needle` in the normalized Step 6; it must occur once."""
    count = step6_normalized.count(needle)
    if count != 1:
        raise AssertionError(
            f"{label}: expected exactly one occurrence in Step 6, found {count}"
        )
    return step6_normalized.index(needle)


def _refusal_bullet(text, label):
    """The one Step 6 top-level bullet that names `cyber_policy_refused`."""
    holding = [
        bullet
        for bullet in _top_level_bullets(_step6_section(text))
        if "cyber_policy_refused" in bullet
    ]
    if len(holding) != 1:
        raise AssertionError(
            f"{label}: expected exactly one Step 6 bullet naming "
            f"`cyber_policy_refused`, found {len(holding)}"
        )
    return holding[0]


# ---------------------------------------------------------------------------
# Matchers (AC-1 to AC-4)
# ---------------------------------------------------------------------------


def assert_refusal_detection(text, label):
    """AC-1: the refusal bullet applies only when the parse fails, reads only
    `ERROR: ` lines, ignores every other line, takes the phrase
    case-insensitively as the signal, and returns L1 byte-exact."""
    bullet = _refusal_bullet(text, label)
    if not bullet.startswith("- Only when the parse fails"):
        raise AssertionError(
            f"{label}: the refusal rule is not limited to a failed parse"
        )
    if REFUSAL_OBJECT not in bullet:
        raise AssertionError(
            f"{label}: the refusal rule does not return the L1 skip object "
            "byte-exact"
        )
    objects = re.findall(r"\{[^{}]*\}", bullet)
    if objects != [REFUSAL_OBJECT]:
        raise AssertionError(
            f"{label}: the refusal rule carries a skip object other than L1: "
            f"{objects!r}"
        )
    for phrase in REFUSAL_DETECTION_PHRASES:
        if phrase not in bullet:
            raise AssertionError(
                f"{label}: the refusal rule does not state {phrase!r}"
            )


def assert_refusal_role_split(text, label):
    """AC-2: the refusal bullet states the role split and the cost of a forged
    line, and carries no exit-code condition."""
    bullet = _refusal_bullet(text, label)
    for phrase in REFUSAL_ROLE_SPLIT_PHRASES:
        if phrase not in bullet:
            raise AssertionError(
                f"{label}: the refusal rule does not state {phrase!r}"
            )
    condition = EXIT_CODE_CONDITION_RE.search(bullet)
    if condition is not None:
        raise AssertionError(
            f"{label}: the refusal rule states an exit-code condition "
            f"({condition.group(0)!r})"
        )


def assert_step6_rule_order(text, label):
    """AC-3: by the positions of each rule's skip object and of the parse
    anchor, the order is exit 124, parse, refusal, rate limit, unsupported
    model, non-JSON; the non-JSON bullet applies only when the parse fails and
    none of the three rules before it matched."""
    step6 = _normalize(_step6_section(text))
    positions = [
        _position(step6, RULE_ANCHORS[rule], f"{label} {rule} rule")
        for rule in RULE_ORDER
    ]
    if positions != sorted(positions):
        raise AssertionError(
            f"{label}: Step 6 does not run {', '.join(RULE_ORDER)} in that order"
        )
    bullet = next(
        b for b in _top_level_bullets(_step6_section(text)) if NON_JSON_OBJECT in b
    )
    if not bullet.startswith(NON_JSON_OPENING):
        raise AssertionError(
            f"{label}: the non-JSON rule does not apply only when the parse "
            "fails and none of the refusal, rate-limit and unsupported-model "
            "rules matched"
        )


def assert_unchanged_rules(text, label):
    """AC-3: the exit-124, parse, rate-limit and unsupported-model bullets and
    the closing line keep their base-commit text, and the non-JSON object is
    unchanged."""
    bullets = _top_level_bullets(_step6_section(text))
    for rule in ("timeout", "parse", "rate_limited", "model"):
        matching = [b for b in bullets if RULE_ANCHORS[rule] in b]
        if len(matching) != 1:
            raise AssertionError(
                f"{label}: expected one Step 6 bullet for the {rule} rule, "
                f"found {len(matching)}"
            )
        if _sha256(matching[0]) != UNCHANGED_RULE_SHA256[rule]:
            raise AssertionError(f"{label}: the {rule} rule changed")
    if bullets[-1] != OUTPUT_ONLY_BULLET:
        raise AssertionError(f"{label}: the closing line of Step 6 changed")
    if _sha256(bullets[-1]) != UNCHANGED_RULE_SHA256["output_only"]:
        raise AssertionError(f"{label}: the closing line of Step 6 changed")
    non_json = [b for b in bullets if NON_JSON_OBJECT in b]
    if len(non_json) != 1:
        raise AssertionError(
            f"{label}: expected one Step 6 bullet returning the non-JSON object"
        )


def assert_text_before_step6_unchanged(text, plugin, label):
    """AC-4: the text from the start of the file to the Step 6 heading is
    byte-identical to its base-commit content."""
    if STEP6_HEADING not in text:
        raise AssertionError(f"{label}: missing heading {STEP6_HEADING!r}")
    before = text[: text.index(STEP6_HEADING)]
    length, digest = PRE_STEP6_PINS[plugin]
    if len(before.encode("utf-8")) != length or _sha256(before) != digest:
        raise AssertionError(
            f"{label}: the text before the Step 6 heading differs from its "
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
# Reference evaluator (AC-5)
# ---------------------------------------------------------------------------

Run = collections.namedtuple(
    "Run", ("exit_code", "parses", "lines", "model_supplied", "model")
)
RefusalParams = collections.namedtuple(
    "RefusalParams", ("prefix", "phrase", "case_insensitive", "restricted")
)


def sample_run(exit_code, parses, lines, model_supplied=False, model=""):
    return Run(exit_code, parses, tuple(lines), model_supplied, model)


def refusal_params(text, label):
    """Read the refusal rule's line prefix, phrase, case rule and line
    restriction from the real Step 6 bullet."""
    bullet = _refusal_bullet(text, label)
    without_objects = re.sub(r"`\{[^{}]*\}`", "", bullet)
    quoted = re.findall(r"`([^`]*)`", without_objects)
    if len(quoted) != 2:
        raise AssertionError(
            f"{label}: expected the refusal rule to quote exactly a line "
            f"prefix and a phrase, found {quoted!r}"
        )
    return RefusalParams(
        prefix=quoted[0],
        phrase=quoted[1],
        case_insensitive="case-insensitively" in bullet,
        restricted=(
            "Look only at lines that begin with" in bullet
            and "every other line is ignored" in bullet
        ),
    )


def _timeout_rule(run, params):
    return TIMEOUT_OBJECT if run.exit_code == 124 else None


def _parse_rule(run, params):
    return "normal" if run.parses else None


def _refusal_rule(run, params):
    if run.parses:
        return None
    lines = run.lines
    if params.restricted:
        lines = [line for line in lines if line.startswith(params.prefix)]
    for line in lines:
        if params.case_insensitive:
            found = params.phrase.casefold() in line.casefold()
        else:
            found = params.phrase in line
        if found:
            return REFUSAL_OBJECT
    return None


def _rate_limit_rule(run, params):
    if run.parses:
        return None
    output = " ".join(run.lines).casefold()
    if any(phrase in output for phrase in RATE_LIMIT_PHRASES):
        return RATE_LIMIT_OBJECT
    return None


def _model_rule(run, params):
    if run.parses or not run.model_supplied or run.exit_code in (0, 124):
        return None
    for line in run.lines:
        if not line.startswith("ERROR: "):
            continue
        lowered = line.casefold()
        if any(phrase in lowered for phrase in MODEL_UNSUPPORTED_PHRASES):
            return MODEL_UNSUPPORTED_OBJECT
        if "does not exist" in lowered and run.model.casefold() in lowered:
            return MODEL_UNSUPPORTED_OBJECT
    return None


def _non_json_rule(run, params):
    return None if run.parses else NON_JSON_OBJECT


RULE_PREDICATES = {
    "timeout": _timeout_rule,
    "parse": _parse_rule,
    "refusal": _refusal_rule,
    "rate_limited": _rate_limit_rule,
    "model": _model_rule,
    "non_json": _non_json_rule,
}


def classify_run(text, run, label="evaluator"):
    """The result Step 6 of the agent `text` gives for `run`: a skip object,
    or `normal`. The rule order comes from the positions of each rule's
    anchor in the real Step 6; the refusal rule's prefix, phrase and case rule
    come from the real refusal bullet."""
    step6 = _normalize(_step6_section(text))
    positions = {
        rule: _position(step6, RULE_ANCHORS[rule], f"{label} {rule} rule")
        for rule in RULE_ORDER
    }
    params = refusal_params(text, label)
    for rule in sorted(positions, key=positions.get):
        verdict = RULE_PREDICATES[rule](run, params)
        if verdict is not None:
            return verdict
    raise AssertionError(f"{label}: no rule of Step 6 handled the run")


REFUSAL_LINE = (
    "ERROR: This content was flagged for possible cybersecurity risk. "
    "If this seems wrong, try rephrasing your request."
)

# Sample runs, named by the test scenario they realize.
TS1_REFUSAL = sample_run(
    1, False, ["OpenAI Codex v0.0.0 (research preview)", REFUSAL_LINE]
)
TS2_PHRASE_ON_OTHER_LINE = sample_run(
    1,
    False,
    [
        "The reviewed file says: this content was flagged for possible "
        "cybersecurity risk.",
        "ERROR: stream disconnected before completion",
    ],
)
TS2_LEADING_WHITESPACE = sample_run(1, False, ["  " + REFUSAL_LINE])
TS3_MIXED_CASE = sample_run(
    1,
    False,
    [
        "ERROR: This content was Flagged For Possible Cybersecurity Risk. "
        "If this seems wrong, try rephrasing your request."
    ],
)
TS4_PARSED_WITH_PHRASE = sample_run(
    0,
    True,
    [
        '{"findings": [{"title": "echoes flagged for possible cybersecurity '
        'risk"}], "summary": "flagged for possible cybersecurity risk"}'
    ],
)
TS5_TIMEOUT_WITH_REFUSAL = sample_run(124, False, [REFUSAL_LINE])
TS6_REFUSAL_AND_RATE_LIMIT = sample_run(
    1, False, [REFUSAL_LINE, "usage limit reached: rate limit exceeded"]
)
PLAIN_RATE_LIMIT = sample_run(1, False, ["ERROR: rate limit exceeded"])
PLAIN_MODEL_UNSUPPORTED = sample_run(
    1,
    False,
    ["ERROR: The model is not supported when using Codex"],
    model_supplied=True,
    model="some-model",
)
PLAIN_FAILURE = sample_run(1, False, ["ERROR: stream disconnected"])


# ---------------------------------------------------------------------------
# Forged Step 6 texts (AC-6)
# ---------------------------------------------------------------------------


def _assert_rejects(matcher, real, forged, label):
    """Negative proof: `matcher` accepts the real text, `forged` differs from
    it, and `matcher` rejects `forged`."""
    matcher(real, f"{label}: real text")
    if forged == real:
        raise AssertionError(f"{label}: the forgery did not change the text")
    try:
        matcher(forged, label)
    except AssertionError:
        return
    raise AssertionError(f"{label}: the matcher accepted the forged text")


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


def _spans_of(lines):
    """(start, end) of each top-level bullet in `lines`."""
    starts = [i for i, line in enumerate(lines) if line.startswith("- ")]
    return list(zip(starts, starts[1:] + [len(lines)]))


def _step6_lines(text):
    """(text before Step 6, lines of Step 6)."""
    start = text.index(STEP6_HEADING)
    return text[:start], text[start:].splitlines(keepends=True)


def _span_holding(lines, needle):
    for span in _spans_of(lines):
        if needle in _normalize("".join(lines[span[0] : span[1]])):
            return span
    raise AssertionError(f"no Step 6 bullet holds {needle!r}")


def _edit_refusal_bullet(text, edit):
    """`text` with `edit` applied to the refusal bullet only."""
    head, lines = _step6_lines(text)
    start, end = _span_holding(lines, REFUSAL_OBJECT)
    edited = edit("".join(lines[start:end]))
    return head + "".join(lines[:start]) + edited + "".join(lines[end:])


def _move_refusal_after_rate_limit(text):
    """A forged agent text whose Step 6 runs the rate-limit rule before the
    refusal rule."""
    head, lines = _step6_lines(text)
    start, end = _span_holding(lines, REFUSAL_OBJECT)
    refusal = lines[start:end]
    rest = lines[:start] + lines[end:]
    rate_end = _span_holding(rest, RATE_LIMIT_OBJECT)[1]
    return head + "".join(rest[:rate_end] + refusal + rest[rate_end:])


def _duplicate_refusal_bullet(text):
    head, lines = _step6_lines(text)
    start, end = _span_holding(lines, REFUSAL_OBJECT)
    return head + "".join(lines[:end] + lines[start:end] + lines[end:])


def _forge_refusal_object(text, old, new):
    forged_object = REFUSAL_OBJECT.replace(old, new)
    if forged_object == REFUSAL_OBJECT:
        raise AssertionError(f"forgery anchor not found in L1: {old!r}")
    return text.replace(REFUSAL_OBJECT, forged_object)


def _read_whole_output(text):
    """A forged agent text whose refusal rule reads the whole output instead
    of only the `ERROR: ` lines."""

    def edit(bullet):
        bullet = _replace_flexible(
            bullet,
            "Look only at lines that begin with",
            "Look at every line, including those that begin with",
        )
        return _replace_flexible(bullet, "; every other line is ignored", "")

    return _edit_refusal_bullet(text, edit)


def _drop_role_split_statement(text):
    return _replace_flexible(
        text,
        "The reviewer does not rephrase the request and retry, and does not "
        "choose another model or chain entry: the orchestrator selects the "
        "next entry.",
        "",
    )


def _add_exit_code_condition(text):
    return _replace_flexible(
        text,
        "- Only when the parse fails: check for a cyber_policy refusal.",
        "- Only when the parse fails and the wrapper exit code is non-zero: "
        "check for a cyber_policy refusal.",
    )


def _revert_non_json_condition(text):
    return _replace_flexible(
        text,
        "none of the refusal, rate-limit and unsupported-model rules above",
        "neither the rate-limit rule nor the unsupported-model rule above",
    )


def _change_one_word(text):
    """The text with one word of the refusal bullet changed."""
    return _replace_flexible(text, "can still forge", "can still fake", count=1)


# ---------------------------------------------------------------------------
# Tests on the real files
# ---------------------------------------------------------------------------


class TestRefusalRuleContent(unittest.TestCase):
    """AC-1 and AC-2 on both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac1_refusal_rule_detects_error_lines_and_returns_l1(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_refusal_detection(text, f"AC-1 {plugin}")

    def test_ac2_refusal_rule_states_role_split_and_no_exit_code_condition(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_refusal_role_split(text, f"AC-2 {plugin}")


class TestStep6Order(unittest.TestCase):
    """AC-3 on both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac3_rules_run_in_the_required_order(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_step6_rule_order(text, f"AC-3 {plugin}")

    def test_ac3_unreworded_rules_keep_their_base_commit_text(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_unchanged_rules(text, f"AC-3 {plugin}")


class TestPluginParityAndPinnedText(unittest.TestCase):
    """AC-4 on both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac4_step6_is_identical_in_both_plugins(self):
        assert_step6_parity(
            self.texts["em-workflow"], self.texts["em-review"], "AC-4"
        )

    def test_ac4_text_before_step6_is_byte_identical_to_base_commit(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_text_before_step6_unchanged(text, plugin, f"AC-4 {plugin}")


class TestReferenceEvaluator(unittest.TestCase):
    """AC-5: the evaluator, driven by the real Step 6 of each plugin,
    classifies the sample runs."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def _classify_all(self, run):
        return {
            plugin: classify_run(text, run, f"AC-5 {plugin}")
            for plugin, text in self.texts.items()
        }

    def _assert_all(self, run, expected):
        for plugin, result in self._classify_all(run).items():
            with self.subTest(plugin=plugin):
                self.assertEqual(expected, result)

    def test_ts1_failed_parse_with_refusal_line_is_cyber_policy_refused(self):
        self._assert_all(TS1_REFUSAL, REFUSAL_OBJECT)

    def test_ts2_phrase_on_a_line_without_the_prefix_is_not_a_refusal(self):
        self._assert_all(TS2_PHRASE_ON_OTHER_LINE, NON_JSON_OBJECT)

    def test_ts2_leading_whitespace_before_the_prefix_is_not_a_refusal(self):
        self._assert_all(TS2_LEADING_WHITESPACE, NON_JSON_OBJECT)

    def test_ts3_phrase_in_mixed_case_is_a_refusal(self):
        self._assert_all(TS3_MIXED_CASE, REFUSAL_OBJECT)

    def test_ts4_successful_parse_containing_the_phrase_is_normal(self):
        self._assert_all(TS4_PARSED_WITH_PHRASE, "normal")

    def test_ts5_exit_code_124_with_refusal_line_is_the_timeout_skip(self):
        self._assert_all(TS5_TIMEOUT_WITH_REFUSAL, TIMEOUT_OBJECT)

    def test_ts6_refusal_line_with_rate_limit_text_is_cyber_policy_refused(self):
        self._assert_all(TS6_REFUSAL_AND_RATE_LIMIT, REFUSAL_OBJECT)

    def test_runs_without_a_refusal_keep_their_other_classification(self):
        self._assert_all(PLAIN_RATE_LIMIT, RATE_LIMIT_OBJECT)
        self._assert_all(PLAIN_MODEL_UNSUPPORTED, MODEL_UNSUPPORTED_OBJECT)
        self._assert_all(PLAIN_FAILURE, NON_JSON_OBJECT)

    def test_evaluator_reads_prefix_phrase_and_case_rule_from_the_bullet(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                params = refusal_params(text, f"AC-5 {plugin}")
                self.assertEqual("ERROR: ", params.prefix)
                self.assertEqual(
                    "flagged for possible cybersecurity risk", params.phrase
                )
                self.assertTrue(params.case_insensitive)
                self.assertTrue(params.restricted)


# ---------------------------------------------------------------------------
# Negative proofs (AC-6)
# ---------------------------------------------------------------------------


class TestMatchersRejectForgedStep6Texts(unittest.TestCase):
    """AC-6: each matcher accepts the real text and rejects the forgery it
    claims to guard against."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_refusal_rule_after_the_rate_limit_rule_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _move_refusal_after_rate_limit(text)
                _assert_rejects(
                    assert_step6_rule_order, text, forged, "forged refusal-late"
                )

    def test_changed_skip_reason_in_l1_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _forge_refusal_object(
                    text,
                    '"skip_reason": "cyber_policy_refused"',
                    '"skip_reason": "harness_unavailable"',
                )
                _assert_rejects(
                    assert_refusal_detection, text, forged, "forged skip_reason"
                )

    def test_changed_summary_in_l1_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _forge_refusal_object(
                    text,
                    '"summary": "skipped: codex refused by cyber_policy"',
                    '"summary": "skipped: codex refused"',
                )
                _assert_rejects(
                    assert_refusal_detection, text, forged, "forged summary"
                )

    def test_changed_skipped_value_in_l1_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _forge_refusal_object(
                    text, '"skipped": true', '"skipped": false'
                )
                _assert_rejects(
                    assert_refusal_detection, text, forged, "forged skipped"
                )

    def test_reading_the_whole_output_instead_of_error_lines_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _read_whole_output(text)
                _assert_rejects(
                    assert_refusal_detection, text, forged, "forged whole-output"
                )

    def test_removed_no_rephrase_and_no_model_statement_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _drop_role_split_statement(text)
                _assert_rejects(
                    assert_refusal_role_split, text, forged, "forged role split"
                )

    def test_exit_code_condition_in_the_refusal_rule_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _add_exit_code_condition(text)
                _assert_rejects(
                    assert_refusal_role_split, text, forged, "forged exit-code"
                )

    def test_second_refusal_bullet_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _duplicate_refusal_bullet(text)
                _assert_rejects(
                    assert_refusal_detection, text, forged, "forged duplicate"
                )

    def test_non_json_rule_that_ignores_the_refusal_rule_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _revert_non_json_condition(text)
                _assert_rejects(
                    assert_step6_rule_order, text, forged, "forged non-JSON"
                )

    def test_changed_unreworded_rule_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text, "Never retry with another model", "Retry with another model"
                )
                _assert_rejects(
                    assert_unchanged_rules, text, forged, "forged unreworded rule"
                )

    def test_edit_before_the_step6_heading_is_rejected(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = text.replace("## Step 5: Execute Codex", "## Step 5: Run Codex")
                _assert_rejects(
                    lambda candidate, label, plugin=plugin: (
                        assert_text_before_step6_unchanged(candidate, plugin, label)
                    ),
                    text,
                    forged,
                    "forged pre-Step-6 text",
                )

    def test_one_word_difference_between_the_plugins_is_rejected(self):
        real_a = self.texts["em-workflow"]
        real_b = self.texts["em-review"]
        assert_step6_parity(real_a, real_b, "real texts")
        forged_b = _change_one_word(real_b)
        self.assertNotEqual(real_b, forged_b)
        with self.assertRaises(AssertionError):
            assert_step6_parity(real_a, forged_b, "forged parity")


class TestEvaluatorFollowsTheDocument(unittest.TestCase):
    """AC-6: the evaluator's result changes when the document it reads
    changes, so it cannot pass for a reason unrelated to Step 6."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def _assert_flips(self, forge, run, real_result, forged_result):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = forge(text)
                self.assertNotEqual(text, forged)
                self.assertEqual(real_result, classify_run(text, run, plugin))
                self.assertEqual(forged_result, classify_run(forged, run, plugin))

    def test_refusal_rule_after_the_rate_limit_rule_flips_ts6(self):
        self._assert_flips(
            _move_refusal_after_rate_limit,
            TS6_REFUSAL_AND_RATE_LIMIT,
            REFUSAL_OBJECT,
            RATE_LIMIT_OBJECT,
        )

    def test_whole_output_reading_flips_ts2(self):
        self._assert_flips(
            _read_whole_output,
            TS2_PHRASE_ON_OTHER_LINE,
            NON_JSON_OBJECT,
            REFUSAL_OBJECT,
        )

    def test_dropping_the_case_rule_flips_ts3(self):
        self._assert_flips(
            lambda text: _edit_refusal_bullet(
                text, lambda bullet: _replace_flexible(bullet, ", case-insensitively", "")
            ),
            TS3_MIXED_CASE,
            REFUSAL_OBJECT,
            NON_JSON_OBJECT,
        )

    def test_changing_the_quoted_phrase_flips_ts1(self):
        self._assert_flips(
            lambda text: _edit_refusal_bullet(
                text,
                lambda bullet: _replace_flexible(
                    bullet,
                    "`flagged for possible cybersecurity risk`",
                    "`flagged for review`",
                ),
            ),
            TS1_REFUSAL,
            REFUSAL_OBJECT,
            NON_JSON_OBJECT,
        )

    def test_changing_the_quoted_prefix_flips_ts1(self):
        self._assert_flips(
            lambda text: _edit_refusal_bullet(
                text,
                lambda bullet: _replace_flexible(
                    bullet, "begin with `ERROR: `", "begin with `WARNING: `"
                ),
            ),
            TS1_REFUSAL,
            REFUSAL_OBJECT,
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
