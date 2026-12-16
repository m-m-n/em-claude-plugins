"""Tests for task0003 (security-review-cyber-policy-refusal): the
`cyber_policy_refused` bullet in the Skip Semantics sections of both plugins'
review-protocol.md.

Covers the task0003 Acceptance Criteria
(feature-docs/security-review-cyber-policy-refusal/tasks/task0003.md):

- AC-1 (TM-2): each protocol's Skip Semantics has exactly one top-level bullet
  naming `cyber_policy_refused`; it carries literal L1 byte-exact on its own
  continuation line, describes the condition of IMPLEMENTATION.md C2 (failed
  parse, a line beginning with `ERROR: `, the phrase `flagged for possible
  cybersecurity risk`, case-insensitive) and states the role split of C3.
- AC-2: the bullet is the top-level bullet directly after the
  `harness_unavailable` bullet, hence before the retryable-set statement, and
  its text is identical in the two protocols.
- AC-3: em-workflow says six retryable values and the exact six-value set.
- AC-4: em-review says five retryable values and the exact five-value set.
- AC-5: removing the new bullet and restoring the two count words gives the
  base-commit file byte for byte (sha256 digest).
- AC-6 (TS-8): every matcher below rejects its forged texts: the bullet
  removed, L1 altered, the bullet moved before the `harness_unavailable`
  bullet, the bullet moved after the retryable-set statement, the role-split
  statement removed, a count word left at its old value, and the
  non-retryable statement's count left at its old value.
- AC-7 (TS-10): this module imports only standard-library modules.

Bullets are the top-level list items of the Skip Semantics section (heading to
the next `## ` heading); continuation lines belong to their bullet. Text
checks run on whitespace-normalized bullets, the literal and the digest on raw
text. Every matcher runs on the real files and is paired with forged texts: a
negative proof first accepts the real text, then rejects the forgery.
"""

import ast
import hashlib
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PLUGINS = ("em-workflow", "em-review")

PROTOCOL_PATHS = {
    plugin: REPO_ROOT / plugin / "references" / "review-protocol.md"
    for plugin in PLUGINS
}

SKIP_SEMANTICS_HEADING = "## Skip Semantics"
HARNESS_UNAVAILABLE_MARK = '"skip_reason": "harness_unavailable"'
CYBER_VALUE = "cyber_policy_refused"

# IMPLEMENTATION.md literal L1, exactly as the bullet carries it.
CYBER_OBJECT = (
    '{"findings": [], "summary": "skipped: codex refused by cyber_policy", '
    '"skipped": true, "skip_reason": "cyber_policy_refused", "source": "codex"}'
)
# The literal sits on its own continuation line, like the neighbouring bullets.
CYBER_LITERAL_LINE = f"  `{CYBER_OBJECT}`"

BULLET_LABEL = "- **codex reviewer** when"

# The condition of IMPLEMENTATION.md C2, as the bullet states it.
# Refreshed by feature-docs/classify-codex-output/tasks/task0002.md (FR6, FR7,
# FR9): the bullet no longer restates the detection condition. It names the
# refusal under OpenAI's cyber_policy and states that the classification
# script decides it and returns the cyber_policy refusal result.
CONDITION_PHRASES = (
    "Codex refused the request under OpenAI's cyber_policy",
    "the classification script `scripts/classify-codex-output.py` decides",
    "its cyber_policy refusal result",
)
# The hand-applied detection condition the classification script owns now.
# The bullet states none of it.
# Added by feature-docs/classify-codex-output/tasks/task0002.md (FR6, FR7).
HAND_CONDITION_PHRASES = (
    "its output did not parse",
    "a line that begins with",
    "ERROR: ",
    "flagged for possible cybersecurity risk",
    "case-insensitively",
)
# The role split of IMPLEMENTATION.md C3.
ROLE_SPLIT_PHRASES = (
    "returns this object and ends",
    "does not rephrase and retry",
    "does not choose another model or chain entry",
    "the orchestrator selects the next entry",
)
# The bullet states neither a shard nor a dispatch cap (em-review wording).
SHARD_TERMS_RE = re.compile(r"shard|dispatch[\s-]+cap", re.I)

RETRYABLE_STATEMENT_RE = re.compile(
    r"These (\w+) `skip_reason` values are the \*\*retryable\*\* set"
)
SKIP_REASON_RE = re.compile(r'skip_reason"?:\s*"([a-z_]+)"')
CHAIN_WALK_SENTENCE = "walks the perspective's fallback chain on exactly these strings"

# The retryable values from the `harness_unavailable` bullet through the
# bullet holding the retryable-set statement, in file order.
# Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR7): both
# protocols carry the same four values in the same order, because
# `contributor_consent_missing` and `review_data_too_large` left the
# vocabulary (see RETIRED_VALUES).
RETRYABLE_VALUES = {
    "em-workflow": [
        "harness_unavailable",
        "cyber_policy_refused",
        "rate_limited",
        "budget_exhausted",
    ],
    "em-review": [
        "harness_unavailable",
        "cyber_policy_refused",
        "rate_limited",
        "budget_exhausted",
    ],
}
# The two values that no longer belong to the retryable group.
RETIRED_VALUES = ("contributor_consent_missing", "review_data_too_large")
COUNT_WORDS = {"em-workflow": "four", "em-review": "four"}
# The count word each protocol carried before the new bullet (the four values
# above minus `cyber_policy_refused`).
OLD_COUNT_WORDS = {"em-workflow": "three", "em-review": "three"}
# The statement that names the non-retryable values, against the new count.
NON_RETRYABLE_STATEMENTS = {
    "em-workflow": (
        "`scratchpad_unavailable`, like every value outside the four above, "
        "is NOT retryable"
    ),
    "em-review": (
        "`scratchpad_unavailable`, like every value outside the four above, "
        "is NOT retryable"
    ),
}

# sha256 of each review-protocol.md at this task's base commit (0feb2f87e),
# i.e. `git show 0feb2f87e:<plugin>/references/review-protocol.md | sha256sum`.
# Refreshed by feature-docs/review-realistic-occurrence-criterion/tasks/task0001.md
# (FR1, FR2, FR3): the em-workflow value is now the digest of the protocol as it
# stands after the Severity section gained the occurrence condition, the rule
# not to report and the exemptions, with the new bullet removed and the count
# words restored. Only the em-workflow value changed; the em-review protocol is
# untouched.
# Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR3, FR6, FR7):
# both values are now the digest of the protocol as it stands after the
# retired harness and the two retired skip reasons left the text, with the
# cyber bullet removed and the count words restored to "three".
# Refreshed by task0003 of review-deleted-paths (FR4): the em-workflow value is
# now the digest of the protocol as it stands after the Inputs section gained
# the `deleted_files` bullet, Review Target Resolution gained the never-Read
# rule for a deleted path and Path-List Validation named `deleted_files`, with
# the new bullet removed and the count words restored. The em-review protocol
# is untouched.
# Refreshed by task0004 of review-deleted-paths (FR4): the em-workflow value is
# now the digest of the protocol as it stands after Review Target Resolution,
# diff mode, gained the handling of a deleted path whose diff is missing or
# holds content other than the deletion, with the new bullet removed and the
# count words restored. The em-review protocol is untouched.
# Refreshed by feature-docs/classify-codex-output/tasks/task0002.md (FR6, FR7,
# FR9): both values are now the digest of the protocol as it stands after the
# codex part of the `harness_unavailable` entry named the classification
# script in place of its hand conditions, with the cyber bullet removed and the
# count words restored. Both values were recomputed from the edited files of
# this task's worktree.
# Refreshed by feature-docs/security-attacker-input-reachability/tasks/task0001.md
# (FR8): the em-workflow value is now the digest of the protocol as it stands
# after exemption (a) gained the qualifier "unless it fails the attacker-input
# condition" and the Severity section gained the paragraph opened by
# `**Attacker-supplied input.**`, with the cyber bullet removed and the count
# words restored. The em-review value is unchanged.
# Refreshed by feature-docs/security-attacker-input-reachability/tasks/task0005.md
# (FR8): the em-workflow value is now the digest of the protocol as it stands at
# the integration tip, after review round 1 rewrote the paragraph opened by
# `**Attacker-supplied input.**`, with the cyber bullet removed and the count
# words restored by the restoration step of `rebuild_base_text`. Against the
# implement base commit, the only changes in the protocol are exemption (a) and
# that paragraph. The em-review value is unchanged.
BASE_SHA256 = {
    "em-workflow": "31c6b4cb019aa61f5ba1c75a7f8e7b6cd6284cf9957ebd4b683ea302f26909a0",
    "em-review": "e2eeb64a8904b8c4f19b6ba8a2db265042ebecec6b8214517cd7f3b131e561dc",
}


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------------------
# Skip Semantics reading
# ---------------------------------------------------------------------------


def _section_range(lines):
    """(start, end) line indexes of the Skip Semantics section: its heading to
    the next `## ` heading or the end of the file."""
    starts = [i for i, line in enumerate(lines) if line.startswith(SKIP_SEMANTICS_HEADING)]
    if len(starts) != 1:
        raise AssertionError(
            f"expected exactly one {SKIP_SEMANTICS_HEADING!r} heading, found {len(starts)}"
        )
    start = starts[0]
    end = next(
        (i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
        len(lines),
    )
    return start, end


def _bullet_ranges(lines):
    """(start, end) line indexes of each top-level bullet of the section; a
    bullet runs to the next top-level bullet or the end of the section."""
    section_start, section_end = _section_range(lines)
    starts = [
        i for i in range(section_start + 1, section_end) if lines[i].startswith("- ")
    ]
    ends = starts[1:] + [section_end]
    return list(zip(starts, ends))


def _read_bullets(text):
    """(lines of the file, bullet ranges, raw bullet texts, normalized bullet
    texts)."""
    lines = text.splitlines(keepends=True)
    ranges = _bullet_ranges(lines)
    raw = ["".join(lines[start:end]) for start, end in ranges]
    return lines, ranges, raw, [_normalize(r) for r in raw]


def _own_indexes(normalized):
    return [i for i, bullet in enumerate(normalized) if CYBER_VALUE in bullet]


def _single_index(indexes, what):
    if len(indexes) != 1:
        raise AssertionError(f"expected exactly one {what}, found {len(indexes)}")
    return indexes[0]


def _harness_index(normalized):
    return _single_index(
        [i for i, b in enumerate(normalized) if HARNESS_UNAVAILABLE_MARK in b],
        "`harness_unavailable` bullet",
    )


def _statement_index(normalized):
    return _single_index(
        [i for i, b in enumerate(normalized) if RETRYABLE_STATEMENT_RE.search(b)],
        "bullet holding the retryable-set statement",
    )


# ---------------------------------------------------------------------------
# Matchers (AC-1 to AC-5). Each takes (text, plugin) and raises AssertionError.
# ---------------------------------------------------------------------------


def assert_bullet_content(text, plugin):
    """AC-1: exactly one top-level bullet names `cyber_policy_refused`; it
    carries L1 byte-exact on its own continuation line, states the C2
    condition and the C3 role split, and mentions no shard or dispatch cap."""
    _, _, raw, normalized = _read_bullets(text)
    index = _single_index(
        _own_indexes(normalized), f"{plugin} bullet naming {CYBER_VALUE!r}"
    )
    bullet = normalized[index]
    if not bullet.startswith(BULLET_LABEL):
        raise AssertionError(f"{plugin}: the bullet does not open with {BULLET_LABEL!r}")
    if CYBER_OBJECT not in raw[index]:
        raise AssertionError(f"{plugin}: the bullet does not carry L1 byte-exact")
    if CYBER_LITERAL_LINE not in raw[index].splitlines():
        raise AssertionError(f"{plugin}: L1 is not on its own continuation line")
    for phrase in CONDITION_PHRASES:
        if phrase not in bullet:
            raise AssertionError(f"{plugin}: the bullet does not state {phrase!r}")
    # Refreshed by feature-docs/classify-codex-output/tasks/task0002.md (FR6,
    # FR7, FR9): the bullet holds no hand-applied detection condition.
    for phrase in HAND_CONDITION_PHRASES:
        if phrase in bullet:
            raise AssertionError(
                f"{plugin}: the bullet restates the detection condition {phrase!r}"
            )
    for phrase in ROLE_SPLIT_PHRASES:
        if phrase not in bullet:
            raise AssertionError(f"{plugin}: the bullet does not state {phrase!r}")
    if SHARD_TERMS_RE.search(bullet):
        raise AssertionError(f"{plugin}: the bullet mentions a shard or a dispatch cap")


def assert_bullet_placement(text, plugin):
    """AC-2: the bullet is the top-level bullet directly after the
    `harness_unavailable` bullet, hence before the retryable-set statement."""
    _, _, _, normalized = _read_bullets(text)
    index = _single_index(
        _own_indexes(normalized), f"{plugin} bullet naming {CYBER_VALUE!r}"
    )
    harness = _harness_index(normalized)
    statement = _statement_index(normalized)
    if index != harness + 1:
        raise AssertionError(
            f"{plugin}: the bullet is not directly after the `harness_unavailable` "
            f"bullet (bullet {index}, harness bullet {harness})"
        )
    if not index < statement:
        raise AssertionError(
            f"{plugin}: the bullet is not before the retryable-set statement"
        )


def assert_retryable_group(text, plugin):
    """AC-3 / AC-4: the retryable-set statement carries this plugin's count
    word, the values from the `harness_unavailable` bullet through the
    statement are exactly this plugin's set in order, and the non-retryable
    statement counts against the same set."""
    _, _, _, normalized = _read_bullets(text)
    harness = _harness_index(normalized)
    statement = _statement_index(normalized)
    if statement < harness:
        raise AssertionError(f"{plugin}: the statement precedes the harness bullet")
    word = RETRYABLE_STATEMENT_RE.search(normalized[statement]).group(1)
    if word != COUNT_WORDS[plugin]:
        raise AssertionError(
            f"{plugin}: the retryable-set statement says {word!r} values, "
            f"expected {COUNT_WORDS[plugin]!r}"
        )
    if CHAIN_WALK_SENTENCE not in normalized[statement]:
        raise AssertionError(f"{plugin}: the statement lost the chain-walk sentence")
    values = []
    for bullet in normalized[harness : statement + 1]:
        for value in SKIP_REASON_RE.findall(bullet):
            if value not in values:
                values.append(value)
    if values != RETRYABLE_VALUES[plugin]:
        raise AssertionError(
            f"{plugin}: the retryable values are {values}, "
            f"expected {RETRYABLE_VALUES[plugin]}"
        )
    after = " ".join(normalized[statement + 1 :])
    if NON_RETRYABLE_STATEMENTS[plugin] not in after:
        raise AssertionError(
            f"{plugin}: the non-retryable statement {NON_RETRYABLE_STATEMENTS[plugin]!r} "
            "is missing after the retryable-set statement"
        )


def rebuild_base_text(text, plugin):
    """AC-5: the file with the new bullet removed and the two count words
    restored to their old values."""
    lines, ranges, raw, normalized = _read_bullets(text)
    index = _single_index(
        _own_indexes(normalized), f"{plugin} bullet naming {CYBER_VALUE!r}"
    )
    start, end = ranges[index]
    rebuilt = "".join(lines[:start] + lines[end:])
    new_word, old_word = COUNT_WORDS[plugin], OLD_COUNT_WORDS[plugin]
    for new, old in (
        (
            f"These {new_word} `skip_reason` values",
            f"These {old_word} `skip_reason` values",
        ),
        (f"outside the {new_word} above", f"outside the {old_word} above"),
    ):
        if rebuilt.count(new) != 1:
            raise AssertionError(
                f"{plugin}: expected exactly one {new!r}, found {rebuilt.count(new)}"
            )
        rebuilt = rebuilt.replace(new, old)
    return rebuilt


def assert_base_restored(text, plugin):
    """AC-5: the rebuilt text hashes to the base-commit digest."""
    digest = hashlib.sha256(rebuild_base_text(text, plugin).encode("utf-8")).hexdigest()
    if digest != BASE_SHA256[plugin]:
        raise AssertionError(
            f"{plugin}: removing the bullet and restoring the count words gives "
            f"sha256 {digest}, the base commit has {BASE_SHA256[plugin]}"
        )


def assert_bullets_identical(texts):
    """AC-2: the bullet's text is identical in the two protocols."""
    bullets = {}
    for plugin in PLUGINS:
        _, _, _, normalized = _read_bullets(texts[plugin])
        index = _single_index(
            _own_indexes(normalized), f"{plugin} bullet naming {CYBER_VALUE!r}"
        )
        bullets[plugin] = normalized[index]
    if bullets["em-workflow"] != bullets["em-review"]:
        raise AssertionError("the new bullet differs between the two protocols")


def non_stdlib_imports(source):
    """AC-7: top-level names imported by `source` that are not standard-library
    modules."""
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module.split(".")[0])
    return sorted(m for m in modules if m not in sys.stdlib_module_names)


# ---------------------------------------------------------------------------
# Forgery builders
# ---------------------------------------------------------------------------


def _replace_flexible(text, phrase, replacement):
    """Replace `phrase` wherever it appears, whatever line wrapping splits it;
    the phrase must occur at least once."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    forged, count = re.subn(pattern, lambda _match: replacement, text)
    if count == 0:
        raise AssertionError(f"forgery anchor {phrase!r} not found")
    return forged


def _own_bullet_lines(text):
    lines, ranges, _, normalized = _read_bullets(text)
    index = _single_index(_own_indexes(normalized), f"bullet naming {CYBER_VALUE!r}")
    return lines, ranges, index


def remove_bullet(text):
    """A forged protocol without the new bullet."""
    lines, ranges, index = _own_bullet_lines(text)
    start, end = ranges[index]
    return "".join(lines[:start] + lines[end:])


def move_bullet_before_harness(text):
    """A forged protocol whose new bullet sits before the `harness_unavailable`
    bullet."""
    lines, ranges, index = _own_bullet_lines(text)
    start, end = ranges[index]
    bullet = lines[start:end]
    rest = lines[:start] + lines[end:]
    _, rest_ranges, _, rest_normalized = _read_bullets("".join(rest))
    insert_at = rest_ranges[_harness_index(rest_normalized)][0]
    return "".join(rest[:insert_at] + bullet + rest[insert_at:])


def move_bullet_after_statement(text):
    """A forged protocol whose new bullet sits after the bullet that holds the
    retryable-set statement, i.e. outside the retryable group."""
    lines, ranges, index = _own_bullet_lines(text)
    start, end = ranges[index]
    bullet = lines[start:end]
    rest = lines[:start] + lines[end:]
    _, rest_ranges, _, rest_normalized = _read_bullets("".join(rest))
    insert_at = rest_ranges[_statement_index(rest_normalized)][1]
    return "".join(rest[:insert_at] + bullet + rest[insert_at:])


def drop_role_split(text):
    """A forged protocol whose new bullet ends at the literal: every line after
    it, the role-split statement, is removed."""
    lines, ranges, index = _own_bullet_lines(text)
    start, end = ranges[index]
    literal_at = next(
        i for i in range(start, end) if lines[i].rstrip("\n") == CYBER_LITERAL_LINE
    )
    return "".join(lines[: literal_at + 1] + lines[end:])


def duplicate_bullet(text):
    """A forged protocol with the new bullet twice."""
    lines, ranges, index = _own_bullet_lines(text)
    start, end = ranges[index]
    return "".join(lines[:end] + lines[start:end] + lines[end:])


def add_retired_bullet(text, value):
    """A forged protocol with one more bullet inside the retryable group,
    directly before the bullet that holds the retryable-set statement. The
    bullet names `value` as a `skip_reason`."""
    lines, ranges, _, normalized = _read_bullets(text)
    start = ranges[_statement_index(normalized)][0]
    bullet = [
        "- **A harness reviewer (agy / codex)** whose call was refused:\n",
        '  `{"findings": [], "summary": "skipped: forged", "skipped": true, '
        f'"skip_reason": "{value}", "source": "<source>"}}`\n',
    ]
    return "".join(lines[:start] + bullet + lines[start:])


def edit_bullet(text, phrase, replacement):
    """A forged protocol whose new bullet has `phrase` replaced, whatever line
    wrapping splits it; the rest of the file keeps its bytes."""
    lines, ranges, index = _own_bullet_lines(text)
    start, end = ranges[index]
    bullet = _replace_flexible("".join(lines[start:end]), phrase, replacement)
    return "".join(lines[:start]) + bullet + "".join(lines[end:])


# ---------------------------------------------------------------------------
# Negative-proof helper
# ---------------------------------------------------------------------------


def _assert_rejects(matcher, real, forged, plugin, label):
    """`matcher` accepts the real text, `forged` differs from it, and `matcher`
    rejects `forged`. Accepting the real text first keeps the proof from
    passing for an unrelated reason."""
    matcher(real, plugin)
    if forged == real:
        raise AssertionError(f"{label}: the forgery did not change the text")
    try:
        matcher(forged, plugin)
    except AssertionError:
        return
    raise AssertionError(f"{label}: the matcher accepted the forged text")


# ---------------------------------------------------------------------------
# Real files
# ---------------------------------------------------------------------------


class TestCyberPolicyRefusedBullet(unittest.TestCase):
    """AC-1 and AC-2 on both protocols."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in PROTOCOL_PATHS.items()}

    def test_ac1_one_bullet_with_literal_condition_and_role_split(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_bullet_content(text, plugin)

    def test_ac2_bullet_directly_after_the_harness_unavailable_bullet(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                assert_bullet_placement(text, plugin)

    def test_ac2_bullet_text_is_identical_in_both_protocols(self):
        assert_bullets_identical(self.texts)


class TestRetryableSetAndCountWords(unittest.TestCase):
    """AC-3 on em-workflow's protocol and AC-4 on em-review's."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in PROTOCOL_PATHS.items()}

    def test_ac3_em_workflow_six_values_and_statements(self):
        assert_retryable_group(self.texts["em-workflow"], "em-workflow")

    def test_ac4_em_review_five_values_and_statements(self):
        assert_retryable_group(self.texts["em-review"], "em-review")


class TestBaseCommitRestored(unittest.TestCase):
    """AC-5 on both protocols."""

    def test_ac5_removing_the_bullet_and_old_count_words_give_the_base_file(self):
        for plugin, path in PROTOCOL_PATHS.items():
            with self.subTest(plugin=plugin):
                assert_base_restored(_read(path), plugin)


# ---------------------------------------------------------------------------
# Negative proofs (AC-6)
# ---------------------------------------------------------------------------


class TestMatchersRejectForgedTexts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in PROTOCOL_PATHS.items()}

    def test_bullet_removed_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = remove_bullet(real)
                for matcher in (
                    assert_bullet_content,
                    assert_bullet_placement,
                    assert_retryable_group,
                    assert_base_restored,
                ):
                    _assert_rejects(matcher, real, forged, plugin, "bullet removed")

    def test_bullet_duplicated_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_rejects(
                    assert_bullet_content,
                    real,
                    duplicate_bullet(real),
                    plugin,
                    "bullet duplicated",
                )

    def test_altered_literal_is_rejected(self):
        alterations = (
            ("skipped false", '"skipped": true', '"skipped": false'),
            (
                "skip_reason changed",
                '"skip_reason": "cyber_policy_refused"',
                '"skip_reason": "harness_unavailable"',
            ),
            (
                "summary changed",
                '"summary": "skipped: codex refused by cyber_policy"',
                '"summary": "skipped: codex refused"',
            ),
            ("source changed", '"source": "codex"', '"source": "claude"'),
            ("findings changed", '"findings": []', '"findings": [{}]'),
        )
        for plugin, real in self.texts.items():
            for label, old, new in alterations:
                with self.subTest(plugin=plugin, alteration=label):
                    forged_object = CYBER_OBJECT.replace(old, new)
                    self.assertNotEqual(forged_object, CYBER_OBJECT)
                    forged = real.replace(CYBER_OBJECT, forged_object)
                    _assert_rejects(
                        assert_bullet_content,
                        real,
                        forged,
                        plugin,
                        f"L1 altered ({label})",
                    )

    def test_literal_off_its_own_line_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = real.replace(
                    f"\n{CYBER_LITERAL_LINE}", f" {CYBER_LITERAL_LINE.strip()}"
                )
                _assert_rejects(
                    assert_bullet_content, real, forged, plugin, "L1 not on its own line"
                )

    def test_bullet_moved_before_harness_unavailable_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = move_bullet_before_harness(real)
                for matcher in (assert_bullet_placement, assert_retryable_group):
                    _assert_rejects(
                        matcher, real, forged, plugin, "bullet before harness_unavailable"
                    )

    def test_bullet_moved_after_retryable_statement_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = move_bullet_after_statement(real)
                for matcher in (assert_bullet_placement, assert_retryable_group):
                    _assert_rejects(
                        matcher, real, forged, plugin, "bullet after retryable statement"
                    )

    def test_role_split_removed_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_rejects(
                    assert_bullet_content,
                    real,
                    drop_role_split(real),
                    plugin,
                    "role split removed",
                )

    def test_each_role_split_statement_reversed_is_rejected(self):
        reversals = (
            ("returns this object and ends", "returns this object"),
            ("does not rephrase and retry", "rephrases and retries"),
            (
                "does not choose another model or chain entry",
                "chooses another model or chain entry",
            ),
            (
                "the orchestrator selects the next entry",
                "the reviewer selects the next entry",
            ),
        )
        for plugin, real in self.texts.items():
            for phrase, replacement in reversals:
                with self.subTest(plugin=plugin, phrase=phrase):
                    _assert_rejects(
                        assert_bullet_content,
                        real,
                        edit_bullet(real, phrase, replacement),
                        plugin,
                        f"role split: {phrase!r} reversed",
                    )

    def test_each_condition_statement_changed_is_rejected(self):
        # Refreshed by feature-docs/classify-codex-output/tasks/task0002.md
        # (FR6, FR7, FR9): the changed statements are the kept cyber_policy
        # phrase and the script statement; each one dropped or changed is
        # rejected, so a bullet that no longer names the classification
        # script as the decider fails.
        changes = (
            ("Codex refused the request under OpenAI's cyber_policy", "Codex failed"),
            ("the classification script", "the reviewer"),
            ("`scripts/classify-codex-output.py`", "`scripts/run_codex_exec.sh`"),
            ("its cyber_policy refusal result", "its result"),
        )
        for plugin, real in self.texts.items():
            for phrase, replacement in changes:
                with self.subTest(plugin=plugin, phrase=phrase):
                    _assert_rejects(
                        assert_bullet_content,
                        real,
                        edit_bullet(real, phrase, replacement),
                        plugin,
                        f"condition: {phrase!r} changed",
                    )

    def test_script_statement_dropped_from_the_bullet_is_rejected(self):
        # Added by feature-docs/classify-codex-output/tasks/task0002.md (FR6,
        # FR7, FR9): the bullet that states neither the script nor its result
        # is rejected.
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = edit_bullet(
                    real,
                    "when the classification script `scripts/classify-codex-output.py` "
                    "decides that Codex refused the request under OpenAI's "
                    "cyber_policy and returns its cyber_policy refusal result",
                    "when Codex refused the request under OpenAI's cyber_policy",
                )
                _assert_rejects(
                    assert_bullet_content, real, forged, plugin, "script statement dropped"
                )

    def test_each_hand_condition_restored_is_rejected(self):
        # Added by feature-docs/classify-codex-output/tasks/task0002.md (FR6,
        # FR7, FR9): a bullet that restates any part of the detection
        # condition the script owns is rejected, whatever else it states.
        for plugin, real in self.texts.items():
            for phrase in HAND_CONDITION_PHRASES:
                with self.subTest(plugin=plugin, phrase=phrase):
                    _assert_rejects(
                        assert_bullet_content,
                        real,
                        edit_bullet(
                            real,
                            "its cyber_policy refusal result",
                            f"its cyber_policy refusal result ({phrase})",
                        ),
                        plugin,
                        f"hand condition {phrase!r} restored",
                    )

    def test_shard_and_dispatch_cap_wording_in_the_bullet_is_rejected(self):
        # Refreshed by feature-docs/classify-codex-output/tasks/task0002.md
        # (FR9): the forgery anchor is the script statement, because the
        # phrase `case-insensitively` left the bullet.
        for plugin, real in self.texts.items():
            for added in ("in every shard", "within the dispatch cap"):
                with self.subTest(plugin=plugin, added=added):
                    _assert_rejects(
                        assert_bullet_content,
                        real,
                        edit_bullet(
                            real,
                            "its cyber_policy refusal result",
                            f"its cyber_policy refusal result {added}",
                        ),
                        plugin,
                        f"wording {added!r} in the bullet",
                    )

    def test_count_word_left_at_its_old_value_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                new_word, old_word = COUNT_WORDS[plugin], OLD_COUNT_WORDS[plugin]
                forged = _replace_flexible(
                    real,
                    f"These {new_word} `skip_reason` values",
                    f"These {old_word} `skip_reason` values",
                )
                for matcher in (assert_retryable_group, assert_base_restored):
                    _assert_rejects(
                        matcher, real, forged, plugin, "count word at old value"
                    )

    def test_non_retryable_statement_count_left_at_its_old_value_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                new_word, old_word = COUNT_WORDS[plugin], OLD_COUNT_WORDS[plugin]
                forged = _replace_flexible(
                    real,
                    f"outside the {new_word} above",
                    f"outside the {old_word} above",
                )
                for matcher in (assert_retryable_group, assert_base_restored):
                    _assert_rejects(
                        matcher, real, forged, plugin, "non-retryable count at old value"
                    )

    def test_a_value_changed_in_the_retryable_group_is_rejected(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = real.replace(
                    '"skip_reason": "rate_limited"', '"skip_reason": "other_reason"'
                )
                _assert_rejects(
                    assert_retryable_group, real, forged, plugin, "rate_limited changed"
                )

    def test_each_plugins_count_word_matcher_rejects_the_other_plugins_text(self):
        # Name kept for records that cite it. Refreshed by retire-muse-spark
        # task0003 (FR7): both protocols carry the same four values and the
        # same count word now, so each plugin's matcher accepts the other
        # plugin's real text and rejects it once one value is dropped.
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                other = next(p for p in PLUGINS if p != plugin)
                assert_retryable_group(self.texts[other], plugin)
                forged = self.texts[other].replace(
                    '"skip_reason": "budget_exhausted"', '"skip_reason": "other_reason"'
                )
                _assert_rejects(
                    assert_retryable_group,
                    real,
                    forged,
                    plugin,
                    f"the {other} text with one value dropped",
                )

    def test_each_kept_value_dropped_from_the_retryable_group_is_rejected(self):
        for plugin, real in self.texts.items():
            for value in RETRYABLE_VALUES[plugin]:
                with self.subTest(plugin=plugin, value=value):
                    forged = real.replace(
                        f'"skip_reason": "{value}"', '"skip_reason": "other_reason"'
                    )
                    _assert_rejects(
                        assert_retryable_group,
                        real,
                        forged,
                        plugin,
                        f"{value} dropped from the retryable group",
                    )

    def test_a_retired_value_added_to_the_retryable_group_is_rejected(self):
        for plugin, real in self.texts.items():
            for value in RETIRED_VALUES:
                with self.subTest(plugin=plugin, value=value):
                    forged = add_retired_bullet(real, value)
                    _assert_rejects(
                        assert_retryable_group,
                        real,
                        forged,
                        plugin,
                        f"{value} added to the retryable group",
                    )

    def test_a_retired_value_added_with_a_matching_count_word_is_rejected(self):
        # The five-value forgery is consistent in itself (five values, the
        # statement says five); the matcher still rejects it, because the set
        # is pinned to the four values and the count word to "four".
        for plugin, real in self.texts.items():
            for value in RETIRED_VALUES:
                with self.subTest(plugin=plugin, value=value):
                    forged = _replace_flexible(
                        add_retired_bullet(real, value),
                        "These four `skip_reason` values",
                        "These five `skip_reason` values",
                    )
                    _assert_rejects(
                        assert_retryable_group,
                        real,
                        forged,
                        plugin,
                        f"{value} added and the count word raised to five",
                    )

    def test_no_retired_value_is_named_anywhere_in_either_protocol(self):
        for plugin, real in self.texts.items():
            for value in RETIRED_VALUES:
                with self.subTest(plugin=plugin, value=value):
                    self.assertNotIn(value, real)

    def test_base_digest_matcher_rejects_an_edit_outside_the_new_bullet(self):
        for plugin, real in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = real.replace(
                    "The orchestrator treats", "The orchestrator always treats", 1
                )
                _assert_rejects(
                    assert_base_restored, real, forged, plugin, "edit outside the bullet"
                )

    def test_differing_bullet_text_between_plugins_is_rejected(self):
        forged = dict(self.texts)
        forged["em-review"] = edit_bullet(
            self.texts["em-review"],
            "the orchestrator selects the next entry",
            "the orchestrator picks the next entry",
        )
        assert_bullets_identical(self.texts)
        with self.assertRaises(AssertionError):
            assert_bullets_identical(forged)


# ---------------------------------------------------------------------------
# AC-7: standard-library imports only
# ---------------------------------------------------------------------------


class TestOwnModuleStdlibOnly(unittest.TestCase):
    def test_ac7_only_standard_library_imports(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertEqual([], non_stdlib_imports(source))

    def test_ac7_matcher_finds_a_third_party_import(self):
        forged = "import re\nimport yaml\nfrom requests import get\n"
        self.assertEqual(["requests", "yaml"], non_stdlib_imports(forged))


if __name__ == "__main__":
    unittest.main()
