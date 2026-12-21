"""Document tests for task0002 (cd-prefix-canonical-path-only): the producer
and the consumer procedures of the canonical worktree path.

The orchestrator hands each implementer a `worktree_path` that is the strict
realpath of `$WT_ROOT/{T}` and derives `tests_yaml_path` from that value. The
implementer's procedures say that the cd target is `worktree_path` exactly as
supplied and that it is assumed to be a canonical absolute path. The path
conditions themselves are stated once, in the Verbatim execution rule of
`references/command-execution-protocol.md`; the documents checked here cite
that rule and do not restate it.

Covers this task's Acceptance Criteria
(feature-docs/cd-prefix-canonical-path-only/tasks/task0002.md):

- AC-1 (FR8; TS10): Step I.2.a of `em-workflow/references/implement-phase.md`
  canonicalizes `$WT_ROOT/{T}` with a strict realpath once the task's
  worktree exists (newly created or reused under the Resume guard), passes
  that value as the worktree_path, gives no fallback to the unresolved
  string, and places the step with the worktree creation and the Resume
  guard, before the approval-gate paragraph.
- AC-2 (FR8; TS10): the `worktree_path:` placeholder of the assignment
  payload names the canonical value; the `tests_yaml_path:` placeholder and
  the `tests_yaml_path` paragraph derive the record path from the canonical
  worktree_path, not from `$WT_ROOT/{T}`.
- AC-3 (FR7; TS12): `em-workflow/agents/implementer.md` (the Inputs section
  and Step 3) and `em-workflow/skills/worktree-task-workflow/SKILL.md` (the
  command execution gate) each state that the cd target is the supplied
  worktree_path, used as is, and that it is assumed to be a canonical
  absolute path.
- AC-4 (FR7, FR8, NFR1; TS14): the changed places cite the Verbatim
  execution rule and do not restate the path conditions; this module imports
  only the standard library. The existing document tests and the full suite
  are run as the suite itself.

Method: slice by heading, normalize whitespace, assert the presence or
absence of stable phrases, never a line number. Every check is a function
from a document text to a list of problems. The live document must yield
none; each forged text, and the verbatim pre-change payload sample, must
yield the problem the check exists to catch.

Later change (set-aside-launch-prompt-scripts/task0004; IMPLEMENTATION.md
SC-7, Decisions D2 and D3): the canonicalization step, the Control-character
check and the payload block left Step I.2.a; `build-launch-prompt.py` builds
the canonical `worktree_path`, runs the control-character check and prints the
prompt, and Step I.2.a holds one `**Launch prompt**` paragraph that runs it for
every selected task and hands each output over as printed. The producer-side
pins of AC-1, AC-2 and of the control-character stop therefore pin that
paragraph, each paired with a negative proof that fails on the verbatim
pre-change excerpt (captured from the base revision and read by file path from
`tests/test_launch_prompt_script_docs.py`); the pins of the removed sentences,
the rejected set of control characters and the payload placeholders are gone
(the script's own tests hold the behaviours). The consumer-side checks (AC-3,
AC-4: the implementer agent, the worktree-task-workflow skill and the gate)
are unchanged, as is the check that other uses of the task worktree path are
kept.

Later change (set-aside-launch-prompt-scripts/task0003): the set-aside of the
task worktree is the set-aside script's, so the check that other uses of the
task worktree path are kept expects the script's call line in Step I.2.a and no
longer a `git worktree move` span of the set-aside paragraph; the verbatim
pre-change span is the negative proof (PRE_CHANGE_SET_ASIDE_MOVE_SPAN).
"""

import ast
import importlib.util
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
IMPLEMENT_PHASE_PATH = REPO_ROOT / "em-workflow" / "references" / "implement-phase.md"
IMPLEMENTER_PATH = REPO_ROOT / "em-workflow" / "agents" / "implementer.md"
SKILL_PATH = REPO_ROOT / "em-workflow" / "skills" / "worktree-task-workflow" / "SKILL.md"

I2A_NAME = "I.2.a: Launch phase"
INPUTS_NAME = "Inputs (from your invocation prompt)"
STEP_3_NAME = "Step 3: Verify the worktree"
GATE_NAME = "Command execution gate"

PROTOCOL_CITATION = "references/command-execution-protocol.md"
RULE_NAME = "Verbatim execution rule"

# Anchors that bound the producer step inside Step I.2.a.
RESUME_GUARD_LAST_ITEM = "- Clean re-attempt (fresh implementer"
GATE_PARAGRAPH_OPENING = "Before launching, verify every `project_commands`"
LAUNCH_LOOP_OPENING = "Launch each selected task as a BACKGROUND"

PAYLOAD_HEADER = "# Task assignment"
TESTS_YAML_PARAGRAPH_OPENING = "`tests_yaml_path` points INSIDE the task's own worktree"

# The verbatim pre-change region of Step I.2.a (base revision): the Canonical
# worktree path, Control-character check and Plan-path check paragraphs, and the
# payload block with the format paragraphs that followed it. Read by file path
# from the module that owns them, so there is one copy of the excerpts.
LAUNCH_PROMPT_TEST_PATH = Path(__file__).with_name("test_launch_prompt_script_docs.py")


def _load_pre_change_excerpts():
    spec = importlib.util.spec_from_file_location(
        "_launch_prompt_pre_change_excerpts", LAUNCH_PROMPT_TEST_PATH
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PRE_CHANGE_CHECKS, module.PRE_CHANGE_PAYLOAD_AND_FORMAT_PARAGRAPHS


PRE_CHANGE_CHECKS, PRE_CHANGE_PAYLOAD_AND_FORMAT = _load_pre_change_excerpts()

# The move span the set-aside paragraph spelled at the base revision of
# set-aside-launch-prompt-scripts/task0003 (verbatim), before the set-aside
# script took it over.
PRE_CHANGE_SET_ASIDE_MOVE_SPAN = (
    "Third, only when the worktree source is\n"
    "present, move the worktree with\n"
    '`git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"`.'
)

LAUNCH_LABEL = "**Launch prompt**"

# Wording of the path-condition statement. A sentence that carries several of
# these markers restates the conditions instead of citing the rule.
CONDITION_MARKERS = (
    "strictly below",
    "existing directory",
    "realpath",
    "`..`",
    "empty component",
    "link component",
    "symbolic link",
)
RESTATEMENT_THRESHOLD = 3

# The Launch prompt paragraph of Step I.2.a (FR8): it runs the script for every
# selected task once its worktree exists, names the script's two rejections,
# stops the phase on any rejection and hands each output over as printed.
LAUNCH_WORKTREE_PHRASE = (
    "has its worktree, whether it was just created or reused under the Resume "
    "guard above"
)
LAUNCH_EVERY_TASK_PHRASE = (
    "run this one line for every selected task, not only the first or the "
    "current one"
)
LAUNCH_HAND_OVER_PHRASES = (
    "each task's script output is passed as that task's implementer prompt "
    "exactly as printed",
    "nothing is added, removed, re-escaped or rebuilt by hand",
)
LAUNCH_CHECK_NAME_PHRASES = (
    "control-character rejection is the Control-character check",
    "plan-path rejection is the Plan-path check",
)
LAUNCH_STOP_PHRASES = (
    "report the IDs of the rejected tasks",
    "launch no implementer for any selected task (clean ones included)",
    "nothing is stripped, repaired or replaced",
    "no prompt is built by hand",
)

# Terminal handling of the rejection stop: the terminal handling of Step I.2.c's
# abort phase, through its `abort` op with `--failed-kind decision` added, the
# one committed write that sets the `implement` step to `failed` with
# `failed_kind` valued `decision`.
LAUNCH_TERMINAL_SOURCE_PHRASE = "Step I.2.c's abort phase"
LAUNCH_TERMINAL_STATUS_PHRASE = "the `implement` step's `status` to `failed`"
LAUNCH_TERMINAL_KIND_PHRASE = "`failed_kind` valued `decision`"
LAUNCH_TERMINAL_COMMIT_PHRASE = "commits exactly that write"
LAUNCH_TERMINAL_INVOCATION_PHRASE = (
    "`python3 {transition_script} --op abort --feature {feature} "
    "--project-root {project_root} --failed-kind decision`"
)
LAUNCH_TERMINAL_ELEMENTS = (
    ("the abort phase as the source", LAUNCH_TERMINAL_SOURCE_PHRASE),
    ("the implement step set to failed", LAUNCH_TERMINAL_STATUS_PHRASE),
    ("failed_kind paired with decision", LAUNCH_TERMINAL_KIND_PHRASE),
    ("the op's committed write", LAUNCH_TERMINAL_COMMIT_PHRASE),
    ("the abort op invocation with decision", LAUNCH_TERMINAL_INVOCATION_PHRASE),
)
LAUNCH_KIND_UNCONDITIONAL_PHRASE = "`failed_kind` is `decision` unconditionally"
LAUNCH_NO_EXTRA_WRITES_PHRASE = (
    "no `create-plan` `needs_update`, no task status or notes write and no "
    "worktree or branch cleanup"
)
LAUNCH_NO_WAIT_PHRASE = (
    "without waiting for the tasks launched by an earlier refill"
)
LAUNCH_STOP_CONDITION_PHRASE = "develop's stop condition 3"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_BULLET_START = re.compile(r"^\s*(?:[-*]|\d+\.)\s")


# --- Text helpers ------------------------------------------------------------


def _normalize_ws(text):
    """Collapse whitespace runs (including line-wrap newlines) to one space."""
    return re.sub(r"\s+", " ", text).strip()


def section_text(text, name, source="document"):
    """The section whose heading text is `name` (optionally followed by more
    words): from the line after its heading up to (not including) the next
    heading of the same or a higher level, or end of file. Headings inside
    fenced code blocks are ignored. Raises AssertionError when the heading is
    absent, so a renamed heading fails loudly instead of letting an absence
    check pass over an empty string."""
    lines = text.splitlines()
    in_fence = False
    start = None
    level = None
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING.match(line)
        if not match:
            continue
        depth = len(match.group(1))
        heading = match.group(2)
        if start is None:
            if heading == name or heading.startswith(name + " "):
                start = i + 1
                level = depth
            continue
        if depth <= level:
            return "\n".join(lines[start:i])
    if start is None:
        raise AssertionError(f"heading not found in {source}: {name}")
    return "\n".join(lines[start:])


def raw_paragraphs(text):
    """Blank-line separated paragraphs of `text`, newlines kept."""
    return [p for p in re.split(r"\n[ \t]*\n", text) if p.strip()]


def blocks(text):
    """Paragraph / list-item blocks: a blank line or a bullet start begins a
    new block. Each block is whitespace-normalized."""
    out = []
    current = []

    def flush():
        if current:
            out.append(_normalize_ws(" ".join(current)))
            current.clear()

    for line in text.splitlines():
        if not line.strip():
            flush()
            continue
        if _BULLET_START.match(line):
            flush()
        current.append(line)
    flush()
    return out


def sentences_of_block(block):
    return [s for s in re.split(r"(?<=\.)\s+", block) if s]


def sentences(text):
    out = []
    for block in blocks(text):
        out.extend(sentences_of_block(block))
    return out


def sentences_with(text, *terms):
    """The sentences of `text` that contain every term (case-sensitive)."""
    return [s for s in sentences(text) if all(t in s for t in terms)]


def blocks_with(text, *terms):
    """The blocks of `text` that contain every term (case-sensitive)."""
    return [b for b in blocks(text) if all(t in b for t in terms)]


def without_sentences(text, *terms):
    """`text` with every sentence that contains all of `terms` removed."""
    kept = [s for s in sentences(text) if not all(t in s for t in terms)]
    return "\n\n".join(kept)


def fenced_blocks(text):
    """The bodies of the fenced code blocks of `text`, as lists of lines."""
    out = []
    current = None
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            if current is None:
                current = []
            else:
                out.append(current)
                current = None
            continue
        if current is not None:
            current.append(line)
    return out


def payload_lines(text):
    """The lines of the one fenced block that starts with the payload header,
    or None when there is not exactly one."""
    found = [b for b in fenced_blocks(text) if b and b[0].strip() == PAYLOAD_HEADER]
    return found[0] if len(found) == 1 else None


# --- Documents ---------------------------------------------------------------


def _read(path):
    return path.read_text(encoding="utf-8")


def i2a_section():
    return section_text(_read(IMPLEMENT_PHASE_PATH), I2A_NAME, "implement-phase.md")


def inputs_section():
    return section_text(_read(IMPLEMENTER_PATH), INPUTS_NAME, "implementer.md")


def step3_section():
    return section_text(_read(IMPLEMENTER_PATH), STEP_3_NAME, "implementer.md")


def gate_section():
    return section_text(_read(SKILL_PATH), GATE_NAME, "SKILL.md")


# --- Checks (text -> list of problems) ----------------------------------------


def _launch_prompt_blocks(section):
    """The raw paragraphs of SECTION that open with the Launch prompt label."""
    return [
        p for p in raw_paragraphs(section) if _normalize_ws(p).startswith(LAUNCH_LABEL)
    ]


def _one_launch_prompt(section):
    """The one Launch prompt paragraph, whitespace-normalized, or None."""
    found = _launch_prompt_blocks(section)
    return _normalize_ws(found[0]) if len(found) == 1 else None


def _missing_in_launch_prompt(section, phrases):
    """One problem per phrase the Launch prompt paragraph lacks; one problem
    when there is not exactly one paragraph."""
    paragraph = _one_launch_prompt(section)
    if paragraph is None:
        return [
            "expected exactly one Launch prompt paragraph, found "
            f"{len(_launch_prompt_blocks(section))}"
        ]
    return [
        f"the Launch prompt paragraph lacks: {phrase}"
        for phrase in phrases
        if phrase not in paragraph
    ]


def check_producer_statement(section):
    """AC-1: the producer step. The Launch prompt paragraph runs the script once
    every selected task has its worktree (created, or reused under the Resume
    guard), hands each output over as printed, and sits with the worktree
    creation and the Resume guard, before the approval gate."""
    problems = _missing_in_launch_prompt(
        section,
        (LAUNCH_WORKTREE_PHRASE,) + LAUNCH_HAND_OVER_PHRASES,
    )
    return problems + _check_producer_placement(section)


def _check_producer_placement(section):
    """The paragraph sits after the Resume guard items and before the
    approval-gate paragraph and the launch-loop paragraph."""
    problems = []
    all_blocks = blocks(section)

    def index_of(opening):
        hits = [i for i, b in enumerate(all_blocks) if b.startswith(opening)]
        return hits[0] if len(hits) == 1 else None

    resume_end = index_of(RESUME_GUARD_LAST_ITEM)
    step = index_of(LAUNCH_LABEL)
    gate = index_of(GATE_PARAGRAPH_OPENING)
    launch = index_of(LAUNCH_LOOP_OPENING)
    for label, idx in (
        ("the last Resume guard item", resume_end),
        ("the Launch prompt paragraph", step),
        ("the approval-gate paragraph", gate),
        ("the launch-loop paragraph", launch),
    ):
        if idx is None:
            problems.append(f"cannot locate {label} in Step I.2.a")
    if problems:
        return problems
    if not resume_end < step < gate < launch:
        problems.append(
            "the Launch prompt paragraph is not between the Resume guard items "
            "and the approval-gate paragraph"
        )
    return problems


def check_producer_prose_removed(section):
    """AC-1, AC-2: the canonicalization sentence, the payload block, the
    `tests_yaml_path` derivation paragraph and every spelling of the payload
    path derivation are gone from Step I.2.a: the script owns them."""
    flat = _normalize_ws(section)
    problems = [
        f"Step I.2.a still holds: {phrase}"
        for phrase in (
            "**Canonical worktree path**",
            "strict realpath",
            TESTS_YAML_PARAGRAPH_OPENING,
            "$WT_ROOT/{T}/test-docs",
        )
        if phrase in flat
    ]
    if payload_lines(section) is not None:
        problems.append("Step I.2.a still holds the assignment payload block")
    return problems


def check_inputs_statement(section):
    """AC-3: the Inputs section of implementer.md."""
    hits = sentences_with(
        section,
        "`worktree_path`",
        "assume",
        "canonical absolute path",
        "exactly as supplied",
    )
    if len(hits) != 1:
        return [
            "expected exactly one sentence that says worktree_path is assumed "
            f"to be a canonical absolute path and used exactly as supplied, found {len(hits)}"
        ]
    return []


def check_cd_target_statement(section):
    """AC-3: Step 3 of implementer.md and the command execution gate of
    SKILL.md."""
    problems = []
    target = sentences_with(
        section,
        "cd target",
        "`worktree_path`",
        "exactly as supplied",
        "rewrite",
        "normalize",
        "resolve",
    )
    if len(target) != 1:
        problems.append(
            "expected exactly one sentence that says the cd target is "
            "`worktree_path` exactly as supplied, not rewritten, normalized "
            f"or resolved, found {len(target)}"
        )
    assumed = sentences_with(
        section, "Assume", "`worktree_path`", "canonical absolute path"
    )
    if len(assumed) != 1:
        problems.append(
            "expected exactly one sentence that assumes worktree_path is a "
            f"canonical absolute path, found {len(assumed)}"
        )
    return problems


def check_cites_rule(section, *statement_terms):
    """AC-4: the block that holds the statement cites the Verbatim execution
    rule of the protocol document."""
    holders = blocks_with(
        section, *statement_terms, RULE_NAME, PROTOCOL_CITATION
    )
    if len(holders) < 1:
        return [
            "no block holds the statement together with a citation of the "
            f"{RULE_NAME} of {PROTOCOL_CITATION}"
        ]
    return []


def find_condition_restatements(text):
    """AC-4: sentences that carry several markers of the path-condition
    wording."""
    return [
        s
        for s in sentences(text)
        if sum(1 for marker in CONDITION_MARKERS if marker in s)
        >= RESTATEMENT_THRESHOLD
    ]


def check_control_char_scope(section):
    """The script runs for every selected task and its control-character
    rejection is named the Control-character check."""
    return _missing_in_launch_prompt(
        section, (LAUNCH_EVERY_TASK_PHRASE, LAUNCH_CHECK_NAME_PHRASES[0])
    )


def check_plan_path_name(section):
    return _missing_in_launch_prompt(section, (LAUNCH_CHECK_NAME_PHRASES[1],))


def check_control_char_stop(section):
    """A rejection reports the rejected task IDs, launches no implementer for
    any selected task and repairs, strips and builds nothing."""
    return _missing_in_launch_prompt(section, LAUNCH_STOP_PHRASES)


def check_control_char_placement(section):
    """The paragraph sits after the Resume guard items and before the
    approval-gate paragraph and the launch-loop paragraph."""
    return _check_producer_placement(section)


def check_control_char_terminal_handling(section):
    """The paragraph takes the terminal handling of Step I.2.c's abort phase:
    it names the abort phase as the source, sets the `implement` step's
    `status` to `failed`, pairs `failed_kind` with the `decision` value, runs
    the `abort` op with `--failed-kind decision` and commits that write. One
    problem per missing element."""
    paragraph = _one_launch_prompt(section)
    if paragraph is None:
        return [
            "expected exactly one Launch prompt paragraph, found "
            f"{len(_launch_prompt_blocks(section))}"
        ]
    return [
        f"the Launch prompt paragraph lacks {label}: {phrase}"
        for label, phrase in LAUNCH_TERMINAL_ELEMENTS
        if phrase not in paragraph
    ]


# --- Forged texts ---------------------------------------------------------------


FORGED_RESTATEMENT = (
    "The worktree_path must be an existing directory strictly below the area, "
    "with no `..` component, and equal to its realpath."
)
FORGED_RESTATEMENT_PLAN_EXAMPLE = (
    "The path is strictly below the area, resolved by realpath, and an existing "
    "directory."
)


def _remove_paragraph_with(section, *terms):
    kept = [p for p in raw_paragraphs(section) if not all(t in _normalize_ws(p) for t in terms)]
    forged = "\n\n".join(kept)
    assert forged != section, f"no paragraph with {terms} to remove"
    return forged


def _move_paragraph_before(section, move_terms, before_opening):
    paragraphs = raw_paragraphs(section)
    moving = [p for p in paragraphs if all(t in _normalize_ws(p) for t in move_terms)]
    assert len(moving) == 1, moving
    rest = [p for p in paragraphs if p is not moving[0]]
    at = [i for i, p in enumerate(rest) if _normalize_ws(p).startswith(before_opening)]
    assert len(at) == 1, at
    # Insert after the paragraph that opens with `before_opening`.
    rest.insert(at[0] + 1, moving[0])
    return "\n\n".join(rest)


def _replace_phrase(text, old, new):
    """`text` with `old` replaced by `new`, whatever line wrap sits between
    the words of `old`. Fails loudly when `old` is absent, so a replacement
    that matches nothing cannot make a forged-copy test pass vacuously."""
    pattern = r"\s+".join(re.escape(word) for word in old.split())
    forged, count = re.subn(pattern, lambda _match: new, text)
    assert count >= 1, f"no text matching {old!r} to replace"
    return forged


# --- Tests -------------------------------------------------------------------------


class TestSectionLocation(unittest.TestCase):
    """The sections are found by heading and are not empty."""

    def test_every_section_is_found_and_nonempty(self):
        for name, getter in (
            (I2A_NAME, i2a_section),
            (INPUTS_NAME, inputs_section),
            (STEP_3_NAME, step3_section),
            (GATE_NAME, gate_section),
        ):
            with self.subTest(section=name):
                self.assertTrue(getter().strip())

    def test_section_text_raises_for_a_missing_heading(self):
        with self.assertRaises(AssertionError):
            section_text("## A\n\nx\n", "Missing")

    def test_section_text_ends_at_the_next_heading_of_the_same_level(self):
        text = "## A\n\nbody a\n\n### A sub\n\nsub\n\n## B\n\nbody b\n"
        a = section_text(text, "A")
        self.assertIn("sub", a)
        self.assertNotIn("body b", a)

    def test_neighbouring_sections_are_not_swallowed(self):
        self.assertNotIn("Wake phase", i2a_section().split("\n", 1)[0])
        self.assertNotIn("### I.2.b", i2a_section())
        self.assertNotIn("Step 4", step3_section())
        self.assertNotIn("Untrusted input", gate_section())
        self.assertNotIn("Data in the assignment prompt", inputs_section())


class TestAC1ProducerCanonicalizes(unittest.TestCase):
    """AC-1 (FR8; TS10): Step I.2.a of implement-phase.md. Re-pinned by
    set-aside-launch-prompt-scripts/task0004: the canonical worktree path is
    the script's, and Step I.2.a runs it through the `**Launch prompt**`
    paragraph."""

    def test_ac1_live_document_states_the_producer_step(self):
        self.assertEqual(check_producer_statement(i2a_section()), [])

    def test_ac1_live_document_holds_no_canonicalization_sentence_or_payload(self):
        self.assertEqual(check_producer_prose_removed(i2a_section()), [])

    def test_ac1_forged_copy_without_the_paragraph_fails(self):
        forged = _remove_paragraph_with(i2a_section(), LAUNCH_LABEL)
        self.assertNotEqual(check_producer_statement(forged), [])

    def test_ac1_pre_change_region_fails_the_producer_matcher(self):
        section = i2a_section()
        paragraph = _launch_prompt_blocks(section)[0]
        forged = section.replace(paragraph, PRE_CHANGE_CHECKS)
        self.assertNotEqual(forged, section)
        self.assertIn(
            "expected exactly one Launch prompt paragraph, found 0",
            check_producer_statement(forged),
        )

    def test_ac1_pre_change_region_fails_the_prose_removed_matcher(self):
        forged = i2a_section() + "\n\n" + PRE_CHANGE_CHECKS + "\n\n" + PRE_CHANGE_PAYLOAD_AND_FORMAT
        problems = check_producer_prose_removed(forged)
        for phrase in (
            "**Canonical worktree path**",
            "strict realpath",
            TESTS_YAML_PARAGRAPH_OPENING,
        ):
            self.assertIn(f"Step I.2.a still holds: {phrase}", problems)
        # The base payload derived the record path from the canonical value,
        # not from `$WT_ROOT/{T}`; that spelling is an extra guard.
        self.assertIn(
            "Step I.2.a still holds: $WT_ROOT/{T}/test-docs",
            check_producer_prose_removed(forged + "\n$WT_ROOT/{T}/test-docs"),
        )
        self.assertIn("Step I.2.a still holds the assignment payload block", problems)

    def test_ac1_non_vacuity_the_pre_change_excerpts_are_the_old_text(self):
        self.assertTrue(PRE_CHANGE_CHECKS.startswith("**Canonical worktree path**"))
        self.assertIn("strict realpath", PRE_CHANGE_CHECKS)
        self.assertEqual(payload_lines(PRE_CHANGE_PAYLOAD_AND_FORMAT)[0], PAYLOAD_HEADER)
        self.assertIn(TESTS_YAML_PARAGRAPH_OPENING, PRE_CHANGE_PAYLOAD_AND_FORMAT)

    def test_ac1_forged_copy_that_covers_only_a_new_worktree_fails(self):
        forged = _replace_phrase(
            i2a_section(), "or reused under the Resume guard above", "or created"
        )
        self.assertNotEqual(forged, i2a_section())
        self.assertNotEqual(check_producer_statement(forged), [])

    def test_ac1_forged_copy_without_the_value_hand_over_fails(self):
        forged = i2a_section()
        for phrase in LAUNCH_HAND_OVER_PHRASES:
            forged = _replace_phrase(forged, phrase, "an unrelated phrase")
        problems = check_producer_statement(forged)
        self.assertEqual(len(problems), len(LAUNCH_HAND_OVER_PHRASES), problems)

    def test_ac1_forged_copy_that_builds_the_path_by_hand_fails(self):
        forged = _replace_phrase(
            i2a_section(),
            "nothing is added, removed, re-escaped or rebuilt by hand",
            "the worktree path is rebuilt from `$WT_ROOT/{T}`",
        )
        self.assertNotEqual(check_producer_statement(forged), [])

    def test_ac1_forged_copy_with_the_step_after_the_approval_gate_fails(self):
        forged = _move_paragraph_before(
            i2a_section(),
            (LAUNCH_LABEL,),
            GATE_PARAGRAPH_OPENING,
        )
        self.assertNotEqual(check_producer_statement(forged), [])

    def test_ac1_other_uses_of_wt_root_t_are_kept(self):
        section = _normalize_ws(i2a_section())
        for expected in (
            '"$WT_ROOT/{T}" \\ "em-workflow/{feature}/integration"',
            # set-aside-launch-prompt-scripts/task0003: the set-aside paragraph
            # sets the worktree aside through the set-aside script's call line,
            # not through a `git worktree move` span of its own.
            "python3 {set_aside_script} --project-root {project_root} "
            "--feature {feature} --task {T}",
            "whether `em-workflow/{feature}/{T}` and/or `$WT_ROOT/{T}` already exist",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, section)

    def test_ac1_the_worktree_move_is_the_set_aside_scripts_not_the_prose(self):
        # set-aside-launch-prompt-scripts/task0003: negative proof of the
        # re-pinned check above. The base revision's set-aside paragraph spelled
        # the move with the task worktree path; the live Step I.2.a does not.
        moved = 'git worktree move "$WT_ROOT/{T}" "$WT_ROOT/retired/{T}-{n}"'
        self.assertNotIn(moved, _normalize_ws(i2a_section()))
        self.assertIn(moved, PRE_CHANGE_SET_ASIDE_MOVE_SPAN)


class TestAC2PayloadMovedToTheScript(unittest.TestCase):
    """AC-2 (FR8; TS10): the payload placeholders and the `tests_yaml_path`
    paragraph left Step I.2.a (set-aside-launch-prompt-scripts/task0004): the
    script prints `worktree_path` as the canonical value and derives
    `tests_yaml_path` from it, and Step I.2.a hands the output over as printed
    and never builds either path itself."""

    def test_ac2_live_section_holds_no_payload_block(self):
        self.assertIsNone(payload_lines(i2a_section()))

    def test_ac2_live_section_derives_no_record_path(self):
        section = _normalize_ws(i2a_section())
        self.assertNotIn("$WT_ROOT/{T}/test-docs", section)
        self.assertNotIn(TESTS_YAML_PARAGRAPH_OPENING, section)
        self.assertNotIn("tests_yaml_path:", section)
        self.assertNotIn("worktree_path:", section)

    def test_ac2_live_section_hands_the_outputs_over_as_printed(self):
        self.assertEqual(
            _missing_in_launch_prompt(i2a_section(), LAUNCH_HAND_OVER_PHRASES), []
        )

    def test_ac2_pre_change_payload_is_flagged(self):
        problems = check_producer_prose_removed(PRE_CHANGE_PAYLOAD_AND_FORMAT)
        self.assertIn("Step I.2.a still holds the assignment payload block", problems)
        self.assertIn(
            f"Step I.2.a still holds: {TESTS_YAML_PARAGRAPH_OPENING}", problems
        )

    def test_ac2_pre_change_placeholders_are_in_the_old_payload(self):
        # Non-vacuity: the base payload block carried the two placeholders the
        # old matchers pinned, so "no payload block" above is a real change.
        flat = _normalize_ws(PRE_CHANGE_PAYLOAD_AND_FORMAT)
        self.assertIn(
            "worktree_path: {canonical worktree_path: the strict realpath of "
            "$WT_ROOT/{T}}",
            flat,
        )
        self.assertIn(
            "tests_yaml_path: {canonical worktree_path}/test-docs/{feature}/"
            "{T}.tests.yaml",
            flat,
        )

    def test_ac2_forged_section_with_the_payload_block_back_is_flagged(self):
        forged = i2a_section() + "\n\n" + PRE_CHANGE_PAYLOAD_AND_FORMAT.split(
            "\n\nKeep this line order."
        )[0]
        self.assertIsNotNone(payload_lines(forged))
        self.assertIn(
            "Step I.2.a still holds the assignment payload block",
            check_producer_prose_removed(forged),
        )


class TestAC3ConsumerProcedures(unittest.TestCase):
    """AC-3 (FR7; TS12): the implementer's procedures."""

    def test_ac3_inputs_section_states_the_assumption(self):
        self.assertEqual(check_inputs_statement(inputs_section()), [])

    def test_ac3_inputs_forged_copy_without_the_statement_fails(self):
        forged = without_sentences(inputs_section(), "assume", "canonical absolute path")
        self.assertNotEqual(forged, "")
        self.assertNotEqual(check_inputs_statement(forged), [])

    def test_ac3_inputs_forged_copy_that_asks_for_resolution_fails(self):
        forged = (
            "`worktree_path` (absolute — your ONLY writable area). Resolve it "
            "with realpath before use."
        )
        self.assertNotEqual(check_inputs_statement(forged), [])

    def test_ac3_step3_states_the_cd_target_and_the_assumption(self):
        self.assertEqual(check_cd_target_statement(step3_section()), [])

    def test_ac3_step3_forged_copy_without_the_statement_fails(self):
        forged = without_sentences(step3_section(), "cd target", "`worktree_path`")
        self.assertNotEqual(check_cd_target_statement(forged), [])

    def test_ac3_step3_forged_copy_without_the_assumption_fails(self):
        forged = without_sentences(step3_section(), "Assume", "canonical absolute path")
        self.assertEqual(len(check_cd_target_statement(forged)), 1)

    def test_ac3_step3_forged_copy_that_asks_for_resolution_fails(self):
        forged = (
            "Before the cd, resolve `worktree_path` with realpath and cd into "
            "the result."
        )
        self.assertNotEqual(check_cd_target_statement(forged), [])

    def test_ac3_gate_states_the_cd_target_and_the_assumption(self):
        self.assertEqual(check_cd_target_statement(gate_section()), [])

    def test_ac3_gate_forged_copy_without_the_statement_fails(self):
        forged = without_sentences(gate_section(), "cd target", "`worktree_path`")
        self.assertNotEqual(check_cd_target_statement(forged), [])

    def test_ac3_gate_forged_copy_without_the_assumption_fails(self):
        forged = without_sentences(gate_section(), "Assume", "canonical absolute path")
        self.assertEqual(len(check_cd_target_statement(forged)), 1)

    def test_ac3_gate_forged_copy_that_asks_for_resolution_fails(self):
        forged = (
            "Run each string after you resolve the cd target to its real "
            "path."
        )
        self.assertNotEqual(check_cd_target_statement(forged), [])


class TestAC4CitesTheRuleAndDoesNotRestateIt(unittest.TestCase):
    """AC-4 (FR7, FR8; TS14): the changed places cite the Verbatim execution
    rule; none restates the path conditions."""

    def test_ac4_launch_prompt_paragraph_restates_no_path_condition(self):
        # set-aside-launch-prompt-scripts/task0004: the path conditions are the
        # script's; the paragraph that runs it states none of them.
        paragraph = _one_launch_prompt(i2a_section())
        self.assertIsNotNone(paragraph)
        self.assertEqual(find_condition_restatements(paragraph), [])
        for marker in ("strictly below", "existing directory", "empty component"):
            with self.subTest(marker=marker):
                self.assertNotIn(marker, paragraph)

    def test_ac4_step3_cites_the_rule(self):
        self.assertEqual(
            check_cites_rule(step3_section(), "cd target", "`worktree_path`"), []
        )

    def test_ac4_gate_cites_the_rule(self):
        self.assertEqual(
            check_cites_rule(gate_section(), "cd target", "`worktree_path`"), []
        )

    def test_ac4_citation_check_flags_a_block_without_the_citation(self):
        forged = (
            "The cd target is `worktree_path` exactly as supplied. Assume "
            "`worktree_path` is a canonical absolute path."
        )
        self.assertNotEqual(
            check_cites_rule(forged, "cd target", "`worktree_path`"), []
        )

    def test_ac4_no_changed_section_restates_the_path_conditions(self):
        for name, getter in (
            (I2A_NAME, i2a_section),
            (INPUTS_NAME, inputs_section),
            (STEP_3_NAME, step3_section),
            (GATE_NAME, gate_section),
        ):
            with self.subTest(section=name):
                self.assertEqual(find_condition_restatements(getter()), [])

    def test_ac4_restatement_check_flags_forged_restatements(self):
        for forged in (FORGED_RESTATEMENT, FORGED_RESTATEMENT_PLAN_EXAMPLE):
            with self.subTest(forged=forged[:40]):
                self.assertNotEqual(find_condition_restatements(forged), [])

    def test_ac4_restatement_check_flags_a_restatement_added_to_a_live_section(self):
        for getter in (i2a_section, inputs_section, step3_section, gate_section):
            with self.subTest(getter=getter.__name__):
                forged = getter() + "\n\n" + FORGED_RESTATEMENT + "\n"
                self.assertNotEqual(find_condition_restatements(forged), [])

    def test_ac4_restatement_check_accepts_a_citing_sentence(self):
        citing = (
            "Assume `worktree_path` is a canonical absolute path, the form that "
            f"the {RULE_NAME} of `{PROTOCOL_CITATION}` describes."
        )
        self.assertEqual(find_condition_restatements(citing), [])

    def test_ac4_this_module_imports_only_the_standard_library(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                imported.add((node.module or "").split(".")[0])
        self.assertTrue(imported)
        self.assertEqual(sorted(imported - set(sys.stdlib_module_names)), [])


class TestControlCharStopLiveDocument(unittest.TestCase):
    """AC-3 (worktree-path-control-char-stop task0001), re-pinned by
    set-aside-launch-prompt-scripts/task0004: the `**Launch prompt**`
    paragraph of Step I.2.a runs the script that rejects a canonical
    worktree_path carrying a control character (the Control-character check),
    for every selected task, and stops the phase on any rejection."""

    def test_ac3_live_check_applies_to_every_selected_task(self):
        self.assertEqual(check_control_char_scope(i2a_section()), [])

    def test_ac3_live_paragraph_names_the_plan_path_check_too(self):
        self.assertEqual(check_plan_path_name(i2a_section()), [])

    def test_ac3_live_check_stops_before_any_launch_prompt(self):
        self.assertEqual(check_control_char_stop(i2a_section()), [])

    def test_ac2_live_check_sits_between_the_worktree_creation_and_the_launch(self):
        self.assertEqual(check_control_char_placement(i2a_section()), [])

    def test_ac3_live_section_yields_no_problem(self):
        section = i2a_section()
        self.assertEqual(
            check_control_char_scope(section)
            + check_plan_path_name(section)
            + check_control_char_stop(section)
            + check_control_char_placement(section)
            + check_control_char_terminal_handling(section),
            [],
        )

    def test_ac3_the_launch_prompt_paragraph_is_one_block(self):
        self.assertEqual(len(_launch_prompt_blocks(i2a_section())), 1)

    def test_ac3_the_rejected_set_of_characters_is_not_restated_in_the_prose(self):
        # The set of rejected characters is the script's (its tests hold the
        # ranges); the prose names the check and nothing of the ranges.
        section = _normalize_ws(i2a_section())
        for text in ("Unicode general category Cc", "U+2028", "U+2029", "U+007F"):
            with self.subTest(text=text):
                self.assertNotIn(text, section)


class TestControlCharStopForgedCopies(unittest.TestCase):
    """AC-4: each forged copy is built from the live section, differs from it,
    and yields at least one problem; the verbatim pre-change paragraphs yield
    the problems the new matchers exist to catch."""

    def test_ac4_pre_change_control_character_check_fails_every_new_matcher(self):
        section = i2a_section()
        paragraph = _launch_prompt_blocks(section)[0]
        forged = section.replace(paragraph, PRE_CHANGE_CHECKS)
        self.assertNotEqual(forged, section)
        for matcher in (
            check_control_char_scope,
            check_plan_path_name,
            check_control_char_stop,
            check_control_char_placement,
            check_control_char_terminal_handling,
        ):
            with self.subTest(matcher=matcher.__name__):
                self.assertNotEqual(matcher(forged), [])

    def test_ac4_forged_copy_without_the_paragraph_fails(self):
        section = i2a_section()
        forged = _remove_paragraph_with(section, LAUNCH_LABEL)
        self.assertNotEqual(forged, section)
        self.assertNotEqual(check_control_char_scope(forged), [])
        self.assertNotEqual(check_control_char_stop(forged), [])
        self.assertNotEqual(check_control_char_placement(forged), [])

    def test_ac4_forged_copy_that_names_one_check_less_fails(self):
        for phrase in LAUNCH_CHECK_NAME_PHRASES:
            with self.subTest(phrase=phrase):
                section = i2a_section()
                forged = _replace_phrase(section, phrase, "an unrelated phrase")
                self.assertNotEqual(forged, section)
                self.assertNotEqual(
                    check_control_char_scope(forged) + check_plan_path_name(forged), []
                )

    def test_ac4_forged_copy_with_the_scope_narrowed_to_one_task_fails(self):
        for narrowed in ("the task being launched", "the current task only"):
            with self.subTest(narrowed=narrowed):
                section = i2a_section()
                forged = _replace_phrase(section, LAUNCH_EVERY_TASK_PHRASE, narrowed)
                self.assertNotEqual(forged, section)
                self.assertNotEqual(check_control_char_scope(forged), [])

    def test_ac4_forged_copy_that_drops_one_stop_clause_fails(self):
        for phrase in LAUNCH_STOP_PHRASES:
            with self.subTest(phrase=phrase):
                section = i2a_section()
                forged = _replace_phrase(section, phrase, "an unrelated phrase")
                self.assertNotEqual(forged, section)
                problems = check_control_char_stop(forged)
                self.assertEqual(problems, [f"the Launch prompt paragraph lacks: {phrase}"])

    def test_ac4_forged_copy_that_still_launches_the_clean_tasks_fails(self):
        section = i2a_section()
        forged = _replace_phrase(
            section,
            "launch no implementer for any selected task (clean ones included)",
            "launch the implementers of the clean tasks",
        )
        self.assertNotEqual(forged, section)
        self.assertNotEqual(check_control_char_stop(forged), [])

    def test_ac4_forged_copy_that_repairs_the_value_and_continues_fails(self):
        section = i2a_section()
        forged = _replace_phrase(
            section,
            "nothing is stripped, repaired or replaced",
            "the characters are stripped and the phase continues",
        )
        self.assertNotEqual(forged, section)
        self.assertNotEqual(check_control_char_stop(forged), [])

    def test_ac4_forged_copy_with_the_paragraph_after_the_launch_loop_fails(self):
        section = i2a_section()
        forged = _move_paragraph_before(section, (LAUNCH_LABEL,), LAUNCH_LOOP_OPENING)
        self.assertNotEqual(forged, section)
        self.assertNotEqual(check_control_char_placement(forged), [])

    def test_ac4_forged_copy_with_the_paragraph_after_the_approval_gate_fails(self):
        section = i2a_section()
        forged = _move_paragraph_before(section, (LAUNCH_LABEL,), GATE_PARAGRAPH_OPENING)
        self.assertNotEqual(forged, section)
        self.assertNotEqual(check_control_char_placement(forged), [])

    def test_ac4_replace_phrase_fails_loudly_when_nothing_matches(self):
        with self.assertRaises(AssertionError):
            _replace_phrase("some text", "absent phrase", "x")


class TestControlCharTerminalHandlingLiveDocument(unittest.TestCase):
    """AC-1 to AC-4 (control-char-abort-terminal-state task0001), re-pinned by
    set-aside-launch-prompt-scripts/task0004: the `**Launch prompt**`
    paragraph ends the implement phase, on a rejection, in the terminal state
    taken from Step I.2.c's abort phase."""

    def _paragraph(self):
        paragraph = _one_launch_prompt(i2a_section())
        self.assertIsNotNone(paragraph)
        return paragraph

    def test_ac1_live_check_finds_the_abort_phase_write_and_commit(self):
        self.assertEqual(check_control_char_terminal_handling(i2a_section()), [])

    def test_ac1_added_text_cites_the_abort_phase_and_does_not_restate_it(self):
        paragraph = self._paragraph()
        for restated in ("reset --hard", "rev-parse", "ABORT_TIP", "TERMINAL_TIP"):
            with self.subTest(restated=restated):
                self.assertNotIn(restated, paragraph)
        self.assertIn("(cited there, not restated here)", paragraph)

    def test_ac2_live_paragraph_states_no_needs_update_status_write_or_cleanup(self):
        self.assertIn(LAUNCH_NO_EXTRA_WRITES_PHRASE, self._paragraph())

    def test_ac2_live_paragraph_does_not_wait_for_tasks_of_an_earlier_refill(self):
        self.assertIn(LAUNCH_NO_WAIT_PHRASE, self._paragraph())

    def test_ac2_live_paragraph_returns_control_through_stop_condition_3(self):
        self.assertIn(LAUNCH_STOP_CONDITION_PHRASE, self._paragraph())

    def test_ac3_live_paragraph_gives_decision_unconditionally(self):
        self.assertIn(LAUNCH_KIND_UNCONDITIONAL_PHRASE, self._paragraph())

    def test_ac3_live_paragraph_names_no_other_failed_kind_value(self):
        self.assertNotIn("`infra`", self._paragraph())

    def test_ac4_the_terminal_handling_does_not_use_the_old_abort_sentence_phrase(self):
        self.assertNotIn("ABORT the implement phase", self._paragraph())


class TestControlCharTerminalHandlingForgedCopies(unittest.TestCase):
    """AC-1, AC-3, AC-4 (control-char-abort-terminal-state task0001): each
    forged copy is built from the live section, differs from it, and yields at
    least one problem."""

    def test_ac1_forged_copy_that_drops_one_element_names_that_element(self):
        for label, phrase in LAUNCH_TERMINAL_ELEMENTS:
            with self.subTest(element=label):
                section = i2a_section()
                forged = _replace_phrase(section, phrase, "an unrelated phrase")
                self.assertNotEqual(forged, section)
                problems = check_control_char_terminal_handling(forged)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(label, problems[0])

    def test_ac1_forged_copy_without_the_paragraph_fails(self):
        section = i2a_section()
        forged = _remove_paragraph_with(section, LAUNCH_LABEL)
        self.assertNotEqual(forged, section)
        self.assertNotEqual(check_control_char_terminal_handling(forged), [])

    def test_ac3_forged_copy_with_another_value_in_place_of_decision_fails(self):
        section = i2a_section()
        forged = _replace_phrase(
            section,
            LAUNCH_TERMINAL_KIND_PHRASE,
            "`failed_kind` valued `infra`",
        )
        self.assertNotEqual(forged, section)
        self.assertNotEqual(check_control_char_terminal_handling(forged), [])

    def test_ac3_forged_copy_that_makes_the_kind_conditional_fails_the_pin(self):
        paragraph = _one_launch_prompt(i2a_section())
        forged = paragraph.replace(
            LAUNCH_KIND_UNCONDITIONAL_PHRASE, "`failed_kind` is `decision` when no journal event exists"
        )
        self.assertNotEqual(forged, paragraph)
        self.assertNotIn(LAUNCH_KIND_UNCONDITIONAL_PHRASE, forged)

    def test_ac4_each_extra_statement_is_needed(self):
        paragraph = _one_launch_prompt(i2a_section())
        for phrase in (
            LAUNCH_NO_EXTRA_WRITES_PHRASE,
            LAUNCH_NO_WAIT_PHRASE,
            LAUNCH_STOP_CONDITION_PHRASE,
            LAUNCH_KIND_UNCONDITIONAL_PHRASE,
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, paragraph)
                self.assertNotIn(phrase, paragraph.replace(phrase, ""))

    def test_ac4_pre_change_paragraph_holds_the_same_facts_in_the_old_words(self):
        # Non-vacuity: the pre-change Control-character check paragraph
        # carried the abort phase, the committed write and stop condition 3,
        # so the pins above keep the facts and only move them.
        flat = _normalize_ws(PRE_CHANGE_CHECKS)
        for phrase in (
            LAUNCH_TERMINAL_SOURCE_PHRASE,
            LAUNCH_TERMINAL_COMMIT_PHRASE,
            LAUNCH_STOP_CONDITION_PHRASE,
            LAUNCH_NO_WAIT_PHRASE,
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, flat)


if __name__ == "__main__":
    unittest.main()
