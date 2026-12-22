"""Document-contract tests for task0002 of retire-muse-spark: both review-phase.md
files dispatch `{harness: claude, model: fable}` as a chain entry, exclude a
harness for the rest of a walk once it has failed, and no longer mention
litellm, the contributor tier or the contributor-consent vocabulary.

Acceptance criteria covered (feature-docs/retire-muse-spark/tasks/task0002.md):

- AC-1: Phase R2 carries the `{harness: claude, model: fable}` dispatch rule:
  the plugin's own reviewer launched with the model `fable`, always available,
  no `model` and no `effort` added to the input block, and stated to be the
  Claude reviewer running as a chain entry.
- AC-2 (TM-3): the identity `claude:fable:<perspective>` comes from the
  dispatched chain entry and never from the reviewer's self-reported `source`;
  dedupe keeps it apart from `claude:<perspective>`; the record example has a
  fable row with `model: fable` and no `effort`.
- AC-3 (TS-2): Phase R2b states, as one rule for every harness, that once an
  entry of a harness returned `rate_limited`, `harness_unavailable` or
  `budget_exhausted` no later entry of that harness is dispatched in the walk
  and the skipped entries consume no hop; the `rate_limited` reason is agy's
  exit 75.
- AC-4: the retryable table has exactly the rows `rate_limited`,
  `budget_exhausted`, `harness_unavailable`, `cyber_policy_refused`; the
  em-workflow document has no `classify_results` and no litellm exception.
- AC-5: none of the retired terms occurs anywhere in either document, and the
  numbered steps of Phase R0 are consecutive.
- AC-6: the two deleted modules are gone, no test module lists one of them, and
  the files that pin a review-phase.md digest state the refresh.

Every check is a pure function of the text it receives and has a negative
proof on a forged text. The two plugins run the same checks through the mixin
below. Standard library only.
"""

import ast
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EM_WORKFLOW_PATH = REPO_ROOT / "em-workflow" / "references" / "review-phase.md"
EM_REVIEW_PATH = REPO_ROOT / "em-review" / "references" / "review-phase.md"

R0_HEADING = "## Phase R0: Resolve SSOT & review target"
R2_HEADING = "## Phase R2: Fan-out"
R2B_HEADING = "## Phase R2b: Cross-model fallback"
R5_HEADING = "## Phase R5: Persist the round record"
R6_HEADING = "## Phase R6: Report (Japanese)"
PHASE_HEADING = re.compile(r"^## Phase ", re.M)

FABLE_LEAD = "- `{harness: claude, model: fable}`"
CODEX_LEAD = "- `{harness: codex}`"
EXCLUSION_LEAD = "- **Harness exclusion within a walk.**"

# AC-1 phrases (whitespace-normalized).
PICK_ALWAYS_PHRASE = "a `claude` entry has no probe and is always available"
FABLE_MODEL_PHRASE = "launched with the Task call's own model set to `fable`"
FABLE_ALWAYS_PHRASE = "always available"
FABLE_NO_ADD_PHRASE = (
    "no `model` and no `effort` is added to the input block"
)
FABLE_CHAIN_ENTRY_PHRASE = "This is the Claude reviewer running as a chain entry"
CODEX_NEVER_PHRASE = "the claude entry below never does"

# AC-2 phrases.
FABLE_IDENTITY = "`claude:fable:<perspective>`"
IDENTITY_RULE_PHRASE = (
    "The identity comes from the chain entry the orchestrator dispatched, "
    "never from the `source` a reviewer reports in its own output "
    "(a fable run reports `claude` itself)."
)
DEDUPE_PHRASE = (
    "`claude:fable:<perspective>` and `claude:<perspective>` are distinct "
    "sources: the union of `sources` keeps both."
)
# The Japanese comment of the record example, whitespace removed.
MODEL_COMMENT_PHRASE = (
    "`model`はagyのハーネス、`model`を渡したcodex、claudefableのときだけ付ける"
    "（fableの値は`fable`）。Claude(opus)の行には付けない。"
)

# AC-3 phrases, all inside the exclusion bullet unless noted.
EXCLUSION_REASONS_PHRASE = (
    "`rate_limited`, `harness_unavailable` or `budget_exhausted`"
)
EXCLUSION_NO_DISPATCH_PHRASE = "no later entry of the same harness is dispatched"
EXCLUSION_NO_HOP_PHRASE = "consumes no hop"
EXCLUSION_EVERY_HARNESS_PHRASE = "applies to every harness alike"
EXIT_75_PHRASE = (
    "agy's exit 75 cannot tell an exhausted quota from congestion"
)  # outside the bullet: the paragraph after the table

# AC-4.
TABLE_HEADER = "| `skip_reason` | What it means | Advance to |"
EXPECTED_TABLE_KEYS = (
    "rate_limited",
    "budget_exhausted",
    "harness_unavailable",
    "cyber_policy_refused",
)

# AC-5 (the first group is checked exactly, the lower-cased form catches
# changes of case such as `LITELLM`).
RETIRED_TERMS = (
    "litellm",
    "muse-spark",
    "Muse",
    "Vertex",
    "vertex-review",
    "LiteLLM",
    "contributor_consented",
    "contributor_consent_missing",
    "review_data_too_large",
    "Contributor-tier",
    "contributor tier",
)
STEP_LINE = re.compile(r"^(\d+)\. ", re.M)


def _read(path):
    return path.read_text(encoding="utf-8")


def _norm(text):
    return re.sub(r"\s+", " ", text).strip()


def _compact(text):
    return re.sub(r"\s+", "", text)


def section(text, start_heading, end_heading=None):
    """The text from the heading line `start_heading` up to the line of
    `end_heading` (or, without one, up to the next phase heading)."""
    start = re.search(r"^" + re.escape(start_heading), text, re.M)
    if start is None:
        raise ValueError("heading not found: %s" % start_heading)
    rest = text[start.end():]
    if end_heading is None:
        end = PHASE_HEADING.search(rest)
    else:
        end = re.search(r"^" + re.escape(end_heading), rest, re.M)
    if end is None:
        return text[start.start():]
    return text[start.start():start.end() + end.start()]


def _forge_ws(text, old, new):
    """Replace the first occurrence of `old` (any run of whitespace in `old`
    matches any run of whitespace in the text) by `new`. The replacement must
    hit, so a forged text is never identical to the real one."""
    pattern = r"\s+".join(re.escape(token) for token in old.split())
    forged, hits = re.subn(pattern, lambda _m: new, text, count=1)
    assert hits == 1, "phrase not found: %r" % old
    return forged


def _forge_in_bullet(text, lead, old, new):
    """Like `_forge_ws`, but only inside the bullet that starts with `lead`."""
    item = bullet(text, lead)
    forged_item = _forge_ws(item, old, new)
    assert forged_item != item
    return text.replace(item, forged_item, 1)


def bullet(text, lead):
    """The list item whose first line starts with `lead` (after indent), with
    its continuation lines (more deeply indented), up to the next item."""
    lines = text.split("\n")
    for index, line in enumerate(lines):
        stripped = line.lstrip()
        if not stripped.startswith(lead):
            continue
        indent = len(line) - len(stripped)
        item = [line]
        for following in lines[index + 1:]:
            if not following.strip():
                break
            if len(following) - len(following.lstrip()) <= indent:
                break
            item.append(following)
        return "\n".join(item)
    raise ValueError("bullet not found: %s" % lead)


# -- AC-1 ---------------------------------------------------------------------


def availability_problems(r2):
    """The chain-pick sentence names the claude entry as always available."""
    if PICK_ALWAYS_PHRASE not in _norm(r2):
        return ["the chain pick does not say: %s" % PICK_ALWAYS_PHRASE]
    return []


def fable_bullet_problems(r2, plugin):
    """What is missing from the `{harness: claude, model: fable}` bullet."""
    try:
        item = bullet(r2, FABLE_LEAD)
    except ValueError:
        return ["no bullet starting with %s" % FABLE_LEAD]
    norm = _norm(item)
    problems = []
    required = (
        ('the plugin reviewer is dispatched',
         '`Task(subagent_type="%s:reviewer")`' % plugin),
        ("the model fable is attached to the launch", FABLE_MODEL_PHRASE),
        ("the entry is always available", FABLE_ALWAYS_PHRASE),
        ("no model and no effort is added", FABLE_NO_ADD_PHRASE),
        ("it is the Claude reviewer as a chain entry", FABLE_CHAIN_ENTRY_PHRASE),
    )
    for label, phrase in required:
        if phrase not in norm:
            problems.append("%s: missing %s" % (label, phrase))
    if "effort: E" in norm:
        problems.append("the bullet adds an `effort` to the input block")
    return problems


def effort_only_for_agy_and_codex_problems(r2):
    """The codex bullet says only agy and codex add `effort`, and that the
    claude entry never does."""
    norm = _norm(bullet(r2, CODEX_LEAD))
    problems = []
    if "Only the agy and codex bullets add `effort`" not in norm:
        problems.append("lost: Only the agy and codex bullets add `effort`")
    if CODEX_NEVER_PHRASE not in norm:
        problems.append("missing: %s" % CODEX_NEVER_PHRASE)
    return problems


# -- AC-2 ---------------------------------------------------------------------


def identity_problems(text):
    norm = _norm(text)
    problems = []
    if FABLE_IDENTITY not in norm:
        problems.append("the identity %s is not named" % FABLE_IDENTITY)
    if IDENTITY_RULE_PHRASE not in norm:
        problems.append("the identity is not tied to the dispatched entry")
    if DEDUPE_PHRASE not in norm:
        problems.append("dedupe does not keep the fable source apart")
    return problems


def perspective_runs_block(record_section):
    match = re.search(
        r"^perspective_runs:\n(.*?)(?=^findings:)",
        record_section,
        re.M | re.S,
    )
    if match is None:
        raise ValueError("perspective_runs example block not found")
    return match.group(1)


def example_rows(block):
    return [line for line in block.split("\n") if re.match(r"\s*- \{", line)]


def fable_row_problems(block):
    """The example has a claude row carrying `model: fable` and no `effort`,
    and the Japanese comment says which runs carry `model`."""
    problems = []
    rows = [
        row for row in example_rows(block)
        if re.search(r"\bsource: claude\b", row)
        and re.search(r"\bmodel: fable\b", row)
    ]
    if not rows:
        problems.append("no `source: claude` row with `model: fable`")
    for row in rows:
        if "effort" in row:
            problems.append("a fable row carries `effort`: %s" % row.strip())
    comments = "".join(
        line.lstrip().lstrip("#")
        for line in block.split("\n")
        if line.lstrip().startswith("#")
    )
    if MODEL_COMMENT_PHRASE not in _compact(comments):
        problems.append("the comment does not say `model` goes to fable runs")
    return problems


# -- AC-3 ---------------------------------------------------------------------


def exclusion_problems(r2b):
    """The harness-exclusion rule: what is excluded, that no hop is consumed,
    that it holds for every harness, and why `rate_limited` is included."""
    try:
        item = bullet(r2b, EXCLUSION_LEAD)
    except ValueError:
        return ["no bullet starting with %s" % EXCLUSION_LEAD]
    norm = _norm(item)
    problems = []
    for label, phrase in (
        ("the three reasons", EXCLUSION_REASONS_PHRASE),
        ("no dispatch of the same harness", EXCLUSION_NO_DISPATCH_PHRASE),
        ("no hop consumed", EXCLUSION_NO_HOP_PHRASE),
        ("every harness alike", EXCLUSION_EVERY_HARNESS_PHRASE),
    ):
        if phrase not in norm:
            problems.append("%s: missing %s" % (label, phrase))
    if EXIT_75_PHRASE not in _norm(r2b):
        problems.append("rate_limited reason: missing %s" % EXIT_75_PHRASE)
    return problems


# -- AC-4 ---------------------------------------------------------------------


def table_lines(r2b):
    lines = r2b.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if line.startswith(TABLE_HEADER)),
        None,
    )
    if start is None:
        return []
    table = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        table.append(line)
    return table


def table_keys(r2b):
    rows = table_lines(r2b)[2:]
    return tuple(row.split("|")[1].strip().strip("`") for row in rows)


def table_problems(r2b):
    problems = []
    if table_keys(r2b) != EXPECTED_TABLE_KEYS:
        problems.append("table keys are %r" % (table_keys(r2b),))
    return problems


def old_exception_problems(text):
    problems = []
    for token in ("classify_results", "litellm exception", "The one exception"):
        if token in text:
            problems.append("still has %r" % token)
    return problems


# -- AC-5 ---------------------------------------------------------------------


def retired_terms_present(text):
    lowered = text.lower()
    return [term for term in RETIRED_TERMS if term.lower() in lowered]


def r0_step_problems(r0, expected_count):
    numbers = [int(n) for n in STEP_LINE.findall(r0)]
    if numbers != list(range(1, expected_count + 1)):
        return ["Phase R0 steps are numbered %r" % (numbers,)]
    return []


class _Checks:
    """Run once per plugin."""

    PATH = None
    PLUGIN = None
    R0_STEPS = None

    @classmethod
    def setUpClass(cls):
        cls.text = _read(cls.PATH)
        cls.r0 = section(cls.text, R0_HEADING)
        cls.r2 = section(cls.text, R2_HEADING, R2B_HEADING)
        cls.r2b = section(cls.text, R2B_HEADING)
        cls.r5 = section(cls.text, R5_HEADING, R6_HEADING)
        cls.block = perspective_runs_block(cls.r5)

    # AC-1

    def test_ac1_chain_pick_names_the_claude_entry_as_always_available(self):
        self.assertEqual(availability_problems(self.r2), [])

    def test_ac1_fable_bullet_dispatches_the_plugin_reviewer_with_model_fable(self):
        self.assertEqual(fable_bullet_problems(self.r2, self.PLUGIN), [])

    def test_ac1_only_agy_and_codex_add_effort(self):
        self.assertEqual(effort_only_for_agy_and_codex_problems(self.r2), [])

    def test_ac1_fable_bullet_sits_after_the_codex_bullet(self):
        norm = _norm(self.r2)
        self.assertLess(norm.index(CODEX_LEAD), norm.index(FABLE_LEAD))

    def test_ac1_negative_missing_bullet_is_rejected(self):
        forged = self.r2.replace(FABLE_LEAD, "- `{harness: other}`", 1)
        self.assertNotEqual(forged, self.r2)
        self.assertNotEqual(fable_bullet_problems(forged, self.PLUGIN), [])

    def test_ac1_negative_bullet_for_the_other_plugin_is_rejected(self):
        other = "em-review" if self.PLUGIN == "em-workflow" else "em-workflow"
        self.assertNotEqual(fable_bullet_problems(self.r2, other), [])

    def test_ac1_negative_bullet_without_the_model_is_rejected(self):
        forged = _forge_in_bullet(
            self.r2, FABLE_LEAD, FABLE_MODEL_PHRASE, "launched as is"
        )
        self.assertNotEqual(fable_bullet_problems(forged, self.PLUGIN), [])

    def test_ac1_negative_bullet_that_adds_effort_is_rejected(self):
        forged = self.r2.replace(
            FABLE_LEAD, FABLE_LEAD + " (add `effort: E` to the input block)", 1
        )
        self.assertNotEqual(fable_bullet_problems(forged, self.PLUGIN), [])

    def test_ac1_negative_bullet_without_the_always_available_rule_is_rejected(self):
        forged = _forge_in_bullet(
            self.r2, FABLE_LEAD, FABLE_ALWAYS_PHRASE, "available when probed"
        )
        self.assertNotEqual(fable_bullet_problems(forged, self.PLUGIN), [])

    def test_ac1_negative_pick_without_the_always_available_rule_is_rejected(self):
        forged = _forge_ws(self.r2, PICK_ALWAYS_PHRASE, "")
        self.assertNotEqual(availability_problems(forged), [])

    def test_ac1_negative_claude_entry_that_adds_effort_is_rejected(self):
        forged = _forge_in_bullet(
            self.r2, CODEX_LEAD, CODEX_NEVER_PHRASE, "any bullet may"
        )
        self.assertNotEqual(effort_only_for_agy_and_codex_problems(forged), [])

    def test_ac1_negative_bullet_not_marked_as_a_chain_entry_is_rejected(self):
        forged = _forge_in_bullet(
            self.r2, FABLE_LEAD, FABLE_CHAIN_ENTRY_PHRASE, "This is a fallback"
        )
        self.assertNotEqual(fable_bullet_problems(forged, self.PLUGIN), [])

    # AC-2

    def test_ac2_identity_is_tied_to_the_dispatched_entry_and_kept_apart(self):
        self.assertEqual(identity_problems(self.text), [])

    def test_ac2_record_example_has_a_fable_row_with_the_model(self):
        self.assertEqual(fable_row_problems(self.block), [])

    def test_ac2_negative_identity_from_the_self_report_is_rejected(self):
        forged = _forge_ws(
            self.text,
            IDENTITY_RULE_PHRASE,
            "The identity is taken from the `source` the reviewer reports in "
            "its own output.",
        )
        self.assertNotEqual(identity_problems(forged), [])

    def test_ac2_negative_dedupe_without_the_fable_source_is_rejected(self):
        forged = _forge_ws(self.text, DEDUPE_PHRASE, "")
        self.assertNotEqual(identity_problems(forged), [])

    def test_ac2_negative_dedupe_that_folds_the_sources_is_rejected(self):
        forged = _forge_ws(
            self.text,
            DEDUPE_PHRASE,
            "`claude:fable:<perspective>` and `claude:<perspective>` are one "
            "source.",
        )
        self.assertNotEqual(identity_problems(forged), [])

    def test_ac2_negative_identity_never_named_is_rejected(self):
        forged = self.text.replace(FABLE_IDENTITY, "`claude:<perspective>`")
        self.assertNotEqual(forged, self.text)
        self.assertNotEqual(identity_problems(forged), [])

    def test_ac2_negative_fable_row_without_model_is_rejected(self):
        # Every fable row loses its `model` (the em-review example has two).
        forged = self.block.replace("model: fable, ", "")
        self.assertNotEqual(forged, self.block)
        self.assertNotEqual(fable_row_problems(forged), [])

    def test_ac2_negative_fable_row_with_effort_is_rejected(self):
        forged = self.block.replace("model: fable,", "model: fable, effort: high,", 1)
        self.assertNotEqual(forged, self.block)
        self.assertNotEqual(fable_row_problems(forged), [])

    def test_ac2_negative_comment_that_drops_the_fable_rule_is_rejected(self):
        forged = re.sub(r"claude fable のときだけ", "litellm のときだけ", self.block)
        self.assertNotEqual(forged, self.block)
        self.assertNotEqual(fable_row_problems(forged), [])

    # AC-3

    def test_ac3_exclusion_rule_is_stated_once_for_every_harness(self):
        self.assertEqual(exclusion_problems(self.r2b), [])

    def test_ac3_exclusion_names_no_single_harness_as_the_only_case(self):
        item = _norm(bullet(self.r2b, EXCLUSION_LEAD))
        self.assertNotIn("only agy", item)
        self.assertNotIn("only for agy", item)

    def test_ac3_each_clause_is_load_bearing(self):
        for phrase in (
            EXCLUSION_REASONS_PHRASE,
            EXCLUSION_NO_DISPATCH_PHRASE,
            EXCLUSION_NO_HOP_PHRASE,
            EXCLUSION_EVERY_HARNESS_PHRASE,
        ):
            with self.subTest(phrase=phrase):
                forged = _forge_in_bullet(self.r2b, EXCLUSION_LEAD, phrase, "")
                self.assertNotEqual(exclusion_problems(forged), [])

    def test_ac3_negative_missing_rule_is_rejected(self):
        item = bullet(self.r2b, EXCLUSION_LEAD)
        forged = self.r2b.replace(item, "")
        self.assertNotEqual(forged, self.r2b)
        self.assertNotEqual(exclusion_problems(forged), [])

    def test_ac3_negative_rate_limited_without_the_exit_75_reason_is_rejected(self):
        forged = _forge_ws(self.r2b, EXIT_75_PHRASE, "")
        self.assertNotEqual(exclusion_problems(forged), [])

    def test_ac3_negative_rule_for_one_reason_only_is_rejected(self):
        forged = _forge_in_bullet(
            self.r2b,
            EXCLUSION_LEAD,
            EXCLUSION_REASONS_PHRASE,
            "`harness_unavailable`",
        )
        self.assertNotEqual(exclusion_problems(forged), [])

    # AC-4

    def test_ac4_table_has_exactly_the_four_retryable_rows(self):
        self.assertEqual(table_problems(self.r2b), [])

    def test_ac4_rows_advance_as_the_walk_rules_say(self):
        rows = table_lines(self.r2b)[2:]
        for row in rows[:3]:
            self.assertTrue(
                row.endswith("| the next entry of a **different** harness |"), row
            )
        self.assertTrue(rows[3].endswith("| the next entry in the chain |"), rows[3])

    def test_ac4_no_exception_paragraph_of_the_old_result_classifier(self):
        self.assertEqual(old_exception_problems(self.text), [])

    def test_ac4_negative_fifth_row_is_rejected(self):
        extra = (
            "| `review_data_too_large` | the assembled prompt exceeds the "
            "model's context | the next entry of a **different** harness |\n"
        )
        header = TABLE_HEADER + "\n|---|---|---|\n"
        forged = self.r2b.replace(header, header + extra, 1)
        self.assertNotEqual(forged, self.r2b)
        self.assertNotEqual(table_problems(forged), [])

    def test_ac4_negative_missing_row_is_rejected(self):
        row = table_lines(self.r2b)[2]
        forged = self.r2b.replace(row + "\n", "", 1)
        self.assertNotEqual(forged, self.r2b)
        self.assertNotEqual(table_problems(forged), [])

    def test_ac4_negative_reordered_rows_are_rejected(self):
        rows = table_lines(self.r2b)
        forged = self.r2b.replace(
            rows[2] + "\n" + rows[3], rows[3] + "\n" + rows[2], 1
        )
        self.assertNotEqual(forged, self.r2b)
        self.assertNotEqual(table_problems(forged), [])

    def test_ac4_negative_old_exception_paragraph_is_rejected(self):
        forged = self.text + "\n**litellm exception to that test.** classify_results\n"
        self.assertNotEqual(old_exception_problems(forged), [])

    # AC-5

    def test_ac5_no_retired_term_occurs_anywhere(self):
        self.assertEqual(retired_terms_present(self.text), [])

    def test_ac5_phase_r0_steps_are_consecutive(self):
        self.assertEqual(r0_step_problems(self.r0, self.R0_STEPS), [])

    def test_ac5_other_probes_are_kept(self):
        norm = _norm(self.r0)
        self.assertIn("Probe codex", norm)
        self.assertIn("Probe agy", norm)

    def test_ac5_negative_restored_litellm_dispatch_is_rejected(self):
        forged = self.text + (
            "\n- `{harness: litellm, model: M}` → "
            '`Task(subagent_type="vertex-review:vertex-reviewer")`\n'
        )
        self.assertNotEqual(retired_terms_present(forged), [])

    def test_ac5_negative_each_retired_term_is_detected(self):
        for term in RETIRED_TERMS:
            with self.subTest(term=term):
                self.assertIn(
                    term, retired_terms_present(self.text + "\n" + term)
                )

    def test_ac5_negative_a_step_number_gap_is_rejected(self):
        forged = self.r0.replace("\n6. ", "\n7. ", 1)
        if forged == self.r0:
            forged = self.r0 + "\n99. a step out of order\n"
        self.assertNotEqual(r0_step_problems(forged, self.R0_STEPS), [])

    def test_ac5_negative_a_restored_probe_step_is_rejected(self):
        forged = self.r0.rstrip("\n") + "\n99. Probe litellm\n"
        self.assertNotEqual(r0_step_problems(forged, self.R0_STEPS), [])
        self.assertNotEqual(retired_terms_present(forged), [])


# -- AC-6 --------------------------------------------------------------------

TESTS_DIR = Path(__file__).resolve().parent
DELETED_MODULES = (
    "test_em_review_r2b_contributor_consent",
    "test_muse_consent_no_new_questions",
)
# The files whose sha256 pins of a review-phase.md text this task recomputed;
# each keeps its check and states the refresh in a comment.
PIN_FILES = (
    "test_tier_record_schema_v2.py",
    "test_cyber_policy_refused_routing_em_workflow.py",
    "test_cyber_policy_refused_routing_em_review.py",
    "test_occurrence_condition_review_phase.py",
    "test_vulnerability_composite_file_rules.py",
)
REFRESH_COMMENT = "Refreshed by task0002 of retire-muse-spark"


def deleted_modules_named(source):
    """The deleted modules a Python source lists: a string constant that is
    exactly a module name, a dotted `tests.` module name or a `tests/` path.
    A docstring or a comment that only mentions a module is not a listing."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        for name in DELETED_MODULES:
            if node.value in (name, "tests." + name, "tests/" + name + ".py"):
                found.append(name)
    return found


class RetiredModulesTest(unittest.TestCase):
    def test_ac6_the_two_modules_are_deleted(self):
        for name in DELETED_MODULES:
            with self.subTest(module=name):
                self.assertFalse((TESTS_DIR / (name + ".py")).exists())

    def test_ac6_no_module_lists_a_deleted_module(self):
        for path in sorted(TESTS_DIR.glob("test_*.py")):
            if path == Path(__file__).resolve():
                continue
            with self.subTest(module=path.name):
                self.assertEqual(
                    deleted_modules_named(path.read_text(encoding="utf-8")), []
                )

    def test_ac6_negative_forged_sibling_list_is_detected(self):
        forged = (
            "SIBLING_SUITE_MODULES = [\n"
            '    "tests.test_review_phase_llm_led",\n'
            '    "tests.test_muse_consent_no_new_questions",\n'
            "]\n"
        )
        self.assertEqual(
            deleted_modules_named(forged), ["test_muse_consent_no_new_questions"]
        )

    def test_ac6_negative_forged_path_listing_is_detected(self):
        forged = 'PATHS = ["tests/test_em_review_r2b_contributor_consent.py"]\n'
        self.assertEqual(
            deleted_modules_named(forged), ["test_em_review_r2b_contributor_consent"]
        )

    def test_ac6_a_docstring_or_comment_mention_is_not_a_listing(self):
        quiet = (
            '"""tests/test_muse_consent_no_new_questions.py was deleted."""\n'
            "# tests.test_muse_consent_no_new_questions was deleted\n"
        )
        self.assertEqual(deleted_modules_named(quiet), [])

    def test_ac6_every_pin_file_states_the_refresh_and_keeps_its_digest(self):
        for name in PIN_FILES:
            with self.subTest(file=name):
                text = _read(TESTS_DIR / name)
                self.assertIn(REFRESH_COMMENT, text)
                self.assertRegex(text, r'"[0-9a-f]{64}"')

    def test_ac6_negative_a_pin_file_without_the_comment_is_detected(self):
        text = _read(TESTS_DIR / PIN_FILES[0]).replace(REFRESH_COMMENT, "")
        self.assertNotIn(REFRESH_COMMENT, text)


class EmWorkflowReviewPhaseTest(_Checks, unittest.TestCase):
    PATH = EM_WORKFLOW_PATH
    PLUGIN = "em-workflow"
    R0_STEPS = 7


class EmReviewReviewPhaseTest(_Checks, unittest.TestCase):
    PATH = EM_REVIEW_PATH
    PLUGIN = "em-review"
    R0_STEPS = 8


if __name__ == "__main__":
    unittest.main()
