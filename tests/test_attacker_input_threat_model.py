"""Tests for task0004 (security-attacker-input-reachability): the THREAT-MODEL.md
template and the plan-writing skill's trust-boundary guidance make every TB-n
name who supplies the input that crosses it, do not count a party that can
commit to the repository as an attacker, and do not make a file a trust
boundary only because such a party or the local user can write it.

Covers task0004 Acceptance Criteria
(feature-docs/security-attacker-input-reachability/tasks/task0004.md):

- AC-1: in the template's full-form skeleton, TB-1 and TB-2 each carry a
  `Supplied by:` line between `Crossing:` and `Boundary files:`, and
  `Crossing:`, `Boundary files:`, `Depth:` stay in that order; a forged
  skeleton whose TB-1 or TB-2 lacks the supplier line, or places it after
  `Boundary files:`, is rejected (FR6).
- AC-2: the template's filling rules (its leading comment) state that every
  TB-n names who supplies the crossing input, that a party that can commit to
  the repository is not counted as an attacker, and that a file only such a
  party or the local user can write is not a trust boundary on that ground
  alone; a forged template missing each rule is rejected, and a rule placed
  outside the filling-rules comment does not satisfy the check (FR6).
- AC-3: plan-writing's `### Finding trust boundaries` subsection states the
  same three points; a forged plan-writing missing each is rejected, and the
  same points placed only outside that subsection do not satisfy the check
  (FR6).
- AC-4: the template's short-form skeleton is unchanged, the threat-modeling
  section of plan-writing stays between the domains criteria heading and the
  VERIFICATION.md template heading, and nothing is added to the VERIFICATION.md
  template section (FR6, FR8). The existing
  `tests/test_threat_model_template.py` checks are exercised by the full
  `python3 -m unittest discover -s tests` run; this module does not import
  them.
- AC-5: this module imports the standard library only (NFR4); the
  no-new-failure comparison with base_commit is the full-suite run.

Every matcher below has a negative proof: a forged copy of the real document
that drops, weakens or misplaces the statement is rejected, and the real
document is accepted. Phrase checks are whitespace-normalized and
case-folded, and are scoped to the region that must hold the statement.
"""

import ast
import os
import re
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_PATH = os.path.join(
    REPO_ROOT, "em-workflow", "references", "templates", "threat-model.md"
)
PLAN_WRITING_SKILL_PATH = os.path.join(
    REPO_ROOT, "em-workflow", "skills", "plan-writing", "SKILL.md"
)

DOMAINS_HEADING = "## domains criteria (assign every value that materially applies)"
THREAT_MODELING_HEADING = "## Threat Modeling (STRIDE)"
FINDING_TB_HEADING = "### Finding trust boundaries"
PICKING_HEADING = "### Picking applicable STRIDE categories"
VERIFICATION_TEMPLATE_HEADING = "## VERIFICATION.md Template (feature-wide)"
PRE_SAVE_HEADING = "## Pre-Save Self-Verification Checklist (MANDATORY)"

SUPPLIER_LABEL = "Supplied by:"
TB_LABELS = ["Crossing:", SUPPLIER_LABEL, "Boundary files:", "Depth:"]

# The three statements (FR6). Compared case-folded and whitespace-normalized.
RULE_SUPPLIER = (
    "names, on its `Supplied by:` line, who supplies the input that crosses it"
)
RULE_COMMITTER = (
    "a party that can commit to the repository is not counted as an attacker"
)
RULE_FILE = (
    "a file that only such a party or the local user can write is not a "
    "trust boundary on that ground alone"
)
RULES = [
    ("supplier-named", RULE_SUPPLIER),
    ("committer-not-attacker", RULE_COMMITTER),
    ("file-not-boundary", RULE_FILE),
]

# The short-form skeleton as it stood at base_commit (AC-4: unchanged).
SHORT_FORM_SKELETON = (
    "# Threat Model: {feature}\n"
    "\n"
    "## Verdict\n"
    "no-trust-boundary\n"
    "\n"
    "## Rationale\n"
    "{What was inspected and why no trust boundary (or no applicable threat)\n"
    "was found. This is the whole analysis for the short form — a few lines.}"
)


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _norm(text):
    return re.sub(r"\s+", " ", text).strip().casefold()


def _remove_phrase(text, phrase):
    """A forgery: `text` with the first occurrence of `phrase` deleted,
    tolerant of line wrapping and case. Raises AssertionError when the phrase
    is not there, so a forgery can never silently equal the real document."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    forged, count = re.subn(pattern, "", text, count=1, flags=re.IGNORECASE)
    if count != 1:
        raise AssertionError(f"cannot forge, phrase not found: {phrase!r}")
    return forged


def _insert_after(text, anchor, addition):
    """A forgery: `addition` placed on its own paragraph right after the
    first `anchor`. Raises AssertionError when the anchor is missing."""
    at = text.find(anchor)
    if at < 0:
        raise AssertionError(f"cannot forge, anchor not found: {anchor!r}")
    at += len(anchor)
    return text[:at] + "\n\n" + addition + "\n" + text[at:]


# --- template: skeletons ----------------------------------------------------

FENCE_RE = re.compile(r"```markdown\n(.*?)\n```", re.DOTALL)
TB_HEADING_RE = re.compile(r"^### TB-(\d+):", re.MULTILINE)


def find_full_form_skeleton(text):
    """The fenced block that carries the threats-identified verdict and the
    Trust Boundaries heading. Raises AssertionError when there is none."""
    for skeleton in FENCE_RE.findall(text):
        if "threats-identified" in skeleton and "## Trust Boundaries" in skeleton:
            return skeleton
    raise AssertionError("no full-form skeleton found")


def find_short_form_skeleton(text):
    """The fenced block that carries a short verdict and no Trust Boundaries
    heading. Raises AssertionError when there is none."""
    for skeleton in FENCE_RE.findall(text):
        if (
            "no-trust-boundary" in skeleton or "no-applicable-threat" in skeleton
        ) and "## Trust Boundaries" not in skeleton:
            return skeleton
    raise AssertionError("no short-form skeleton found")


def tb_subsections(skeleton):
    """{n: text} of every `### TB-n:` subsection, each running to the next
    `### TB-` heading or the end of the skeleton."""
    matches = list(TB_HEADING_RE.finditer(skeleton))
    result = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(skeleton)
        result[int(match.group(1))] = skeleton[match.start() : end]
    return result


def tb_label_sequence(subsection):
    """The labeled lines (Crossing / Supplied by / Boundary files / Depth)
    of one TB-n subsection, in the order they appear before its table."""
    found = []
    for line in subsection.splitlines()[1:]:
        stripped = line.strip()
        if stripped.startswith("|"):
            break
        for label in TB_LABELS:
            if stripped.startswith(label):
                found.append(label)
    return found


def label_value(subsection, label):
    """The text of one labeled line, wrapped continuation lines included:
    from after the label up to the next labeled line, table row or blank
    line. Raises AssertionError when the label is missing."""
    lines = subsection.splitlines()
    for index, line in enumerate(lines):
        if line.strip().startswith(label):
            parts = [line.strip()[len(label) :].strip()]
            for follower in lines[index + 1 :]:
                stripped = follower.strip()
                if (
                    not stripped
                    or stripped.startswith("|")
                    or any(stripped.startswith(other) for other in TB_LABELS)
                ):
                    break
                parts.append(stripped)
            return " ".join(part for part in parts if part)
    raise AssertionError(f"label not found: {label}")


def assert_supplier_lines(skeleton):
    """AC-1: TB-1 and TB-2 each carry Crossing / Supplied by / Boundary files /
    Depth in that order, each supplier line has a placeholder, and TB-1's
    placeholder asks for the party that supplies the input. Raises
    AssertionError otherwise."""
    subsections = tb_subsections(skeleton)
    for n in (1, 2):
        if n not in subsections:
            raise AssertionError(f"TB-{n} subsection missing")
        sequence = tb_label_sequence(subsections[n])
        if sequence != TB_LABELS:
            raise AssertionError(f"TB-{n}: expected {TB_LABELS} in order, got {sequence}")
        if not label_value(subsections[n], SUPPLIER_LABEL):
            raise AssertionError(f"TB-{n}: the supplier line has no placeholder")
    placeholder = _norm(label_value(subsections[1], SUPPLIER_LABEL))
    for word in ("party", "supplies"):
        if word not in placeholder:
            raise AssertionError(f"TB-1: supplier placeholder lacks {word!r}")


def _drop_nth_label_line(skeleton, label, occurrence):
    """A forgery: the skeleton without the `occurrence`-th line (1-based)
    that starts with `label`."""
    lines = skeleton.split("\n")
    seen = 0
    for index, line in enumerate(lines):
        if line.startswith(label):
            seen += 1
            if seen == occurrence:
                return "\n".join(lines[:index] + lines[index + 1 :])
    raise AssertionError(f"cannot forge, {label!r} occurrence {occurrence} not found")


def _move_supplier_after_boundary_files(skeleton, occurrence):
    """A forgery: the `occurrence`-th supplier line moved to just after the
    `occurrence`-th `Boundary files:` line."""
    lines = skeleton.split("\n")
    seen = 0
    for index, line in enumerate(lines):
        if line.startswith(SUPPLIER_LABEL):
            seen += 1
            if seen == occurrence:
                supplier = lines.pop(index)
                break
    else:
        raise AssertionError("cannot forge, supplier line not found")
    seen = 0
    for index, line in enumerate(lines):
        if line.startswith("Boundary files:"):
            seen += 1
            if seen == occurrence:
                lines.insert(index + 1, supplier)
                return "\n".join(lines)
    raise AssertionError("cannot forge, Boundary files line not found")


# --- template: filling rules ------------------------------------------------

COMMENT_RE = re.compile(r"<!--(.*?)-->", re.DOTALL)


def filling_rules_comment(text):
    """The leading HTML comment that carries the `Filling rules:` list.
    Raises AssertionError when there is none."""
    for match in COMMENT_RE.finditer(text):
        if "Filling rules:" in match.group(1):
            return match.group(1)
    raise AssertionError("no filling-rules comment found")


def assert_phrase_in_filling_rules(text, phrase):
    if _norm(phrase) not in _norm(filling_rules_comment(text)):
        raise AssertionError(f"filling rules lack: {phrase!r}")


# --- plan-writing -----------------------------------------------------------


def subsection(text, heading):
    """`heading` and its body, up to the next `##` or `###` heading. Raises
    AssertionError when the heading is missing."""
    start = text.find(heading)
    if start < 0:
        raise AssertionError(f"heading not found: {heading}")
    body_start = start + len(heading)
    following = re.search(r"^#{2,3} ", text[body_start:], re.MULTILINE)
    end = body_start + following.start() if following else len(text)
    return text[start:end]


def assert_phrase_in_finding_trust_boundaries(text, phrase):
    if _norm(phrase) not in _norm(subsection(text, FINDING_TB_HEADING)):
        raise AssertionError(f"`{FINDING_TB_HEADING}` lacks: {phrase!r}")


def assert_threat_modeling_section_placement(text):
    """AC-4: the threat-modeling heading sits strictly between the domains
    criteria heading and the VERIFICATION.md template heading."""
    domains_pos = text.index(DOMAINS_HEADING)
    section_pos = text.index(THREAT_MODELING_HEADING)
    verification_pos = text.index(VERIFICATION_TEMPLATE_HEADING)
    if not (domains_pos < section_pos < verification_pos):
        raise AssertionError(
            f"threat-modeling section misplaced: domains={domains_pos} "
            f"section={section_pos} verification_template={verification_pos}"
        )


def verification_template_section(text):
    start = text.index(VERIFICATION_TEMPLATE_HEADING)
    end = text.index(PRE_SAVE_HEADING, start)
    return text[start:end]


def assert_verification_template_untouched(text):
    """AC-4: the VERIFICATION.md template section holds none of the three
    statements and no supplier label."""
    section = _norm(verification_template_section(text))
    for key, phrase in RULES:
        if _norm(phrase) in section:
            raise AssertionError(f"VERIFICATION.md template section carries rule {key}")
    if _norm(SUPPLIER_LABEL) in section:
        raise AssertionError("VERIFICATION.md template section carries the supplier label")


def assert_short_form_unchanged(text):
    """AC-4: the short-form skeleton equals the base text and carries no
    supplier line, no TB-n and no TM-n."""
    skeleton = find_short_form_skeleton(text)
    if SUPPLIER_LABEL in skeleton or "TB-" in skeleton or "TM-" in skeleton:
        raise AssertionError("short form carries a TB-n, a TM-n or a supplier line")
    if skeleton != SHORT_FORM_SKELETON:
        raise AssertionError("short-form skeleton differs from the base text")


# ---------------------------------------------------------------------------
# AC-1
# ---------------------------------------------------------------------------


class TemplateTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(TEMPLATE_PATH)
        cls.skeleton = find_full_form_skeleton(cls.text)


class TestAC1SupplierLineInFullFormSkeleton(TemplateTestCase):
    def test_ac1_real_skeleton_has_supplier_line_between_crossing_and_boundary_files(self):
        assert_supplier_lines(self.skeleton)

    def test_ac1_tb1_and_tb2_labels_are_in_the_planned_order(self):
        subsections = tb_subsections(self.skeleton)
        for n in (1, 2):
            with self.subTest(tb=n):
                self.assertEqual(tb_label_sequence(subsections[n]), TB_LABELS)

    def test_ac1_negative_proof_rejects_skeleton_without_tb1_supplier_line(self):
        forged = _drop_nth_label_line(self.skeleton, SUPPLIER_LABEL, 1)
        with self.assertRaises(AssertionError):
            assert_supplier_lines(forged)

    def test_ac1_negative_proof_rejects_skeleton_without_tb2_supplier_line(self):
        forged = _drop_nth_label_line(self.skeleton, SUPPLIER_LABEL, 2)
        with self.assertRaises(AssertionError):
            assert_supplier_lines(forged)

    def test_ac1_negative_proof_rejects_tb1_supplier_line_after_boundary_files(self):
        forged = _move_supplier_after_boundary_files(self.skeleton, 1)
        with self.assertRaises(AssertionError):
            assert_supplier_lines(forged)

    def test_ac1_negative_proof_rejects_tb2_supplier_line_after_boundary_files(self):
        forged = _move_supplier_after_boundary_files(self.skeleton, 2)
        with self.assertRaises(AssertionError):
            assert_supplier_lines(forged)

    def test_ac1_negative_proof_rejects_supplier_line_before_crossing(self):
        lines = self.skeleton.split("\n")
        supplier_at = next(i for i, l in enumerate(lines) if l.startswith(SUPPLIER_LABEL))
        crossing_at = next(i for i, l in enumerate(lines) if l.startswith("Crossing:"))
        supplier = lines.pop(supplier_at)
        lines.insert(crossing_at, supplier)
        with self.assertRaises(AssertionError):
            assert_supplier_lines("\n".join(lines))

    def test_ac1_negative_proof_rejects_empty_supplier_placeholder(self):
        forged = re.sub(
            r"^Supplied by:.*$", "Supplied by:", self.skeleton, count=1, flags=re.MULTILINE
        )
        self.assertNotEqual(forged, self.skeleton)
        with self.assertRaises(AssertionError):
            assert_supplier_lines(forged)

    def test_ac1_negative_proof_rejects_tb1_placeholder_that_does_not_ask_for_the_party(self):
        forged = re.sub(
            r"^Supplied by:.*$", "Supplied by: {...}", self.skeleton, count=1, flags=re.MULTILINE
        )
        self.assertNotEqual(forged, self.skeleton)
        with self.assertRaises(AssertionError):
            assert_supplier_lines(forged)

    def test_ac1_negative_proof_a_supplier_line_outside_the_skeleton_does_not_count(self):
        # The label written only in the surrounding prose, not in the fenced
        # block, must not satisfy the skeleton check.
        skeleton_less = self.text.replace(self.skeleton, self.skeleton.replace(SUPPLIER_LABEL, "Origin:"))
        self.assertNotEqual(skeleton_less, self.text)
        forged = skeleton_less + "\n" + SUPPLIER_LABEL + " the party\n"
        with self.assertRaises(AssertionError):
            assert_supplier_lines(find_full_form_skeleton(forged))


# ---------------------------------------------------------------------------
# AC-2
# ---------------------------------------------------------------------------


class TestAC2TemplateFillingRules(TemplateTestCase):
    def test_ac2_filling_rules_state_each_rule(self):
        for key, phrase in RULES:
            with self.subTest(rule=key):
                assert_phrase_in_filling_rules(self.text, phrase)

    def test_ac2_negative_proof_rejects_template_missing_each_rule(self):
        for key, phrase in RULES:
            with self.subTest(rule=key):
                forged = _remove_phrase(self.text, phrase)
                with self.assertRaises(AssertionError):
                    assert_phrase_in_filling_rules(forged, phrase)

    def test_ac2_negative_proof_rule_placed_outside_the_comment_does_not_count(self):
        for key, phrase in RULES:
            with self.subTest(rule=key):
                forged = _remove_phrase(self.text, phrase) + "\n\n" + phrase + "\n"
                with self.assertRaises(AssertionError):
                    assert_phrase_in_filling_rules(forged, phrase)

    def test_ac2_negative_proof_comment_without_filling_rules_is_rejected(self):
        forged = self.text.replace("Filling rules:", "Rules:", 1)
        self.assertNotEqual(forged, self.text)
        with self.assertRaises(AssertionError):
            assert_phrase_in_filling_rules(forged, RULE_SUPPLIER)

    def test_ac2_negative_proof_a_weakened_rule_is_rejected(self):
        weakened = self.text.replace("is not counted as an attacker", "may be counted as an attacker", 1)
        self.assertNotEqual(weakened, self.text)
        with self.assertRaises(AssertionError):
            assert_phrase_in_filling_rules(weakened, RULE_COMMITTER)


# ---------------------------------------------------------------------------
# AC-3
# ---------------------------------------------------------------------------


class PlanWritingTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(PLAN_WRITING_SKILL_PATH)


class TestAC3FindingTrustBoundaries(PlanWritingTestCase):
    def test_ac3_subsection_states_each_point(self):
        for key, phrase in RULES:
            with self.subTest(rule=key):
                assert_phrase_in_finding_trust_boundaries(self.text, phrase)

    def test_ac3_negative_proof_rejects_plan_writing_missing_each_point(self):
        for key, phrase in RULES:
            with self.subTest(rule=key):
                forged = _remove_phrase(self.text, phrase)
                with self.assertRaises(AssertionError):
                    assert_phrase_in_finding_trust_boundaries(forged, phrase)

    def test_ac3_negative_proof_point_placed_only_outside_the_subsection_does_not_count(self):
        for key, phrase in RULES:
            with self.subTest(rule=key):
                forged = _insert_after(
                    _remove_phrase(self.text, phrase), PICKING_HEADING, phrase
                )
                self.assertIn(_norm(phrase), _norm(forged))
                with self.assertRaises(AssertionError):
                    assert_phrase_in_finding_trust_boundaries(forged, phrase)

    def test_ac3_negative_proof_subsection_heading_missing_is_rejected(self):
        forged = self.text.replace(FINDING_TB_HEADING, "### Finding boundaries", 1)
        self.assertNotEqual(forged, self.text)
        with self.assertRaises(AssertionError):
            assert_phrase_in_finding_trust_boundaries(forged, RULE_SUPPLIER)

    def test_ac3_subsection_stops_at_the_next_subsection_heading(self):
        body = subsection(self.text, FINDING_TB_HEADING)
        self.assertNotIn(PICKING_HEADING, body)
        self.assertTrue(body.startswith(FINDING_TB_HEADING))


# ---------------------------------------------------------------------------
# AC-4
# ---------------------------------------------------------------------------


class TestAC4ShortFormAndPlacement(PlanWritingTestCase):
    def test_ac4_short_form_skeleton_is_unchanged(self):
        assert_short_form_unchanged(_read(TEMPLATE_PATH))

    def test_ac4_negative_proof_rejects_short_form_with_a_supplier_line(self):
        real = _read(TEMPLATE_PATH)
        forged = real.replace(
            "## Verdict\nno-trust-boundary\n",
            "## Verdict\nno-trust-boundary\nSupplied by: {party}\n",
            1,
        )
        self.assertNotEqual(forged, real)
        with self.assertRaises(AssertionError):
            assert_short_form_unchanged(forged)

    def test_ac4_negative_proof_rejects_short_form_with_a_changed_rationale(self):
        real = _read(TEMPLATE_PATH)
        forged = real.replace("a few lines.}", "a few lines, then the supplier.}", 1)
        self.assertNotEqual(forged, real)
        with self.assertRaises(AssertionError):
            assert_short_form_unchanged(forged)

    def test_ac4_threat_modeling_section_stays_between_domains_and_verification_template(self):
        assert_threat_modeling_section_placement(self.text)

    def test_ac4_negative_proof_rejects_section_moved_before_domains(self):
        forged = (
            THREAT_MODELING_HEADING + "\n\n" + DOMAINS_HEADING + "\n\n"
            + VERIFICATION_TEMPLATE_HEADING + "\n"
        )
        with self.assertRaises(AssertionError):
            assert_threat_modeling_section_placement(forged)

    def test_ac4_negative_proof_rejects_section_moved_after_verification_template(self):
        forged = (
            DOMAINS_HEADING + "\n\n" + VERIFICATION_TEMPLATE_HEADING + "\n\n"
            + THREAT_MODELING_HEADING + "\n"
        )
        with self.assertRaises(AssertionError):
            assert_threat_modeling_section_placement(forged)

    def test_ac4_verification_template_section_gains_nothing(self):
        assert_verification_template_untouched(self.text)

    def test_ac4_negative_proof_rejects_a_rule_added_to_the_verification_template(self):
        for key, phrase in RULES:
            with self.subTest(rule=key):
                forged = _insert_after(self.text, "## Build Verification", phrase)
                with self.assertRaises(AssertionError):
                    assert_verification_template_untouched(forged)

    def test_ac4_negative_proof_rejects_a_supplier_label_added_to_the_verification_template(self):
        forged = _insert_after(self.text, "## Build Verification", "Supplied by: x")
        with self.assertRaises(AssertionError):
            assert_verification_template_untouched(forged)


# ---------------------------------------------------------------------------
# AC-5
# ---------------------------------------------------------------------------


def non_stdlib_imports(source):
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


class TestAC5StdlibOnly(unittest.TestCase):
    def test_ac5_only_standard_library_imports(self):
        self.assertEqual(non_stdlib_imports(_read(os.path.abspath(__file__))), [])

    def test_ac5_negative_proof_detects_a_third_party_import(self):
        self.assertEqual(
            non_stdlib_imports("import os\nimport yaml\nfrom requests import get\n"),
            ["requests", "yaml"],
        )


if __name__ == "__main__":
    unittest.main()
