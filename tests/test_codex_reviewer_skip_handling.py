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
PROTOCOL_PATHS = {
    plugin: REPO_ROOT / plugin / "references" / "review-protocol.md"
    for plugin in PLUGINS
}
# Refreshed by feature-docs/classify-codex-output/tasks/task0001.md (FR4, FR9):
# the Step 6 rule properties are asserted against the classification script.
SCRIPT_PATHS = {
    plugin: REPO_ROOT / plugin / "scripts" / "classify-codex-output.py"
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

# Refreshed by feature-docs/classify-codex-output/tasks/task0001.md (FR4, FR9):
# Step 6 of both agents runs the classification script and holds no hand
# classification rule. These terms replace the anchors of the removed rules:
# the script bullet, the bullet that keeps the agent from classifying, the
# bullet that returns the script's object, the fallback bullet, the kept
# no-rephrase rule and the closing line.
SCRIPT_CALL = 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/classify-codex-output.py"'
SCRIPT_BULLET_PHRASES = (
    SCRIPT_CALL,
    "in one foreground Bash call",
    "the exit code the task notification reports",
    "the output file path the notification names",
    "each as its own quoted argument",
)
NOT_BYPASSED_PHRASES = (
    "Do not read the output file or classify the run yourself",
    "the script decides the result",
)
VERBATIM_BULLET_START = (
    "- When the script exits 0 and prints one JSON object, return that object "
    "verbatim"
)
VERBATIM_BULLET_PHRASES = ("without adding, removing, or rewriting any field",)
FALLBACK_PHRASES = (
    "the script exits non-zero",
    "prints anything other than one JSON object",
)
NO_REPHRASE_PHRASES = (
    "does not rephrase the request and retry",
    "does not choose another model or chain entry",
    "the orchestrator selects the next entry",
    "Never retry with another model or without `-m`",
)
OUTPUT_ONLY_BULLET = "- Output ONLY the JSON object."
# The hand classification wording Step 6 no longer carries (compared
# lowercased).
HAND_RULE_PHRASES = (
    "flagged for possible cybersecurity risk",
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
    "cyber_policy",
    "rate_limited",
    "parse codex's json",
    "exit code 124",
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


def _step6_bullets(text):
    return _top_level_bullets(_step6_section(text))


def assert_script_rule_first(text, label):
    """AC-1: the first rule of Step 6 runs the classification script in one
    foreground Bash call with the exit code the task notification reports,
    the output file path and the supplied model; no other bullet runs it."""
    bullets = _step6_bullets(text)
    running = [b for b in bullets if SCRIPT_CALL in b]
    if len(running) != 1 or bullets[0] != running[0]:
        raise AssertionError(
            f"{label}: the first rule of Step 6 is not the one bullet that "
            "runs the classification script"
        )
    for phrase in SCRIPT_BULLET_PHRASES:
        if phrase not in bullets[0]:
            raise AssertionError(
                f"{label}: the script bullet of Step 6 does not state {phrase!r}"
            )


def assert_script_does_the_classifying(text, label):
    """AC-1: the agent neither reads the output file nor classifies the run;
    the script decides the result."""
    step6 = _normalize(_step6_section(text))
    for phrase in NOT_BYPASSED_PHRASES:
        if phrase not in step6:
            raise AssertionError(f"{label}: Step 6 does not state {phrase!r}")


def assert_script_precedes_the_returns(text, label):
    """AC-1: the script runs before Step 6 returns anything: the script bullet
    comes before the verbatim-return bullet and the fallback bullet."""
    step6 = _normalize(_step6_section(text))
    for needle in (SCRIPT_CALL, VERBATIM_BULLET_START, NON_JSON_OBJECT):
        if step6.count(needle) != 1:
            raise AssertionError(
                f"{label}: expected exactly one occurrence of {needle!r} in "
                f"Step 6, found {step6.count(needle)}"
            )
    script_at = step6.index(SCRIPT_CALL)
    if not script_at < step6.index(VERBATIM_BULLET_START) < step6.index(
        NON_JSON_OBJECT
    ):
        raise AssertionError(
            f"{label}: Step 6 does not run the script, then return its object, "
            "then fall back"
        )


def assert_script_object_returned_verbatim(text, label):
    """AC-3: the script's object is returned verbatim, field for field."""
    matching = [b for b in _step6_bullets(text) if b.startswith(VERBATIM_BULLET_START)]
    if len(matching) != 1:
        raise AssertionError(
            f"{label}: expected one Step 6 bullet that returns the script's "
            f"object verbatim, found {len(matching)}"
        )
    for phrase in VERBATIM_BULLET_PHRASES:
        if phrase not in matching[0]:
            raise AssertionError(f"{label}: the verbatim bullet lacks {phrase!r}")


def assert_fallback_rule(text, label):
    """AC-2: when the script fails the agent returns exactly the non-JSON
    skip object, and no other skip object (nor the old object with `skipped`
    false) appears anywhere."""
    normalized = _normalize(text)
    if OLD_NON_JSON_OBJECT in normalized:
        raise AssertionError(f"{label}: the old non-JSON object is still present")
    if re.search(r'\{[^{}]*non-JSON[^{}]*"skipped": false[^{}]*\}', normalized):
        raise AssertionError(
            f"{label}: an object with non-JSON output and `skipped` false remains"
        )
    step6_objects = re.findall(r'\{"[^{}]*\}', _normalize(_step6_section(text)))
    if step6_objects != [NON_JSON_OBJECT]:
        raise AssertionError(
            f"{label}: Step 6 holds {step6_objects!r}, expected only the "
            "non-JSON skip object"
        )
    bullet = next(b for b in _step6_bullets(text) if NON_JSON_OBJECT in b)
    for phrase in FALLBACK_PHRASES:
        if phrase not in bullet:
            raise AssertionError(
                f"{label}: the fallback bullet does not state {phrase!r}"
            )


def assert_no_hand_rules(text, label):
    """AC-3: Step 6 holds none of the hand classification wording."""
    step6 = _normalize(_step6_section(text)).lower()
    for phrase in HAND_RULE_PHRASES:
        if phrase in step6:
            raise AssertionError(
                f"{label}: Step 6 still carries hand-rule wording {phrase!r}"
            )


def assert_no_rephrase_rule_kept(text, label):
    """AC-3: the rule against rephrasing and retrying, choosing another model
    or chain entry, and running without `-m` stays, and the closing line
    stays."""
    step6 = _normalize(_step6_section(text))
    for phrase in NO_REPHRASE_PHRASES:
        if phrase not in step6:
            raise AssertionError(f"{label}: Step 6 does not state {phrase!r}")
    if _step6_bullets(text)[-1] != OUTPUT_ONLY_BULLET:
        raise AssertionError(f"{label}: the closing line of Step 6 changed")


def assert_step6_delegates_to_the_script(text, label):
    """Every Step 6 property of this module, for the forgeries that must fail
    at least one of them."""
    assert_script_rule_first(text, label)
    assert_script_does_the_classifying(text, label)
    assert_script_precedes_the_returns(text, label)
    assert_script_object_returned_verbatim(text, label)
    assert_fallback_rule(text, label)
    assert_no_hand_rules(text, label)
    assert_no_rephrase_rule_kept(text, label)


def run_script(plugin, exit_code, content, model=None):
    """What the classification script of `plugin` prints for a run whose
    output file holds `content`; the script must exit 0."""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "output.txt"
        path.write_bytes(
            content if isinstance(content, bytes) else content.encode("utf-8")
        )
        args = [str(exit_code), str(path)]
        if model is not None:
            args.append(model)
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT_PATHS[plugin]), *args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
            cwd=directory,
        )
    if result.returncode != 0:
        raise AssertionError(
            f"{plugin}: the script exited {result.returncode}: {result.stderr!r}"
        )
    return result.stdout.decode("utf-8")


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

    # Refreshed by feature-docs/classify-codex-output/tasks/task0001.md (FR4,
    # FR9): the exit-124 rule moved into the classification script. Each
    # method keeps the property in its name and asserts it against the script
    # (the output is ignored, partial findings are discarded) and against
    # Step 6 (the first rule runs the script with the notification's exit
    # code, before any return).

    VALID = '{"findings": [{"title": "partial"}], "summary": "s", "source": "codex"}\n'

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac1_first_rule_returns_timeout_object_on_exit_124(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_script_rule_first(text, f"AC-1 {plugin}")
                self.assertEqual(
                    TIMEOUT_OBJECT + "\n", run_script(plugin, 124, self.VALID)
                )
                self.assertEqual(
                    TIMEOUT_OBJECT + "\n", run_script(plugin, 124, "ERROR: x\n")
                )

    def test_ac1_exit_124_rule_precedes_the_parse_rule(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_script_precedes_the_returns(text, f"AC-1 {plugin}")
                self.assertEqual(
                    TIMEOUT_OBJECT + "\n", run_script(plugin, 124, self.VALID)
                )
                self.assertEqual(self.VALID, run_script(plugin, 1, self.VALID))


class TestStep6NonJsonRule(unittest.TestCase):
    """AC-2 on both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac2_non_json_returns_skip_object_and_old_object_is_gone(self):
        # Refreshed by feature-docs/classify-codex-output/tasks/task0001.md
        # (FR4, FR9): the script returns the non-JSON object for a failed
        # parse that matches no other rule, and Step 6 returns it when the
        # script fails; the old object with `skipped` false stays absent from
        # the agents and is never printed by the script.
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_fallback_rule(text, f"AC-2 {plugin}")
                printed = run_script(plugin, 1, "ERROR: stream disconnected\n")
                self.assertEqual(NON_JSON_OBJECT + "\n", printed)
                self.assertNotEqual(OLD_NON_JSON_OBJECT + "\n", printed)
                self.assertNotIn('"skipped": false', printed)


class TestStep6RateLimitAndModelRules(unittest.TestCase):
    """AC-3 on both codex-reviewer agents."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in AGENT_PATHS.items()}

    def test_ac3_rules_keep_objects_and_follow_exit_124_and_parse(self):
        # Refreshed by feature-docs/classify-codex-output/tasks/task0001.md
        # (FR4, FR9): the rate-limit and unsupported-model objects are
        # asserted against the script, which applies them only after the
        # exit-124 rule and a failed parse; Step 6 holds no hand rule.
        parsed = '{"findings": [], "summary": "rate limit and 429", "source": "codex"}\n'
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_no_hand_rules(text, f"AC-3 {plugin}")
                rate = "ERROR: rate limit exceeded\n"
                model = "ERROR: The model is not supported when using Codex\n"
                self.assertEqual(
                    RATE_LIMIT_OBJECT + "\n", run_script(plugin, 1, rate)
                )
                self.assertEqual(
                    MODEL_UNSUPPORTED_OBJECT + "\n",
                    run_script(plugin, 1, model, model="some-model"),
                )
                self.assertEqual(TIMEOUT_OBJECT + "\n", run_script(plugin, 124, rate))
                self.assertEqual(
                    TIMEOUT_OBJECT + "\n",
                    run_script(plugin, 124, model, model="some-model"),
                )
                self.assertEqual(parsed, run_script(plugin, 1, parsed))
                self.assertEqual(
                    NON_JSON_OBJECT + "\n",
                    run_script(plugin, 0, model, model="some-model"),
                )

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
    """A forged agent text whose Step 6 returns the script's object before it
    runs the script (the script bullet and the next two bullets reordered)."""
    head, lines, starts = _step6_bullet_line_ranges(text)
    first, second, third, fourth = starts[0], starts[1], starts[2], starts[3]
    swapped = (
        lines[:first]
        + lines[third:fourth]
        + lines[first:third]
        + lines[fourth:]
    )
    return head + "".join(swapped)


def _move_timeout_rule_last(text):
    """A forged agent text whose script bullet is the last rule of Step 6."""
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

    # Refreshed by feature-docs/classify-codex-output/tasks/task0001.md (FR4,
    # FR9): the Step 6 forgeries below target the delegation to the
    # classification script. Each method keeps the property in its name: the
    # forged Step 6 text breaks it, and the matcher that guards it rejects the
    # forgery after accepting the real text.

    def test_parse_first_order_is_rejected(self):
        # The script's object is returned before the script runs.
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _swap_first_two_step6_bullets(text)
                for matcher in (
                    assert_script_rule_first,
                    assert_script_precedes_the_returns,
                ):
                    _assert_rejects(matcher, text, forged, "forged parse-first")

    def test_exit_124_rule_placed_last_is_rejected(self):
        # The script bullet is the last rule of Step 6.
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _move_timeout_rule_last(text)
                for matcher in (
                    assert_script_rule_first,
                    assert_script_precedes_the_returns,
                ):
                    _assert_rejects(matcher, text, forged, "forged timeout-last")

    def test_exit_124_rule_that_reads_output_text_is_rejected(self):
        # The agent reads and classifies the output itself.
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text,
                    "Do not read the output file or classify the run yourself",
                    "Read the output file and classify the run yourself",
                )
                _assert_rejects(
                    assert_script_does_the_classifying, text, forged, "forged output-text"
                )

    def test_exit_124_rule_that_keeps_partial_findings_is_rejected(self):
        # The fallback keeps whatever findings the output holds instead of
        # returning the non-JSON skip object.
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = text.replace(
                    NON_JSON_OBJECT, "whatever findings the output holds"
                )
                _assert_rejects(
                    assert_fallback_rule, text, forged, "forged partial findings"
                )

    def test_timeout_object_that_is_not_a_skip_is_rejected(self):
        # The skip object the agent returns is not a skip.
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = text.replace(
                    NON_JSON_OBJECT,
                    NON_JSON_OBJECT.replace('"skipped": true', '"skipped": false'),
                )
                _assert_rejects(
                    assert_fallback_rule, text, forged, "forged skip object"
                )

    def test_old_non_json_object_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                replaced = text.replace(NON_JSON_OBJECT, OLD_NON_JSON_OBJECT)
                _assert_rejects(
                    assert_fallback_rule, text, replaced, "forged old object replaces new"
                )
                both = text.replace(
                    NON_JSON_OBJECT, NON_JSON_OBJECT + "\n  " + OLD_NON_JSON_OBJECT
                )
                _assert_rejects(
                    assert_fallback_rule, text, both, "forged old object alongside new"
                )

    def test_rate_limit_rule_not_limited_to_a_failed_parse_is_rejected(self):
        # A hand-applied rate-limit rule is restored in Step 6.
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = text.replace(
                    "- Output ONLY the JSON object.",
                    "- Check the raw output for `rate limit` wording and return "
                    "the rate-limit skip.\n- Output ONLY the JSON object.",
                )
                _assert_rejects(
                    assert_no_hand_rules, text, forged, "forged rate-limit rule"
                )

    def test_a_restored_hand_rule_of_any_kind_is_rejected(self):
        wording = (
            "flagged for possible cybersecurity risk",
            "usage limit",
            "too many requests",
            "model is not supported",
            "unsupported model",
            "does not exist",
            "an HTTP 429 reply",
            "the CODEX_TIMEOUT marker line",
            "Look only at lines that begin with `ERROR: `",
        )
        for plugin, text in self.agents.items():
            for phrase in wording:
                with self.subTest(plugin=plugin, phrase=phrase):
                    forged = text.replace(
                        "- Output ONLY the JSON object.",
                        f"- Also look for {phrase}.\n- Output ONLY the JSON object.",
                    )
                    _assert_rejects(
                        assert_no_hand_rules, text, forged, f"forged {phrase}"
                    )

    def test_a_dropped_no_rephrase_rule_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text,
                    "Never retry with another model or without `-m`.",
                    "",
                )
                _assert_rejects(
                    assert_no_rephrase_rule_kept, text, forged, "forged no-rephrase"
                )

    def test_a_dropped_fallback_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text, "prints anything other than one JSON object", "prints anything"
                )
                _assert_rejects(
                    assert_fallback_rule, text, forged, "forged fallback condition"
                )

    def test_a_rewritten_script_object_return_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text,
                    "without adding, removing, or rewriting any field",
                    "after adding the fields you think are missing",
                )
                _assert_rejects(
                    assert_script_object_returned_verbatim,
                    text,
                    forged,
                    "forged rewritten object",
                )

    def test_a_script_bullet_that_drops_the_notification_exit_code_is_rejected(self):
        for plugin, text in self.agents.items():
            with self.subTest(plugin=plugin):
                forged = _replace_flexible(
                    text,
                    "the exit code the task notification reports",
                    "the exit code you expect",
                )
                _assert_rejects(
                    assert_script_rule_first, text, forged, "forged exit code source"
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
