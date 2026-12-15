"""Tests for task0001 (large-diff-review-coverage): Codex reviewer timeout and
non-JSON skip handling in em-workflow and em-review.

Covers the task0001 Acceptance Criteria
(feature-docs/large-diff-review-coverage/tasks/task0001.md):

- AC-1 (FR1): in both codex-reviewer agents, the first rule of Step 6 checks
  wrapper exit code 124 before any JSON parse, returns exactly the timeout
  skip object, decides on the exit code only, and discards partial findings.
- AC-2 (FR2): in both agents, output that fails to parse and matches neither
  the rate-limit nor the unsupported-model rule returns exactly the non-JSON
  skip object; the old non-JSON object with `skipped` false appears nowhere.
- AC-3: the rate-limit and unsupported-model rules keep their objects
  byte-identical and sit after the exit-124 rule and the parse rule.
- AC-4 (FR10): em-workflow's review-protocol.md names the timeout and
  non-JSON cases under `harness_unavailable`, lists five retryable values
  including `review_data_too_large` and `contributor_consent_missing`, and
  keeps `scratchpad_unavailable` non-retryable.
- AC-5 (FR17): em-review's review-protocol.md names the timeout and non-JSON
  cases under `harness_unavailable`, keeps exactly four retryable values
  (including `contributor_consent_missing`) with `review_data_too_large`
  non-retryable, and no em-review file mentions shards or a dispatch cap.
- AC-7: this module checks AC-1 to AC-5 on the real files, including the
  order inside Step 6, and its matchers reject forged texts (parse-first
  order, the old non-JSON object, a four-value em-workflow retryable set).

Refreshed by feature-docs/muse-guard-deny-recovery/tasks/task0002.md (FR1,
FR2, FR9): both protocols gained the retryable `skip_reason`
`contributor_consent_missing` (em-workflow now five retryable values,
em-review four), the new bullet's skip object is pinned verbatim, and each
new pin is paired with forged texts the matcher rejects.

Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR7): both
protocols dropped the retryable `skip_reason` values `contributor_consent_missing`
and `review_data_too_large`, so each holds the same four retryable values
(`harness_unavailable`, `cyber_policy_refused`, `rate_limited`,
`budget_exhausted`) and the same non-retryable statement for
`scratchpad_unavailable`. The pins of the removed bullets are replaced by
matchers that reject a retired value anywhere in the Skip Semantics, and the
set forgeries now add a retired value or drop a kept one.

All checks are text inspection over whitespace-normalized text. Order checks
compare positions inside the Step 6 section, which runs from the Step 6
heading to the end of the file.
"""

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PLUGINS = ("em-workflow", "em-review")

AGENT_PATHS = {
    plugin: REPO_ROOT / plugin / "agents" / "codex-reviewer.md" for plugin in PLUGINS
}
PROTOCOL_PATHS = {
    plugin: REPO_ROOT / plugin / "references" / "review-protocol.md"
    for plugin in PLUGINS
}

STEP6_HEADING = "## Step 6: Parse and return"
SKIP_SEMANTICS_HEADING = "## Skip Semantics"

# The skip objects of Step 6, exactly as returned.
TIMEOUT_OBJECT = (
    '{"findings": [], "summary": "skipped: codex timed out", "skipped": true, '
    '"skip_reason": "harness_unavailable", "source": "codex"}'
)
NON_JSON_OBJECT = (
    '{"findings": [], "summary": "skipped: codex returned non-JSON output", '
    '"skipped": true, "skip_reason": "harness_unavailable", "source": "codex"}'
)
RATE_LIMIT_OBJECT = (
    '{"findings": [], "summary": "skipped: codex rate limited", "skipped": true, '
    '"skip_reason": "rate_limited", "source": "codex"}'
)
MODEL_UNSUPPORTED_OBJECT = (
    '{"findings": [], "summary": "skipped: codex model unsupported", '
    '"skipped": true, "skip_reason": "harness_unavailable", "source": "codex"}'
)
# The object the non-JSON rule returned before this task: a clean-looking
# result with `skipped` false.
OLD_NON_JSON_OBJECT = (
    '{"findings": [], "summary": "codex returned non-JSON output", '
    '"skipped": false, "skip_reason": null, "source": "codex"}'
)

# Anchor of the parse rule, the second rule of Step 6.
PARSE_ANCHOR = "parse Codex's JSON"

# Key terms the first rule of Step 6 must carry (AC-1).
FIRST_RULE_PHRASES = (
    "exit code 124",
    "before any JSON parse",
    "never from the output text",
    "discard",
    "partial findings",
    "valid JSON",
)

RETRYABLE_STATEMENT_RE = re.compile(
    r"These (\w+) `skip_reason` values are the \*\*retryable\*\* set"
)
SKIP_REASON_RE = re.compile(r'skip_reason"?:\s*"([a-z_]+)"')

# Refreshed by feature-docs/security-review-cyber-policy-refusal/tasks/task0003.md
# (FR4): both protocols gained the retryable `skip_reason`
# `cyber_policy_refused`, so em-workflow's retryable set holds six values and
# em-review's holds five. The new bullet itself is pinned by
# tests/test_cyber_policy_refused_skip_semantics.py.
# Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR7): both
# protocols hold the same four values.
EM_WORKFLOW_RETRYABLE = {
    "harness_unavailable",
    "cyber_policy_refused",
    "rate_limited",
    "budget_exhausted",
}
EM_REVIEW_RETRYABLE = {
    "harness_unavailable",
    "cyber_policy_refused",
    "rate_limited",
    "budget_exhausted",
}

# The two values that left the vocabulary (retire-muse-spark FR7). Neither is
# a retryable value any more, and no Skip Semantics bullet may name them.
RETIRED_SKIP_VALUES = ("contributor_consent_missing", "review_data_too_large")
FOUR_VALUE_NON_RETRYABLE_STATEMENT = (
    "`scratchpad_unavailable`, like every value outside the four above, is NOT retryable"
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def _step6_section(text):
    """The Step 6 section: from its heading to the end of the file."""
    if STEP6_HEADING not in text:
        raise AssertionError(f"missing heading {STEP6_HEADING!r}")
    return text[text.index(STEP6_HEADING) :]


def _skip_semantics_section(text):
    """The Skip Semantics section: from its heading to the next `## `
    heading or the end of the file."""
    if SKIP_SEMANTICS_HEADING not in text:
        raise AssertionError(f"missing heading {SKIP_SEMANTICS_HEADING!r}")
    start = text.index(SKIP_SEMANTICS_HEADING)
    following = re.search(r"^## ", text[start + len(SKIP_SEMANTICS_HEADING) :], re.M)
    if following is None:
        return text[start:]
    return text[start : start + len(SKIP_SEMANTICS_HEADING) + following.start()]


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
# Step 6 matchers (AC-1, AC-2, AC-3)
# ---------------------------------------------------------------------------


def _position(step6_normalized, needle, label):
    if step6_normalized.count(needle) != 1:
        raise AssertionError(
            f"{label}: expected exactly one occurrence in Step 6, found "
            f"{step6_normalized.count(needle)}"
        )
    return step6_normalized.index(needle)


def assert_exit_124_rule_first(text, label):
    """AC-1: the first rule of Step 6 checks wrapper exit code 124 before any
    JSON parse and returns exactly the timeout skip object."""
    first = _top_level_bullets(_step6_section(text))[0]
    if TIMEOUT_OBJECT not in first:
        raise AssertionError(
            f"{label}: the first rule of Step 6 does not return exactly the "
            "timeout skip object"
        )
    for phrase in FIRST_RULE_PHRASES:
        if phrase not in first:
            raise AssertionError(
                f"{label}: the first rule of Step 6 does not state {phrase!r}"
            )


def assert_exit_124_precedes_parse(text, label):
    """AC-1: within Step 6 the timeout object comes before the parse rule."""
    step6 = _normalize(_step6_section(text))
    timeout_at = _position(step6, TIMEOUT_OBJECT, f"{label} timeout object")
    parse_at = _position(step6, PARSE_ANCHOR, f"{label} parse rule")
    if timeout_at > parse_at:
        raise AssertionError(
            f"{label}: the parse rule comes before the exit-124 rule in Step 6"
        )


def assert_non_json_rule(text, label):
    """AC-2: the non-JSON rule returns exactly the non-JSON skip object, only
    after a failed parse that matched none of the refusal, rate-limit and
    unsupported-model rules; the old object appears nowhere."""
    normalized = _normalize(text)
    if OLD_NON_JSON_OBJECT in normalized:
        raise AssertionError(f"{label}: the old non-JSON object is still present")
    if re.search(r'\{[^{}]*non-JSON[^{}]*"skipped": false[^{}]*\}', normalized):
        raise AssertionError(
            f"{label}: an object with non-JSON output and `skipped` false remains"
        )
    step6 = _normalize(_step6_section(text))
    non_json_at = _position(step6, NON_JSON_OBJECT, f"{label} non-JSON object")
    rate_at = _position(step6, RATE_LIMIT_OBJECT, f"{label} rate-limit object")
    model_at = _position(
        step6, MODEL_UNSUPPORTED_OBJECT, f"{label} unsupported-model object"
    )
    if non_json_at < rate_at or non_json_at < model_at:
        raise AssertionError(
            f"{label}: the non-JSON rule comes before the rate-limit or "
            "unsupported-model rule"
        )
    bullet = next(
        b for b in _top_level_bullets(_step6_section(text)) if NON_JSON_OBJECT in b
    )
    # Refreshed by feature-docs/security-review-cyber-policy-refusal/tasks/task0002.md
    # (FR3): the non-JSON bullet now applies only when the parse fails and
    # none of the refusal, rate-limit and unsupported-model rules matched, so
    # the condition word is "none of" in place of "neither". The other checks
    # of this matcher are unchanged.
    for phrase in ("parse fails", "none of"):
        if phrase not in bullet:
            raise AssertionError(
                f"{label}: the non-JSON rule does not state {phrase!r}"
            )


def assert_rate_limit_and_model_rules_after_parse(text, label):
    """AC-3: both rules keep their objects and apply only after the exit-124
    rule and a failed parse."""
    step6 = _normalize(_step6_section(text))
    timeout_at = _position(step6, TIMEOUT_OBJECT, f"{label} timeout object")
    parse_at = _position(step6, PARSE_ANCHOR, f"{label} parse rule")
    rate_at = _position(step6, RATE_LIMIT_OBJECT, f"{label} rate-limit object")
    model_at = _position(
        step6, MODEL_UNSUPPORTED_OBJECT, f"{label} unsupported-model object"
    )
    if not (timeout_at < parse_at < rate_at and parse_at < model_at):
        raise AssertionError(
            f"{label}: the rate-limit and unsupported-model rules do not both "
            "follow the exit-124 rule and the parse rule"
        )
    bullets = _top_level_bullets(_step6_section(text))
    rate_bullet = next(b for b in bullets if RATE_LIMIT_OBJECT in b)
    model_bullet = next(b for b in bullets if MODEL_UNSUPPORTED_OBJECT in b)
    if not rate_bullet.startswith("- Only when the parse fails:"):
        raise AssertionError(
            f"{label}: the rate-limit rule is not limited to a failed parse"
        )
    if not model_bullet.startswith("- Only when the parse fails, `model` was supplied"):
        raise AssertionError(
            f"{label}: the unsupported-model rule is not limited to a failed parse"
        )
    if "other than 124" not in model_bullet:
        raise AssertionError(
            f"{label}: the unsupported-model rule does not exclude exit code 124"
        )


# ---------------------------------------------------------------------------
# Skip Semantics matchers (AC-4, AC-5)
# ---------------------------------------------------------------------------


def _harness_unavailable_bullet(bullets):
    return next(
        (b for b in bullets if '"skip_reason": "harness_unavailable"' in b), None
    )


# Refreshed by feature-docs/classify-codex-output/tasks/task0002.md (FR6, FR7,
# FR9): the codex part of the `harness_unavailable` bullet names the
# classification script and its three results, and no longer states the hand
# conditions (wrapper exit code 124, output that is not parseable JSON). The
# agy part and the skip object stay word for word.
AGY_HARNESS_PART = (
    "agy: wrapper script or CLI missing, or any wrapper exit code other than 0 "
    "and 75, a timeout (124) included"
)
CODEX_HARNESS_PART_PHRASES = (
    "wrapper script or CLI missing",
    "the classification script `scripts/classify-codex-output.py` returns its",
    "timeout",
    "unsupported-model",
    "non-JSON-output result",
    "the script itself fails",
)
HAND_CONDITION_PHRASES_IN_HARNESS_BULLET = ("exit code 124", "parseable JSON")
HARNESS_UNAVAILABLE_OBJECT = (
    '{"findings": [], "summary": "skipped: codex-cli unavailable", "skipped": true, '
    '"skip_reason": "harness_unavailable", "source": "codex"}'
)


def _codex_part_of_harness_bullet(bullet, label):
    """The codex part of the whitespace-normalized `harness_unavailable`
    bullet: the text after `; codex: ` up to the closing `):`."""
    marker = "; codex: "
    if marker not in bullet:
        raise AssertionError(
            f"{label}: the `harness_unavailable` bullet has no codex part"
        )
    return bullet.split(marker, 1)[1].split("):", 1)[0]


def assert_harness_unavailable_names_timeout_and_non_json(text, label):
    """AC-4 / AC-5 (refreshed by classify-codex-output task0002, FR6, FR7): the
    codex part of the `harness_unavailable` bullet keeps `wrapper script or CLI
    missing`, names the classification script with its timeout, unsupported-model
    and non-JSON-output results and the script's own failure, and states
    neither `exit code 124` nor `parseable JSON`; the agy part and the skip
    object stay word for word."""
    bullets = _top_level_bullets(_skip_semantics_section(text))
    bullet = _harness_unavailable_bullet(bullets)
    if bullet is None:
        raise AssertionError(f"{label}: no `harness_unavailable` bullet")
    codex_part = _codex_part_of_harness_bullet(bullet, label)
    for phrase in CODEX_HARNESS_PART_PHRASES:
        if phrase not in codex_part:
            raise AssertionError(
                f"{label}: the codex part of the `harness_unavailable` bullet "
                f"does not state {phrase!r}"
            )
    for phrase in HAND_CONDITION_PHRASES_IN_HARNESS_BULLET:
        if phrase in bullet:
            raise AssertionError(
                f"{label}: the `harness_unavailable` bullet still states the "
                f"hand condition {phrase!r}"
            )
    if AGY_HARNESS_PART not in bullet:
        raise AssertionError(
            f"{label}: the agy part of the `harness_unavailable` bullet changed"
        )
    if HARNESS_UNAVAILABLE_OBJECT not in bullet:
        raise AssertionError(
            f"{label}: the `harness_unavailable` skip object changed"
        )


def _retryable_group(bullets):
    """(statement count word, set of skip_reason values from the
    `harness_unavailable` bullet through the bullet holding the retryable-set
    statement, index of that bullet)."""
    start = next(
        (i for i, b in enumerate(bullets) if '"skip_reason": "harness_unavailable"' in b),
        None,
    )
    end = next((i for i, b in enumerate(bullets) if RETRYABLE_STATEMENT_RE.search(b)), None)
    if start is None or end is None or end < start:
        raise AssertionError("retryable-set statement not found after the first harness bullet")
    word = RETRYABLE_STATEMENT_RE.search(bullets[end]).group(1)
    values = set()
    for bullet in bullets[start : end + 1]:
        values.update(SKIP_REASON_RE.findall(bullet))
    return word, values, end


def _assert_retryable_set(text, label, expected, count_word):
    bullets = _top_level_bullets(_skip_semantics_section(text))
    word, values, end = _retryable_group(bullets)
    if word != count_word:
        raise AssertionError(
            f"{label}: the retryable-set statement says {word!r} values, "
            f"expected {count_word!r}"
        )
    if values != expected:
        raise AssertionError(
            f"{label}: the retryable values are {sorted(values)}, "
            f"expected {sorted(expected)}"
        )
    statement_bullet = bullets[end]
    if "walks the perspective's fallback chain on exactly these strings" not in (
        statement_bullet
    ):
        raise AssertionError(
            f"{label}: the retryable-set statement lost the chain-walk sentence"
        )
    return bullets, end


def _assert_four_value_retryable_set(text, label, expected):
    bullets, end = _assert_retryable_set(text, label, expected, "four")
    after = " ".join(bullets[end + 1 :])
    if FOUR_VALUE_NON_RETRYABLE_STATEMENT not in after:
        raise AssertionError(
            f"{label}: `scratchpad_unavailable` is not stated non-retryable "
            "against the four-value set"
        )
    if 'skip_reason: "scratchpad_unavailable"' not in " ".join(bullets):
        raise AssertionError(
            f"{label}: the `scratchpad_unavailable` bullet is missing"
        )
    return bullets, end


def assert_em_workflow_retryable_set(text, label):
    """AC-4: four retryable values; `scratchpad_unavailable` stays
    non-retryable."""
    # Refreshed by retire-muse-spark task0003 (FR7): `review_data_too_large`
    # and `contributor_consent_missing` left the set, so it holds four values
    # and the non-retryable statement is measured against "four".
    _assert_four_value_retryable_set(text, label, EM_WORKFLOW_RETRYABLE)
    assert_no_retired_skip_reason(text, label)


def assert_em_review_retryable_set(text, label):
    """AC-5: the same four retryable values; `scratchpad_unavailable` stays
    non-retryable."""
    # Refreshed by retire-muse-spark task0003 (FR7): em-review's set equals
    # em-workflow's, and `review_data_too_large` is no longer a value at all.
    _assert_four_value_retryable_set(text, label, EM_REVIEW_RETRYABLE)
    assert_no_retired_skip_reason(text, label)


def assert_no_retired_skip_reason(text, label):
    """FR7: no Skip Semantics bullet names `contributor_consent_missing` or
    `review_data_too_large`, inside or outside the retryable group."""
    bullets = _top_level_bullets(_skip_semantics_section(text))
    for value in RETIRED_SKIP_VALUES:
        named = [i for i, b in enumerate(bullets) if value in b]
        if named:
            raise AssertionError(
                f"{label}: Skip Semantics bullet(s) {named} still name {value!r}"
            )
    section = _skip_semantics_section(text)
    for value in RETIRED_SKIP_VALUES:
        if value in section:
            raise AssertionError(f"{label}: the Skip Semantics still names {value!r}")


SHARD_TERMS_RE = re.compile(r"shard|dispatch[\s-]+cap", re.I)


def find_shard_terms(text):
    """Mentions of shards or a dispatch cap in `text`."""
    return SHARD_TERMS_RE.findall(text)


def _em_review_text_files():
    root = REPO_ROOT / "em-review"
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    )


# ---------------------------------------------------------------------------
# Real files
# ---------------------------------------------------------------------------


class TestStep6ExitCode124Rule(unittest.TestCase):
    """AC-1 on both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac1_first_rule_returns_timeout_object_on_exit_124(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_exit_124_rule_first(text, f"AC-1 {plugin}")

    def test_ac1_exit_124_rule_precedes_the_parse_rule(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_exit_124_precedes_parse(text, f"AC-1 {plugin}")


class TestStep6NonJsonRule(unittest.TestCase):
    """AC-2 on both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac2_non_json_returns_skip_object_and_old_object_is_gone(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_non_json_rule(text, f"AC-2 {plugin}")


class TestStep6RateLimitAndModelRules(unittest.TestCase):
    """AC-3 on both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac3_rules_keep_objects_and_follow_exit_124_and_parse(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_rate_limit_and_model_rules_after_parse(text, f"AC-3 {plugin}")

    def test_step6_text_is_identical_in_both_agents(self):
        step6 = {
            plugin: _normalize(_step6_section(text))
            for plugin, text in self.texts.items()
        }
        self.assertEqual(step6["em-workflow"], step6["em-review"])


class TestEmWorkflowProtocolSkipSemantics(unittest.TestCase):
    """AC-4 on em-workflow's review-protocol.md."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PROTOCOL_PATHS["em-workflow"])

    def test_ac4_harness_unavailable_names_timeout_and_non_json(self):
        # Refreshed by feature-docs/classify-codex-output/tasks/task0002.md
        # (FR6, FR7, FR9): the matcher requires the classification script
        # statement and the words timeout and non-JSON in the codex part, and
        # rejects the hand conditions.
        assert_harness_unavailable_names_timeout_and_non_json(
            self.text, "AC-4 em-workflow"
        )

    def test_ac4_four_retryable_values_with_scratchpad_non_retryable(self):
        # Name kept for records that cite it; the set is four values again
        # since retire-muse-spark task0003 (FR7).
        assert_em_workflow_retryable_set(self.text, "AC-4 em-workflow")

    def test_fr1_contributor_consent_bullet_in_retryable_group(self):
        # Name kept for records that cite it. Refreshed by retire-muse-spark
        # task0003 (FR7): the contributor-consent bullet is gone, so this now
        # pins that no retired value is named in the Skip Semantics.
        assert_no_retired_skip_reason(self.text, "FR1 em-workflow")


class TestEmReviewProtocolSkipSemantics(unittest.TestCase):
    """AC-5 on em-review's review-protocol.md and the em-review file set."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PROTOCOL_PATHS["em-review"])

    def test_ac5_harness_unavailable_names_timeout_and_non_json(self):
        # Refreshed by feature-docs/classify-codex-output/tasks/task0002.md
        # (FR6, FR7, FR9): see the AC-4 test of the em-workflow protocol.
        assert_harness_unavailable_names_timeout_and_non_json(
            self.text, "AC-5 em-review"
        )

    def test_ac5_three_retryable_values_with_review_data_too_large_non_retryable(self):
        # Name kept for records that cite it; the set is four values since
        # retire-muse-spark task0003 (FR7), and `review_data_too_large` is no
        # longer a value at all.
        assert_em_review_retryable_set(self.text, "AC-5 em-review")

    def test_fr2_contributor_consent_bullet_in_retryable_group(self):
        # Name kept for records that cite it. Refreshed by retire-muse-spark
        # task0003 (FR7): the contributor-consent bullet is gone, so this now
        # pins that no retired value is named in the Skip Semantics.
        assert_no_retired_skip_reason(self.text, "FR2 em-review")

    def test_ac5_no_em_review_file_mentions_shards_or_a_dispatch_cap(self):
        files = _em_review_text_files()
        self.assertTrue(files, "no em-review files found")
        for path in files:
            with self.subTest(path=str(path.relative_to(REPO_ROOT))):
                text = path.read_text(encoding="utf-8", errors="replace")
                self.assertEqual([], find_shard_terms(text))


# ---------------------------------------------------------------------------
# Negative proofs: each matcher rejects the forged text it claims to guard
# against (AC-7).
# ---------------------------------------------------------------------------


def _assert_rejects(matcher, real, forged, label):
    """Negative proof: `matcher` accepts the real text, `forged` differs from
    it, and `matcher` rejects `forged`. Accepting the real text first keeps
    the proof from passing for an unrelated reason."""
    matcher(real, f"{label}: real text")
    if forged == real:
        raise AssertionError(f"{label}: the forgery did not change the text")
    try:
        matcher(forged, label)
    except AssertionError:
        return
    raise AssertionError(f"{label}: the matcher accepted the forged text")


def _replace_flexible(text, phrase, replacement):
    """Replace `phrase` wherever it appears, whatever line wrapping splits it."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    return re.sub(pattern, lambda _match: replacement, text)


def _step6_bullet_line_ranges(text):
    """(head, lines of Step 6, [start index of each top-level bullet])."""
    start = text.index(STEP6_HEADING)
    lines = text[start:].splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.startswith("- ")]
    return text[:start], lines, starts


def _swap_first_two_step6_bullets(text):
    """A forged agent text whose Step 6 puts the parse rule before the
    exit-124 rule."""
    head, lines, starts = _step6_bullet_line_ranges(text)
    first, second, third = starts[0], starts[1], starts[2]
    swapped = lines[:first] + lines[second:third] + lines[first:second] + lines[third:]
    return head + "".join(swapped)


def _move_timeout_rule_last(text):
    """A forged agent text whose exit-124 rule is the last rule of Step 6."""
    head, lines, starts = _step6_bullet_line_ranges(text)
    first, second = starts[0], starts[1]
    return head + "".join(lines[:first] + lines[second:] + lines[first:second])


def _retired_bullet_lines(value):
    return [
        "- **A harness reviewer (agy / codex)** whose call was refused:\n",
        '  `{"findings": [], "summary": "skipped: forged", "skipped": true, '
        f'"skip_reason": "{value}", "source": "<source>"}}`\n',
    ]


def _skip_semantics_bullet_starts(lines):
    section_start = next(
        i for i, line in enumerate(lines) if line.startswith(SKIP_SEMANTICS_HEADING)
    )
    return [
        i for i in range(section_start + 1, len(lines)) if lines[i].startswith("- ")
    ]


def _add_retired_bullet_in_group(text, value):
    """A forged protocol text with a bullet naming `value` inside the
    retryable group, directly before the bullet holding the retryable-set
    statement."""
    lines = text.splitlines(keepends=True)
    statement = next(
        i
        for i in _skip_semantics_bullet_starts(lines)
        if RETRYABLE_STATEMENT_RE.search(
            _normalize("".join(lines[i : _bullet_end(lines, i)]))
        )
    )
    return "".join(lines[:statement] + _retired_bullet_lines(value) + lines[statement:])


def _bullet_end(lines, start):
    end = start + 1
    while (
        end < len(lines)
        and not lines[end].startswith("- ")
        and not lines[end].startswith("## ")
    ):
        end += 1
    return end


def _add_retired_bullet_after_group(text, value):
    """A forged protocol text with a bullet naming `value` right after the
    bullet holding the retryable-set statement, outside the retryable group."""
    lines = text.splitlines(keepends=True)
    statement = next(
        i
        for i in _skip_semantics_bullet_starts(lines)
        if RETRYABLE_STATEMENT_RE.search(
            _normalize("".join(lines[i : _bullet_end(lines, i)]))
        )
    )
    end = _bullet_end(lines, statement)
    return "".join(lines[:end] + _retired_bullet_lines(value) + lines[end:])


class TestMatchersRejectForgedTexts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.agents = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}
        cls.protocols = {
            plugin: _read(path) for plugin, path in PROTOCOL_PATHS.items()
        }

    def test_parse_first_order_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _swap_first_two_step6_bullets(text)
                for matcher in (
                    assert_exit_124_rule_first,
                    assert_exit_124_precedes_parse,
                    assert_rate_limit_and_model_rules_after_parse,
                ):
                    _assert_rejects(matcher, text, forged, "forged parse-first")

    def test_exit_124_rule_placed_last_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _move_timeout_rule_last(text)
                for matcher in (
                    assert_exit_124_rule_first,
                    assert_exit_124_precedes_parse,
                    assert_rate_limit_and_model_rules_after_parse,
                ):
                    _assert_rejects(matcher, text, forged, "forged timeout-last")

    def test_exit_124_rule_that_reads_output_text_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text, "never from the output text", "from any text"
                )
                _assert_rejects(
                    assert_exit_124_rule_first, text, forged, "forged output-text"
                )

    def test_exit_124_rule_that_keeps_partial_findings_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(text, "partial findings", "findings")
                _assert_rejects(
                    assert_exit_124_rule_first, text, forged, "forged partial findings"
                )

    def test_timeout_object_that_is_not_a_skip_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = text.replace(
                    TIMEOUT_OBJECT,
                    TIMEOUT_OBJECT.replace('"skipped": true', '"skipped": false'),
                )
                _assert_rejects(
                    assert_exit_124_rule_first, text, forged, "forged timeout object"
                )

    def test_old_non_json_object_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                replaced = text.replace(NON_JSON_OBJECT, OLD_NON_JSON_OBJECT)
                _assert_rejects(
                    assert_non_json_rule, text, replaced, "forged old object replaces new"
                )
                both = text.replace(
                    NON_JSON_OBJECT, NON_JSON_OBJECT + "\n  " + OLD_NON_JSON_OBJECT
                )
                _assert_rejects(
                    assert_non_json_rule, text, both, "forged old object alongside new"
                )

    def test_rate_limit_rule_not_limited_to_a_failed_parse_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text, "- Only when the parse fails: check", "- Check"
                )
                _assert_rejects(
                    assert_rate_limit_and_model_rules_after_parse,
                    text,
                    forged,
                    "forged rate-limit rule",
                )

    def _forged_four_value_set_cases(self, real, count_word_text):
        """The forged texts every four-value matcher must reject: a changed
        count word, a changed non-retryable count, a kept value dropped, a
        retired value added (inside the group, and outside it), and a retired
        value added with a count word that agrees with it."""
        cases = [
            (
                "forged count word",
                _replace_flexible(
                    real,
                    "These four `skip_reason` values",
                    f"These {count_word_text} `skip_reason` values",
                ),
            ),
            (
                "forged non-retryable statement count word",
                _replace_flexible(
                    real, "outside the four above", f"outside the {count_word_text} above"
                ),
            ),
            (
                "forged set without budget_exhausted",
                real.replace(
                    '"skip_reason": "budget_exhausted"', '"skip_reason": "other_reason"'
                ),
            ),
        ]
        for value in RETIRED_SKIP_VALUES:
            cases.append(
                (
                    f"forged set with {value} added",
                    _add_retired_bullet_in_group(real, value),
                )
            )
            cases.append(
                (
                    f"forged set with {value} added and a matching count word",
                    _replace_flexible(
                        _add_retired_bullet_in_group(real, value),
                        "These four `skip_reason` values",
                        "These five `skip_reason` values",
                    ),
                )
            )
            cases.append(
                (
                    f"forged text with {value} added outside the group",
                    _add_retired_bullet_after_group(real, value),
                )
            )
        return cases

    def test_three_value_em_workflow_retryable_set_is_rejected(self):
        # Name kept for records that cite it. Refreshed by retire-muse-spark
        # task0003 (FR7): the em-workflow set is four values; the forgeries
        # move the count word to five, drop a kept value or add a retired one.
        real = self.protocols["em-workflow"]
        for label, forged in self._forged_four_value_set_cases(real, "five"):
            with self.subTest(forged=label):
                _assert_rejects(assert_em_workflow_retryable_set, real, forged, label)

    def test_four_value_em_review_retryable_set_is_rejected(self):
        # Name kept for records that cite it. Refreshed by retire-muse-spark
        # task0003 (FR7): the em-review set is the same four values; the
        # forgeries move the count word to five, drop a kept value or add a
        # retired one.
        real = self.protocols["em-review"]
        for label, forged in self._forged_four_value_set_cases(real, "five"):
            with self.subTest(forged=label):
                _assert_rejects(assert_em_review_retryable_set, real, forged, label)

    def test_contributor_consent_bullet_forgeries_are_rejected(self):
        # Name kept for records that cite it. Refreshed by retire-muse-spark
        # task0003 (FR7): the contributor-consent bullet is gone, so the
        # forgeries add a bullet that names a retired value, in the retryable
        # group and after it; the no-retired-value matcher rejects both.
        matchers = {
            "em-workflow": assert_em_workflow_retryable_set,
            "em-review": assert_em_review_retryable_set,
        }
        for plugin, real in self.protocols.items():
            for value in RETIRED_SKIP_VALUES:
                with self.subTest(plugin=plugin, value=value):
                    label = f"forged {value} bullet ({plugin})"
                    for where, forged in (
                        ("in the group", _add_retired_bullet_in_group(real, value)),
                        ("after the group", _add_retired_bullet_after_group(real, value)),
                    ):
                        _assert_rejects(
                            assert_no_retired_skip_reason,
                            real,
                            forged,
                            f"{label} {where}",
                        )
                        _assert_rejects(
                            matchers[plugin], real, forged, f"{label} {where}"
                        )

    def test_protocol_without_timeout_and_non_json_cases_is_rejected(self):
        # Refreshed by feature-docs/classify-codex-output/tasks/task0002.md
        # (FR6, FR7, FR9): the forgeries drop the non-JSON-output result and
        # the timeout result from the codex part; the text they replace is the
        # script statement, because `not parseable JSON` left the entry.
        cases = (
            (
                "forged missing non-JSON case",
                "non-JSON-output result",
                "unusable result",
            ),
            (
                "forged missing timeout case",
                "its timeout, unsupported-model or",
                "its unsupported-model or",
            ),
        )
        for plugin, text in self.protocols.items():
            for label, phrase, replacement in cases:
                with self.subTest(plugin=plugin, case=label):
                    forged = _replace_flexible(text, phrase, replacement)
                    _assert_rejects(
                        assert_harness_unavailable_names_timeout_and_non_json,
                        text,
                        forged,
                        label,
                    )

    def test_protocol_that_restores_a_hand_condition_is_rejected(self):
        # Added by feature-docs/classify-codex-output/tasks/task0002.md (FR6,
        # FR7, FR9): a `harness_unavailable` entry that states the wrapper exit
        # code 124 rule or the parseable-JSON rule again is rejected, even
        # when it still names the script.
        cases = (
            (
                "forged restored exit code 124",
                "or the script itself fails",
                "a timeout (wrapper exit code 124), or the script itself fails",
            ),
            (
                "forged restored parseable JSON",
                "or the script itself fails",
                "output that is not parseable JSON, or the script itself fails",
            ),
        )
        for plugin, text in self.protocols.items():
            for label, phrase, replacement in cases:
                with self.subTest(plugin=plugin, case=label):
                    forged = _replace_flexible(text, phrase, replacement)
                    _assert_rejects(
                        assert_harness_unavailable_names_timeout_and_non_json,
                        text,
                        forged,
                        label,
                    )

    def test_protocol_that_drops_the_script_statement_is_rejected(self):
        # Added by feature-docs/classify-codex-output/tasks/task0002.md (FR6,
        # FR7, FR9): the codex part that does not name the classification
        # script, or drops the script's own failure, is rejected; so is a
        # change to the agy part or to the skip object.
        cases = (
            (
                "forged script replaced by the wrapper",
                "the classification script `scripts/classify-codex-output.py` returns its",
                "the wrapper returns its",
            ),
            (
                "forged script path changed",
                "`scripts/classify-codex-output.py`",
                "`scripts/run_codex_exec.sh`",
            ),
            (
                "forged script failure dropped",
                ", or the script itself fails",
                "",
            ),
            (
                "forged agy part changed",
                "a timeout (124) included",
                "a timeout (124) excluded",
            ),
            (
                "forged skip object changed",
                '"summary": "skipped: codex-cli unavailable"',
                '"summary": "skipped: codex unavailable"',
            ),
        )
        for plugin, text in self.protocols.items():
            for label, phrase, replacement in cases:
                with self.subTest(plugin=plugin, case=label):
                    forged = _replace_flexible(text, phrase, replacement)
                    _assert_rejects(
                        assert_harness_unavailable_names_timeout_and_non_json,
                        text,
                        forged,
                        label,
                    )

    def test_codex_part_of_the_harness_entry_is_worded_the_same_in_both_protocols(self):
        # Added by feature-docs/classify-codex-output/tasks/task0002.md (FR6,
        # FR7): the codex part of the `harness_unavailable` entry reads the
        # same in em-workflow and em-review.
        parts = {}
        for plugin, text in self.protocols.items():
            bullet = _harness_unavailable_bullet(
                _top_level_bullets(_skip_semantics_section(text))
            )
            parts[plugin] = _codex_part_of_harness_bullet(bullet, plugin)
        self.assertEqual(parts["em-workflow"], parts["em-review"])

    def test_shard_and_dispatch_cap_mentions_are_found(self):
        self.assertTrue(find_shard_terms("the diff is split into shards"))
        self.assertTrue(find_shard_terms("a Dispatch cap of 24"))
        self.assertTrue(find_shard_terms("a dispatch-cap per pass"))
        self.assertEqual([], find_shard_terms("no such mention here"))


if __name__ == "__main__":
    unittest.main()
