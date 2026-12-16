"""Tests for task0004: reviewer-side role framing (llm-led-review).

Covers task0004 Acceptance Criteria
(feature-docs/llm-led-review/tasks/task0004.md):

- AC-1: em-workflow/references/review-protocol.md states that exactly one
  reviewer runs per selected perspective -- a harness reviewer (codex /
  litellm) as the main review, the Claude reviewer only as the
  no-available-entry fallback -- and contains no surviving text framing a
  harness reviewer as a second opinion, a cross-validation partner or an
  agreement source.
- AC-2: review-protocol.md still contains every input field name it
  documents today, every skip_reason string byte-identical, the retryable-set
  statement, the three severity levels, the investigation budget, the
  output-schema rules, the read-only constraint and the untrusted-input
  section -- all frozen, verified by section hash where the section is
  wholly unchanged.
- AC-3: review-output-schema.json parses as JSON, its finding `category`
  enum contains all six registry perspectives including `license`, and its
  `required` lists, `additionalProperties` flags, `severity` enum and root
  `source` enum are unchanged.
- AC-4: em-workflow/agents/reviewer.md states the fallback-only dispatch
  condition in both its description and its body, keeps its frontmatter
  fields unchanged, and keeps its protocol-following steps intact.
- AC-5: em-workflow/agents/codex-reviewer.md states the primary-review role
  in both its description and its body, keeps its frontmatter fields
  unchanged, and keeps its scratchpad temp-file discipline section verbatim.
- AC-6: this file asserts AC-1 through AC-5, including the negative
  assertions of AC-1 (this docstring plus the test classes below constitute
  that coverage).

Following the pattern of tests/test_codex_reviewer_temp_file_isolation.py:
locate files relative to this test file's own path, anchor section
extraction on literal headings/markers, and freeze wholly-unchanged sections
by sha256 of their exact bytes (computed once from the pre-edit file) rather
than embedding large text blocks that risk a transcription mismatch. Small,
single-line/short-phrase invariants (skip_reason strings, field names) are
checked as plain substrings, matching this repository's existing convention.
"""

import hashlib
import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PROTOCOL_PATH = REPO_ROOT / "em-workflow" / "references" / "review-protocol.md"
SCHEMA_PATH = REPO_ROOT / "em-workflow" / "references" / "review-output-schema.json"
REVIEWER_AGENT_PATH = REPO_ROOT / "em-workflow" / "agents" / "reviewer.md"
CODEX_REVIEWER_AGENT_PATH = REPO_ROOT / "em-workflow" / "agents" / "codex-reviewer.md"

# task0005 (codex-wrapper-fallback-removal, TS14): this module's frozen
# digests above (PROTOCOL_BULLETS_SHA256, FROZEN_SECTIONS,
# REVIEWER_STEPS_SHA256, CODEX_REVIEWER_STEPS_SHA256) and its schema
# equality pins (FROZEN_SCHEMA_ROOT, FROZEN_FINDING_REQUIRED,
# FROZEN_SEVERITY_ENUM, FROZEN_SOURCE_ENUM) are derived from the byte
# content of these source documents -- the review protocol
# (em-workflow/references/review-protocol.md), the review output schema
# (em-workflow/references/review-output-schema.json), the reviewer agent
# (em-workflow/agents/reviewer.md) and the codex-reviewer agent
# (em-workflow/agents/codex-reviewer.md) -- built from this module's own
# *_PATH constants above so no path string is duplicated.
DIGEST_SOURCE_DOCUMENTS = (
    PROTOCOL_PATH,
    SCHEMA_PATH,
    REVIEWER_AGENT_PATH,
    CODEX_REVIEWER_AGENT_PATH,
)

# The coupling rule this declaration exists to record.
DIGEST_SOURCE_DOCUMENTS_RULE = (
    "a task that declares one of these documents in its `files` "
    "must also declare this module, because editing the document "
    "forces this module's digest to be recomputed"
)


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize_whitespace(text):
    """Collapse whitespace runs (including markdown's ~79-column line wraps)
    to a single space, so multi-word phrase checks survive reflowing that
    does not change meaning."""
    return re.sub(r"\s+", " ", text)


def _extract_section(text, start_marker, end_marker, label):
    """Return text[start_marker:end_marker), raising AssertionError naming
    `label` if either marker is missing -- so a renamed/removed anchor fails
    loudly instead of silently matching nothing."""
    if start_marker not in text:
        raise AssertionError(f"{label}: missing start marker {start_marker!r}")
    start = text.index(start_marker)
    if end_marker is None:
        return text[start:]
    if end_marker not in text[start:]:
        raise AssertionError(f"{label}: missing end marker {end_marker!r}")
    end = text.index(end_marker, start)
    return text[start:end]


def _assert_section_hash(text, start_marker, end_marker, expected_sha256, label):
    """The real check behind every 'this section is frozen' assertion below,
    extracted into a helper so TestValidationDetectsRegressions can run it
    against forged/mutated input inside assertRaises."""
    section = _extract_section(text, start_marker, end_marker, label)
    actual = hashlib.sha256(section.encode("utf-8")).hexdigest()
    if actual != expected_sha256:
        raise AssertionError(
            f"{label}: section byte content changed "
            f"(expected sha256 {expected_sha256}, got {actual})"
        )


# ---------------------------------------------------------------------------
# AC-1: review-protocol.md dispatch-rule statement + no second-opinion framing
# ---------------------------------------------------------------------------

# The three harness-description bullets (em-workflow:reviewer /
# em-workflow:codex-reviewer / vertex-review:vertex-reviewer) must stay
# verbatim per the task plan's Design section ("keeps all three entries and
# their harness descriptions"). Hash computed from the pre-edit file.
PROTOCOL_BULLETS_START = (
    "- `em-workflow:reviewer` (Claude) — loads the perspective skill named in its"
)
PROTOCOL_BULLETS_END = "For a selected perspective, the review phase dispatches"
# Refreshed when the agy harness was added.
# Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR3, FR6, D3):
# the vertex-reviewer bullet left the list and the Claude reviewer bullet
# gained the chain-entry role.
PROTOCOL_BULLETS_SHA256 = (
    "5c3e0608ea6d24ef315e5b71f89358f09718bce7ba2c96d4e52cae141356f835"
)

# Phrases that would frame a harness reviewer as a second opinion / a
# cross-validation partner / an agreement source (AC-1 negative assertions),
# plus the exact old phrasing ("Any cross-model reviewer") this task rewords
# in the Skip Semantics section.
FORBIDDEN_FRAMING_PHRASES = [
    "second opinion",
    "cross-model check",
    "agreement partner",
    "cross-validation partner",
    "agreement source",
    "cross-model reviewer",
]

DISPATCH_RULE_PHRASES = [
    "exactly one",
    "main review",
    "fallback",
    "no available harness entry",
    "never dispatched together",
]


class TestSingleReviewerDispatchStatement(unittest.TestCase):
    """AC-1 (positive): the opening section states that exactly one reviewer
    runs per selected perspective -- a harness reviewer as the main review,
    the Claude reviewer only as the no-available-entry fallback."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PROTOCOL_PATH)
        cls.normalized = _normalize_whitespace(cls.text.lower())

    def test_states_exactly_one_reviewer_dispatched_per_perspective(self):
        self.assertIn(
            "exactly one",
            self.normalized,
            "AC-1: must state that exactly one reviewer is dispatched per "
            "selected perspective",
        )

    def test_states_harness_reviewer_as_main_review(self):
        self.assertIn(
            "main review",
            self.normalized,
            "AC-1: must frame the harness reviewer (codex/litellm) as the "
            "MAIN review for the perspective",
        )

    def test_states_claude_reviewer_as_fallback_only_when_no_harness_entry(self):
        self.assertIn(
            "fallback",
            self.normalized,
            "AC-1: must state the Claude reviewer runs only as fallback",
        )
        self.assertIn(
            "no available harness entry",
            self.normalized,
            "AC-1: fallback condition must be 'no available harness entry' "
            "in the perspective's registry chain",
        )

    def test_states_the_two_are_mutually_exclusive(self):
        self.assertIn(
            "never dispatched together",
            self.normalized,
            "AC-1: must state a harness reviewer and the Claude reviewer "
            "are never dispatched together for the same perspective",
        )

    def test_three_harness_description_bullets_stay_verbatim(self):
        _assert_section_hash(
            self.text,
            PROTOCOL_BULLETS_START,
            PROTOCOL_BULLETS_END,
            PROTOCOL_BULLETS_SHA256,
            "AC-1 (harness description bullets)",
        )


class TestNoSecondOpinionFramingSurvives(unittest.TestCase):
    """AC-1 (negative): no surviving text frames a harness reviewer as a
    second opinion, a cross-validation partner, or an agreement source."""

    @classmethod
    def setUpClass(cls):
        cls.lowered = _read(PROTOCOL_PATH).lower()

    def test_no_forbidden_framing_phrase_present(self):
        for phrase in FORBIDDEN_FRAMING_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertNotIn(
                    phrase,
                    self.lowered,
                    f"AC-1: forbidden framing phrase {phrase!r} must not "
                    "survive in review-protocol.md",
                )


# ---------------------------------------------------------------------------
# AC-2: review-protocol.md frozen invariants (inputs, skip_reason strings,
# retryable set, severity, investigation budget, output schema, read-only,
# untrusted-input)
# ---------------------------------------------------------------------------

INPUT_FIELD_NAMES = [
    "perspective",
    "perspective_skill",
    "model",
    "effort",
    "review_mode",
    "protocol_path",
    "schema_path",
    "changed_files",
    # Refreshed by task0003 of review-deleted-paths (FR4): the Inputs section
    # gained the `deleted_files` field directly after `changed_files`.
    "deleted_files",
    "diff_cmd_quoted",
    "spec_path",
    "project_root",
    "round_context",
    "threat_model_path",
]

# All skip_reason string values documented in review-protocol.md today.
# Refreshed by feature-docs/security-review-cyber-policy-refusal/tasks/task0003.md
# (FR4): the list gained `cyber_policy_refused`.
# Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR7): the list
# lost `review_data_too_large` and `contributor_consent_missing`, which are
# gone from the vocabulary (see RETIRED_SKIP_REASONS).
SKIP_REASON_STRINGS = [
    "protocol_unresolved",
    "no_spec",
    "harness_unavailable",
    "cyber_policy_refused",
    "rate_limited",
    "budget_exhausted",
    "skill_unresolved",
    "schema_unresolved",
    "scratchpad_unavailable",
]

# Refreshed by feature-docs/large-diff-review-coverage/tasks/task0001.md (FR10):
# em-workflow's retryable set gained `review_data_too_large`. Refreshed again
# by feature-docs/muse-guard-deny-recovery/tasks/task0002.md (FR1, FR9): it
# gained `contributor_consent_missing`, so it holds five values. Refreshed again
# by feature-docs/security-review-cyber-policy-refusal/tasks/task0003.md (FR4):
# it gained `cyber_policy_refused`, so it holds six values and both statements
# below say six.
# Refreshed again by feature-docs/retire-muse-spark/tasks/task0003.md (FR7):
# `contributor_consent_missing` and `review_data_too_large` left the
# vocabulary, so the set holds four values and both statements below say four.
RETRYABLE_SKIP_REASONS = [
    "rate_limited",
    "budget_exhausted",
    "harness_unavailable",
    "cyber_policy_refused",
]

# The two values the retryable set must not carry any more, and which no
# protocol text may name (retire-muse-spark FR7, AC-2, AC-5).
RETIRED_SKIP_REASONS = [
    "contributor_consent_missing",
    "review_data_too_large",
]

RETRYABLE_STATEMENT = "These four `skip_reason` values are the **retryable** set"
NON_RETRYABLE_STATEMENT = (
    "`scratchpad_unavailable`, like every value outside the four above, "
    "is NOT retryable"
)


def assert_retryable_statements(text, label):
    """AC-2 (refreshed): the doc states that the four retryable values are
    the retryable set, names each of them, marks `scratchpad_unavailable`
    non-retryable against the same four, and names neither retired value."""
    # Refreshed by retire-muse-spark task0003 (FR7): the statements and the
    # messages below are about four values, and the two retired values must
    # not appear anywhere in the text.
    normalized = _normalize_whitespace(text)
    for reason in RETRYABLE_SKIP_REASONS:
        if f'"{reason}"' not in text:
            raise AssertionError(f"{label}: retryable value {reason!r} is missing")
    for reason in RETIRED_SKIP_REASONS:
        if reason in text:
            raise AssertionError(f"{label}: retired value {reason!r} is still named")
    if RETRYABLE_STATEMENT not in normalized:
        raise AssertionError(f"{label}: the four-value retryable-set statement is missing")
    if NON_RETRYABLE_STATEMENT not in normalized:
        raise AssertionError(
            f"{label}: the non-retryable statement against the four-value set "
            "is missing"
        )

SEVERITY_LEVELS = ["critical", "high", "medium"]

FROZEN_SECTIONS = [
    (
        # Refreshed by feature-docs/threat-model-stride/tasks/task0005.md
        # (FR8): the Inputs section gained the `threat_model_path` bullet.
        # Refreshed by feature-docs/review-perspective-model-effort/tasks/task0003.md
        # (FR7): the Inputs section gained the `effort` item after the
        # `model` item.
        # Refreshed by retrospect-direct-apply: the `lessons` item was
        # removed when feature-docs/LESSONS.md was retired.
        # Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR3,
        # FR6): the `model` item lost the litellm-harness entry and says the
        # Claude reviewer's model `fable` is set at dispatch; the `effort`
        # item says the Claude reviewer never receives it.
        # Refreshed by task0003 of review-deleted-paths (FR4): the Inputs
        # section gained the `deleted_files` bullet directly after the
        # `changed_files` bullet.
        "Inputs",
        "## Inputs (all reviewers)",
        "## Step 0 Fail-Closed Resolution",
        "98ea5b03ce76d04415db7d76d9a96854064ad446eabc1edf1cc713427d03fd81",
    ),
    (
        "Investigation Budget",
        "## Investigation Budget",
        "## Severity",
        "37b1cba2d815315bb68494b933381d9d102486f0e7ead73111643533961330d7",
    ),
    (
        # Refreshed by feature-docs/review-realistic-occurrence-criterion/tasks/task0001.md
        # (FR1, FR2, FR3): the Severity section gained the occurrence
        # condition in the `medium` item, the rule not to report and the
        # exemptions. The `critical` and `high` items and the paragraph of
        # existing exclusions stay word for word.
        # Refreshed by feature-docs/security-attacker-input-reachability/tasks/task0001.md
        # (FR8): exemption (a) gained the qualifier "unless it fails the
        # attacker-input condition", and the section gained the last paragraph
        # opened by `**Attacker-supplied input.**`.
        # Refreshed by feature-docs/security-attacker-input-reachability/tasks/task0005.md
        # (FR8): the value is the digest of the section as it stands at the
        # integration tip, after review round 1 rewrote the paragraph opened
        # by `**Attacker-supplied input.**`. Against the implement base commit,
        # the only changes in the digested text are exemption (a) and that
        # paragraph.
        "Severity",
        "## Severity",
        "## Output Schema",
        "501caeb4915890a22837b34b3c59b2cccc5aeb0030f7e9b068d2e3da2b1d4014",
    ),
    (
        # Refreshed by feature-docs/security-review-repro-steps/tasks/task0001.md:
        # the Output Schema section gained the `reproduction` example field
        # and its four value rules.
        # Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR6):
        # the example's `source` value list lost `litellm`.
        "Output Schema",
        "## Output Schema",
        "## Round Continuity",
        "6d145bb02bda205d4b230e805974e87ed485bfa098fb71d805008037819f2125",
    ),
    (
        # Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR6):
        # the network-calls bullet no longer allows `codex exec -p litellm`.
        "Read-only Constraint",
        "## Read-only Constraint",
        "## Untrusted-Input Handling",
        "0c538a211bce70c22445b191e7483d01df856ac2fea130c7eb6214e41cb3a872",
    ),
    (
        "Untrusted-Input Handling",
        "## Untrusted-Input Handling",
        None,
        "54535adf0677b89e1e2f9ab64be8ad24f2a73f33a1f4dd3d09bf9a3be548e5c6",
    ),
]


class TestFrozenInputFieldNames(unittest.TestCase):
    """AC-2: every input field name documented today is still documented,
    scoped to the Inputs section so a stray use of a common word (e.g.
    'model' in prose elsewhere) cannot false-positive this check."""

    @classmethod
    def setUpClass(cls):
        text = _read(PROTOCOL_PATH)
        cls.inputs_section = _extract_section(
            text,
            "## Inputs (all reviewers)",
            "## Step 0 Fail-Closed Resolution",
            "AC-2 (Inputs section)",
        )

    def test_every_documented_input_field_name_present(self):
        for field in INPUT_FIELD_NAMES:
            with self.subTest(field=field):
                self.assertIn(
                    f"`{field}`",
                    self.inputs_section,
                    f"AC-2: input field name `{field}` must still be "
                    "documented in the Inputs section",
                )


class TestFrozenSkipReasonStrings(unittest.TestCase):
    """AC-2: every skip_reason string is byte-identical to today's set."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PROTOCOL_PATH)

    def test_every_skip_reason_string_present_verbatim(self):
        for reason in SKIP_REASON_STRINGS:
            with self.subTest(reason=reason):
                self.assertIn(
                    f'"{reason}"',
                    self.text,
                    f"AC-2: skip_reason value {reason!r} must still appear "
                    "verbatim",
                )

    def test_retryable_set_statement_present(self):
        normalized = _normalize_whitespace(self.text)
        self.assertIn(
            "the **retryable** set",
            normalized,
            "AC-2: the doc must still state the retryable-set concept",
        )
        self.assertIn(
            "walks the perspective's fallback chain on exactly these",
            normalized,
            "AC-2: the doc must still state Phase R2b walks the chain on "
            "exactly these strings",
        )

    def test_exactly_four_retryable_reasons_named(self):
        # Name kept for records that cite it: the set holds five values since
        # muse-guard-deny-recovery task0002 (FR1), four before it.
        for reason in RETRYABLE_SKIP_REASONS:
            with self.subTest(reason=reason):
                self.assertIn(f'"{reason}"', self.text)
        # Refreshed by security-review-cyber-policy-refusal task0003 (FR4):
        # six values since `cyber_policy_refused` joined the set.
        # Refreshed by retire-muse-spark task0003 (FR7): four values since
        # `contributor_consent_missing` and `review_data_too_large` left it.
        self.assertEqual(
            4,
            len(RETRYABLE_SKIP_REASONS),
            "AC-2: exactly four reasons are retryable",
        )
        self.assertIn(
            RETRYABLE_STATEMENT,
            _normalize_whitespace(self.text),
            "AC-2: the doc must state that these four values are the "
            "retryable set",
        )

    def test_non_retryable_skip_reasons_statement_present(self):
        normalized = _normalize_whitespace(self.text)
        # Refreshed by feature-docs/large-diff-review-coverage/tasks/task0001.md
        # (FR10): `review_data_too_large` joined the retryable set, so the
        # non-retryable statement names `scratchpad_unavailable` alone.
        # Refreshed by feature-docs/muse-guard-deny-recovery/tasks/task0002.md
        # (FR1): the set it is measured against holds five values.
        self.assertIn(
            NON_RETRYABLE_STATEMENT,
            normalized,
            "AC-2: the doc must still mark scratchpad_unavailable "
            "non-retryable",
        )

    def test_retryable_statements_match_the_real_protocol(self):
        assert_retryable_statements(self.text, "AC-2 real protocol")


class TestFrozenSeverityLevels(unittest.TestCase):
    """AC-2: the three severity levels stay exactly critical/high/medium."""

    def test_three_severity_levels_defined_verbatim(self):
        text = _read(PROTOCOL_PATH)
        section = _extract_section(
            text, "## Severity", "## Output Schema", "AC-2 (Severity section)"
        )
        for level in SEVERITY_LEVELS:
            with self.subTest(level=level):
                self.assertIn(f"`{level}`", section)


class TestFrozenSectionsUnchanged(unittest.TestCase):
    """AC-2: sections that carry no task0004 edit stay byte-identical to
    the pre-edit file, verified by sha256 rather than a giant embedded
    literal (avoids transcription risk while still proving verbatim)."""

    def test_frozen_sections_hash_unchanged(self):
        text = _read(PROTOCOL_PATH)
        for label, start, end, expected in FROZEN_SECTIONS:
            with self.subTest(section=label):
                _assert_section_hash(text, start, end, expected, f"AC-2 ({label})")


# ---------------------------------------------------------------------------
# AC-3: review-output-schema.json category enum widened to six perspectives
# ---------------------------------------------------------------------------

REGISTRY_PERSPECTIVES = [
    "security",
    "performance",
    "architecture",
    "spec",
    "comprehensive",
    "license",
]

FROZEN_SCHEMA_ROOT = {
    "required": ["findings", "summary", "skipped", "skip_reason", "source"],
    "additionalProperties": False,
}

# Refreshed by feature-docs/security-review-repro-steps/tasks/task0001.md:
# the finding `required` list gained `reproduction` after `suggestion`.
FROZEN_FINDING_REQUIRED = [
    "file",
    "line",
    "line_end",
    "severity",
    "category",
    "title",
    "description",
    "suggestion",
    "reproduction",
]

FROZEN_SEVERITY_ENUM = ["critical", "high", "medium"]
# Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR6, TM-4):
# `litellm` left the root `source` enum.
FROZEN_SOURCE_ENUM = ["claude", "agy", "codex", "tool"]


class TestReviewOutputSchemaCategoryWidened(unittest.TestCase):
    """AC-3: schema parses; category enum contains all six registry
    perspectives including license; required/additionalProperties/severity
    enum/source enum are unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.raw = _read(SCHEMA_PATH)
        cls.data = json.loads(cls.raw)

    def test_schema_parses_as_json(self):
        # setUpClass already parsed it; re-parse here so THIS test fails
        # (not errors at class level) on malformed JSON.
        json.loads(self.raw)

    def test_category_enum_contains_all_six_registry_perspectives(self):
        category_enum = self.data["properties"]["findings"]["items"]["properties"][
            "category"
        ]["enum"]
        for perspective in REGISTRY_PERSPECTIVES:
            with self.subTest(perspective=perspective):
                self.assertIn(
                    perspective,
                    category_enum,
                    f"AC-3: category enum must include registry perspective "
                    f"{perspective!r}",
                )
        self.assertEqual(
            6,
            len(REGISTRY_PERSPECTIVES),
            "AC-3: exactly six registry perspectives are expected",
        )

    def test_root_required_and_additional_properties_unchanged(self):
        self.assertEqual(
            FROZEN_SCHEMA_ROOT["required"],
            self.data["required"],
            "AC-3: root required list must be unchanged",
        )
        self.assertEqual(
            FROZEN_SCHEMA_ROOT["additionalProperties"],
            self.data["additionalProperties"],
            "AC-3: root additionalProperties must be unchanged",
        )

    def test_finding_required_and_additional_properties_unchanged(self):
        finding_schema = self.data["properties"]["findings"]["items"]
        self.assertEqual(
            FROZEN_FINDING_REQUIRED,
            finding_schema["required"],
            "AC-3: finding required list must be unchanged",
        )
        self.assertFalse(
            finding_schema["additionalProperties"],
            "AC-3: finding additionalProperties must stay false",
        )

    def test_severity_enum_unchanged(self):
        severity_enum = self.data["properties"]["findings"]["items"]["properties"][
            "severity"
        ]["enum"]
        self.assertEqual(FROZEN_SEVERITY_ENUM, severity_enum)

    def test_root_source_enum_unchanged(self):
        source_enum = self.data["properties"]["source"]["enum"]
        self.assertEqual(FROZEN_SOURCE_ENUM, source_enum)


# ---------------------------------------------------------------------------
# AC-4: agents/reviewer.md fallback-only role statement
# ---------------------------------------------------------------------------

REVIEWER_FROZEN_FRONTMATTER_LINES = [
    "name: reviewer",
    "model: opus",
    "effort: xhigh",
    "tools: Read, Glob, Grep, Bash, Skill",
]

# Everything from the original opening body sentence through EOF (i.e. the
# Step 0/1/2/3 protocol-following steps) must stay byte-identical; this
# task only inserts a new sentence BEFORE this anchor.
REVIEWER_STEPS_START = (
    "You review the current code change from **exactly one perspective**"
)
REVIEWER_STEPS_SHA256 = (
    "31bd8390460eb3145cead4d99279226e2100f034eafafd4d0127a3699d8625c1"
)

FALLBACK_ROLE_PHRASES = ["fallback", "no available harness entry"]

# Refreshed by feature-docs/retire-muse-spark/tasks/task0003.md (FR3, D3): the
# Claude reviewer also runs as the chain entry below, so its description and
# body no longer read as "fallback only".
CHAIN_ENTRY_LITERAL = "{harness: claude, model: fable}"
DESCRIPTION_CHAIN_ENTRY_PHRASES = ["chain のエントリ", "model fable"]


class TestReviewerAgentFallbackRoleStatement(unittest.TestCase):
    """AC-4: description and body state the fallback-only dispatch
    condition; frontmatter fields and protocol-following steps unchanged."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(REVIEWER_AGENT_PATH)
        frontmatter_end = cls.text.index("---", 3)
        cls.frontmatter = cls.text[:frontmatter_end]
        cls.body = cls.text[frontmatter_end:]

    def test_description_states_fallback_only_dispatch_condition(self):
        # Name kept for records that cite it. Refreshed by retire-muse-spark
        # task0003 (FR3, D3): the description still states the fallback
        # dispatch condition, and now also the chain-entry role.
        description_match = re.search(
            r"^description:\s*(.*)$", self.frontmatter, re.MULTILINE
        )
        self.assertIsNotNone(
            description_match, "AC-4: frontmatter must have a description field"
        )
        description = description_match.group(1)
        # The description is a plain YAML scalar, so it cannot carry the
        # `{harness: claude, model: fable}` literal (a colon followed by a
        # space); it names the chain entry and the model in words instead.
        for phrase in FALLBACK_ROLE_PHRASES + DESCRIPTION_CHAIN_ENTRY_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(
                    phrase,
                    description,
                    f"AC-4: description must state {phrase!r}",
                )

    def test_body_states_fallback_only_dispatch_condition(self):
        # Name kept for records that cite it. Refreshed by retire-muse-spark
        # task0003 (FR3, D3): the body states the fallback dispatch condition
        # and the chain-entry role.
        # Only the portion before the unchanged original opening sentence
        # is new task0004 prose.
        new_prose_end = self.body.index(REVIEWER_STEPS_START)
        new_prose = _normalize_whitespace(self.body[:new_prose_end].lower())
        for phrase in FALLBACK_ROLE_PHRASES + [CHAIN_ENTRY_LITERAL]:
            with self.subTest(phrase=phrase):
                self.assertIn(
                    phrase,
                    new_prose,
                    f"AC-4: body role statement must state {phrase!r}",
                )
        self.assertIn(
            "never run alongside a harness reviewer",
            new_prose,
            "AC-4: body must state mutual exclusivity with a harness "
            "reviewer for the same perspective",
        )

    def test_frontmatter_fields_unchanged(self):
        for line in REVIEWER_FROZEN_FRONTMATTER_LINES:
            with self.subTest(line=line):
                self.assertIn(line, self.frontmatter)

    def test_protocol_following_steps_intact(self):
        _assert_section_hash(
            self.body,
            REVIEWER_STEPS_START,
            None,
            REVIEWER_STEPS_SHA256,
            "AC-4 (Steps 0-3)",
        )


# ---------------------------------------------------------------------------
# AC-5: agents/codex-reviewer.md primary-review role statement
# ---------------------------------------------------------------------------

CODEX_REVIEWER_FROZEN_FRONTMATTER_LINES = [
    "name: codex-reviewer",
    "model: haiku",
    "effort: medium",
    "tools: Bash, Read, Skill",
    "skills:",
    "  - codex-prompting",
]

# Everything from "## Step 0" through EOF -- including the availability
# probe, the wrapper-script delegation, the skip objects, and critically the
# scratchpad temp-file discipline section -- must stay byte-identical; this
# task (llm-led-review/task0004) only edits the description and the opening
# body sentence before this anchor.
#
# Updated by feature-docs/codex-wrapper-fallback-removal/task0002: Step 5
# gained one sentence of prose stating the caller's Bash-tool timeout
# (600000 milliseconds), outside the fenced wrapper-invocation command,
# which that task's own byte-level pin
# (tests/test_codex_reviewer_temp_file_isolation.py) keeps unchanged. This
# hash is recomputed from the post-task0002 file; it is not this file's own
# task that changed, so no further edit here is expected from that feature.
#
# Refreshed again by feature-docs/threat-model-stride/tasks/task0005.md
# (FR8): Step 4's `<task>` and `<grounding_rules>` prose gained the
# `threat_model_path` / THREAT-MODEL.md carriage sentences.
#
# Refreshed again: the temp-file discipline section now opens with "Do
# not write any file", and Step 5 limits the Bash call to the `PROMPT`
# (and optional `SCHEMA`) assignment plus the wrapper line, with `PROMPT`
# assigned through a quoted heredoc rather than a single-quoted string.
#
# Refreshed again by feature-docs/codex-interactive-guard-hook/tasks/task0003.md
# (FR13): Step 4's `<grounding_rules>` prose gained one rule forbidding
# interactive-mode interpreter and shell launches and naming the
# non-interactive alternatives. Nothing else in Steps 0-6 changed.
#
# Refreshed again by feature-docs/security-review-repro-steps/tasks/task0002.md
# (FR2/FR4): Step 2 gained a sentence adding the skill's `## reproduction`
# section to the perspective brief, and Step 4's `<task>` bullet gained a
# sentence stating that the reproduction instructions are part of the
# `<task>` block. Nothing else in Steps 0-6 changed.
#
# Refreshed again by feature-docs/large-diff-review-coverage/tasks/task0001.md
# (FR1/FR2): Step 6 gained the exit-code-124 rule as its first rule, and its
# non-JSON rule returns a `harness_unavailable` skip object. Nothing else in
# Steps 0-6 changed.
#
# Refreshed by feature-docs/review-perspective-model-effort/tasks/task0003.md
# (FR6): Step 5 gained one prose paragraph, directly after the `model` paragraph,
# stating that a supplied `effort` is added as `--effort "<effort>"` right
# before `"$PROMPT"`. The fenced wrapper lines did not change. Nothing else
# in Steps 0-6 changed.
#
# Refreshed again: Step 4's `<structured_output_contract>` bullet now pins
# `"source": "codex"` at the top level only, and Step 6 returns Codex's JSON
# verbatim (the rule that forced `source` / `category` onto every finding was
# removed). Nothing else in Steps 0-6 changed.
#
# Refreshed again by feature-docs/security-review-cyber-policy-refusal/tasks/task0002.md
# (FR2/FR3): Step 6 gained the cyber_policy refusal rule between the parse
# rule and the rate-limit rule, and its non-JSON rule now applies only when
# none of the refusal, rate-limit and unsupported-model rules matched. Nothing
# else in Steps 0-6 changed.
#
# Refreshed again by feature-docs/review-realistic-occurrence-criterion/tasks/task0002.md
# (FR5): Step 4's `<task>` bullet gained, after its present text, the
# instruction to include the `## Severity` section of the protocol resolved in
# Step 0 verbatim in the `<task>` block. Nothing else in Steps 0-6 changed.
#
# Refreshed again when the wrapper call moved to `run_in_background: true`:
# Step 5 replaced its 600000-millisecond timeout sentence with the background
# launch and notification wait, and Step 6's timeout rule takes the exit code
# from the task notification. Nothing else in Steps 0-6 changed.
#
# Refreshed again by feature-docs/classify-codex-output/tasks/task0001.md
# (FR4, FR5): the temp-file discipline section was removed, Step 5 gained the
# no-file paragraph and its closing paragraph now names what Step 6 takes from
# the notification, its effort paragraph names the classification script's
# non-JSON skip, and Step 6 runs the classification script instead of applying
# the hand rules. Steps 0-4 did not change.
CODEX_REVIEWER_STEPS_START = (
    "## Step 0: Read the protocol (strict fail-closed resolution)"
)
CODEX_REVIEWER_STEPS_SHA256 = (
    "67ac5e1bfb1b2b1bfc831b5d8adc1ee59654983001bf27ebccdf1dce52b1d0b7"
)

PRIMARY_ROLE_PHRASE = "main review"


class TestCodexReviewerAgentPrimaryRoleStatement(unittest.TestCase):
    """AC-5: description and body state the primary-review role through
    Codex CLI; frontmatter fields unchanged; scratchpad temp-file discipline
    section (and every other Step) verbatim."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CODEX_REVIEWER_AGENT_PATH)
        frontmatter_end = cls.text.index("---", 3)
        cls.frontmatter = cls.text[:frontmatter_end]
        cls.body = cls.text[frontmatter_end:]

    def test_description_states_primary_review_role(self):
        description_match = re.search(
            r"^description:\s*(.*)$", self.frontmatter, re.MULTILINE
        )
        self.assertIsNotNone(
            description_match, "AC-5: frontmatter must have a description field"
        )
        description = description_match.group(1).lower()
        self.assertIn(
            "main",
            description,
            "AC-5: description must state the MAIN-review role",
        )
        self.assertNotIn(
            "クロスバリデーション",
            description_match.group(1),
            "AC-5: description must not still frame this as a "
            "cross-validation run",
        )

    def test_body_opening_sentence_states_primary_review_role(self):
        new_prose_end = self.body.index(CODEX_REVIEWER_STEPS_START)
        opening_prose = _normalize_whitespace(self.body[:new_prose_end].lower())
        self.assertIn(
            PRIMARY_ROLE_PHRASE,
            opening_prose,
            "AC-5: body opening sentence must state the main-review role",
        )
        self.assertNotIn(
            "independent second-model review",
            opening_prose,
            "AC-5: body must not still frame this as an independent "
            "second-model review for cross-validation",
        )

    def test_frontmatter_fields_unchanged(self):
        for line in CODEX_REVIEWER_FROZEN_FRONTMATTER_LINES:
            with self.subTest(line=line):
                self.assertIn(line, self.frontmatter)

    def test_steps_including_scratchpad_discipline_section_verbatim(self):
        _assert_section_hash(
            self.body,
            CODEX_REVIEWER_STEPS_START,
            None,
            CODEX_REVIEWER_STEPS_SHA256,
            "AC-5 (Steps 0-6, incl. scratchpad discipline)",
        )


# ---------------------------------------------------------------------------
# Regression proof: the helpers above must be able to fail, not just pass.
# ---------------------------------------------------------------------------


class TestValidationDetectsRegressions(unittest.TestCase):
    """Per tdd-testing discipline (a test that can never fail is not a
    test): run the real helper functions above against forged input inside
    assertRaises, proving each detects the defect it claims to guard."""

    def test_missing_section_marker_is_detected(self):
        with self.assertRaises(AssertionError):
            _extract_section(
                "no markers here at all",
                "## Does Not Exist",
                "## Also Missing",
                "fake-section",
            )

    def test_missing_end_marker_is_detected(self):
        with self.assertRaises(AssertionError):
            _extract_section(
                "## Start\nsome content, no end heading",
                "## Start",
                "## Missing End",
                "fake-section",
            )

    def test_section_hash_mismatch_is_detected(self):
        with self.assertRaises(AssertionError):
            _assert_section_hash(
                "## Start\nmutated content\n## End",
                "## Start",
                "## End",
                "0" * 64,
                "fake-section",
            )

    def test_section_hash_match_passes(self):
        text = "## Start\nstable content\n## End"
        expected = hashlib.sha256(
            text[text.index("## Start") : text.index("## End")].encode("utf-8")
        ).hexdigest()
        # Does not raise.
        _assert_section_hash(text, "## Start", "## End", expected, "fake-section")

    def test_retryable_statements_reject_the_old_four_value_text(self):
        # Name kept for records that cite it; the old texts it rejects are
        # the five-value wording since security-review-cyber-policy-refusal
        # task0003 (FR4).
        real = _read(PROTOCOL_PATH)
        # Real text first: the proof must not pass for an unrelated reason.
        assert_retryable_statements(real, "real protocol")
        # Refreshed by security-review-cyber-policy-refusal task0003 (FR4):
        # the forged old-count texts are the five-value wording (the count
        # word and non-retryable count before `cyber_policy_refused` joined).
        # Refreshed by retire-muse-spark task0003 (FR7): the real text holds
        # four values, so the forged old-count texts say six (the count
        # before this task) and the forgeries that add a retired value or drop
        # a kept one are measured against the four-value set.
        old_count = real.replace(
            "These four `skip_reason` values", "These six `skip_reason` values"
        )
        old_non_retryable = real.replace(
            "outside the four above", "outside the six above"
        )
        without_value = real.replace(
            '"budget_exhausted"', '"other_budget_reason"'
        )
        without_cyber_value = real.replace(
            '"cyber_policy_refused"', '"other_policy_reason"'
        )
        with_contributor_value = real + (
            '\n- a forged bullet `"skip_reason": "contributor_consent_missing"`\n'
        )
        with_oversized_value = real + (
            '\n- a forged bullet `skip_reason: "review_data_too_large"`\n'
        )
        for name, forged in (
            ("old count word", old_count),
            ("old non-retryable count word", old_non_retryable),
            ("missing budget_exhausted", without_value),
            ("missing cyber_policy_refused", without_cyber_value),
            ("added contributor_consent_missing", with_contributor_value),
            ("added review_data_too_large", with_oversized_value),
        ):
            with self.subTest(forged=name):
                self.assertNotEqual(real, forged)
                with self.assertRaises(AssertionError):
                    assert_retryable_statements(forged, name)

    def test_forbidden_framing_phrase_detection_is_meaningful(self):
        forged = "this reviewer exists to provide a second opinion on the diff"
        self.assertTrue(
            any(phrase in forged for phrase in FORBIDDEN_FRAMING_PHRASES),
            "the forbidden-phrase list must actually match a forged "
            "second-opinion sentence",
        )

    def test_missing_input_field_is_detected_by_membership_check(self):
        section_without_model = "\n".join(
            f"- `{f}`" for f in INPUT_FIELD_NAMES if f != "model"
        )
        self.assertNotIn(
            "`model`",
            section_without_model,
            "sanity check: the forged section genuinely omits `model`",
        )


# ---------------------------------------------------------------------------
# task0007 (rework round 1): the Claude reviewer's trigger framing widens to
# cover both the fan-out-time and the chain-exhaustion-time route.
#
# Covers task0007 AC-3 (feature-docs/llm-led-review/tasks/task0007.md):
# review-protocol.md and agents/reviewer.md state the Claude reviewer's
# trigger as "no chain entry is available at the moment of the decision --
# at fan-out, or after the chain walk has exhausted every entry", and keep
# the constraint that a Claude reviewer and a harness reviewer are never
# dispatched simultaneously for the same perspective. Both halves are
# asserted in both files below.
# ---------------------------------------------------------------------------

MOMENT_OF_DECISION_PHRASES = [
    "no chain entry is available at the moment of the decision",
    "at fan-out",
    "chain walk has exhausted every entry",
]


class TestProtocolTriggerFramingCoversBothRoutes(unittest.TestCase):
    """AC-3 (review-protocol.md): the fallback trigger is framed as 'no
    chain entry available at the moment of the decision', covering both the
    R2 fan-out route and the R2b chain-exhaustion route, and the
    mutual-exclusivity constraint (never dispatched together / never a
    second opinion alongside a completed harness run) survives."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(PROTOCOL_PATH)
        cls.normalized = _normalize_whitespace(cls.text)

    def test_states_trigger_as_moment_of_decision(self):
        for phrase in MOMENT_OF_DECISION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.normalized)

    def test_still_states_never_dispatched_together(self):
        self.assertIn("never dispatched together", self.normalized.lower())

    def test_still_states_no_second_opinion_alongside_completed_run(self):
        self.assertIn(
            "never runs as a second, parallel opinion", self.normalized
        )

    def test_old_no_available_harness_entry_phrase_still_present(self):
        # task0004's AC-1 pinned this phrase; task0007 widens the framing
        # but must not delete it.
        self.assertIn("no available harness entry", self.normalized.lower())


class TestReviewerAgentTriggerFramingCoversBothRoutes(unittest.TestCase):
    """AC-3 (agents/reviewer.md): same trigger framing, same
    mutual-exclusivity constraint, stated in the agent's own body -- while
    the frontmatter and the protocol-following steps (task0004's frozen
    hash boundary) stay untouched."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(REVIEWER_AGENT_PATH)
        cls.normalized = _normalize_whitespace(cls.text)

    def test_states_trigger_as_moment_of_decision(self):
        for phrase in MOMENT_OF_DECISION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.normalized)

    def test_still_states_never_run_alongside_a_harness_reviewer(self):
        self.assertIn(
            "you never run alongside a harness reviewer", self.normalized
        )

    def test_still_states_no_second_opinion_alongside_completed_run(self):
        self.assertIn(
            "never as a second opinion alongside one that already "
            "completed",
            self.normalized,
        )

    def test_frontmatter_fields_unchanged_by_this_task(self):
        for line in REVIEWER_FROZEN_FRONTMATTER_LINES:
            with self.subTest(line=line):
                self.assertIn(line, self.text)

    def test_protocol_following_steps_still_intact(self):
        frontmatter_end = self.text.index("---", 3)
        body = self.text[frontmatter_end:]
        _assert_section_hash(
            body,
            REVIEWER_STEPS_START,
            None,
            REVIEWER_STEPS_SHA256,
            "task0007 (Steps 0-3 unchanged)",
        )



# ---------------------------------------------------------------------------
# retire-muse-spark task0003 (FR3, FR6, FR7, D3): the Claude reviewer is also a
# chain entry, no document of the reviewer contract names the retired harness
# or the retired skip reasons, and the schema no longer accepts `litellm`.
# (feature-docs/retire-muse-spark/tasks/task0003.md)
# ---------------------------------------------------------------------------

PLUGINS = ("em-workflow", "em-review")

EM_REVIEW_PROTOCOL_PATH = REPO_ROOT / "em-review" / "references" / "review-protocol.md"
PROTOCOL_PATHS_BY_PLUGIN = {
    "em-workflow": PROTOCOL_PATH,
    "em-review": EM_REVIEW_PROTOCOL_PATH,
}
SCHEMA_PATHS_BY_PLUGIN = {
    "em-workflow": SCHEMA_PATH,
    "em-review": REPO_ROOT / "em-review" / "references" / "review-output-schema.json",
}
CONTRACT_PATH = REPO_ROOT / "em-workflow" / "references" / "review-evaluation-contract.md"

# AC-5: the six documents this task rewrites carry none of these terms.
RETIRED_TERMS = (
    "litellm",
    "muse-spark",
    "muse_guard",
    "Muse",
    "Vertex",
    "vertex-review",
    "vertex-reviewer",
    "LiteLLM",
    "contributor_consent_missing",
    "review_data_too_large",
)
REWRITTEN_DOCUMENTS = (
    PROTOCOL_PATH,
    EM_REVIEW_PROTOCOL_PATH,
    SCHEMA_PATHS_BY_PLUGIN["em-workflow"],
    SCHEMA_PATHS_BY_PLUGIN["em-review"],
    REVIEWER_AGENT_PATH,
    CONTRACT_PATH,
)

_FALLBACK_ONLY_QUALIFIER = re.compile(r"\bonly\b|のみ|だけ", re.IGNORECASE)


def _sentences(text):
    """Whitespace-normalized sentences of `text`; a sentence ends at `。` or
    at a `.`, `!` or `?` followed by whitespace."""
    flat = _normalize_whitespace(text).replace("。", "。\n")
    sentences = []
    for chunk in flat.split("\n"):
        sentences.extend(re.split(r"(?<=[.!?])\s+", chunk))
    return [sentence for sentence in sentences if sentence]


def fallback_only_sentences(text):
    """Sentences that say something runs only (のみ / だけ) as a fallback."""
    return [
        sentence
        for sentence in _sentences(text)
        if "fallback" in sentence.lower() and _FALLBACK_ONLY_QUALIFIER.search(sentence)
    ]


def retired_terms_in(text):
    """The retired terms `text` names (case-sensitive, so `Muse` and `muse_guard`
    are told apart); `litellm` is also looked up case-insensitively."""
    found = [term for term in RETIRED_TERMS if term in text]
    if "litellm" not in found and "litellm" in text.lower():
        found.append("litellm")
    return found


def _protocol_opening(text):
    """The part of a protocol before its Inputs section: the reviewer list and
    the dispatch statement."""
    return _extract_section(text, "# ", "## Inputs (all reviewers)", "protocol opening")


def _claude_reviewer_bullet(text, plugin):
    """The `<plugin>:reviewer` bullet of the reviewer list, whitespace-normalized."""
    start_marker = f"- `{plugin}:reviewer` (Claude)"
    end_marker = f"- `{plugin}:agy-reviewer`"
    return _normalize_whitespace(
        _extract_section(text, start_marker, end_marker, f"{plugin} Claude bullet")
    )


def assert_claude_reviewer_runs_as_chain_entry(text, plugin):
    """AC-3 (protocols): the Claude reviewer bullet names the chain entry, and
    the opening does not read as "fallback only"."""
    bullet = _claude_reviewer_bullet(text, plugin)
    if CHAIN_ENTRY_LITERAL not in bullet:
        raise AssertionError(
            f"{plugin}: the Claude reviewer bullet does not name {CHAIN_ENTRY_LITERAL!r}"
        )
    if "fable" not in bullet:
        raise AssertionError(f"{plugin}: the Claude reviewer bullet does not name fable")
    sentences = fallback_only_sentences(_protocol_opening(text))
    if sentences:
        raise AssertionError(
            f"{plugin}: the opening says the Claude reviewer runs only as a "
            f"fallback: {sentences!r}"
        )


def assert_em_workflow_dispatch_statement_covers_chain_entry(text):
    """AC-3 (em-workflow protocol): the dispatch statement keeps the fallback
    and says the chain entry's reviewer is the main review as well."""
    opening = _normalize_whitespace(_protocol_opening(text))
    statement = opening[opening.index("For a selected perspective") :]
    for phrase in ("model `fable`", "fallback"):
        if phrase not in statement:
            raise AssertionError(f"the dispatch statement does not state {phrase!r}")


class TestClaudeReviewerAlsoRunsAsChainEntry(unittest.TestCase):
    """AC-3: both protocols and em-workflow's reviewer.md say the Claude
    reviewer also runs as the chain entry with model fable, and none of them
    reads as "fallback only"."""

    @classmethod
    def setUpClass(cls):
        cls.protocols = {
            plugin: _read(path) for plugin, path in PROTOCOL_PATHS_BY_PLUGIN.items()
        }
        cls.agent = _read(REVIEWER_AGENT_PATH)

    def test_protocols_name_the_chain_entry_and_do_not_read_fallback_only(self):
        for plugin, text in self.protocols.items():
            with self.subTest(plugin=plugin):
                assert_claude_reviewer_runs_as_chain_entry(text, plugin)

    def test_em_workflow_dispatch_statement_covers_the_chain_entry(self):
        assert_em_workflow_dispatch_statement_covers_chain_entry(
            self.protocols["em-workflow"]
        )

    def test_em_review_says_claude_opus_runs_for_every_perspective(self):
        bullet = _claude_reviewer_bullet(self.protocols["em-review"], "em-review")
        self.assertIn("Claude(opus)", bullet)
        self.assertIn("every selected perspective", bullet)

    def test_agent_description_and_body_say_both_roles(self):
        frontmatter_end = self.agent.index("---", 3)
        description = re.search(
            r"^description:\s*(.*)$", self.agent[:frontmatter_end], re.MULTILINE
        ).group(1)
        opening = self.agent[frontmatter_end : self.agent.index(REVIEWER_STEPS_START)]
        for label, text, chain_entry in (
            ("description", description, "chain のエントリ"),
            ("body", opening, CHAIN_ENTRY_LITERAL),
        ):
            with self.subTest(part=label):
                self.assertIn(chain_entry, text)
                self.assertIn("fable", text)
                self.assertIn("fallback", text)
                self.assertEqual([], fallback_only_sentences(text))

    def test_agent_description_is_a_plain_yaml_scalar_without_colon_space(self):
        frontmatter = self.agent[: self.agent.index("---", 3)]
        description = re.search(
            r"^description:\s*(.*)$", frontmatter, re.MULTILINE
        ).group(1)
        self.assertNotIn(": ", description)
        self.assertNotIn(" #", description)

    def test_agent_frontmatter_model_and_effort_are_unchanged(self):
        frontmatter = self.agent[: self.agent.index("---", 3)]
        self.assertIn("model: opus", frontmatter)
        self.assertIn("effort: xhigh", frontmatter)


class TestFallbackOnlyDetectionCanFail(unittest.TestCase):
    """The AC-3 matchers reject the fallback-only wording they guard against."""

    def test_a_fallback_only_sentence_in_the_opening_is_rejected(self):
        for plugin, path in PROTOCOL_PATHS_BY_PLUGIN.items():
            with self.subTest(plugin=plugin):
                real = _read(path)
                assert_claude_reviewer_runs_as_chain_entry(real, plugin)
                forged = real.replace(
                    "## Inputs (all reviewers)",
                    f"`{plugin}:reviewer` (the Claude reviewer) runs only as the "
                    "**fallback**, when that perspective's chain has no available "
                    "harness entry.\n\n## Inputs (all reviewers)",
                    1,
                )
                self.assertNotEqual(real, forged)
                with self.assertRaises(AssertionError):
                    assert_claude_reviewer_runs_as_chain_entry(forged, plugin)

    def test_protocol_without_the_chain_entry_is_rejected(self):
        for plugin, path in PROTOCOL_PATHS_BY_PLUGIN.items():
            with self.subTest(plugin=plugin):
                real = _read(path)
                forged = real.replace(CHAIN_ENTRY_LITERAL, "{harness: claude}")
                self.assertNotEqual(real, forged)
                with self.assertRaises(AssertionError):
                    assert_claude_reviewer_runs_as_chain_entry(forged, plugin)

    def test_fallback_only_sentences_are_found_in_english_and_japanese(self):
        self.assertTrue(
            fallback_only_sentences("The Claude reviewer runs only as the fallback.")
        )
        self.assertTrue(
            fallback_only_sentences(
                "この観点の chain に空きが無いときのみ fallback として dispatch されます。"
            )
        )
        self.assertTrue(
            fallback_only_sentences("fallback のときだけ動きます。")
        )
        self.assertEqual(
            [],
            fallback_only_sentences(
                "It runs as the chain entry and as the Claude(opus) fallback."
            ),
        )

    def test_agent_that_says_fallback_only_is_rejected_by_the_sentence_check(self):
        forged = (
            "この観点の registry chain に no available harness entry のときのみ "
            "fallback として dispatch されます。"
        )
        self.assertEqual(1, len(fallback_only_sentences(forged)))


class TestRetiredTermsAreGone(unittest.TestCase):
    """AC-5: the six rewritten documents name none of the retired terms."""

    def test_no_rewritten_document_names_a_retired_term(self):
        for path in REWRITTEN_DOCUMENTS:
            with self.subTest(path=str(path.relative_to(REPO_ROOT))):
                self.assertEqual([], retired_terms_in(_read(path)))

    def test_the_term_check_finds_each_retired_term(self):
        for term in RETIRED_TERMS:
            with self.subTest(term=term):
                self.assertIn(term, retired_terms_in(f"text with {term} inside"))
        self.assertIn("litellm", retired_terms_in("a LITELLM proxy"))
        self.assertEqual([], retired_terms_in("agy and codex only"))


class TestSchemaRejectsALitellmSource(unittest.TestCase):
    """AC-1 (TM-4, TS-6): `litellm` is not in either schema's root `source`
    enum, so an output that names it does not match the schema."""

    EXPECTED = {
        "em-workflow": ["claude", "agy", "codex", "tool"],
        "em-review": ["claude", "agy", "codex"],
    }

    @staticmethod
    def source_matches_schema(schema, value):
        """The root `source` of an output matches the schema when it is one of
        the enum values (the only keyword the property carries)."""
        return value in schema["properties"]["source"]["enum"]

    def test_source_enum_of_each_plugin_is_exactly_its_expected_list(self):
        for plugin, path in SCHEMA_PATHS_BY_PLUGIN.items():
            with self.subTest(plugin=plugin):
                schema = json.loads(_read(path))
                self.assertEqual(
                    self.EXPECTED[plugin], schema["properties"]["source"]["enum"]
                )

    def test_a_litellm_source_does_not_match_either_schema(self):
        for plugin, path in SCHEMA_PATHS_BY_PLUGIN.items():
            with self.subTest(plugin=plugin):
                schema = json.loads(_read(path))
                self.assertFalse(self.source_matches_schema(schema, "litellm"))
                for kept in self.EXPECTED[plugin]:
                    self.assertTrue(self.source_matches_schema(schema, kept))

    def test_the_check_notices_a_schema_that_still_lists_litellm(self):
        schema = json.loads(_read(SCHEMA_PATHS_BY_PLUGIN["em-workflow"]))
        schema["properties"]["source"]["enum"].append("litellm")
        self.assertTrue(self.source_matches_schema(schema, "litellm"))


if __name__ == "__main__":
    unittest.main()
