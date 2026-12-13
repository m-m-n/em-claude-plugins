"""Tests for the batch second-opinion consultation's harness chain.

The Codex consultation in em-workflow/references/question-resolution.md walks
a two-entry chain -- `agy` first, then `codex` with the model `gpt-6.3-astra`
at effort `high` -- the same first two entries as the review chains, and only
falls to the Opus escalation once no entry of that chain is left.

- AC-5: question-resolution.md's availability probe describes both entries in
  order, and states no third entry.
- AC-6: the wrapper-invocation step carries the `agy` and `codex` invocation
  forms and no `--litellm` flag, and the chain advances on the wrapper's exit
  code alone -- never by classifying the reply, which is what the wrapper's
  own no-response-shape-recognition contract requires.
- AC-7: the end-of-consultation reasons and the Opus escalation's entry
  condition both cover an exhausted chain, and step 10 records which entry
  answered.

retire-muse-spark task0005 (FR5, FR11, NFR4): the consultation, the pre-survey
routes in tier-rules.yaml and the pre-survey step of the develop skill name no
retired harness term. TestRetiredTermsAreGoneFromTheDocs reads all three
documents and pairs every check with a forged document that brings the retired
entry back.

Per Test Notes: standard library only. The wrapper is exercised through a
stubbed `codex` first on PATH that appends its argv to a JSON-lines log --
the subprocess-harness pattern tests/test_codex_wrapper_single_invocation.py
already uses -- so the assertions are about the real launch, not about the
script's text.
"""

import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "em-workflow" / "scripts" / "run_codex_exec.sh"
QUESTION_RESOLUTION_DOC = (
    REPO_ROOT / "em-workflow" / "references" / "question-resolution.md"
)
TIER_RULES = REPO_ROOT / "em-workflow" / "references" / "tier-rules.yaml"
DEVELOP_SKILL = REPO_ROOT / "em-workflow" / "skills" / "develop" / "SKILL.md"
EM_WORKFLOW_REVIEWERS = REPO_ROOT / "em-workflow" / "references" / "reviewers.yaml"
EM_REVIEW_REVIEWERS = REPO_ROOT / "em-review" / "references" / "reviewers.yaml"
GUARD_PATHS = {
    "em-workflow": REPO_ROOT / "em-workflow" / "hooks" / "muse_guard.py",
    "em-review": REPO_ROOT / "em-review" / "hooks" / "muse_guard.py",
}

STUB_SOURCE = """#!/usr/bin/env python3
import json
import os
import sys

with open(os.environ["CODEX_STUB_LOG"], "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"argv": sys.argv[1:]}) + "\\n")

print("STUB_ANSWER: ok")
sys.exit(0)
"""


def _norm(text):
    return re.sub(r"\s+", " ", text)


def _between(text, start, end):
    """The slice of `text` from `start` up to (not including) `end`."""
    head = text.index(start)
    return text[head : text.index(end, head + len(start))]


# The two harness entries of the consultation chain, as step 1 states them.
TWO_ENTRY_CHAIN_PHRASE = (
    "two harness entries, tried in this order — `agy`, then `codex` with the "
    "model `gpt-6.3-astra` at effort `high` —"
)
# Step 2's invocation forms, one per entry.
AGY_INVOCATION = (
    '`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/run_agy_exec.py" '
    '-C "{project_root}" "$PROMPT"` for the `agy` entry'
)
CODEX_INVOCATION = (
    '`"${CLAUDE_PLUGIN_ROOT}/scripts/run_codex_exec.sh" readonly '
    '-m gpt-6.3-astra --effort high -C "{project_root}" "$PROMPT"` '
    "for the `codex` entry"
)
# Terms none of the three consultation / pre-survey documents may carry. Matched
# on lowercased, whitespace-collapsed text, so `LiteLLM` and a line-wrapped
# `contributor tier` are both caught.
RETIRED_TERMS = (
    "litellm",
    "muse-spark",
    "muse_guard",
    "contributor_consented",
    "contributor tier",
    "contributor-tier",
)


def _retired_terms_in(text):
    """The retired terms `text` carries, in RETIRED_TERMS order."""
    lowered = _norm(text).lower()
    return [term for term in RETIRED_TERMS if term in lowered]


def _probe_states_the_two_entry_chain(step_1):
    """Step 1 names exactly the `agy` and `codex` entries, in that order, and
    no retired term."""
    return TWO_ENTRY_CHAIN_PHRASE in step_1 and not _retired_terms_in(step_1)


def _step_2_carries_only_the_two_invocations(step_2):
    """Step 2 carries the `agy` and `codex` invocation forms and no
    `--litellm` flag."""
    return (
        AGY_INVOCATION in step_2
        and CODEX_INVOCATION in step_2
        and "--litellm" not in step_2
        and not _retired_terms_in(step_2)
    )


def _run_wrapper(*args):
    """Run the wrapper with a stubbed `codex` first on PATH. Returns
    (CompletedProcess, [launch argv, ...])."""
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        bindir = tmpdir / "bin"
        bindir.mkdir()
        stub = bindir / "codex"
        stub.write_text(STUB_SOURCE, encoding="utf-8")
        stub.chmod(0o755)
        log_path = tmpdir / "launches.jsonl"

        env = dict(os.environ)
        env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
        env["CODEX_STUB_LOG"] = str(log_path)
        env["HOME"] = str(tmpdir)

        proc = subprocess.run(
            [str(SCRIPT_PATH), *args],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(tmpdir),
        )
        launches = [
            json.loads(line)["argv"]
            for line in log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ] if log_path.is_file() else []
        return proc, launches


def _flag_value(argv, flag):
    """The argument following `flag`, or None when the flag is absent."""
    for i, token in enumerate(argv):
        if token == flag and i + 1 < len(argv):
            return argv[i + 1]
    return None


class TestWrapperLitellmFlag(unittest.TestCase):
    """AC-1 through AC-4: the wrapper's own launch."""

    def test_litellm_expands_to_profile_and_model(self):
        proc, launches = _run_wrapper("readonly", "--litellm", "muse-spark", "hi")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(len(launches), 1)
        argv = launches[0]
        self.assertEqual(_flag_value(argv, "-p"), "litellm")
        self.assertEqual(_flag_value(argv, "-m"), "muse-spark")

    def test_model_value_passes_through_verbatim(self):
        # AC-1: the wrapper never defaults, rewrites or tier-maps the name.
        proc, launches = _run_wrapper(
            "readonly", "--litellm", "some-other-model", "hi"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(_flag_value(launches[0], "-m"), "some-other-model")

    def test_litellm_path_drops_ignore_user_config(self):
        # AC-2: --ignore-user-config suppresses the `-p litellm` profile
        # layering, so it must not reach the launch on this path.
        _proc, launches = _run_wrapper("readonly", "--litellm", "muse-spark", "hi")
        self.assertNotIn("--ignore-user-config", launches[0])

    def test_default_path_keeps_ignore_user_config_and_names_no_model(self):
        # AC-2, the other half: the pre-existing path is untouched.
        _proc, launches = _run_wrapper("readonly", "hi")
        argv = launches[0]
        self.assertIn("--ignore-user-config", argv)
        self.assertNotIn("-p", argv)
        self.assertNotIn("-m", argv)

    def test_litellm_composes_with_workdir_flag(self):
        _proc, launches = _run_wrapper(
            "readonly", "--litellm", "muse-spark", "-C", "/tmp", "hi"
        )
        argv = launches[0]
        self.assertEqual(_flag_value(argv, "-C"), "/tmp")
        self.assertEqual(_flag_value(argv, "-m"), "muse-spark")

    def test_litellm_without_model_is_a_usage_error(self):
        # AC-3
        proc, launches = _run_wrapper("readonly", "--litellm")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--litellm requires a model argument", proc.stderr)
        self.assertEqual(launches, [])

    def test_usage_message_advertises_the_flag(self):
        # AC-3: a flag the script accepts is named where it tells the caller
        # what it accepts.
        proc, _launches = _run_wrapper("readonly")
        self.assertIn("--litellm", proc.stderr)

    def test_exactly_one_launch_on_the_litellm_path(self):
        # AC-4: no chain inside the wrapper.
        _proc, launches = _run_wrapper("readonly", "--litellm", "muse-spark", "hi")
        self.assertEqual(len(launches), 1)


class TestConsultationProcedureChain(unittest.TestCase):
    """AC-5 through AC-7: question-resolution.md's consultation procedure."""

    @classmethod
    def setUpClass(cls):
        cls.text = QUESTION_RESOLUTION_DOC.read_text(encoding="utf-8")
        marker = "### Codex consultation procedure"
        assert marker in cls.text
        cls.section = cls.text.split(marker, 1)[1]
        cls.norm_section = _norm(cls.section)
        # Step ranges, cut from the whitespace-normalized section so line
        # wrapping never matters. Step 1 runs up to the step 2 heading, step 2
        # up to the step 3 heading, and the combined range up to step 3.
        step_1 = "1. **Availability probe.**"
        step_2 = "2. **Wrapper invocation.**"
        step_3 = "3. **One turn per call.**"
        cls.step_1 = _between(cls.norm_section, step_1, step_2)
        cls.step_2 = _between(cls.norm_section, step_2, step_3)
        cls.step_1_to_2 = _between(cls.norm_section, step_1, step_3)

    def test_probe_states_two_entries_in_order(self):
        # AC-5: `agy` first, then `codex` at gpt-6.3-astra / high, and nothing
        # after them.
        self.assertIn(TWO_ENTRY_CHAIN_PHRASE, self.step_1)
        self.assertTrue(_probe_states_the_two_entry_chain(self.step_1))

    def test_probe_states_no_third_entry(self):
        # AC-5: the third entry is gone, in step 1 and in the whole section.
        self.assertNotIn("three harness entries", self.norm_section)
        self.assertEqual(_retired_terms_in(self.step_1), [])
        self.assertEqual(_retired_terms_in(self.section), [])

    def test_probe_check_rejects_the_retired_entry_put_back_as_a_third(self):
        # AC-5 forged document: the chain as it was before the retirement.
        forged = self.step_1.replace(
            "`gpt-6.3-astra` at effort `high` —",
            "`gpt-6.3-astra` at effort `high`, then `litellm` with the model "
            "`muse-spark` —",
        ).replace("two harness entries", "three harness entries")
        self.assertNotEqual(forged, self.step_1)
        self.assertFalse(_probe_states_the_two_entry_chain(forged))

    def test_probe_check_rejects_the_entries_in_the_wrong_order(self):
        forged = self.step_1.replace(
            "`agy`, then `codex`", "`codex`, then `agy`"
        )
        self.assertNotEqual(forged, self.step_1)
        self.assertFalse(_probe_states_the_two_entry_chain(forged))

    def test_probe_check_rejects_a_probe_that_carries_a_retired_prerequisite(self):
        forged = self.step_1 + (
            ' and `[ -n "${LITELLM_API_KEY:-}" ]` must hold'
        )
        self.assertFalse(_probe_states_the_two_entry_chain(forged))

    def test_route_no_longer_excludes_codex_models(self):
        self.assertNotIn("No entry of the route uses Codex's own models", self.norm_section)

    def test_agy_probe_names_the_wrapper_python_and_the_cli(self):
        self.assertIn(
            "- `agy`: `test -f \"${CLAUDE_PLUGIN_ROOT}/scripts/run_agy_exec.py\" "
            "&& command -v python3 >/dev/null && command -v agy >/dev/null "
            "&& echo available || echo unavailable`",
            self.step_1,
        )

    def test_codex_probe_names_the_wrapper_and_the_cli(self):
        self.assertIn(
            "- `codex`: `test -f \"${CLAUDE_PLUGIN_ROOT}/scripts/run_codex_exec.sh\" "
            "&& command -v codex >/dev/null && echo available || echo unavailable`",
            self.step_1,
        )

    def test_step_2_names_the_codex_invocation(self):
        self.assertIn(
            "`\"${CLAUDE_PLUGIN_ROOT}/scripts/run_codex_exec.sh\" readonly "
            "-m gpt-6.3-astra --effort high -C \"{project_root}\" \"$PROMPT\"` "
            "for the `codex` entry",
            self.step_2,
        )

    def test_probe_states_one_consultation_runs_on_one_entry(self):
        # AC-5: the chain reaches a reachable harness; it is not a second
        # opinion placed beside an answer already given.
        self.assertIn(
            "one consultation runs entirely on the first of them that "
            "probes available",
            self.norm_section,
        )
        self.assertIn(
            "never to place a second model beside an answer an entry "
            "already gave",
            self.norm_section,
        )

    def test_exhausted_chain_reaches_the_escalation(self):
        # AC-5: the pre-existing escalation wording still governs, now
        # keyed on the whole chain rather than on one wrapper.
        self.assertIn(
            "No entry available → skip straight to the Opus escalation "
            "below, which runs in Codex's place",
            self.norm_section,
        )

    def test_wrapper_invocation_carries_the_agy_and_codex_forms_only(self):
        # AC-6
        self.assertIn(AGY_INVOCATION, self.step_2)
        self.assertIn(CODEX_INVOCATION, self.step_2)
        self.assertNotIn("--litellm", self.step_2)
        self.assertNotIn("-p litellm", self.step_2)
        self.assertTrue(_step_2_carries_only_the_two_invocations(self.step_2))

    def test_invocation_check_rejects_a_litellm_flag_put_back(self):
        # AC-6 forged document: the call form the retired entry used.
        forged = self.step_2 + (
            " and for the `litellm` entry the same call with "
            "`--litellm muse-spark` inserted before `-C`"
        )
        self.assertFalse(_step_2_carries_only_the_two_invocations(forged))

    def test_invocation_check_rejects_a_step_without_the_codex_model(self):
        forged = self.step_2.replace("-m gpt-6.3-astra --effort high ", "")
        self.assertNotEqual(forged, self.step_2)
        self.assertFalse(_step_2_carries_only_the_two_invocations(forged))

    def test_advance_is_decided_on_the_exit_code_alone(self):
        # AC-6: no response-shape recognition, matching the wrapper's
        # contract. The absence of rate-limit prose is pinned separately in
        # tests/test_question_resolution_doc.py; this is the positive half.
        self.assertIn(
            "A turn whose wrapper call exits non-zero", self.norm_section
        )
        self.assertIn("decided on the exit code alone", self.norm_section)
        self.assertIn(
            "the reply is never inspected to classify why the launch failed",
            self.norm_section,
        )

    def test_turns_already_spent_still_count_against_the_ceiling(self):
        # AC-6: advancing does not buy a fresh five-turn budget.
        self.assertIn(
            "Turns already spent still count against the ceiling below",
            self.norm_section,
        )

    def test_last_entry_failure_ends_the_consultation(self):
        # AC-7
        self.assertIn(
            "A non-zero exit on the last available entry ends the "
            "consultation",
            self.norm_section,
        )

    def test_end_of_consultation_reasons_cover_the_exhausted_chain(self):
        # AC-7, fallback-sequence step 6.
        norm_text = _norm(self.text)
        self.assertIn(
            "a non-zero wrapper exit hit the last available entry of the "
            "consultation's harness chain, or the availability probe found "
            "no entry of that chain available",
            norm_text,
        )

    def test_escalation_entry_condition_covers_the_exhausted_chain(self):
        # AC-7
        escalation = _norm(self.text.split("### Opus escalation", 1)[1])
        self.assertIn(
            "by a non-zero wrapper exit on the last available entry of its "
            "harness chain",
            escalation,
        )
        self.assertIn(
            "the availability probe found no entry of that chain available "
            "and no consultation turn ran at all",
            escalation,
        )

    def test_step_10_records_which_entry_answered(self):
        # AC-7
        self.assertIn(
            "when a consultation turn ran, which entry of the "
            "consultation's harness chain answered",
            _norm(self.text),
        )


class TestRetiredTermsAreGoneFromTheDocs(unittest.TestCase):
    """retire-muse-spark task0005 (FR5, FR11, NFR4): the consultation
    procedure, tier-rules.yaml's pre-survey routes and the develop skill's
    pre-survey step name no retired harness term anywhere in their text."""

    DOCS = {
        "question-resolution.md": QUESTION_RESOLUTION_DOC,
        "tier-rules.yaml": TIER_RULES,
        "develop/SKILL.md": DEVELOP_SKILL,
    }

    def test_no_document_carries_a_retired_term(self):
        for name, path in self.DOCS.items():
            with self.subTest(document=name):
                self.assertEqual(
                    _retired_terms_in(path.read_text(encoding="utf-8")), []
                )

    def test_the_check_is_not_vacuous_for_each_retired_term(self):
        for term in RETIRED_TERMS:
            with self.subTest(term=term):
                self.assertEqual(
                    _retired_terms_in(f"text before {term} text after"), [term]
                )

    def test_the_check_ignores_case_and_line_wrapping(self):
        self.assertEqual(_retired_terms_in("the LiteLLM proxy"), ["litellm"])
        self.assertEqual(
            _retired_terms_in("read as the contributor\n   tier"),
            ["contributor tier"],
        )

    def test_the_check_rejects_each_document_with_the_retired_entry_back(self):
        # Forged documents: the text each document carried before the
        # retirement, appended to the real one.
        forged_tails = {
            "question-resolution.md": (
                "then `litellm` with the model `muse-spark`"
            ),
            "tier-rules.yaml": (
                '- "em-workflow/scripts/run_codex_exec.sh readonly '
                '--litellm muse-spark"'
            ),
            "develop/SKILL.md": "ハーネスは agy → codex → litellm の順に試し",
        }
        self.assertEqual(set(forged_tails), set(self.DOCS))
        for name, path in self.DOCS.items():
            with self.subTest(document=name):
                real = path.read_text(encoding="utf-8")
                self.assertEqual(_retired_terms_in(real), [])
                self.assertNotEqual(
                    _retired_terms_in(real + "\n" + forged_tails[name]), []
                )


# Names this module defined while the consultation read the contributor tier:
# the loader of the consent-check command out of the criteria module, and the
# standard / contributor invocation constants.
RETIRED_MODULE_NAMES = (
    "CONTRIBUTOR_TIER_CRITERIA_TESTS",
    "_pinned_consent_check_command",
    "STANDARD_INVOCATION",
    "CONTRIBUTOR_INVOCATION",
)


def _retired_names_defined_by(module):
    """The RETIRED_MODULE_NAMES `module` still defines."""
    return [name for name in RETIRED_MODULE_NAMES if hasattr(module, name)]


class TestContributorTierCriteriaModuleIsRetired(unittest.TestCase):
    """retire-muse-spark task0005 AC-5 (FR11, D1): the criteria module is gone
    and this module neither loads it nor keeps the cases that used it."""

    CRITERIA_MODULE = REPO_ROOT / "tests" / "test_contributor_tier_criteria.py"

    def test_the_criteria_module_no_longer_exists(self):
        self.assertFalse(self.CRITERIA_MODULE.exists())

    def test_this_module_defines_no_loader_or_invocation_constant_for_it(self):
        self.assertEqual(_retired_names_defined_by(sys.modules[__name__]), [])

    def test_the_names_check_catches_a_loader_put_back(self):
        forged = types.SimpleNamespace(_pinned_consent_check_command=None)
        self.assertEqual(
            _retired_names_defined_by(forged), ["_pinned_consent_check_command"]
        )
        self.assertEqual(_retired_names_defined_by(types.SimpleNamespace()), [])

    def test_the_procedure_class_has_no_consent_or_contributor_case(self):
        names = [
            name
            for name in dir(TestConsultationProcedureChain)
            if name.startswith("test_")
            and ("consent" in name or "contributor" in name)
        ]
        self.assertEqual(names, [])


def _registry_litellm_problems(text):
    """What a registry text still holds of the retired litellm harness:
    a `{harness: litellm ...}` chain entry, or the model name `muse-spark`
    anywhere (comments included)."""
    problems = []
    if re.search(r"\{harness:\s*litellm\b", text):
        problems.append("litellm-chain-entry")
    if "muse-spark" in text.lower():
        problems.append("muse-spark-name")
    return problems


class TestRegistriesAssignOnlyMuseSpark(unittest.TestCase):
    """AC-8, as rewritten by retire-muse-spark task0001 (FR1, FR2, FR9): no
    chain of either registry names the harness `litellm` or the model
    `muse-spark`. The class keeps its original identifier because the test
    record of feature consult-litellm-contributor-tier names it; the
    assertions below are the retired check turned into an absence check."""

    def test_no_litellm_harness_and_no_muse_spark_survive_in_either_registry(self):
        for path in (EM_WORKFLOW_REVIEWERS, EM_REVIEW_REVIEWERS):
            text = path.read_text(encoding="utf-8")
            with self.subTest(registry=path.name, plugin=path.parent.parent.name):
                self.assertEqual(_registry_litellm_problems(text), [])

    def test_no_retired_vertex_model_name_survives_anywhere_in_either_registry(
        self,
    ):
        for path in (EM_WORKFLOW_REVIEWERS, EM_REVIEW_REVIEWERS):
            text = path.read_text(encoding="utf-8").lower()
            for stale in ("vertex-glm", "vertex-deepseek", "deepseek"):
                with self.subTest(plugin=path.parent.parent.name, name=stale):
                    self.assertNotIn(stale, text)

    def test_the_check_reports_a_litellm_chain_entry(self):
        forged = (
            "    primary_chain:\n"
            "      - {harness: agy, model: gemini-4-carbon, effort: high}\n"
            "      - {harness: litellm, model: other-model}\n"
        )
        self.assertEqual(_registry_litellm_problems(forged), ["litellm-chain-entry"])

    def test_the_check_reports_the_muse_spark_name_in_a_comment(self):
        forged = "# of those, this registry assigns exactly one: Muse-Spark\n"
        self.assertEqual(_registry_litellm_problems(forged), ["muse-spark-name"])

    def test_the_check_reports_the_retired_chain_entry_as_both_problems(self):
        forged = "      - {harness: litellm, model: muse-spark}\n"
        self.assertEqual(
            _registry_litellm_problems(forged), ["litellm-chain-entry", "muse-spark-name"]
        )

    def test_the_check_accepts_the_claude_chain_entry(self):
        forged = "      - {harness: claude, model: fable}\n"
        self.assertEqual(_registry_litellm_problems(forged), [])


def _load_guard(path):
    spec = importlib.util.spec_from_file_location(
        f"muse_guard_{path.parent.parent.name.replace('-', '_')}", path
    )
    module = importlib.util.module_from_spec(spec)
    # The module body runs with bytecode writing off, so the load leaves no
    # `__pycache__` next to the hook; the caller's value is put back on every
    # exit, a raising body included.
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


# Each row is (expected classification, label, command). The deny rows are
# what AC-9 adds; the allow rows are the no-misfire floor the flag must not
# erode -- a wrapper call on the Standard tier, and the pre-existing
# commit-message / search-pattern shapes the guard has always let through.
GUARD_CASES = [
    (
        True,
        "wrapper, flag and value as separate tokens",
        '"${CLAUDE_PLUGIN_ROOT}/scripts/run_codex_exec.sh" readonly '
        '--litellm muse-spark-contributor -C /x "p"',
    ),
    (
        True,
        "wrapper, --litellm=value in one token",
        '/a/b/run_codex_exec.sh readonly --litellm=muse-spark-contributor "p"',
    ),
    (
        True,
        "wrapper behind a recognized wrapper word",
        'timeout 600 /a/run_codex_exec.sh readonly '
        '--litellm muse-spark-contributor "p"',
    ),
    (
        True,
        "wrapper inside a shell command string",
        "bash -c '/a/run_codex_exec.sh readonly "
        "--litellm muse-spark-contributor \"p\"'",
    ),
    (
        True,
        "bare codex on the contributor tier still classifies",
        'codex exec -p litellm -m muse-spark-contributor "p"',
    ),
    (
        False,
        "wrapper on the Standard tier",
        '"${CLAUDE_PLUGIN_ROOT}/scripts/run_codex_exec.sh" readonly '
        '--litellm muse-spark -C /x "p"',
    ),
    (
        False,
        "wrapper with no model selection at all",
        '/a/run_codex_exec.sh readonly -C /x "p"',
    ),
    (
        False,
        "commit message that happens to be the tier name",
        "git commit -m muse-spark-contributor",
    ),
    (
        False,
        "search pattern that happens to be the tier name",
        "grep -m muse-spark-contributor file",
    ),
    (
        False,
        "the tier name as a plain argument to an unrelated command",
        "echo --litellm muse-spark-contributor",
    ),
    (
        False,
        "-m is not the wrapper's own flag",
        'run_codex_exec.sh readonly -m muse-spark-contributor "p"',
    ),
    (
        False,
        "--litellm is not codex's own flag",
        'codex exec --litellm muse-spark-contributor "p"',
    ),
]


class TestConsentGuardCoversTheWrapperFlag(unittest.TestCase):
    """AC-9: `--litellm` is a model selection the consent guard sees."""

    @classmethod
    def setUpClass(cls):
        cls.guards = {name: _load_guard(path) for name, path in GUARD_PATHS.items()}

    def test_classification(self):
        for expected, label, command in GUARD_CASES:
            for plugin, guard in self.guards.items():
                with self.subTest(plugin=plugin, case=label):
                    self.assertEqual(
                        guard.is_contributor_invocation(command),
                        expected,
                        f"{label}: {command}",
                    )

    def test_case_table_is_non_vacuous(self):
        # Both verdicts are actually exercised, so a classifier stuck on one
        # answer cannot pass the table above.
        verdicts = {expected for expected, _label, _cmd in GUARD_CASES}
        self.assertEqual(verdicts, {True, False})

    def test_both_copies_carry_the_flag_name(self):
        for name, path in GUARD_PATHS.items():
            with self.subTest(plugin=name):
                self.assertIn(
                    '_LITELLM_FLAG_NAME = "--litellm"',
                    path.read_text(encoding="utf-8"),
                )


class TestGuardLoadWritesNoBytecode(unittest.TestCase):
    """AC-1, AC-2, AC-3 (hook-test-bytecode-suppression-others task0002; FR1,
    FR2): `_load_guard` turns bytecode writing off only while the guard
    module's body runs, for both plugins' `muse_guard.py`, and puts the
    caller's value back on every exit.

    Every test sets the starting value of `sys.dont_write_bytecode` itself: in a
    whole run the inherited value is already True (tests/test_merge_ci_wait.py
    sets it at import), and a test that inherited it would pass against a
    loader that never restored the flag. The module execution step is replaced
    for the duration of one load wherever a test needs to observe it or make it
    raise, so a broken loader writes nothing under `em-workflow/hooks/` or
    `em-review/hooks/` in those tests."""

    def setUp(self):
        # Registered first, so the value the test found comes back whether the
        # test passes, fails or errors.
        self.addCleanup(setattr, sys, "dont_write_bytecode", sys.dont_write_bytecode)

    def load(self, name, starting, exec_step=None):
        """`_load_guard` for one plugin's guard, with
        `sys.dont_write_bytecode` set to `starting` just before the call. When
        `exec_step` is given it replaces the module execution step for the
        duration of the call and is handed the module."""
        sys.dont_write_bytecode = starting
        if exec_step is None:
            return _load_guard(GUARD_PATHS[name])

        def replaced(loader, module):
            return exec_step(module)

        with mock.patch.object(
            importlib.machinery.SourceFileLoader, "exec_module", replaced
        ):
            return _load_guard(GUARD_PATHS[name])

    @staticmethod
    def cache_listing(directory):
        """The entries of `directory` with their size and modification time;
        empty when the directory does not exist."""
        if not directory.is_dir():
            return {}
        listing = {}
        for entry in directory.iterdir():
            stat = entry.stat()
            listing[entry.name] = (stat.st_size, stat.st_mtime_ns)
        return listing

    def test_ac1_flag_is_true_at_the_module_execution_step(self):
        for name in GUARD_PATHS:
            for starting in (False, True):
                with self.subTest(copy=name, starting=starting):
                    seen = []
                    self.load(
                        name, starting, lambda module: seen.append(sys.dont_write_bytecode)
                    )
                    self.assertEqual(seen, [True])

    def test_ac1_flag_is_true_at_a_module_execution_step_that_raises(self):
        def raising(module):
            raise RuntimeError("guard body raised; flag=%r" % sys.dont_write_bytecode)

        for name in GUARD_PATHS:
            for starting in (False, True):
                with self.subTest(copy=name, starting=starting):
                    with self.assertRaises(RuntimeError) as caught:
                        self.load(name, starting, raising)
                    self.assertEqual(
                        str(caught.exception), "guard body raised; flag=True"
                    )

    def test_ac1_a_real_load_adds_nothing_to_the_hooks_bytecode_cache(self):
        # The starting value is off: the one case in which a loader that does
        # not suppress writes a cache file next to the hook.
        for name, path in GUARD_PATHS.items():
            with self.subTest(copy=name):
                cache_dir = path.parent / "__pycache__"
                before = self.cache_listing(cache_dir)
                self.load(name, False)
                self.assertEqual(self.cache_listing(cache_dir), before)

    def test_ac2_flag_holds_the_starting_value_after_the_load_returns(self):
        for name in GUARD_PATHS:
            for starting in (False, True):
                with self.subTest(copy=name, starting=starting):
                    self.load(name, starting)
                    self.assertIs(sys.dont_write_bytecode, starting)

    def test_ac2_the_load_still_returns_the_executed_guard_module(self):
        for name, path in GUARD_PATHS.items():
            for starting in (False, True):
                with self.subTest(copy=name, starting=starting):
                    module = self.load(name, starting)
                    self.assertEqual(
                        module.__name__, f"muse_guard_{name.replace('-', '_')}"
                    )
                    self.assertEqual(Path(module.__file__), path)
                    self.assertTrue(callable(module.is_contributor_invocation))

    def test_ac3_the_exception_propagates_and_the_flag_holds_the_starting_value(self):
        for name in GUARD_PATHS:
            for starting in (False, True):
                with self.subTest(copy=name, starting=starting):
                    failure = RuntimeError("guard body raised")

                    def raising(module):
                        raise failure

                    with self.assertRaises(RuntimeError) as caught:
                        self.load(name, starting, raising)
                    self.assertIs(caught.exception, failure)
                    self.assertIs(sys.dont_write_bytecode, starting)


if __name__ == "__main__":
    unittest.main()
