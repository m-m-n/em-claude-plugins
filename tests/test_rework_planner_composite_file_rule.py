"""Tests for task0003 (vulnerability-composite-site-file): the rework-planner
contract tells the planner to read the composite `file` of a `vulnerability`
finding as its manifest part whenever it needs a path.

Covers the Acceptance Criteria of
feature-docs/vulnerability-composite-site-file/tasks/task0003.md (scenario
TS-10 and TS-12 of its VERIFICATION.md):

- AC-1: the `## Additional input: `rework_source`` section of
  `em-workflow/references/contracts/rework-planner-contract.md` carries, in one
  paragraph after the example block, the statements that the `file` of a
  finding with category `vulnerability` is a composite value, that the manifest
  part is read when a path is needed (a task's `files`), and where the manifest
  part is defined (`references/review-phase.md`, Phase R3b, the paragraph that
  begins with "`vulnerability` site identity").
- AC-2: the text check accepts the shipped contract and rejects forged copies
  that drop the category condition, drop the manifest-part statement or drop
  the citation, and further forged copies that break the placement.
- AC-3: the contract does not restate the cut rule, and the rest of the
  document keeps its text (the example block, the two paragraphs around the new
  one, no mention of `vulnerability` elsewhere, no numbered list, no new
  mention of the user question tool).
- AC-4: this module imports only the standard library.

Every check takes a document text as its input, so the same check runs on the
shipped document and on a forged copy. A forged copy is made by a replacement
that fails when it changes nothing. Phrases are compared on
whitespace-normalized text, so a line wrap never decides the result. The check
cuts out the `rework_source` section first and fails when the rule is absent
from it, so a match elsewhere in the document does not count.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACT_PATH = (
    REPO_ROOT
    / "em-workflow"
    / "references"
    / "contracts"
    / "rework-planner-contract.md"
)
THIS_FILE = Path(__file__).resolve()

SECTION_HEADING = "## Additional input: `rework_source`"
NEXT_SECTION_HEADING = "## Additional input: `plugin_versioning`"

VULNERABILITY = "`vulnerability`"
LEAD_PHRASE = '"`vulnerability` site identity"'

# The statements the rule paragraph must make, as (label, phrases). A statement
# is made when every one of its phrases is in the whitespace-normalized
# paragraph.
STATEMENTS = (
    ("category", ("`category` is `vulnerability`",)),
    ("composite", ("composite value", "`file`")),
    ("category-decides", ("no run identity", "`category`")),
    ("manifest-part", ("reads the manifest part", "needs a path", "`files`")),
    (
        "citation",
        (
            "`references/review-phase.md`",
            "Phase R3b",
            "the paragraph that begins with",
            LEAD_PHRASE,
        ),
    ),
)

# Text that would restate the cut rule or the composite form, which the review
# document owns. Checked against the whole contract.
RESTATEMENT_MARKERS = (
    ("last-separator", re.compile(r"last\s+`#`")),
    ("everything-before", re.compile(r"(?i)everything\s+before")),
    ("separator-literal", re.compile(r"`#`|\"#\"")),
    ("composite-form", re.compile(r"#\{|\}#")),
)

# The text of the rework_source section that the rule leaves as it was: the
# example block and the two paragraphs around the rule paragraph.
BASE_EXAMPLE_BLOCK = """\
rework_source:
  type: review                   # review | verify
  review_round: 2                # review-sourced only
  findings:                      # review-sourced only
    - stable_id: abc123
      severity: high
      category: security
      file: src/auth.go
      title: "…"
      description: "…"
      suggestion: "…"
  failed_items: []                # verify-sourced only
existing_tasks: {}                # workflow.yaml tasks snapshot
next_task_id: task0007
verification_index:               # VERIFICATION.md scenario IDs -> requirement IDs
  TS-1: [FR1]
  TS-2: [NFR1]
implementation_path: /absolute/.../IMPLEMENTATION.md
spec_path: /absolute/.../SPEC.md
verification_path: /absolute/.../VERIFICATION.md
plugin_versioning: {}             # orchestrator-resolved value, not a path
"""

BASE_TYPE_PARAGRAPH = (
    "`type: review` populates `findings` (and `review_round`); `type: verify` "
    "populates `failed_items` instead and `review_round` does not apply. "
    "`existing_tasks`, `next_task_id`, `verification_index`, the three "
    "document paths (`implementation_path` / `spec_path` / "
    "`verification_path`) and `plugin_versioning` are present for both source "
    "types."
)

BASE_VALUE_INPUTS_PARAGRAPH = (
    "The `value_inputs` component of `input_digest` (rule R1) for this worker "
    "has two members, keyed `plugin_versioning` and `rework_source`. "
    "`rework_source` is digested itself — a content change to "
    "findings/failed_items requires a fresh digest regardless of whether any "
    "file input changed. `plugin_versioning` is a `value_inputs` member as "
    "well: its digest follows rule R1's normalization applied to the value, "
    "so a change of exemption state or plugin layout between dispatch and "
    "return makes the result stale."
)

# The sentences of the shipped rule paragraph, used to cut a statement out of
# a forged copy.
SENTENCE_CATEGORY_CLAUSE = "whose `category` is `vulnerability`"
SENTENCE_MANIFEST = (
    "Whenever the planner needs a path from such an entry, for example for a "
    "task's `files`, it reads the manifest part of that value, not the whole "
    "value."
)
SENTENCE_CITATION = (
    "The manifest part is defined in `references/review-phase.md`, Phase R3b, "
    'in the paragraph that begins with "`vulnerability` site identity"; this '
    "contract does not restate it."
)
RULE_PARAGRAPH_START = "An entry of `rework_source.findings`"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _read(path):
    return Path(path).read_text(encoding="utf-8")


def _norm(text):
    """Whitespace-normalized text: any run of whitespace is one space."""
    return re.sub(r"\s+", " ", text).strip()


def _words_pattern(phrase):
    """A regular expression that matches `phrase` whatever whitespace separates
    its words."""
    return r"\s+".join(re.escape(word) for word in phrase.split())


def _forge(text, old, new):
    """Replace the first occurrence of `old` (compared whitespace-tolerantly)
    with `new`. Fails when `old` is absent or the replacement changes nothing,
    so a forged copy is never accidentally identical to the real text."""
    forged, count = re.subn(_words_pattern(old), lambda _m: new, text, count=1)
    assert count == 1, f"cannot forge: {old!r} is not in the text"
    assert forged != text, "the replacement changed nothing"
    return forged


def _is_fence(line):
    return line.lstrip().startswith("```")


def _level2_section(text, heading):
    """Text from the line equal to `heading` up to the next level-2 heading,
    ignoring headings inside fenced code. None when the heading is absent."""
    lines = text.splitlines()
    start = None
    in_fence = False
    for index, line in enumerate(lines):
        if _is_fence(line):
            in_fence = not in_fence
            continue
        if not in_fence and line.strip() == heading:
            start = index
            break
    if start is None:
        return None
    end = len(lines)
    in_fence = False
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if _is_fence(line):
            in_fence = not in_fence
            continue
        if not in_fence and line.startswith("## "):
            end = index
            break
    return "\n".join(lines[start:end])


def _example_block(section_text):
    """The content of the first fenced block and the text after its closing
    fence, or (None, None) when the section has no closed fenced block."""
    lines = section_text.splitlines()
    fences = [index for index, line in enumerate(lines) if _is_fence(line)]
    if len(fences) < 2:
        return None, None
    block = "\n".join(lines[fences[0] + 1 : fences[1]])
    after = "\n".join(lines[fences[-1] + 1 :])
    return block, after


def _paragraphs(text):
    return [_norm(block) for block in re.split(r"\n\s*\n", text) if block.strip()]


def _numbered_items(text):
    return re.findall(r"^\d+\. ", text, re.MULTILINE)


def _without_section(text, heading):
    section = _level2_section(text, heading)
    return text if section is None else text.replace(section, "", 1)


def rule_problems(text):
    """The problems of the manifest-part rule in a rework-planner contract
    text. An empty list means the rule is stated as the task plan requires."""
    section = _level2_section(text, SECTION_HEADING)
    if section is None:
        return [f"section: heading absent: {SECTION_HEADING}"]
    _block, after = _example_block(section)
    if after is None:
        return ["example-block: the section has no example block"]

    found = [p for p in _paragraphs(after) if VULNERABILITY in p]
    if not found:
        return [
            "paragraph: no paragraph about `vulnerability` findings after the "
            "example block of the section"
        ]
    if len(found) > 1:
        return [f"paragraph: the rule is spread over {len(found)} paragraphs"]
    paragraph = found[0]

    problems = []
    for label, phrases in STATEMENTS:
        missing = [phrase for phrase in phrases if phrase not in paragraph]
        if missing:
            problems.append(f"{label}: statement missing, no {missing}")
    for label in ("value_inputs", "plugin_versioning"):
        if f"`{label}`" in paragraph:
            problems.append(f"own-paragraph: the paragraph also names `{label}`")
    if "AskUserQuestion" in paragraph:
        problems.append("user-question-tool: the paragraph names the tool")
    if _numbered_items(section):
        problems.append("numbered-list: the section holds a numbered list")
    flat = _norm(text)
    for label, pattern in RESTATEMENT_MARKERS:
        if pattern.search(flat):
            problems.append(f"restated: the cut rule or the form is restated ({label})")
    if VULNERABILITY in _without_section(text, SECTION_HEADING):
        problems.append("elsewhere: `vulnerability` is named outside the section")
    return problems


def unchanged_problems(text):
    """The problems of the text the rule leaves as it was."""
    section = _level2_section(text, SECTION_HEADING)
    if section is None:
        return [f"section: heading absent: {SECTION_HEADING}"]
    block, after = _example_block(section)
    if block is None:
        return ["example-block: the section has no example block"]
    problems = []
    if _norm(block) != _norm(BASE_EXAMPLE_BLOCK):
        problems.append("example-block: the example block changed")
    paragraphs = _paragraphs(after)
    if BASE_TYPE_PARAGRAPH not in paragraphs:
        problems.append("type-paragraph: the source types paragraph changed")
    if BASE_VALUE_INPUTS_PARAGRAPH not in paragraphs:
        problems.append("value-inputs-paragraph: the value_inputs paragraph changed")
    if _level2_section(text, NEXT_SECTION_HEADING) is None:
        problems.append("next-section: the plugin_versioning section is gone")
    return problems


def _has(problems, key):
    return any(problem.startswith(f"{key}:") for problem in problems)


def _cut_rule_paragraph(text):
    """(text without the shipped rule paragraph, that paragraph as written)."""
    match = re.search(
        re.escape(RULE_PARAGRAPH_START) + r".*?(?:\n\s*\n|\Z)", text, re.DOTALL
    )
    assert match, "the shipped rule paragraph was not found"
    return text[: match.start()] + text[match.end() :], match.group(0)


def non_stdlib_imports(source):
    """The top-level module names the source imports that are not in the
    standard library. Relative imports count as non-standard."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                found.add("." * node.level + (node.module or ""))
            else:
                found.add((node.module or "").split(".")[0])
    return sorted(found - set(sys.stdlib_module_names))


# ---------------------------------------------------------------------------
# AC-1: the shipped contract states the rule
# ---------------------------------------------------------------------------


class ShippedRuleTests(unittest.TestCase):
    """AC-1: the rule is in the `rework_source` section, after the example
    block, in a paragraph of its own."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)
        section = _level2_section(cls.text, SECTION_HEADING)
        assert section is not None, "the rework_source section is absent"
        _block, after = _example_block(section)
        cls.found = [p for p in _paragraphs(after) if VULNERABILITY in p]

    def _rule(self):
        self.assertTrue(
            self.found, "no paragraph about `vulnerability` findings after the example block"
        )
        return self.found[0]

    def test_ac1_shipped_contract_has_no_rule_problem(self):
        self.assertEqual(rule_problems(self.text), [])

    def test_ac1_exactly_one_paragraph_of_the_section_states_the_rule(self):
        self.assertEqual(len(self.found), 1)

    def test_ac1_rule_covers_findings_by_category_vulnerability(self):
        self.assertIn("`category` is `vulnerability`", self._rule())
        self.assertIn("`rework_source.findings`", self._rule())

    def test_ac1_rule_says_the_file_is_a_composite_value(self):
        self.assertIn("composite value", self._rule())
        self.assertIn("`file`", self._rule())

    def test_ac1_rule_says_the_category_decides_for_lack_of_run_identity(self):
        self.assertIn("no run identity", self._rule())

    def test_ac1_rule_reads_the_manifest_part_when_a_path_is_needed(self):
        self.assertIn("reads the manifest part", self._rule())
        self.assertIn("needs a path", self._rule())
        self.assertIn("`files`", self._rule())

    def test_ac1_rule_cites_the_definition_by_phase_and_lead_phrase(self):
        paragraph = self._rule()
        self.assertIn("`references/review-phase.md`", paragraph)
        self.assertIn("Phase R3b", paragraph)
        self.assertIn(LEAD_PHRASE, paragraph)

    def test_ac1_rule_follows_the_example_block(self):
        section = _level2_section(self.text, SECTION_HEADING)
        block, after = _example_block(section)
        self.assertNotIn(VULNERABILITY, block)
        self.assertIn(VULNERABILITY, after)

    def test_ac1_negative_sample_without_the_rule_reports_it_absent(self):
        problems = rule_problems(f"{SECTION_HEADING}\n\n```yaml\nx: 1\n```\n\ntext\n")
        self.assertTrue(_has(problems, "paragraph"))

    def test_ac1_negative_sample_without_the_section_reports_it_absent(self):
        self.assertTrue(_has(rule_problems("# Title\n\ntext\n"), "section"))


# ---------------------------------------------------------------------------
# AC-2: forged copies are rejected
# ---------------------------------------------------------------------------


class ForgedCopyTests(unittest.TestCase):
    """AC-2: the check rejects a copy that drops one statement or breaks the
    placement. Each forged copy differs from the shipped text."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def _rejected(self, forged, key):
        self.assertNotEqual(forged, self.text)
        problems = rule_problems(forged)
        self.assertTrue(
            _has(problems, key), f"expected a {key!r} problem, got {problems}"
        )

    def test_ac2_forged_copy_without_the_category_condition_is_rejected(self):
        forged = _forge(self.text, SENTENCE_CATEGORY_CLAUSE, "")
        self._rejected(forged, "category")

    def test_ac2_forged_copy_that_recognises_by_the_value_is_rejected(self):
        forged = _forge(
            self.text, "`category` is `vulnerability`", "`file` holds a `#`"
        )
        self._rejected(forged, "category")

    def test_ac2_forged_copy_without_the_manifest_part_statement_is_rejected(self):
        forged = _forge(self.text, SENTENCE_MANIFEST, "")
        self._rejected(forged, "manifest-part")

    def test_ac2_forged_copy_that_reads_the_whole_value_is_rejected(self):
        forged = _forge(self.text, "it reads the manifest part", "it reads the value")
        self._rejected(forged, "manifest-part")

    def test_ac2_forged_copy_without_the_citation_is_rejected(self):
        forged = _forge(self.text, SENTENCE_CITATION, "")
        self._rejected(forged, "citation")

    def test_ac2_forged_copy_citing_the_file_without_the_paragraph_is_rejected(self):
        forged = _forge(
            self.text,
            ', in the paragraph that begins with "`vulnerability` site identity"',
            "",
        )
        self._rejected(forged, "citation")

    def test_ac2_forged_copy_citing_no_phase_is_rejected(self):
        forged = _forge(self.text, "Phase R3b, ", "")
        self._rejected(forged, "citation")

    def test_ac2_forged_copy_without_the_composite_statement_is_rejected(self):
        forged = _forge(self.text, "has a composite value as its `file`", "has a `file`")
        self._rejected(forged, "composite")

    def test_ac2_forged_copy_without_the_category_decides_sentence_is_rejected(self):
        forged = _forge(
            self.text,
            "This input carries no run identity, so the `category` alone decides it.",
            "",
        )
        self._rejected(forged, "category-decides")

    def test_ac2_forged_copy_without_the_whole_rule_is_rejected(self):
        without, _paragraph = _cut_rule_paragraph(self.text)
        self._rejected(without, "paragraph")

    def test_ac2_forged_copy_with_the_rule_in_another_section_is_rejected(self):
        without, paragraph = _cut_rule_paragraph(self.text)
        forged = without.replace(
            NEXT_SECTION_HEADING,
            NEXT_SECTION_HEADING + "\n\n" + paragraph.strip(),
            1,
        )
        self._rejected(forged, "paragraph")

    def test_ac2_forged_copy_naming_vulnerability_in_another_section_is_rejected(self):
        forged = _forge(
            self.text,
            NEXT_SECTION_HEADING,
            NEXT_SECTION_HEADING + "\n\nA `vulnerability` note.",
        )
        self._rejected(forged, "elsewhere")

    def test_ac2_forged_copy_with_the_rule_before_the_example_block_is_rejected(self):
        without, paragraph = _cut_rule_paragraph(self.text)
        forged = without.replace(
            SECTION_HEADING, SECTION_HEADING + "\n\n" + paragraph.strip(), 1
        )
        self._rejected(forged, "paragraph")

    def test_ac2_forged_copy_with_the_rule_in_two_paragraphs_is_rejected(self):
        forged = _forge(
            self.text,
            "Whenever the planner needs a path",
            "\n\nAnother `vulnerability` note. Whenever the planner needs a path",
        )
        self._rejected(forged, "paragraph")

    def test_ac2_forged_copy_with_the_rule_merged_into_value_inputs_is_rejected(self):
        forged = _forge(
            self.text,
            "this contract does not restate it.",
            "this contract does not restate it. `plugin_versioning` is a "
            "`value_inputs` member too.",
        )
        self._rejected(forged, "own-paragraph")

    def test_ac2_forged_copy_naming_the_user_question_tool_is_rejected(self):
        forged = _forge(
            self.text,
            "this contract does not restate it.",
            "this contract does not restate it. The planner asks through "
            "AskUserQuestion.",
        )
        self._rejected(forged, "user-question-tool")


# ---------------------------------------------------------------------------
# AC-3: the cut rule is not restated, the rest of the document is unchanged
# ---------------------------------------------------------------------------


class NotRestatedAndUnchangedTests(unittest.TestCase):
    """AC-3."""

    @classmethod
    def setUpClass(cls):
        cls.text = _read(CONTRACT_PATH)

    def _rejected(self, forged, key):
        self.assertNotEqual(forged, self.text)
        problems = rule_problems(forged)
        self.assertTrue(
            _has(problems, key), f"expected a {key!r} problem, got {problems}"
        )

    def test_ac3_shipped_contract_does_not_restate_the_cut_rule(self):
        flat = _norm(self.text)
        for label, pattern in RESTATEMENT_MARKERS:
            self.assertIsNone(pattern.search(flat), label)

    def test_ac3_forged_copy_stating_the_last_separator_is_rejected(self):
        forged = _forge(
            self.text,
            "this contract does not restate it.",
            "The manifest part is everything before the last `#` of the value.",
        )
        self._rejected(forged, "restated")

    def test_ac3_forged_copy_stating_the_composite_form_is_rejected(self):
        forged = _forge(
            self.text,
            "has a composite value as its `file`",
            "has a composite value as its `file`, {manifest_file}#{package}@{advisory_id}",
        )
        self._rejected(forged, "restated")

    def test_ac3_forged_copy_naming_the_separator_is_rejected(self):
        forged = _forge(
            self.text,
            "reads the manifest part of that value",
            'reads the manifest part of that value (cut at the "#")',
        )
        self._rejected(forged, "restated")

    def test_ac3_example_block_and_neighbouring_paragraphs_keep_their_text(self):
        self.assertEqual(unchanged_problems(self.text), [])

    def test_ac3_forged_copy_with_a_changed_example_block_is_rejected(self):
        forged = _forge(self.text, "category: security", "category: vulnerability")
        self.assertTrue(_has(unchanged_problems(forged), "example-block"))

    def test_ac3_forged_copy_with_a_changed_type_paragraph_is_rejected(self):
        forged = _forge(self.text, "does not apply.", "does not apply here.")
        self.assertTrue(_has(unchanged_problems(forged), "type-paragraph"))

    def test_ac3_forged_copy_with_a_changed_value_inputs_paragraph_is_rejected(self):
        forged = _forge(self.text, "makes the result stale.", "makes it stale.")
        self.assertTrue(_has(unchanged_problems(forged), "value-inputs-paragraph"))

    def test_ac3_the_rest_of_the_document_does_not_name_vulnerability(self):
        rest = _without_section(self.text, SECTION_HEADING)
        self.assertNotIn(VULNERABILITY, rest)
        self.assertNotIn("vulnerabilit", rest.lower())

    def test_ac3_the_section_holds_no_numbered_list(self):
        section = _level2_section(self.text, SECTION_HEADING)
        self.assertEqual(_numbered_items(section), [])

    def test_ac3_forged_copy_with_a_numbered_list_is_rejected(self):
        forged = _forge(
            self.text,
            "this contract does not restate it.",
            "this contract does not restate it.\n\n1. one\n2. two",
        )
        self._rejected(forged, "numbered-list")

    def test_ac3_the_new_paragraph_does_not_name_the_user_question_tool(self):
        _text, paragraph = _cut_rule_paragraph(self.text)
        self.assertNotIn("AskUserQuestion", paragraph)


# ---------------------------------------------------------------------------
# AC-4: standard library only
# ---------------------------------------------------------------------------


class StandardLibraryOnlyTests(unittest.TestCase):
    """AC-4 (NFR6)."""

    def test_ac4_this_module_imports_only_the_standard_library(self):
        self.assertEqual(non_stdlib_imports(_read(THIS_FILE)), [])

    def test_ac4_negative_sample_detects_a_third_party_import(self):
        self.assertEqual(non_stdlib_imports("import re\nimport yaml\n"), ["yaml"])

    def test_ac4_negative_sample_detects_a_relative_import(self):
        self.assertEqual(non_stdlib_imports("from . import helper\n"), ["."])


if __name__ == "__main__":
    unittest.main()
