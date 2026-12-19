"""Tests for task0004 (security-attacker-input-reachability) and task0001
(attacker-input-rule-alignment): the THREAT-MODEL.md template and the
plan-writing skill's trust-boundary guidance make every TB-n name who supplies
the input that crosses it, and state who is not counted as an attacker by
citing the attacker-input condition of `references/review-protocol.md`
`## Severity`, with its limits, instead of excluding a party that can commit
to the repository, or a file only such a party or the local user can write,
unconditionally.

Covers task0004 Acceptance Criteria
(feature-docs/security-attacker-input-reachability/tasks/task0004.md):

- AC-1: in the template's full-form skeleton, TB-1 and TB-2 each carry a
  `Supplied by:` line between `Crossing:` and `Boundary files:`, and
  `Crossing:`, `Boundary files:`, `Depth:` stay in that order; a forged
  skeleton whose TB-1 or TB-2 lacks the supplier line, or places it after
  `Boundary files:`, is rejected (FR6).
- AC-2: the template's filling rules (its leading comment) state every
  statement in `RULES`; a forged template missing each statement is rejected,
  and a statement placed outside the filling-rules comment does not satisfy
  the check (FR6).
- AC-3: plan-writing's `### Finding trust boundaries` subsection states the
  same statements; a forged plan-writing missing each is rejected, and the
  same statements placed only outside that subsection do not satisfy the
  check (FR6).
- AC-4: the template's short-form skeleton is unchanged, the threat-modeling
  section of plan-writing stays between the domains criteria heading and the
  VERIFICATION.md template heading, and nothing is added to the VERIFICATION.md
  template section (FR6, FR8). The existing
  `tests/test_threat_model_template.py` checks are exercised by the full
  `python3 -m unittest discover -s tests` run; this module does not import
  them.
- AC-5: this module imports the standard library only (NFR4); the
  no-new-failure comparison with base_commit is the full-suite run.

Covers task0001 Acceptance Criteria
(feature-docs/attacker-input-rule-alignment/tasks/task0001.md). `RULES` holds
the supplier statement plus the statements that replace the two unconditional
sentences (citation of the attacker-input condition, the committer range and
its limit, the file range and its limit, the restricted-process coverage). The
checks this task adds, each with a forged-copy negative proof:

- AC-1, AC-2 (plan-writing) and AC-3 (template): the old committer sentence
  and the old file sentence, each matched as a whole sentence with its final
  period, are absent from the region; a conditional rewording that continues
  the sentence is not the old sentence; each old sentence restored into the
  region is rejected; a weakened committer or file statement is rejected; the
  full-form and short-form skeletons equal their base-commit text (FR1, FR2,
  FR3, NFR5).
- AC-4: the forgery helpers raise AssertionError when their target is absent,
  so a forgery can never silently equal the real document (FR6, FR7, NFR3).
- AC-5: neither region holds the protocol's own definition phrases ("does not
  already hold the privileges the attack would gain", "through a path that
  really exists", "treated as reachable"); the phrases are checked to be real
  protocol text, so the absence checks cannot pass vacuously (NFR1, NFR2).
- AC-6: the placement checks above keep passing with the new statements, and
  this module imports the standard library only (NFR3, NFR4).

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

# The statements both regions carry (FR1, FR2, FR3, FR6). Compared
# case-folded and whitespace-normalized. Each is one clause that stays inside
# one sentence (or one bullet in the template), so the same constant matches
# the plan-writing paragraph and the template's filling-rules bullets.
RULE_SUPPLIER = (
    "names, on its `Supplied by:` line, who supplies the input that crosses it"
)
# Citation of the attacker-input condition: the term, the section and the
# path of the protocol are all named (FR1).
RULE_CITATION = (
    "who is not counted as an attacker follows the attacker-input condition"
)
RULE_CITATION_SOURCE = (
    "in the `## Severity` section of `references/review-protocol.md`"
)
# Committer range and its limit (FR1).
RULE_COMMITTER = (
    "a party that can commit to the repository is excluded only where that "
    "condition excludes it"
)
RULE_COMMITTER_LIMIT = (
    "a path by which its attack reaches beyond its own privileges is not "
    "excluded"
)
# File range, its limit and the restricted-process coverage (FR2).
RULE_FILE = (
    "whether a file that only such a party or the local user can write is a "
    "trust boundary follows the same condition"
)
RULE_FILE_LIMIT = (
    "a file through which an attack gets beyond the writer's own privileges "
    "is not excluded"
)
RULE_RESTRICTED = (
    "this covers a process restricted by a permission system, a sandbox or a "
    "guard hook whose attack gets past that restriction"
)
RULES = [
    ("supplier-named", RULE_SUPPLIER),
    ("citation-term", RULE_CITATION),
    ("citation-source", RULE_CITATION_SOURCE),
    ("committer-range", RULE_COMMITTER),
    ("committer-limit", RULE_COMMITTER_LIMIT),
    ("file-range", RULE_FILE),
    ("file-limit", RULE_FILE_LIMIT),
    ("restricted-process", RULE_RESTRICTED),
]

# The two unconditional sentences this task removes, each with its final
# period. Matched as whole sentences: a rewording that continues the sentence
# past "attacker" or "alone" is not the old sentence.
OLD_COMMITTER_SENTENCE = (
    "A party that can commit to the repository is not counted as an attacker."
)
OLD_FILE_SENTENCE = (
    "A file that only such a party or the local user can write is not a "
    "trust boundary on that ground alone."
)
OLD_SENTENCES = [
    ("old-committer-sentence", OLD_COMMITTER_SENTENCE),
    ("old-file-sentence", OLD_FILE_SENTENCE),
]

# Forged weakenings of a statement (negative proofs): each turns a conditional
# statement into the unconditional one it replaced, or flips its limit.
WEAKENINGS = [
    (
        "committer-range-unconditional",
        RULE_COMMITTER,
        "a party that can commit to the repository is not counted as an attacker",
    ),
    (
        "committer-limit-flipped",
        RULE_COMMITTER_LIMIT,
        RULE_COMMITTER_LIMIT.replace("is not excluded", "is excluded"),
    ),
    (
        "file-range-unconditional",
        RULE_FILE,
        "a file that only such a party or the local user can write is not a "
        "trust boundary",
    ),
    (
        "file-limit-flipped",
        RULE_FILE_LIMIT,
        RULE_FILE_LIMIT.replace("is not excluded", "is excluded"),
    ),
]

# The protocol's own definition phrases. Only review-protocol.md states them;
# the two regions cite the condition and do not restate it (NFR1, NFR2).
DEFINITION_PHRASES = [
    ("privileges-the-attack-would-gain",
     "does not already hold the privileges the attack would gain"),
    ("path-that-really-exists", "through a path that really exists"),
    ("treated-as-reachable", "treated as reachable"),
]

REVIEW_PROTOCOL_PATH = os.path.join(
    REPO_ROOT, "em-workflow", "references", "review-protocol.md"
)
SEVERITY_HEADING = "## Severity"
ATTACKER_INPUT_TERM = "attacker-input condition"

# The full-form skeleton as it stood at base_commit (unchanged by this task).
FULL_FORM_SKELETON = (
    "# Threat Model: {feature}\n"
    "\n"
    "## Verdict\n"
    "threats-identified\n"
    "\n"
    "## Rationale\n"
    "{What was inspected: the feature's inputs, its tier, and the domains that\n"
    "set the analysis depth. Why the verdict holds.}\n"
    "\n"
    "## Trust Boundaries\n"
    "\n"
    "### TB-1: {boundary name}\n"
    "Crossing: {what crosses this boundary, from which party to which party —\n"
    "e.g. user input, an external service, a file from outside the project,\n"
    "another process, untrusted text interpolated into an LLM prompt, a\n"
    "privilege change}\n"
    "Supplied by: {the party that supplies the input crossing this boundary}\n"
    "Boundary files: {project-relative paths where this boundary is implemented}\n"
    "Depth: {standard|deep} ({the domains that drove a deep depth, when deep})\n"
    "\n"
    "| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |\n"
    "|---|---|---|---|---|---|\n"
    "| {one of the six STRIDE category names} | {the threat, citing SPEC.md / REQUIREMENTS.md IDs instead of copying their text} | TM-1 | {the mitigation} | {task ID + AC label (full/reduced), or TASK.md (minimal)} | {VERIFICATION.md item (full/reduced), or TASK.md Expected Result (minimal)} |\n"
    "\n"
    "### TB-2: {boundary name}\n"
    "Crossing: {...}\n"
    "Supplied by: {...}\n"
    "Boundary files: {...}\n"
    "Depth: {...}\n"
    "\n"
    "| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |\n"
    "|---|---|---|---|---|---|\n"
    "| {category} | {threat} | TM-2 | {mitigation} | {...} | {...} |"
)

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


def _replace_phrase(text, phrase, replacement):
    """A forgery: `text` with the first occurrence of `phrase` replaced by
    `replacement`, tolerant of line wrapping and case. Raises AssertionError
    when the phrase is not there, so a forgery can never silently equal the
    real document."""
    pattern = r"\s+".join(re.escape(word) for word in phrase.split())
    forged, count = re.subn(
        pattern, lambda _match: replacement, text, count=1, flags=re.IGNORECASE
    )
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


def assert_phrase_absent_from_filling_rules(text, phrase):
    """The filling-rules comment does not hold `phrase`; a phrase placed only
    outside the comment does not count against it."""
    if _norm(phrase) in _norm(filling_rules_comment(text)):
        raise AssertionError(f"filling rules still hold: {phrase!r}")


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


def assert_phrase_absent_from_finding_trust_boundaries(text, phrase):
    """`### Finding trust boundaries` does not hold `phrase`; a phrase placed
    only outside the subsection does not count against it."""
    if _norm(phrase) in _norm(subsection(text, FINDING_TB_HEADING)):
        raise AssertionError(f"`{FINDING_TB_HEADING}` still holds: {phrase!r}")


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


def assert_full_form_unchanged(text):
    """The full-form skeleton equals the base text."""
    if find_full_form_skeleton(text) != FULL_FORM_SKELETON:
        raise AssertionError("full-form skeleton differs from the base text")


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
        # The committer statement with its range limit removed reads as an
        # unconditional exclusion again.
        for key, phrase, weakened_phrase in WEAKENINGS:
            with self.subTest(rule=key):
                weakened = _replace_phrase(self.text, phrase, weakened_phrase)
                self.assertNotEqual(weakened, self.text)
                with self.assertRaises(AssertionError):
                    assert_phrase_in_filling_rules(weakened, phrase)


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

    def test_ac3_negative_proof_a_weakened_rule_is_rejected(self):
        for key, phrase, weakened_phrase in WEAKENINGS:
            with self.subTest(rule=key):
                weakened = _replace_phrase(self.text, phrase, weakened_phrase)
                self.assertNotEqual(weakened, self.text)
                with self.assertRaises(AssertionError):
                    assert_phrase_in_finding_trust_boundaries(weakened, phrase)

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
# task0001 (attacker-input-rule-alignment)
# ---------------------------------------------------------------------------


class RegionAbsenceChecks:
    """task0001 AC-1, AC-2, AC-3, AC-5: what a region must not hold. A concrete
    class supplies `text` and three region operations:

    - `absent(text, phrase)`: raises AssertionError when the region of `text`
      holds `phrase`;
    - `place_inside(text, addition)`: `text` with `addition` placed inside the
      region;
    - `place_outside(text, addition)`: `text` with `addition` placed outside
      the region.

    Every forgery is built before the `assertRaises` block, so a forgery that
    cannot be built fails the test instead of passing as a rejection."""

    def absent(self, text, phrase):
        raise NotImplementedError

    def place_inside(self, text, addition):
        raise NotImplementedError

    def place_outside(self, text, addition):
        raise NotImplementedError

    # -- the two old sentences ------------------------------------------------

    def test_task0001_old_sentences_are_absent_from_the_region(self):
        for key, sentence in OLD_SENTENCES:
            with self.subTest(sentence=key):
                self.absent(self.text, sentence)

    def test_task0001_negative_proof_rejects_each_old_sentence_restored_into_the_region(self):
        for key, sentence in OLD_SENTENCES:
            with self.subTest(sentence=key):
                forged = self.place_inside(self.text, sentence)
                self.assertNotEqual(forged, self.text)
                with self.assertRaisesRegex(AssertionError, "still hold"):
                    self.absent(forged, sentence)

    def test_task0001_negative_proof_old_sentence_matching_ignores_case_and_line_wrapping(self):
        for key, sentence in OLD_SENTENCES:
            with self.subTest(sentence=key):
                wrapped = sentence.upper().replace(" ", "\n  ")
                forged = self.place_inside(self.text, wrapped)
                self.assertNotEqual(forged, self.text)
                with self.assertRaisesRegex(AssertionError, "still hold"):
                    self.absent(forged, sentence)

    def test_task0001_a_conditional_rewording_is_not_the_old_sentence(self):
        for key, sentence in OLD_SENTENCES:
            with self.subTest(sentence=key):
                reworded = sentence[:-1] + " where that condition excludes it."
                forged = self.place_inside(self.text, reworded)
                self.assertNotEqual(forged, self.text)
                self.absent(forged, sentence)

    def test_task0001_an_old_sentence_placed_only_outside_the_region_does_not_count(self):
        for key, sentence in OLD_SENTENCES:
            with self.subTest(sentence=key):
                forged = self.place_outside(self.text, sentence)
                self.assertIn(_norm(sentence), _norm(forged))
                self.absent(forged, sentence)

    # -- the protocol's definition phrases ------------------------------------

    def test_task0001_definition_phrases_are_absent_from_the_region(self):
        for key, phrase in DEFINITION_PHRASES:
            with self.subTest(phrase=key):
                self.absent(self.text, phrase)

    def test_task0001_negative_proof_rejects_each_definition_phrase_placed_in_the_region(self):
        for key, phrase in DEFINITION_PHRASES:
            with self.subTest(phrase=key):
                forged = self.place_inside(self.text, phrase)
                self.assertNotEqual(forged, self.text)
                with self.assertRaisesRegex(AssertionError, "still hold"):
                    self.absent(forged, phrase)

    def test_task0001_negative_proof_definition_phrase_matching_ignores_case_and_line_wrapping(self):
        for key, phrase in DEFINITION_PHRASES:
            with self.subTest(phrase=key):
                wrapped = phrase.upper().replace(" ", "\n  ")
                forged = self.place_inside(self.text, wrapped)
                self.assertNotEqual(forged, self.text)
                with self.assertRaisesRegex(AssertionError, "still hold"):
                    self.absent(forged, phrase)

    def test_task0001_a_definition_phrase_placed_only_outside_the_region_does_not_count(self):
        for key, phrase in DEFINITION_PHRASES:
            with self.subTest(phrase=key):
                forged = self.place_outside(self.text, phrase)
                self.assertIn(_norm(phrase), _norm(forged))
                self.absent(forged, phrase)


class TestTask0001TemplateRegion(RegionAbsenceChecks, TemplateTestCase):
    """The region is the HTML comment that carries `Filling rules:`."""

    def absent(self, text, phrase):
        assert_phrase_absent_from_filling_rules(text, phrase)

    def place_inside(self, text, addition):
        return _insert_after(text, "Filling rules:", addition)

    def place_outside(self, text, addition):
        return _insert_after(text, "## Full form (verdict: `threats-identified`)", addition)


class TestTask0001PlanWritingRegion(RegionAbsenceChecks, PlanWritingTestCase):
    """The region is the `### Finding trust boundaries` subsection."""

    def absent(self, text, phrase):
        assert_phrase_absent_from_finding_trust_boundaries(text, phrase)

    def place_inside(self, text, addition):
        return _insert_after(text, FINDING_TB_HEADING, addition)

    def place_outside(self, text, addition):
        return _insert_after(text, PICKING_HEADING, addition)


class TestTask0001SkeletonsUnchanged(TemplateTestCase):
    """task0001 AC-3: the full-form and short-form skeletons equal their
    base-commit text."""

    def test_task0001_full_form_skeleton_equals_the_base_text(self):
        assert_full_form_unchanged(self.text)

    def test_task0001_short_form_skeleton_equals_the_base_text(self):
        assert_short_form_unchanged(self.text)

    def test_task0001_negative_proof_rejects_a_changed_full_form_skeleton(self):
        forged = _replace_phrase(
            self.text, "### TB-2: {boundary name}", "### TB-2: {boundary name} (changed)"
        )
        self.assertNotEqual(forged, self.text)
        with self.assertRaisesRegex(AssertionError, "full-form skeleton differs"):
            assert_full_form_unchanged(forged)

    def test_task0001_negative_proof_rejects_a_filling_rule_pasted_into_the_full_form_skeleton(self):
        forged = _replace_phrase(
            self.text, "Depth: {...}", "Depth: {...}\n" + RULE_COMMITTER
        )
        self.assertNotEqual(forged, self.text)
        with self.assertRaisesRegex(AssertionError, "full-form skeleton differs"):
            assert_full_form_unchanged(forged)

    def test_task0001_negative_proof_rejects_a_changed_short_form_skeleton(self):
        forged = _replace_phrase(self.text, "a few lines.}", "a few lines, changed.}")
        self.assertNotEqual(forged, self.text)
        with self.assertRaisesRegex(AssertionError, "short-form skeleton differs"):
            assert_short_form_unchanged(forged)


def assert_protocol_holds(protocol_text, phrase):
    if _norm(phrase) not in _norm(protocol_text):
        raise AssertionError(f"the protocol lacks: {phrase!r}")


class TestTask0001CitationTargetsExist(unittest.TestCase):
    """task0001 AC-1, AC-5: the citation points at text that exists in the
    protocol, and the definition phrases are real protocol text, so neither
    the citation nor the absence checks can pass vacuously."""

    @classmethod
    def setUpClass(cls):
        cls.protocol = _read(REVIEW_PROTOCOL_PATH)

    def test_task0001_the_cited_path_resolves_from_the_plugin_root(self):
        path = RULE_CITATION_SOURCE.split("`")[-2]
        self.assertEqual(path, "references/review-protocol.md")
        self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT, "em-workflow", path)))

    def test_task0001_the_cited_section_heading_exists_in_the_protocol(self):
        self.assertIn("\n" + SEVERITY_HEADING + "\n", self.protocol)
        self.assertIn(_norm("`" + SEVERITY_HEADING + "`"), _norm(RULE_CITATION_SOURCE))

    def test_task0001_the_cited_term_exists_in_the_protocol(self):
        assert_protocol_holds(self.protocol, ATTACKER_INPUT_TERM)
        self.assertIn(ATTACKER_INPUT_TERM, _norm(RULE_CITATION))

    def test_task0001_the_protocol_holds_each_definition_phrase(self):
        for key, phrase in DEFINITION_PHRASES:
            with self.subTest(phrase=key):
                assert_protocol_holds(self.protocol, phrase)

    def test_task0001_negative_proof_rejects_a_protocol_missing_a_definition_phrase(self):
        for key, phrase in DEFINITION_PHRASES:
            with self.subTest(phrase=key):
                forged = _remove_phrase(self.protocol, phrase)
                with self.assertRaisesRegex(AssertionError, "protocol lacks"):
                    assert_protocol_holds(forged, phrase)

    def test_task0001_negative_proof_rejects_a_protocol_missing_the_cited_term(self):
        # The protocol names the term more than once; the forgery drops every
        # occurrence.
        pattern = r"\s+".join(re.escape(word) for word in ATTACKER_INPUT_TERM.split())
        forged, count = re.subn(pattern, "", self.protocol, flags=re.IGNORECASE)
        self.assertGreaterEqual(count, 1)
        with self.assertRaisesRegex(AssertionError, "protocol lacks"):
            assert_protocol_holds(forged, ATTACKER_INPUT_TERM)


class TestTask0001ForgeryHelpersFailLoudly(unittest.TestCase):
    """task0001 AC-4: a forgery whose target text is absent raises
    AssertionError, so it can never silently equal the real document."""

    def test_remove_phrase_raises_when_the_phrase_is_absent(self):
        with self.assertRaisesRegex(AssertionError, "cannot forge"):
            _remove_phrase("some other text", RULE_COMMITTER)

    def test_replace_phrase_raises_when_the_phrase_is_absent(self):
        with self.assertRaisesRegex(AssertionError, "cannot forge"):
            _replace_phrase("some other text", RULE_COMMITTER, "x")

    def test_insert_after_raises_when_the_anchor_is_absent(self):
        with self.assertRaisesRegex(AssertionError, "cannot forge"):
            _insert_after("some other text", FINDING_TB_HEADING, "x")

    def test_replace_phrase_replaces_the_first_occurrence_across_line_wrapping_and_case(self):
        forged = _replace_phrase("one Two\n  three four two three", "two three", "X")
        self.assertEqual(forged, "one X four two three")

    def test_replace_phrase_treats_the_replacement_literally(self):
        forged = _replace_phrase("keep a b keep", "a b", r"\1 \g<0>")
        self.assertEqual(forged, r"keep \1 \g<0> keep")

    def test_each_forgery_target_of_this_module_is_found_in_the_real_documents(self):
        template = _read(TEMPLATE_PATH)
        plan_writing = _read(PLAN_WRITING_SKILL_PATH)
        for key, phrase in RULES:
            with self.subTest(rule=key):
                _remove_phrase(template, phrase)
                _remove_phrase(plan_writing, phrase)
        for key, phrase, _weakened in WEAKENINGS:
            with self.subTest(weakening=key):
                _replace_phrase(template, phrase, "x")
                _replace_phrase(plan_writing, phrase, "x")
        _insert_after(template, "Filling rules:", "x")
        _insert_after(template, "## Full form (verdict: `threats-identified`)", "x")
        _insert_after(plan_writing, FINDING_TB_HEADING, "x")
        _insert_after(plan_writing, PICKING_HEADING, "x")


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
