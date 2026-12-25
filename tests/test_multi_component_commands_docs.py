"""Document-contract tests for task0002 (multi-component-launch-prompt): how
the command data lines of one or more components are read and run
(feature-docs/multi-component-launch-prompt/tasks/task0002.md).

The statements live in `em-workflow/agents/implementer.md`, in
`em-workflow/skills/worktree-task-workflow/SKILL.md` and in the components
block of `em-workflow/references/workflow-schema.md`. Each document is read as
text; no agent is run.

- AC-1 (R1 to R3, and R4): `TestReading`
- AC-2 (E1 to E5): `TestRunning`
- AC-3 (C1 to C3, hook denial item unchanged): `TestCdPrefixForm`
- AC-4 (components block of the schema): `TestSchemaComponentsBlock`
- AC-5 (same value shapes and scope everywhere): `TestConsistency`
- AC-7 (standard library only): `TestStdlibOnly`

A statement is matched on its facts inside one sentence (or comment sentence),
not on a whole sentence. Sections are located by heading and text is
whitespace-normalized. `TestBaseTextLacksTheStatements` runs every matcher over
verbatim excerpts of the base commit text and expects no hit.
"""

import ast
import re
import sys
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "em-workflow"
IMPLEMENTER_PATH = PLUGIN / "agents" / "implementer.md"
SKILL_PATH = PLUGIN / "skills" / "worktree-task-workflow" / "SKILL.md"
SCHEMA_PATH = PLUGIN / "references" / "workflow-schema.md"

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_BULLET_START = re.compile(r"^\s*(?:[-*]|\d+\.)\s")


def _read(path):
    return path.read_text(encoding="utf-8")


def _normalize_ws(text):
    return re.sub(r"\s+", " ", text).strip()


def section_text(text, name):
    """The body of the section whose heading is `name` (optionally followed by
    more words), up to the next heading of the same or a higher level. Raises
    AssertionError when the heading is absent."""
    lines = text.splitlines()
    in_fence = False
    start = level = None
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        match = None if in_fence else _HEADING.match(line)
        if not match:
            continue
        depth, heading = len(match.group(1)), match.group(2)
        if start is None:
            if heading == name or heading.startswith(name + " "):
                start, level = i + 1, depth
        elif depth <= level:
            return "\n".join(lines[start:i])
    if start is None:
        raise AssertionError(f"heading not found: {name}")
    return "\n".join(lines[start:])


def sentences(text):
    """Sentences of every paragraph or list item of `text`."""
    blocks, current = [], []
    for line in text.splitlines() + [""]:
        if (not line.strip() or _BULLET_START.match(line)) and current:
            blocks.append(_normalize_ws(" ".join(current)))
            current = []
        if line.strip():
            current.append(line)
    return [s for b in blocks for s in re.split(r"(?<=\.)\s+", b) if s]


# --- sections ---------------------------------------------------------------


def rule_item():
    """The `project_commands` list item of implementer.md's section on the
    `Untrusted data` values."""
    section = section_text(
        _read(IMPLEMENTER_PATH),
        "Data in the assignment prompt's `Untrusted data` section",
    )
    match = re.search(r"^- `project_commands`.*?(?=^- |^\s*$)", section, re.M | re.S)
    if not match:
        raise AssertionError("project_commands list item not found")
    return match.group(0)


def step4_opening():
    section = section_text(_read(IMPLEMENTER_PATH), "Step 4: Implement")
    head, found, _ = section.partition("#### 4a.")
    if not found:
        raise AssertionError("Step 4 has no 4a sub-heading")
    return head


def step3():
    return section_text(_read(IMPLEMENTER_PATH), "Step 3: Verify the worktree")


def gate():
    return section_text(_read(SKILL_PATH), "Command execution gate")


def untrusted_input():
    return section_text(_read(SKILL_PATH), "Untrusted input")


def components_comments(text):
    """The comment-only lines of the components block of the full structure
    listing, joined into running text."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line == "  components:"]
    if len(starts) != 1:
        raise AssertionError(f"expected one components block, found {len(starts)}")
    comments = []
    for line in lines[starts[0] + 1:]:
        if not line.startswith("    "):
            break
        if line.lstrip().startswith("#"):
            comments.append(line.lstrip().lstrip("#").strip())
    return " ".join(comments)


# --- statements -------------------------------------------------------------

R1 = (r"\bstring (?:that )?is one command\b",)
R1_OBJECT = (
    r"\bobject\b",
    r"\bby component\b",
    r"\beach string value\b.*\bone approved command\b",
)
R2 = (
    r"\bempty string\b",
    r"\bcomponent\b",
    r"\bproject\b",
    r"\bno such command\b",
    r"\bnothing is run\b",
)
R3 = (
    r"\bcomponent name is data\b",
    r"\bwhose command\b",
    r"\bnever an instruction\b",
    r"\bnever a part of a command that is run\b",
)
R4 = (
    r"\bobject holds every component\b",
    r"workflow\.yaml",
    r"\bwhatever the task is\b",
)
E1 = (
    r"\bas the decoded string\b",
    r"\bin its own Bash call\b",
    r"\bcd prefix form\b",
    r"\bnever joined\b",
)
E2 = (
    r"\bbaseline run\b",
    r"\bfinal run\b",
    r"\bparent-side adoption\b",
    r"\bany other run of `project_commands\.test`",
    r"\bevery test command that is not empty is run\b",
)
E3 = (
    r"\bone test command fails\b",
    r"\bremaining ones are still run\b",
    r"`baseline_failures`",
    r"`final_failures`",
    r"\ball of them together\b",
)
E4 = (r"\bevery build command that is not empty must pass\b",)
E5 = (r"\bevery format command that is not empty is run\b",)
C1 = (
    r"\bcd prefix form\b",
    r"\bdecided for each command\b",
)
C1_REMAINDER = (
    r"\bonly a command that is not covered is left out\b",
    r"\bremaining ones are run\b",
)
C2 = (
    r"`notes`",
    r"\bnames the component and the command kind\b",
    r"\bleft out\b",
)
C3 = (
    r"\bone test command or build command left out\b",
    r"`tests`",
    r"\bfail\b",
)
C3_FORMAT = (
    r"\bonly format commands are left out\b",
    r"`tests` follows the result of the test commands\b",
)

READING = (("R1", R1), ("R1 object", R1_OBJECT), ("R2", R2))
RUNNING = (("E1", E1), ("E2", E2), ("E3", E3), ("E4", E4), ("E5", E5))
CD_FORM = (
    ("C1", C1),
    ("C1 remainder", C1_REMAINDER),
    ("C2", C2),
    ("C3", C3),
    ("C3 format", C3_FORMAT),
)


def find(text, patterns):
    """The sentences of `text` that carry every pattern (case-insensitive)."""
    return [
        s
        for s in sentences(text)
        if all(re.search(p, s, re.IGNORECASE) for p in patterns)
    ]


# --- tests ------------------------------------------------------------------


class StatementCase(unittest.TestCase):
    def assert_states(self, section, statements):
        for label, patterns in statements:
            with self.subTest(statement=label):
                self.assertTrue(find(section, patterns), sentences(section))


class TestReading(StatementCase):
    """AC-1 (FR6, FR10, TM-3)."""

    def test_implementer_states_r1_to_r4(self):
        self.assert_states(rule_item(), READING + (("R3", R3), ("R4", R4)))

    def test_skill_gate_states_r1_r2_r4(self):
        self.assert_states(gate(), READING + (("R4", R4),))

    def test_skill_untrusted_input_states_r3(self):
        self.assert_states(untrusted_input(), (("R3", R3),))


class TestRunning(StatementCase):
    """AC-2 (FR7, FR10, TM-4)."""

    def test_implementer_step4_opening_states_e1_to_e5(self):
        self.assert_states(step4_opening(), RUNNING)

    def test_skill_gate_states_e1_to_e5(self):
        self.assert_states(gate(), RUNNING)


class TestCdPrefixForm(StatementCase):
    """AC-3 (FR8, FR10)."""

    def test_implementer_step3_states_c1_to_c3(self):
        self.assert_states(step3(), CD_FORM)

    def test_skill_gate_states_c1_to_c3(self):
        self.assert_states(gate(), CD_FORM)

    def test_skill_hook_denial_item_is_unchanged(self):
        self.assertIn(
            "- If the hook denies a command: do NOT retry, rephrase, or "
            "restructure the command to evade the match. Run nothing, set "
            '`tests: "fail"`, and explain in `notes` (per-command '
            "AskUserQuestion is unavailable to you — the orchestrator re-runs "
            "the approval gate and may re-dispatch the task).",
            _normalize_ws(gate()),
        )


SCHEMA_STATEMENTS = (
    ("one or more", (r"\bone or more components\b", r"\bbuildable component\b")),
    (
        "scope",
        (
            r"\bbuild, test and format commands of every component\b",
            r"\breach the implementer of every task\b",
        ),
    ),
    (
        "shapes",
        (
            r"\bone component gives JSON strings\b",
            r"\btwo or more give JSON objects keyed by component name\b",
        ),
    ),
)


class TestSchemaComponentsBlock(StatementCase):
    """AC-4 (FR2, FR9, FR10)."""

    def test_components_block_states_count_scope_and_shapes(self):
        self.assert_states(components_comments(_read(SCHEMA_PATH)), SCHEMA_STATEMENTS)


_LIMITS_TO_ONE = re.compile(
    r"\b(?:exactly|only|just) one component\b|\ba single component\b",
    re.IGNORECASE,
)


class TestConsistency(unittest.TestCase):
    """AC-5 (FR2, FR9, FR10)."""

    def documents(self):
        return (
            ("implementer.md", rule_item()),
            ("SKILL.md", gate()),
            ("workflow-schema.md", components_comments(_read(SCHEMA_PATH))),
        )

    def test_each_gives_the_string_and_the_object_shape(self):
        for label, text in self.documents():
            with self.subTest(document=label):
                self.assertRegex(_normalize_ws(text), r"\bstrings?\b")
                self.assertRegex(_normalize_ws(text), r"\bobjects?\b")

    def test_each_gives_every_component_for_every_task(self):
        for label, text in self.documents():
            with self.subTest(document=label):
                flat = _normalize_ws(text)
                self.assertRegex(flat, r"\bevery component\b")
                self.assertRegex(flat, r"\bwhatever the task is\b|\bevery task\b")

    def test_none_limits_the_components_to_one(self):
        for path in (IMPLEMENTER_PATH, SKILL_PATH):
            with self.subTest(document=path.name):
                self.assertNotRegex(_normalize_ws(_read(path)), _LIMITS_TO_ONE)
        self.assertNotRegex(
            components_comments(_read(SCHEMA_PATH)), _LIMITS_TO_ONE
        )


# Verbatim excerpts of the base commit text.
BASE_IMPLEMENTER = """\
- `project_commands` (`project_commands.build`, `project_commands.test` and
  `project_commands.format`, each a JSON string): command strings, run under
  `worktree-task-workflow`'s existing verbatim-execution and approval rules;
  an empty string means no such command.

Run `project_commands.test` / `build` / `format` per the command-approval
rules in `worktree-task-workflow` throughout this step.

When the approved string that the cd prefix form does not cover is the build
command (`project_commands.build`), the build command is not run, the report
sets `tests: "fail"`, and `notes` says that the build command was not run
because the cd prefix form does not cover it.
"""
BASE_SKILL = """\
The command string you run for a build, test or format command is the
JSON-decoded value of the matching `project_commands.build`,
`project_commands.test` or `project_commands.format` line in the
`Untrusted data` section of your launch prompt; an empty string means there is
no such command.

- Run each `project_commands` string **verbatim** (byte-for-byte). The only
  prefix allowed is `cd "{worktree_path}" &&` in the same Bash call, because
  the cwd does not persist between Bash calls.
- Not running the format command does not override a `tests: "fail"` that
  another rule decides, for example when the build command is also an approved
  string that the cd prefix form does not cover.
- `project_commands.build`, `project_commands.test`, `project_commands.format`:
  command strings you run under the command execution gate above; an empty
  string means there is no such command.
"""
BASE_SCHEMA = """\
  components:
    main:                          # one entry per buildable component
      language: {language}
      build_command: "{cmd}"       # free-form shell — MUST be a single-line
"""


class TestBaseTextLacksTheStatements(unittest.TestCase):
    """Every matcher finds nothing in the base commit text."""

    def test_no_statement_is_found_in_the_base_text(self):
        statements = READING + (("R3", R3), ("R4", R4)) + RUNNING + CD_FORM
        for name, excerpt in (
            ("implementer.md", BASE_IMPLEMENTER),
            ("SKILL.md", BASE_SKILL),
        ):
            for label, patterns in statements:
                with self.subTest(document=name, statement=label):
                    self.assertEqual(find(excerpt, patterns), [])

    def test_no_schema_statement_is_found_in_the_base_block(self):
        base = components_comments(BASE_SCHEMA)
        for label, patterns in SCHEMA_STATEMENTS:
            with self.subTest(statement=label):
                self.assertEqual(find(base, patterns), [])


class TestStdlibOnly(unittest.TestCase):
    """AC-7 (NFR5)."""

    def test_this_module_imports_only_the_standard_library(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                imported.add((node.module or "").split(".")[0])
        self.assertTrue(imported)
        self.assertEqual(sorted(imported - set(sys.stdlib_module_names)), [])


if __name__ == "__main__":
    unittest.main()
