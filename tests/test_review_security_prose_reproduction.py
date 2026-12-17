"""Tests for task0001 (security-review-cyber-policy-refusal): the prose-only
reproduction paragraph appended to the `## reproduction` section of the
review-security skills of both plugins.

Covers task0001 Acceptance Criteria
(feature-docs/security-review-cyber-policy-refusal/tasks/task0001.md):

- AC-1: in both `review-security/SKILL.md` files the `## reproduction`
  section states that reproduction steps are written as prose stating the
  input, the path and the result.
- AC-2: in both files the section states that the reviewer does not construct
  inputs that use a bypass technique and actually run them through a guard or
  a command to confirm the finding.
- AC-3: in both files the base-commit content is an exact prefix of the
  current content, the paragraph is appended after one blank line as one
  paragraph, no heading follows `## reproduction`, and the whitespace-
  normalized section still carries the existing wording.
- AC-4: the two reproduction sections, each from its heading to the end of
  the file, are byte-identical and both carry the appended paragraph.
- AC-5 (TS-9): every matcher passes on the real files and rejects each forged
  text: the prohibition statement removed, the prose statement removed, one
  section differing from the other by one character, and the new paragraph
  moved before the existing first paragraph of the section.
- AC-6 (TS-10): this module imports the standard library only.
- AC-7 is the full-suite run; it has no test of its own here.

Per tdd-testing's "search existing tests before declaring none exist": the
test directory was searched by both path and basename for
`review-security/SKILL.md`. The modules that read those files are
`tests/test_reproduction_reviewer_instructions.py`,
`tests/test_threat_model_review_security.py` and
`tests/test_sca_axis_skill_and_version.py`. The first one pins the wording of
the reproduction section and the digest of the text before it; none of the
three asserts the prose-only reproduction paragraph, so they do not cover
AC-1, AC-2 or AC-4.

Conventions follow tests/test_reproduction_reviewer_instructions.py: files are
located relative to this module, pre-change content is pinned by the base
commit's byte length and sha256 digest, phrase checks are whitespace-normalized
and scoped to the `## reproduction` section, and every matcher has a negative
proof that first accepts the real text and then rejects a forgery built from
it.
"""

import ast
import hashlib
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PLUGINS = ("em-workflow", "em-review")

SKILL_PATHS = {
    plugin: REPO_ROOT / plugin / "skills" / "review-security" / "SKILL.md"
    for plugin in PLUGINS
}

REPRODUCTION_HEADING = "## reproduction"
REPRODUCTION_HEADING_RE = re.compile(r"^## reproduction$", re.MULTILINE)
ANY_HEADING_RE = re.compile(r"^#{1,6} ", re.MULTILINE)

# Byte length and sha256 digest of each skill file at the task's base commit,
# computed from the file at that commit. The new paragraph is appended, so
# these bytes are an exact prefix of the current file.
# Refreshed by feature-docs/security-attacker-input-reachability/tasks/task0002.md
# (FR8): the em-workflow length and digest were recomputed because that task
# adds one paragraph to the "What NOT to flag" section, which sits inside the
# pinned prefix. The em-review entry is unchanged.
# Refreshed again by
# feature-docs/attacker-input-rule-alignment/tasks/task0003.md:
# the em-workflow length and digest were recomputed because that task
# rewords the scope clause of the attacker-input paragraph, which sits inside
# the pinned prefix. The prefix boundary did not move.
BASE_COMMIT_SKILL = {
    "em-workflow": {
        "length": 4360,
        "sha256": "13fb05392e5d53219b31e3298418202e981fbdd0f9a9d95d9ed3442b7a99ed56",
    },
    "em-review": {
        "length": 2015,
        "sha256": "3ec7fc68fceeba5c31c2db854ac3cfdde224353780bc953a4d3065716fd785ef",
    },
}

# AC-1: the statement that the reproduction is written as prose.
PROSE_STATEMENT = (
    "Write the reproduction steps as prose that states the input, the path it "
    "takes to the vulnerable code, and the result."
)

# AC-2: the statement that bypass inputs are not built and run.
PROHIBITION_STATEMENT = (
    "Do not construct inputs that use a bypass technique and actually run "
    "them through a guard or a command to confirm the finding; the prose "
    "description is the reproduction."
)

# AC-3: the wording of the base-commit section that must stay.
NULL_RULE_PHRASE = (
    "`reproduction` is null only when neither steps nor a confirmation "
    "method can be given"
)
EXISTING_PHRASES = [
    "steps that reproduce it",
    "equivalent confirmation method",
    "the path by which that input reaches the vulnerable code",
    "the observable result",
    NULL_RULE_PHRASE,
]


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize(text):
    """Collapse whitespace runs (markdown's ~79-column wraps included) to a
    single space and strip the ends."""
    return re.sub(r"\s+", " ", text).strip()


def _sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def _reproduction_section(text, label):
    """The one `## reproduction` line through the end of the file."""
    matches = list(REPRODUCTION_HEADING_RE.finditer(text))
    if len(matches) != 1:
        raise AssertionError(
            f"{label}: expected exactly one line `## reproduction`, "
            f"found {len(matches)}"
        )
    return text[matches[0].start() :]


def _appended_part(text, plugin):
    """The text that follows the base-commit content, as a string."""
    return text.encode("utf-8")[BASE_COMMIT_SKILL[plugin]["length"] :].decode(
        "utf-8"
    )


# ---------------------------------------------------------------------------
# Matchers
# ---------------------------------------------------------------------------


def _assert_prose_statement(text, label):
    section = _normalize(_reproduction_section(text, label))
    if PROSE_STATEMENT not in section:
        raise AssertionError(
            f"{label}: the `## reproduction` section lacks the prose "
            f"statement {PROSE_STATEMENT!r}"
        )


def _assert_prohibition_statement(text, label):
    section = _normalize(_reproduction_section(text, label))
    if PROHIBITION_STATEMENT not in section:
        raise AssertionError(
            f"{label}: the `## reproduction` section lacks the prohibition "
            f"statement {PROHIBITION_STATEMENT!r}"
        )


def _assert_base_is_exact_prefix(text, plugin, label):
    """The base-commit bytes are an exact prefix and exactly one paragraph,
    after one blank line, follows them."""
    pin = BASE_COMMIT_SKILL[plugin]
    raw = text.encode("utf-8")
    if len(raw) <= pin["length"]:
        raise AssertionError(
            f"{label}: nothing is appended to the base-commit content "
            f"({len(raw)} bytes, base is {pin['length']})"
        )
    actual = _sha256(raw[: pin["length"]])
    if actual != pin["sha256"]:
        raise AssertionError(
            f"{label}: the base-commit content is not an exact prefix "
            f"(expected sha256 {pin['sha256']}, got {actual})"
        )
    appended = raw[pin["length"] :]
    if not appended.startswith(b"\n") or appended[1:2] in (b"\n", b""):
        raise AssertionError(
            f"{label}: the appended paragraph must follow exactly one blank line"
        )
    if b"\n\n" in appended[1:]:
        raise AssertionError(f"{label}: more than one paragraph is appended")
    if not appended.endswith(b"\n"):
        raise AssertionError(f"{label}: the file must end with a newline")


def _assert_reproduction_is_last_section(text, label):
    section = _reproduction_section(text, label)
    later = ANY_HEADING_RE.findall(section[len(REPRODUCTION_HEADING) :])
    if later:
        raise AssertionError(
            f"{label}: a heading follows `## reproduction`; it must be the "
            f"last section of the file"
        )


def _assert_existing_wording_kept(text, label):
    section = _normalize(_reproduction_section(text, label))
    missing = [p for p in EXISTING_PHRASES if p not in section]
    if missing:
        raise AssertionError(
            f"{label}: existing reproduction wording missing: {missing!r}"
        )


def _assert_new_statements_follow_existing_paragraphs(text, label):
    """Both new statements come after the existing null rule, which closes
    the base-commit section."""
    section = _normalize(_reproduction_section(text, label))
    null_at = section.find(NULL_RULE_PHRASE)
    if null_at < 0:
        raise AssertionError(f"{label}: the existing null rule is missing")
    for statement in (PROSE_STATEMENT, PROHIBITION_STATEMENT):
        at = section.find(statement)
        if at < 0:
            raise AssertionError(f"{label}: missing statement {statement!r}")
        if at < null_at:
            raise AssertionError(
                f"{label}: the new paragraph comes before the existing "
                f"paragraphs of the section"
            )


def _assert_sections_identical(text_a, text_b, label):
    section_a = _reproduction_section(text_a, f"{label} [first]")
    section_b = _reproduction_section(text_b, f"{label} [second]")
    if section_a != section_b:
        raise AssertionError(f"{label}: the two `## reproduction` sections differ")


def _assert_section_carries_appended_paragraph(text, plugin, label):
    """Parity is only meaningful when the compared section includes the new
    paragraph, so require it explicitly."""
    if not _appended_part(text, plugin).strip():
        raise AssertionError(f"{label}: the section carries no appended paragraph")


# ---------------------------------------------------------------------------
# AC-1 to AC-4 on the real files
# ---------------------------------------------------------------------------


class TestSkillsCarryTheProseReproductionParagraph(unittest.TestCase):
    """AC-1 to AC-4 on the real review-security skills."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in SKILL_PATHS.items()}

    def test_ac1_section_states_reproduction_is_written_as_prose(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_prose_statement(text, f"AC-1 {plugin}")

    def test_ac2_section_states_bypass_inputs_are_not_built_and_run(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_prohibition_statement(text, f"AC-2 {plugin}")

    def test_ac3_base_commit_content_is_an_exact_prefix(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_base_is_exact_prefix(text, plugin, f"AC-3 {plugin}")

    def test_ac3_no_heading_follows_reproduction(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_reproduction_is_last_section(text, f"AC-3 {plugin}")

    def test_ac3_existing_wording_is_kept(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_existing_wording_kept(text, f"AC-3 {plugin}")

    def test_ac3_new_paragraph_follows_the_existing_paragraphs(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_new_statements_follow_existing_paragraphs(
                    text, f"AC-3 {plugin}"
                )

    def test_ac4_sections_are_byte_identical_and_carry_the_paragraph(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_section_carries_appended_paragraph(
                    text, plugin, f"AC-4 {plugin}"
                )
        _assert_sections_identical(
            self.texts["em-workflow"], self.texts["em-review"], "AC-4"
        )


# ---------------------------------------------------------------------------
# AC-5 (TS-9): every matcher rejects forged text built from the real text
# ---------------------------------------------------------------------------


def _with_appended(text, plugin, appended):
    """The base-commit content of `text` followed by `appended`."""
    base_length = BASE_COMMIT_SKILL[plugin]["length"]
    return (text.encode("utf-8")[:base_length]).decode("utf-8") + appended


def _flip_character(text, index):
    replacement = "X" if text[index] != "X" else "Y"
    return text[:index] + replacement + text[index + 1 :]


def _differing_positions(first, second):
    return sum(1 for a, b in zip(first, second) if a != b) + abs(
        len(first) - len(second)
    )


class TestMatchersRejectForgedText(unittest.TestCase):
    """Each matcher first accepts the real text, then rejects a forgery."""

    @classmethod
    def setUpClass(cls):
        cls.texts = {plugin: _read(path) for plugin, path in SKILL_PATHS.items()}

    def _normalized_appended_without(self, plugin, statement):
        appended = _normalize(_appended_part(self.texts[plugin], plugin))
        removed = appended.replace(statement, "").strip()
        self.assertNotEqual(removed, appended)
        return "\n" + removed + "\n"

    def test_prohibition_statement_removed_fails_ac2(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_prohibition_statement(text, f"real {plugin}")
                forged = _with_appended(
                    text,
                    plugin,
                    self._normalized_appended_without(
                        plugin, PROHIBITION_STATEMENT
                    ),
                )
                self.assertNotEqual(forged, text)
                with self.assertRaises(AssertionError):
                    _assert_prohibition_statement(forged, "forged prohibition")

    def test_prose_statement_removed_fails_ac1(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_prose_statement(text, f"real {plugin}")
                forged = _with_appended(
                    text,
                    plugin,
                    self._normalized_appended_without(plugin, PROSE_STATEMENT),
                )
                self.assertNotEqual(forged, text)
                with self.assertRaises(AssertionError):
                    _assert_prose_statement(forged, "forged prose")

    def test_sections_differing_by_one_character_fail_ac4(self):
        workflow = self.texts["em-workflow"]
        review = self.texts["em-review"]
        _assert_sections_identical(workflow, review, "real parity")
        for plugin, text in self.texts.items():
            _assert_section_carries_appended_paragraph(
                text, plugin, f"real {plugin}"
            )
        section_start = review.index(REPRODUCTION_HEADING)
        positions = {
            "first paragraph": section_start + len(REPRODUCTION_HEADING) + 2,
            "appended paragraph": len(review) - 2,
        }
        for name, index in positions.items():
            with self.subTest(position=name):
                forged = _flip_character(review, index)
                self.assertEqual(_differing_positions(review, forged), 1)
                with self.assertRaises(AssertionError):
                    _assert_sections_identical(workflow, forged, "forged parity")

    def test_new_paragraph_moved_before_the_first_paragraph_fails_ac3(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_base_is_exact_prefix(text, plugin, f"real {plugin}")
                _assert_new_statements_follow_existing_paragraphs(
                    text, f"real {plugin}"
                )
                base = _with_appended(text, plugin, "")
                paragraph = _appended_part(text, plugin).strip("\n")
                heading = REPRODUCTION_HEADING + "\n\n"
                body_at = base.index(heading) + len(heading)
                forged = base[:body_at] + paragraph + "\n\n" + base[body_at:]
                self.assertNotEqual(forged, text)
                self.assertEqual(
                    sorted(p.strip() for p in forged.split("\n\n")),
                    sorted(p.strip() for p in text.split("\n\n")),
                )
                with self.assertRaises(AssertionError):
                    _assert_new_statements_follow_existing_paragraphs(
                        forged, "forged order"
                    )
                with self.assertRaises(AssertionError):
                    _assert_base_is_exact_prefix(forged, plugin, "forged order")

    def test_edited_base_commit_content_fails_ac3(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_base_is_exact_prefix(text, plugin, f"real {plugin}")
                forged = text.replace("Every finding MUST", "Every finding SHOULD")
                self.assertNotEqual(forged, text)
                with self.assertRaises(AssertionError):
                    _assert_base_is_exact_prefix(forged, plugin, "forged prefix")

    def test_unchanged_base_commit_content_fails_ac3(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                forged = _with_appended(text, plugin, "")
                with self.assertRaises(AssertionError):
                    _assert_base_is_exact_prefix(forged, plugin, "nothing appended")

    def test_two_blank_lines_before_the_paragraph_fail_ac3(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_base_is_exact_prefix(text, plugin, f"real {plugin}")
                forged = _with_appended(
                    text, plugin, "\n" + _appended_part(text, plugin)
                )
                with self.assertRaises(AssertionError):
                    _assert_base_is_exact_prefix(forged, plugin, "forged spacing")

    def test_a_second_paragraph_fails_ac3(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_base_is_exact_prefix(text, plugin, f"real {plugin}")
                forged = text + "\nA further paragraph.\n"
                with self.assertRaises(AssertionError):
                    _assert_base_is_exact_prefix(forged, plugin, "forged paragraph")

    def test_a_heading_after_reproduction_fails_ac3(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_reproduction_is_last_section(text, f"real {plugin}")
                forged = text + "\n## trailing\n\nmore\n"
                with self.assertRaises(AssertionError):
                    _assert_reproduction_is_last_section(forged, "forged heading")

    def test_removed_existing_wording_fails_ac3(self):
        replacements = {
            "observable result": (r"observable\s+result", "outcome"),
            "null rule": (r"is\s+null\s+only\s+when", "may be null when"),
            "confirmation method": (
                r"equivalent\s+confirmation\s+method",
                "alternative check",
            ),
        }
        for plugin, text in self.texts.items():
            _assert_existing_wording_kept(text, f"real {plugin}")
            for name, (pattern, replacement) in replacements.items():
                with self.subTest(plugin=plugin, wording=name):
                    forged = re.sub(pattern, replacement, text, count=1)
                    self.assertNotEqual(forged, text)
                    with self.assertRaises(AssertionError):
                        _assert_existing_wording_kept(forged, "forged wording")

    def test_a_phrase_outside_the_section_does_not_satisfy_the_matchers(self):
        for plugin, text in self.texts.items():
            with self.subTest(plugin=plugin):
                _assert_prose_statement(text, f"real {plugin}")
                _assert_prohibition_statement(text, f"real {plugin}")
                section_start = text.index(REPRODUCTION_HEADING)
                forged = (
                    text[:section_start]
                    + PROSE_STATEMENT
                    + "\n"
                    + PROHIBITION_STATEMENT
                    + "\n\n"
                    + _with_appended(text, plugin, "")[section_start:]
                )
                with self.assertRaises(AssertionError):
                    _assert_prose_statement(forged, "forged scope")
                with self.assertRaises(AssertionError):
                    _assert_prohibition_statement(forged, "forged scope")

    def test_a_missing_or_repeated_heading_fails_every_section_matcher(self):
        text = self.texts["em-workflow"]
        _assert_prose_statement(text, "real em-workflow")
        _assert_sections_identical(text, self.texts["em-review"], "real parity")
        missing = text.replace(REPRODUCTION_HEADING, "## Reproduction")
        repeated = text + "\n" + REPRODUCTION_HEADING + "\n"
        for name, forged in (("missing", missing), ("repeated", repeated)):
            with self.subTest(heading=name):
                with self.assertRaises(AssertionError):
                    _assert_prose_statement(forged, "forged heading")
                with self.assertRaises(AssertionError):
                    _assert_sections_identical(forged, text, "forged heading")


# ---------------------------------------------------------------------------
# AC-6 (TS-10)
# ---------------------------------------------------------------------------


def _non_stdlib_imports(source):
    """Top-level names imported by `source` that are not standard-library
    modules."""
    tree = ast.parse(source)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module is not None and node.level == 0:
                modules.add(node.module.split(".")[0])
    return sorted(m for m in modules if m not in sys.stdlib_module_names)


class TestOwnModuleStdlibOnly(unittest.TestCase):
    """AC-6: this module imports the standard library only."""

    def test_only_standard_library_imports(self):
        source = Path(__file__).read_text(encoding="utf-8")
        self.assertEqual(_non_stdlib_imports(source), [])

    def test_the_scan_accepts_standard_library_imports(self):
        source = "import os.path\nfrom pathlib import Path\n"
        self.assertEqual(_non_stdlib_imports(source), [])

    def test_the_scan_reports_a_third_party_import(self):
        source = "import yaml\nfrom numpy import array\nimport os\n"
        self.assertEqual(_non_stdlib_imports(source), ["numpy", "yaml"])


if __name__ == "__main__":
    unittest.main()
