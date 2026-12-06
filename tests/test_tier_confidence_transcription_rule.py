"""Tests for task0002 (decide-tier-nonfinite-rule-guard): the single-owner
rule for transcribing a basis whose score lacks buckets into
`tier_decision.confidence`.

Covers task0002 Acceptance Criteria
(feature-docs/decide-tier-nonfinite-rule-guard/tasks/task0002.md):

- AC-1: the mapping section of `references/phases/create-spec-phase.md`
  (bold heading to end-marker sentence) states each element of the rule:
  (a) only the buckets "0"-"3" present in the source are transcribed;
  (b) values are copied verbatim, a non-numeric value included;
  (c) a missing bucket is not filled;
  (d) an absent or non-mapping source gives an empty mapping for that
  basis;
  (e) one `confidence` entry per `bases` entry;
  (f) schema_version 1 records follow the same rule.
- AC-2: the three phrases `tests/test_tier_record_schema_v2.py` pins in the
  mapping section are still present.
- AC-3: the tier decision persistence section of `references/phase-state.md`
  cites `references/phases/create-spec-phase.md` and names the
  Tier-decision record mapping table, for the transcription into
  `tier_decision.confidence`.
- AC-4: the step 8 list item of SKILL.md's tier decision procedure does the
  same.
- AC-5: single ownership. The phrases for (b), (c) and (d) appear in
  create-spec-phase.md and in none of phase-state.md, SKILL.md and
  workflow-schema.md; the pre-change text of each document fails its own
  check.
- AC-6: this module imports only the standard library, is discovered by
  `python3 -m unittest discover -s tests`, and every matcher has a negative
  proof and a non-vacuity guard.

Test Notes followed:
- Every check is a text check with no subprocess. Files are read as UTF-8.
- Phrases are matched after removing all whitespace, so a hard line wrap
  (Japanese prose in SKILL.md has no space at the break) cannot break a
  phrase. The same normalization is used for the English documents.
- The pre-change region of each document is kept below as a frozen sample.
  No git history is read at test time.
- "No difference from `base_commit`" for the protected module and for
  every `plugin.json` / `marketplace.json` is not a text property of the
  working tree; it is checked with `git diff` against `base_commit` when the
  task is finished.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EM_WORKFLOW_ROOT = REPO_ROOT / "em-workflow"

CREATE_SPEC_PHASE_PATH = (
    EM_WORKFLOW_ROOT / "references" / "phases" / "create-spec-phase.md"
)
PHASE_STATE_PATH = EM_WORKFLOW_ROOT / "references" / "phase-state.md"
SKILL_PATH = EM_WORKFLOW_ROOT / "skills" / "develop" / "SKILL.md"
WORKFLOW_SCHEMA_PATH = EM_WORKFLOW_ROOT / "references" / "workflow-schema.md"

MAPPING_TABLE_HEADING = "**Tier-decision record mapping.**"
MAPPING_TABLE_END_MARKER = (
    "After this point `workflow.yaml`'s `tier` is the value read."
)
TIER_PERSISTENCE_START = "## tier decision persistence"
TIER_UPGRADE_START = "## tier upgrade completion record"
STEP8_START_PATTERN = r"(?m)^8\. \*\*永続化\*\*"

OWNER_PATH_PHRASE = "references/phases/create-spec-phase.md"
TABLE_NAME_PHRASE = "Tier-decision record mapping"
CONFIDENCE_FIELD_PHRASE = "tier_decision.confidence"

# One implementer-chosen phrase per element of the rule (AC-1 (a)-(f)).
# Each of (b), (c) and (d) is specific to its element and occurs in no
# document other than create-spec-phase.md (AC-5).
RULE_PHRASES = {
    "a": "that are present in the source are transcribed",
    "b": "a value that is not a number included",
    "c": "gets no default and no zero",
    "d": "the source is absent or is not a mapping",
    "e": "each `bases` entry yields exactly one `confidence` entry",
    "f": "a `schema_version: 1` record follows the same rule",
}
OWNERSHIP_KEYS = ("b", "c", "d")

# The three phrases tests/test_tier_record_schema_v2.py pins in the mapping
# section (AC-2).
PINNED_MAPPING_PHRASES = (
    "each `bases` entry contributes one `confidence` entry keyed by this `basis`",
    "four bucket probabilities",
    "`score.probabilities`",
)

# ---------------------------------------------------------------------------
# Frozen pre-change samples (the `base_commit` text of each inspected
# region). They are what AC-5's "the base_commit text fails its own check"
# is proven against, without reading git history.
# ---------------------------------------------------------------------------

BASE_MAPPING_SAMPLE = """\
**Tier-decision record mapping.** This section is the single owner of the
correspondence between the persisted tier record's fields
(`references/phase-state.md`'s tier decision persistence schema), the four
`tier_decision` sub-fields (`references/workflow-schema.md`), and the
retrospect tier signal's members (`skills/develop/SKILL.md`'s retrospect
フェーズ, `signals.tier_decision`). `references/workflow-schema.md` and
`skills/develop/SKILL.md` cite this table by path; neither restates a row
of it. One row per persisted-record member, including each `bases` entry
member on its own row.

| `phase-state/tier.yaml` field | `workflow.yaml` `tier_decision` sub-field | `signals.tier_decision` member |
|---|---|---|
| `bases` | not carried as a single value -- folded into `confidence` via its two entry-member rows below | `bases` (verbatim) |
| `bases[].basis` | part of `confidence`: each `bases` entry contributes one `confidence` entry keyed by this `basis` | `bases[].basis` (verbatim) |
| `bases[].score` | part of `confidence`: that entry's four bucket probabilities (`score.probabilities`, buckets `"0"`-`"3"`) | `bases[].score` (verbatim) |
| `bases[].observed_at` | not carried -- `tier_decision` has no per-basis timestamp slot | `bases[].observed_at` (verbatim) |

Every basis identifier this table's source and targets carry (`bases[].basis`
in the persisted record, and wherever `signals.tier_decision.bases` echoes
it) is one of `references/tier-rules.yaml`'s `decision_basis` values --
cited there, not restated.

A `schema_version: 1` persisted record transcribes through this same table
unchanged on resume: its `bases` entries carry `probabilities` where a
`schema_version: 2` entry carries `score`, feeding `confidence` the same
way, and it never carries `fallback_reason` -- that row's target is simply
never populated for such a record.

"""

BASE_PERSISTENCE_SAMPLE = """\
## tier decision persistence

`feature-docs/{feature}/phase-state/tier.yaml` holds the tier decision
`skills/develop/SKILL.md` Step A's tier-decision procedure makes, following
the same not-owned-by-one-phase exemption this document already grants
`backfill.yaml` above (see "## File layout"). One file per feature.

**schema_version 1 compatibility**: an existing `tier.yaml` record at
`schema_version: 1` predates `fallback_reason` and spells the bases entry's
`score` member `probabilities` instead. Such a record remains valid on
resume: it is reused as-is, without re-decision and without rewriting.

`workflow.yaml`'s `tier` / `tier_decision` (`references/workflow-schema.md`)
becomes the authoritative tier value once create-spec transcribes this
record into it, but `tier.yaml` itself is not deleted at that point: the
retrospect phase (`skills/develop/SKILL.md`, retrospect フェーズ) reads its
`bases` and `pre_survey_estimate` for its own tier-decision signal, so the
file is retained for the whole run rather than becoming moot at
transcription the way `backfill.yaml` does.

"""

BASE_STEP8_SAMPLE = """\
8. **永続化**: 決定した直後、他の何よりも先に、上記 7. で確保した
   integration worktree の絶対パス配下の
   `feature-docs/{feature}/phase-state/tier.yaml`
   （すなわち
   `$PROJECT_ROOT/.claude/worktrees/em-workflow/{feature}/integration/feature-docs/{feature}/phase-state/tier.yaml`）
   へ次の規則で記録し、同じ worktree の絶対パスを対象にした既存の
   `commit-docs.sh` でコミットする（スクリプト変更は不要 —
   `commit-docs.sh` は既に feature-docs ツリー全体をステージする）:
   - `schema_version` は常に `2`。
   - `bases` には、実際に行われて使用可能だった判定呼び出しの分だけ
     エントリを積む（`description_only` が先、次に
     `description_plus_code`）。1 件も無ければ空リストのまま
     `bases` キー自体は残す。
   - `pre_survey_estimate` は 3. の Codex 事前調査が使用可能だったときのみ
     書く。
   - `decided_at` は常に書く。
   - `fallback_reason` は、評価器が返した `decided_by` が
     `threshold_rows:` から始まらないときのみ書く。値は
     その `decided_by` と理由テキストをまとめたものである。
   フィールドの詳細な定義は `references/phase-state.md` の tier decision
   persistence 節参照。

この記録の各フィールドから、後で `workflow.yaml` の `tier_decision` と
retrospect の `signals.tier_decision` へどう対応するかは
`references/phases/create-spec-phase.md` の Tier transcription 節が持つ
写像表を唯一の定義元とし、ここでは繰り返さない。
"""


# ---------------------------------------------------------------------------
# Locators and matchers
# ---------------------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def _squash(text):
    """Text with every whitespace character removed: insensitive to a hard
    line wrap, including the break inside Japanese prose that has no space."""
    return re.sub(r"\s+", "", text)


def _section_between(text, start_marker, end_marker, start_from=0):
    start = text.index(start_marker, start_from)
    end = text.index(end_marker, start)
    return text[start:end]


def _mapping_section(text):
    return _section_between(text, MAPPING_TABLE_HEADING, MAPPING_TABLE_END_MARKER)


def _persistence_section(text):
    return _section_between(text, TIER_PERSISTENCE_START, TIER_UPGRADE_START)


def _step8_item(text):
    """The step 8 list item: from the line beginning "8. **永続化**" up to
    (not including) the first later non-blank line that starts at column 0."""
    match = re.search(STEP8_START_PATTERN, text)
    if match is None:
        raise ValueError("step 8 list item not found")
    start = match.start()
    lines = text[start:].splitlines(keepends=True)
    consumed = len(lines[0])
    for line in lines[1:]:
        if line.strip() and not line[0].isspace():
            break
        consumed += len(line)
    return text[start : start + consumed]


def _missing_rule_phrases(section):
    """Keys of the AC-1 rule elements whose phrase is absent from `section`."""
    squashed = _squash(section)
    return [key for key, phrase in RULE_PHRASES.items() if _squash(phrase) not in squashed]


def _missing_pinned_phrases(section):
    return [phrase for phrase in PINNED_MAPPING_PHRASES if phrase not in section]


def _cites_mapping_table_for_confidence(region):
    """True when one statement of `region` -- a blank-line separated
    paragraph, further split at the Japanese full stop -- names the owning
    document by path, names the Tier-decision record mapping table, and
    speaks of the transcription into `tier_decision.confidence`."""
    needed = (
        _squash(OWNER_PATH_PHRASE),
        _squash(TABLE_NAME_PHRASE),
        _squash(CONFIDENCE_FIELD_PHRASE),
    )
    for unit in re.split(r"\n[ \t]*\n|。", region):
        squashed = _squash(unit)
        if all(token in squashed for token in needed):
            return True
    return False


def _ownership_problems(owner_text, citers, keys=OWNERSHIP_KEYS):
    """Single-ownership check: every phrase of `keys` appears in the owner
    and in none of the citing documents. Returns a list of problems."""
    problems = []
    owner_squashed = _squash(owner_text)
    for key in keys:
        phrase = _squash(RULE_PHRASES[key])
        if phrase not in owner_squashed:
            problems.append(f"owner lacks phrase {key!r}")
        for name, text in citers.items():
            if phrase in _squash(text):
                problems.append(f"{name} restates phrase {key!r}")
    return problems


def _non_stdlib_imports(source):
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                modules.add(node.module.split(".")[0])
    return sorted(m for m in modules if m not in sys.stdlib_module_names)


def _complete_rule_sample():
    """A forged region that carries every element's phrase."""
    return "\n".join(RULE_PHRASES.values())


GOOD_PERSISTENCE_STATEMENT = (
    "How `bases` is transcribed into `tier_decision.confidence` is owned by "
    "the Tier-decision record mapping table in "
    "`references/phases/create-spec-phase.md`, cited here, not restated."
)
GOOD_STEP8_STATEMENT = (
    "`tier_decision.confidence` への転記は "
    "`references/phases/create-spec-phase.md` の Tier-decision record "
    "mapping 表に従い、その規則はここでは繰り返さない。"
)


# ---------------------------------------------------------------------------
# AC-1: the mapping section states each element of the rule.
# ---------------------------------------------------------------------------


class TestMappingSectionStatesRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CREATE_SPEC_PHASE_PATH)
        cls.section = _mapping_section(cls.text)

    def test_ac1_mapping_section_is_located_and_nonempty(self):
        self.assertGreater(len(self.section.strip()), 200)

    def test_ac1_every_rule_element_has_its_phrase(self):
        self.assertEqual(_missing_rule_phrases(self.section), [])

    def test_ac1_each_element_is_checked_on_its_own(self):
        squashed = _squash(self.section)
        for key, phrase in RULE_PHRASES.items():
            with self.subTest(element=key):
                self.assertIn(_squash(phrase), squashed)

    # -- negative proofs + non-vacuity guards ------------------------------

    def test_negative_proof_removing_one_phrase_is_detected(self):
        for key, phrase in RULE_PHRASES.items():
            with self.subTest(element=key):
                forged = _complete_rule_sample().replace(phrase, "")
                self.assertEqual(_missing_rule_phrases(forged), [key])

    def test_negative_proof_pre_change_mapping_sample_fails(self):
        sample = _mapping_section(BASE_MAPPING_SAMPLE + MAPPING_TABLE_END_MARKER)
        self.assertGreater(len(sample.strip()), 200)
        self.assertEqual(_missing_rule_phrases(sample), list(RULE_PHRASES))

    def test_non_vacuity_complete_sample_passes_the_matcher(self):
        self.assertEqual(_missing_rule_phrases(_complete_rule_sample()), [])

    def test_non_vacuity_line_wrap_does_not_break_a_phrase(self):
        wrapped = RULE_PHRASES["c"].replace(" ", "\n  ", 1)
        self.assertNotIn(RULE_PHRASES["c"], wrapped)
        forged = _complete_rule_sample().replace(RULE_PHRASES["c"], wrapped)
        self.assertEqual(_missing_rule_phrases(forged), [])

    def test_non_vacuity_mapping_locator_stops_at_the_end_marker(self):
        sample = "head\n" + MAPPING_TABLE_HEADING + " body " + MAPPING_TABLE_END_MARKER
        sample += " " + RULE_PHRASES["c"]
        self.assertNotIn(RULE_PHRASES["c"], _mapping_section(sample))


# ---------------------------------------------------------------------------
# AC-2: the phrases the protected module pins are still present.
# ---------------------------------------------------------------------------


class TestPinnedMappingPhrasesRemain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _mapping_section(_read(CREATE_SPEC_PHASE_PATH))

    def test_ac2_pinned_phrases_are_still_in_the_mapping_section(self):
        self.assertGreater(len(self.section.strip()), 200)
        self.assertEqual(_missing_pinned_phrases(self.section), [])

    def test_ac2_end_marker_sentence_is_unchanged(self):
        text = _read(CREATE_SPEC_PHASE_PATH)
        self.assertEqual(text.count(MAPPING_TABLE_END_MARKER), 1)

    # -- negative proof + non-vacuity guard --------------------------------

    def test_negative_proof_removing_a_pinned_phrase_is_detected(self):
        for phrase in PINNED_MAPPING_PHRASES:
            with self.subTest(phrase=phrase):
                forged = self.section.replace(phrase, "")
                self.assertEqual(_missing_pinned_phrases(forged), [phrase])

    def test_non_vacuity_pre_change_sample_carries_every_pinned_phrase(self):
        sample = _mapping_section(BASE_MAPPING_SAMPLE + MAPPING_TABLE_END_MARKER)
        self.assertEqual(_missing_pinned_phrases(sample), [])


# ---------------------------------------------------------------------------
# AC-3: phase-state.md's persistence section cites the mapping table.
# ---------------------------------------------------------------------------


class TestPersistenceSectionCitesTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.section = _persistence_section(_read(PHASE_STATE_PATH))

    def test_ac3_persistence_section_is_located_and_nonempty(self):
        self.assertGreater(len(self.section.strip()), 200)

    def test_ac3_section_cites_the_table_for_confidence_transcription(self):
        self.assertTrue(_cites_mapping_table_for_confidence(self.section))

    # -- negative proofs + non-vacuity guards ------------------------------

    def test_negative_proof_pre_change_persistence_sample_fails(self):
        sample = _persistence_section(BASE_PERSISTENCE_SAMPLE + TIER_UPGRADE_START)
        self.assertGreater(len(sample.strip()), 200)
        self.assertFalse(_cites_mapping_table_for_confidence(sample))

    def test_negative_proof_statement_without_the_path_fails(self):
        forged = GOOD_PERSISTENCE_STATEMENT.replace(OWNER_PATH_PHRASE, "the owner")
        self.assertFalse(_cites_mapping_table_for_confidence(forged))

    def test_negative_proof_statement_without_the_table_name_fails(self):
        forged = GOOD_PERSISTENCE_STATEMENT.replace(TABLE_NAME_PHRASE, "the table")
        self.assertFalse(_cites_mapping_table_for_confidence(forged))

    def test_negative_proof_statement_without_the_confidence_field_fails(self):
        forged = GOOD_PERSISTENCE_STATEMENT.replace(CONFIDENCE_FIELD_PHRASE, "the field")
        self.assertFalse(_cites_mapping_table_for_confidence(forged))

    def test_negative_proof_pieces_in_separate_paragraphs_fail(self):
        forged = (
            "It is `tier_decision.confidence`.\n\n"
            "See `references/phases/create-spec-phase.md`.\n\n"
            "The Tier-decision record mapping table."
        )
        self.assertFalse(_cites_mapping_table_for_confidence(forged))

    def test_non_vacuity_good_statement_passes_the_matcher(self):
        self.assertTrue(_cites_mapping_table_for_confidence(GOOD_PERSISTENCE_STATEMENT))

    def test_non_vacuity_line_wrap_does_not_break_the_citation(self):
        wrapped = GOOD_PERSISTENCE_STATEMENT.replace(
            "Tier-decision record mapping", "Tier-decision\nrecord mapping"
        )
        self.assertNotEqual(wrapped, GOOD_PERSISTENCE_STATEMENT)
        self.assertTrue(_cites_mapping_table_for_confidence(wrapped))


# ---------------------------------------------------------------------------
# AC-4: SKILL.md's step 8 list item cites the mapping table.
# ---------------------------------------------------------------------------


class TestStep8CitesTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(SKILL_PATH)
        cls.item = _step8_item(cls.text)

    def test_ac4_step8_item_is_located_and_nonempty(self):
        self.assertGreater(len(self.item.strip()), 200)
        self.assertIn("commit-docs.sh", self.item)

    def test_ac4_item_cites_the_table_for_confidence_transcription(self):
        self.assertTrue(_cites_mapping_table_for_confidence(self.item))

    def test_ac4_item_ends_before_the_paragraph_after_the_list(self):
        self.assertNotIn("写像表を唯一の定義元", self.item)

    # -- negative proofs + non-vacuity guards ------------------------------

    def test_negative_proof_pre_change_step8_sample_fails(self):
        sample = _step8_item(BASE_STEP8_SAMPLE)
        self.assertGreater(len(sample.strip()), 200)
        self.assertFalse(_cites_mapping_table_for_confidence(sample))

    def test_negative_proof_the_paragraph_after_the_list_does_not_count(self):
        # The paragraph after the list already cites the table, but it is
        # outside the step 8 item, so it must not satisfy AC-4.
        self.assertIn("create-spec-phase.md", BASE_STEP8_SAMPLE)
        self.assertFalse(_cites_mapping_table_for_confidence(_step8_item(BASE_STEP8_SAMPLE)))

    def test_negative_proof_statement_without_the_path_fails(self):
        forged = GOOD_STEP8_STATEMENT.replace(OWNER_PATH_PHRASE, "owner")
        self.assertFalse(_cites_mapping_table_for_confidence(forged))

    def test_negative_proof_statement_without_the_table_name_fails(self):
        forged = GOOD_STEP8_STATEMENT.replace("Tier-decision record mapping", "写像")
        self.assertFalse(_cites_mapping_table_for_confidence(forged))

    def test_negative_proof_statement_without_the_confidence_field_fails(self):
        forged = GOOD_STEP8_STATEMENT.replace(CONFIDENCE_FIELD_PHRASE, "confidence")
        self.assertFalse(_cites_mapping_table_for_confidence(forged))

    def test_non_vacuity_good_statement_passes_the_matcher(self):
        self.assertTrue(_cites_mapping_table_for_confidence(GOOD_STEP8_STATEMENT))

    def test_non_vacuity_a_statement_added_to_the_item_is_found(self):
        forged = BASE_STEP8_SAMPLE.replace(
            "   persistence 節参照。\n",
            "   persistence 節参照。\n   " + GOOD_STEP8_STATEMENT + "\n",
            1,
        )
        self.assertNotEqual(forged, BASE_STEP8_SAMPLE)
        self.assertTrue(_cites_mapping_table_for_confidence(_step8_item(forged)))

    def test_non_vacuity_item_locator_keeps_sub_bullets_and_blank_lines(self):
        sample = "8. **永続化**: a\n   - x\n\n   - y\n\nnext paragraph\n"
        self.assertEqual(_step8_item(sample), "8. **永続化**: a\n   - x\n\n   - y\n\n")

    def test_non_vacuity_item_locator_stops_at_the_next_column_0_line(self):
        sample = "8. **永続化**: a\n   - x\n9. **次**: b\n"
        self.assertEqual(_step8_item(sample), "8. **永続化**: a\n   - x\n")


# ---------------------------------------------------------------------------
# AC-5: single ownership.
# ---------------------------------------------------------------------------


class TestSingleOwnership(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owner = _read(CREATE_SPEC_PHASE_PATH)
        cls.phase_state = _read(PHASE_STATE_PATH)
        cls.skill = _read(SKILL_PATH)
        cls.schema = _read(WORKFLOW_SCHEMA_PATH)
        cls.citers = {
            "phase-state.md": cls.phase_state,
            "SKILL.md": cls.skill,
            "workflow-schema.md": cls.schema,
        }

    def test_ac5_documents_are_located_and_nonempty(self):
        for name, text in (("create-spec-phase.md", self.owner), *self.citers.items()):
            with self.subTest(document=name):
                self.assertGreater(len(text.strip()), 1000)

    def test_ac5_rule_phrases_live_only_in_the_owner(self):
        self.assertEqual(_ownership_problems(self.owner, self.citers), [])

    def test_ac5_the_phrases_chosen_for_ownership_are_the_b_c_d_elements(self):
        self.assertEqual(OWNERSHIP_KEYS, ("b", "c", "d"))

    # -- negative proofs ---------------------------------------------------

    def test_negative_proof_a_phrase_added_to_the_persistence_section_trips_it(self):
        for key in OWNERSHIP_KEYS:
            with self.subTest(element=key):
                forged_text = self.phase_state.replace(
                    TIER_UPGRADE_START,
                    RULE_PHRASES[key] + "\n\n" + TIER_UPGRADE_START,
                    1,
                )
                self.assertIn(RULE_PHRASES[key], _persistence_section(forged_text))
                problems = _ownership_problems(
                    _complete_rule_sample(),
                    {**self.citers, "phase-state.md": forged_text},
                )
                self.assertEqual(problems, [f"phase-state.md restates phrase {key!r}"])

    def test_negative_proof_a_phrase_added_to_skill_or_schema_trips_it(self):
        for name in ("SKILL.md", "workflow-schema.md"):
            for key in OWNERSHIP_KEYS:
                with self.subTest(document=name, element=key):
                    forged = self.citers[name] + "\n" + RULE_PHRASES[key]
                    problems = _ownership_problems(
                        _complete_rule_sample(), {**self.citers, name: forged}
                    )
                    self.assertEqual(problems, [f"{name} restates phrase {key!r}"])

    def test_negative_proof_a_wrapped_copy_in_a_citer_still_trips_it(self):
        wrapped = RULE_PHRASES["c"].replace(" ", "\n", 1)
        problems = _ownership_problems(
            _complete_rule_sample(),
            {**self.citers, "SKILL.md": self.skill + "\n" + wrapped},
        )
        self.assertEqual(problems, ["SKILL.md restates phrase 'c'"])

    def test_negative_proof_pre_change_owner_sample_lacks_every_phrase(self):
        sample = _mapping_section(BASE_MAPPING_SAMPLE + MAPPING_TABLE_END_MARKER)
        problems = _ownership_problems(sample, {})
        self.assertEqual(problems, [f"owner lacks phrase {k!r}" for k in OWNERSHIP_KEYS])

    def test_negative_proof_pre_change_samples_fail_their_own_checks(self):
        owner_sample = _mapping_section(BASE_MAPPING_SAMPLE + MAPPING_TABLE_END_MARKER)
        persistence_sample = _persistence_section(
            BASE_PERSISTENCE_SAMPLE + TIER_UPGRADE_START
        )
        step8_sample = _step8_item(BASE_STEP8_SAMPLE)
        for name, sample in (
            ("create-spec-phase.md", owner_sample),
            ("phase-state.md", persistence_sample),
            ("SKILL.md", step8_sample),
        ):
            self.assertGreater(len(sample.strip()), 200, name)
        self.assertNotEqual(_missing_rule_phrases(owner_sample), [])
        self.assertFalse(_cites_mapping_table_for_confidence(persistence_sample))
        self.assertFalse(_cites_mapping_table_for_confidence(step8_sample))

    # -- non-vacuity guards ------------------------------------------------

    def test_non_vacuity_owner_with_the_phrases_and_clean_citers_pass(self):
        owner = _complete_rule_sample()
        self.assertEqual(_ownership_problems(owner, {"citer": "nothing here"}), [])

    def test_non_vacuity_phrases_are_specific_to_their_elements(self):
        for key in OWNERSHIP_KEYS:
            for other_key, other in RULE_PHRASES.items():
                if other_key != key:
                    with self.subTest(element=key, other=other_key):
                        self.assertNotIn(_squash(RULE_PHRASES[key]), _squash(other))


# ---------------------------------------------------------------------------
# AC-6: this module's own hygiene.
# ---------------------------------------------------------------------------


class TestModuleHygiene(unittest.TestCase):
    def test_ac6_only_standard_library_imports(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertGreater(len(source.strip()), 1000)
        self.assertEqual(_non_stdlib_imports(source), [])

    def test_ac6_module_file_name_matches_discovery_convention(self):
        self.assertTrue(Path(__file__).name.startswith("test_"))
        self.assertEqual(Path(__file__).suffix, ".py")

    def test_negative_proof_a_third_party_import_is_detected(self):
        self.assertEqual(_non_stdlib_imports("import yaml\nimport os\n"), ["yaml"])
        self.assertEqual(_non_stdlib_imports("from yaml import safe_load\n"), ["yaml"])

    def test_non_vacuity_standard_library_only_source_passes(self):
        self.assertEqual(_non_stdlib_imports("import os\nfrom pathlib import Path\n"), [])


if __name__ == "__main__":
    unittest.main()
