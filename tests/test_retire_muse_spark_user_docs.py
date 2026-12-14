"""Tests for task0008 (retire-muse-spark): the user-facing description of the
review chain after litellm (muse-spark) was retired, and the major bump of
the two plugins' versions.

Covers task0008 Acceptance Criteria
(feature-docs/retire-muse-spark/tasks/task0008.md):

- AC-1 (FR1, FR2, FR7): both READMEs' chain tables equal the tables of
  SPEC.md FR1 (em-workflow, six perspectives) and FR2 (em-review, five
  perspectives, comprehensive included and not empty); the R2b paragraph names
  exactly the four retryable values, routes `cyber_policy_refused` to the next
  entry, routes the other three to the next entry of a different harness, and
  states the in-walk harness exclusion rule (IMPLEMENTATION.md C5, C6).
- AC-2 (FR9): em-workflow's README states nine PreToolUse(Bash) hooks in the
  IMPLEMENTATION.md C11 order and does not name muse_guard.py; neither README's
  requirements section names LiteLLM or vertex-review.
- AC-3 (FR9): the retired words (vertex-review, LiteLLM, Vertex, Muse,
  litellm) are absent from both plugin.json descriptions, the em-workflow and
  em-review marketplace entries, both READMEs and both review skills; the
  description phrases the existing tests ask for are still present (TS-8).
- AC-4 (FR10, NFR3, TS-8): each plugin's version is equal in plugin.json and
  in its marketplace entry, and its major is greater than the major at the
  base commit (compared as integers). plugin-dev's version and the
  marketplace's top-level description are the base commit's values.
- AC-5 (FR11): tests/test_muse_consent_version_bump.py does not exist and no
  other test module names it.

The base values are literals of the base commit (the way this repository's
version tests keep them), never read back from the files under test. Every
matcher has a negative proof on forged text. Standard library only.
"""

import ast
import json
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TESTS_DIR = REPO_ROOT / "tests"
MARKETPLACE_PATH = REPO_ROOT / ".claude-plugin" / "marketplace.json"
PLUGIN_JSON_PATHS = {
    "em-workflow": REPO_ROOT / "em-workflow" / ".claude-plugin" / "plugin.json",
    "em-review": REPO_ROOT / "em-review" / ".claude-plugin" / "plugin.json",
}
README_PATHS = {
    "em-workflow": REPO_ROOT / "em-workflow" / "README.md",
    "em-review": REPO_ROOT / "em-review" / "README.md",
}
SKILL_PATHS = {
    "em-workflow": REPO_ROOT / "em-workflow" / "skills" / "review" / "SKILL.md",
    "em-review": REPO_ROOT / "em-review" / "skills" / "multi-review" / "SKILL.md",
}

# Values at the base commit of retire-muse-spark (f07ad4658).
BASE_VERSIONS = {"em-workflow": "0.6.5", "em-review": "0.7.3", "plugin-dev": "0.1.2"}
BASE_MARKETPLACE_DESCRIPTION = "Personal marketplace of Claude Code plugins maintained by em"


def _read(path):
    return path.read_text(encoding="utf-8")


def _load_json(path):
    return json.loads(_read(path))


def _marketplace_entry(data, name):
    for entry in data.get("plugins", []):
        if entry.get("name") == name:
            return entry
    raise AssertionError(f"no marketplace entry named {name!r}")


def _forge(text, old, new):
    """Replace `old` once; the replacement must hit, so a forged text never
    silently equals the real one."""
    if old not in text:
        raise AssertionError(f"forge anchor not found: {old!r}")
    forged = text.replace(old, new, 1)
    assert forged != text, "mutation did not apply"
    return forged


# ---------------------------------------------------------------------------
# AC-3: the retired words
# ---------------------------------------------------------------------------

RETIRED_TERMS = ("vertex-review", "litellm", "vertex", "muse")


def retired_terms_in(text):
    """The retired terms that occur in `text`, compared without regard to
    case ("LiteLLM", "Vertex AI", "Meta Muse" and "litellm-harness" are all
    covered by the four stems)."""
    lowered = text.lower()
    return [term for term in RETIRED_TERMS if term in lowered]


# ---------------------------------------------------------------------------
# AC-1: the chain tables (SPEC.md FR1 and FR2)
# ---------------------------------------------------------------------------

CHAIN_HEADER = ("観点", "1 段目", "2 段目", "3 段目")

CARBON_HIGH = "agy gemini-4-carbon/high"
NEON_XHIGH = "agy gemini-4-neon/xhigh"
SOL_XHIGH = "codex gpt-6.2-sol/xhigh"
ASTRA_XHIGH = "codex gpt-6.2-astra/xhigh"
ASTRA_HIGH = "codex gpt-6.3-astra/high"
FABLE = "claude fable"
OPUS_HIGH = "agy claude-opus-5-5/high"

EM_WORKFLOW_CHAINS = {
    "security": (CARBON_HIGH, ASTRA_XHIGH, FABLE),
    "architecture": (CARBON_HIGH, ASTRA_HIGH, FABLE),
    "comprehensive": (CARBON_HIGH, ASTRA_HIGH, FABLE),
    "performance": (NEON_XHIGH, SOL_XHIGH, OPUS_HIGH),
    "spec": (NEON_XHIGH, SOL_XHIGH, OPUS_HIGH),
    "license": ("agy gemini-4-neon/low", "codex gpt-6.2-sol/low", "agy claude-opus-5-5/low"),
}
EM_REVIEW_CHAINS = {
    "security": (CARBON_HIGH, ASTRA_XHIGH, FABLE),
    "architecture": (CARBON_HIGH, ASTRA_HIGH, FABLE),
    "comprehensive": (CARBON_HIGH, ASTRA_HIGH, FABLE),
    "performance": (NEON_XHIGH, SOL_XHIGH, OPUS_HIGH),
    "spec": (NEON_XHIGH, SOL_XHIGH, OPUS_HIGH),
}
EXPECTED_CHAINS = {"em-workflow": EM_WORKFLOW_CHAINS, "em-review": EM_REVIEW_CHAINS}


def chain_table(text):
    """The chain table as {perspective: (1st, 2nd, 3rd)} read from the lines
    that follow the header row, or None when the header row is absent."""
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        cells = tuple(cell.strip() for cell in line.strip().strip("|").split("|"))
        if line.strip().startswith("|") and cells == CHAIN_HEADER:
            start = index
            break
    if start is None:
        return None
    rows = {}
    for line in lines[start + 1 :]:
        if not line.strip().startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if set(cells[0]) <= set("-: "):
            continue  # the |---|---| separator row
        rows[cells[0]] = tuple(cells[1:])
    return rows


def chain_problems(text, expected):
    rows = chain_table(text)
    if rows is None:
        return ["chain-table-missing"]
    problems = []
    for perspective, chain in expected.items():
        if perspective not in rows:
            problems.append(f"perspective-missing:{perspective}")
        elif rows[perspective] != chain:
            problems.append(f"chain-mismatch:{perspective}")
    for perspective in rows:
        if perspective not in expected:
            problems.append(f"perspective-unexpected:{perspective}")
    return problems


def _rewrite_chain_row(text, perspective, cells):
    """Forge a copy of `text` whose chain-table row for `perspective` carries
    `cells`; raises when no row names it."""
    out, applied = [], False
    for line in text.splitlines(keepends=True):
        if line.startswith(f"| {perspective} |"):
            line = "| " + " | ".join((perspective,) + tuple(cells)) + " |\n"
            applied = True
        out.append(line)
    if not applied:
        raise AssertionError(f"no chain-table row names {perspective!r}")
    return "".join(out)


class _ReadmeCase(unittest.TestCase):
    plugin = None

    @classmethod
    def setUpClass(cls):
        cls.text = _read(README_PATHS[cls.plugin])


class _ChainTableMixin:
    def test_ac1_chain_table_equals_the_spec_table(self):
        self.assertEqual(chain_problems(self.text, EXPECTED_CHAINS[self.plugin]), [])

    def test_ac1_chain_table_is_not_vacuous(self):
        rows = chain_table(self.text)
        self.assertIsNotNone(rows)
        self.assertEqual(len(rows), len(EXPECTED_CHAINS[self.plugin]))
        for perspective, chain in rows.items():
            self.assertEqual(len(chain), 3, perspective)
            self.assertTrue(all(chain), perspective)

    def test_ac1_forged_litellm_row_is_rejected(self):
        forged = _rewrite_chain_row(
            self.text, "security", (CARBON_HIGH, ASTRA_XHIGH, "litellm muse-spark")
        )
        self.assertEqual(
            chain_problems(forged, EXPECTED_CHAINS[self.plugin]),
            ["chain-mismatch:security"],
        )
        self.assertIn("litellm", retired_terms_in(forged))

    def test_ac1_forged_empty_comprehensive_chain_is_rejected(self):
        forged = _rewrite_chain_row(self.text, "comprehensive", ("（なし。Claude 専用）", "-", "-"))
        self.assertEqual(
            chain_problems(forged, EXPECTED_CHAINS[self.plugin]),
            ["chain-mismatch:comprehensive"],
        )

    def test_ac1_forged_table_without_a_perspective_is_rejected(self):
        row = next(
            line for line in self.text.splitlines(keepends=True) if line.startswith("| spec |")
        )
        forged = _forge(self.text, row, "")
        self.assertEqual(
            chain_problems(forged, EXPECTED_CHAINS[self.plugin]), ["perspective-missing:spec"]
        )

    def test_ac1_forged_readme_without_the_table_header_is_rejected(self):
        forged = _forge(self.text, "| 観点 | 1 段目 | 2 段目 | 3 段目 |", "| 観点 | チェーン |")
        self.assertEqual(chain_problems(forged, EXPECTED_CHAINS[self.plugin]), ["chain-table-missing"])


class TestEmWorkflowChainTable(_ChainTableMixin, _ReadmeCase):
    plugin = "em-workflow"


class TestEmReviewChainTable(_ChainTableMixin, _ReadmeCase):
    plugin = "em-review"

    def test_ac1_comprehensive_is_not_described_as_claude_only(self):
        for phrase in ("comprehensive は Claude 専用", "設計上 Claude のみ", "（なし。Claude 専用）"):
            self.assertNotIn(phrase, self.text)

    def test_ac1_forged_claude_only_comprehensive_wording_is_detected(self):
        forged = self.text + "\ncomprehensive は Claude 専用。\n"
        self.assertIn("comprehensive は Claude 専用", forged)


# ---------------------------------------------------------------------------
# AC-1: the R2b paragraph (IMPLEMENTATION.md C5, C6)
# ---------------------------------------------------------------------------

HOP_ANCHOR = "R2b はスキップ理由が retryable なときだけチェーンを進める"
RETRYABLE_VALUES = {"rate_limited", "budget_exhausted", "harness_unavailable", "cyber_policy_refused"}
RETIRED_SKIP_REASONS = ("contributor_consent_missing", "review_data_too_large")
ROUTING_SENTENCE = (
    "`cyber_policy_refused` は次のエントリへ、"
    "`rate_limited` / `budget_exhausted` / `harness_unavailable` は**別ハーネス**の次エントリへ飛ぶ。"
)
WALK_EXCLUSION = "同じ walk の残りではそのハーネスのエントリを呼ばず、ホップも数えない"
PER_SHARD_HOPS = "ホップ数はシャードごとに数える"


def hop_paragraph(text):
    """The README line holding the R2b paragraph (the README keeps a
    paragraph on one line); an empty string when none does."""
    for line in text.splitlines():
        if HOP_ANCHOR in line:
            return line
    return ""


def hop_problems(text, split_passes):
    """`split_passes` is True for em-workflow, whose review splits a large
    input into shards and counts hops per shard."""
    paragraph = hop_paragraph(text)
    if not paragraph:
        return ["hop-paragraph-missing"]
    problems = []
    values = set(re.findall(r"`([a-z]+(?:_[a-z]+)+)`", paragraph))
    if values != RETRYABLE_VALUES:
        problems.append("retryable-set:" + ",".join(sorted(values ^ RETRYABLE_VALUES)))
    if ROUTING_SENTENCE not in paragraph:
        problems.append("routing-sentence-missing")
    anchor = paragraph.find("`rate_limited`")
    if anchor >= 0 and "cyber_policy_refused" in paragraph[anchor:]:
        problems.append("cyber-policy-refused-in-different-harness-group")
    if WALK_EXCLUSION not in paragraph:
        problems.append("walk-exclusion-missing")
    if split_passes and PER_SHARD_HOPS not in paragraph:
        problems.append("per-shard-hops-missing")
    for retired in RETIRED_SKIP_REASONS:
        if retired in text:
            problems.append(f"retired-skip-reason:{retired}")
    return problems


class _HopParagraphMixin:
    split_passes = False

    def problems(self, text):
        return hop_problems(text, self.split_passes)

    def test_ac1_hop_paragraph_states_the_four_values_and_the_walk_rule(self):
        self.assertEqual(self.problems(self.text), [])

    def test_ac1_forged_paragraph_with_a_retired_value_is_rejected(self):
        forged = _forge(
            self.text,
            "`harness_unavailable` は**別ハーネス**",
            "`harness_unavailable` / `review_data_too_large` は**別ハーネス**",
        )
        self.assertIn("retryable-set:review_data_too_large", self.problems(forged))
        self.assertIn("retired-skip-reason:review_data_too_large", self.problems(forged))

    def test_ac1_forged_paragraph_without_the_walk_exclusion_is_rejected(self):
        forged = _forge(self.text, WALK_EXCLUSION, "")
        self.assertEqual(self.problems(forged), ["walk-exclusion-missing"])

    def test_ac1_forged_paragraph_with_the_refusal_in_the_other_group_is_rejected(self):
        forged = _forge(
            self.text,
            "`harness_unavailable` は**別ハーネス**",
            "`harness_unavailable` / `cyber_policy_refused` は**別ハーネス**",
        )
        problems = self.problems(forged)
        self.assertIn("cyber-policy-refused-in-different-harness-group", problems)
        self.assertIn("routing-sentence-missing", problems)

    def test_ac1_forged_paragraph_with_rate_limited_in_the_next_entry_group_is_rejected(self):
        forged = _forge(
            self.text,
            "`cyber_policy_refused` は次のエントリへ、`rate_limited` / ",
            "`rate_limited` / `cyber_policy_refused` は次のエントリへ、",
        )
        self.assertIn("routing-sentence-missing", self.problems(forged))

    def test_ac1_forged_readme_without_the_paragraph_is_rejected(self):
        forged = _forge(self.text, HOP_ANCHOR, "R2b の説明")
        self.assertEqual(self.problems(forged), ["hop-paragraph-missing"])

    def test_ac1_retired_skip_reasons_are_absent_from_the_whole_readme(self):
        for retired in RETIRED_SKIP_REASONS:
            self.assertNotIn(retired, self.text)


class TestEmWorkflowHopParagraph(_HopParagraphMixin, _ReadmeCase):
    plugin = "em-workflow"
    split_passes = True

    def test_ac1_forged_paragraph_without_the_per_shard_rule_is_rejected(self):
        forged = _forge(self.text, PER_SHARD_HOPS, "")
        self.assertEqual(self.problems(forged), ["per-shard-hops-missing"])


class TestEmReviewHopParagraph(_HopParagraphMixin, _ReadmeCase):
    plugin = "em-review"


# ---------------------------------------------------------------------------
# AC-2: em-workflow's PreToolUse(Bash) hooks and both requirements sections
# ---------------------------------------------------------------------------

# IMPLEMENTATION.md C11: the nine PreToolUse(Bash) hooks in hooks.json order.
HOOK_ORDER = (
    "gitleaks-precommit.sh",
    "kill-guard.py",
    "bash_guard.py",
    "failed-run-cleanup-guard.py",
    "interpreter-mismatch-guard.py",
    "loop-command-guard.py",
    "cross-repo-write-guard.py",
    "destructive-guard.py",
    "heredoc-stdin-guard.py",
)
HOOK_SENTENCE_RE = re.compile(
    r"PreToolUse\(Bash\) の (\d+) 本は `hooks\.json` に次の順で登録している（([^）]*)）"
)


def hook_problems(text):
    match = HOOK_SENTENCE_RE.search(text)
    if match is None:
        return ["hook-sentence-missing"]
    problems = []
    if int(match.group(1)) != len(HOOK_ORDER):
        problems.append(f"hook-count:{match.group(1)}")
    if tuple(name.strip() for name in match.group(2).split("→")) != HOOK_ORDER:
        problems.append("hook-order")
    if "muse_guard" in text:
        problems.append("muse-guard-named")
    return problems


def markdown_section(text, heading):
    """The body of the "## heading" section up to the next "## " heading, or
    None when the section is absent."""
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return match.group(1) if match else None


class TestEmWorkflowHooks(_ReadmeCase):
    plugin = "em-workflow"

    def test_ac2_readme_states_nine_hooks_in_the_c11_order(self):
        self.assertEqual(hook_problems(self.text), [])

    def test_ac2_forged_ten_hook_sentence_is_rejected(self):
        forged = _forge(self.text, "PreToolUse(Bash) の 9 本", "PreToolUse(Bash) の 10 本")
        self.assertEqual(hook_problems(forged), ["hook-count:10"])

    def test_ac2_forged_sentence_with_muse_guard_back_in_the_list_is_rejected(self):
        forged = _forge(
            self.text,
            "failed-run-cleanup-guard.py → interpreter-mismatch-guard.py",
            "failed-run-cleanup-guard.py → muse_guard.py → interpreter-mismatch-guard.py",
        )
        problems = hook_problems(forged)
        self.assertIn("hook-order", problems)
        self.assertIn("muse-guard-named", problems)

    def test_ac2_forged_sentence_with_two_hooks_swapped_is_rejected(self):
        forged = _forge(
            self.text,
            "kill-guard.py → bash_guard.py",
            "bash_guard.py → kill-guard.py",
        )
        self.assertEqual(hook_problems(forged), ["hook-order"])

    def test_ac2_forged_readme_without_the_sentence_is_rejected(self):
        forged = _forge(self.text, "に次の順で登録している", "に登録している")
        self.assertEqual(hook_problems(forged), ["hook-sentence-missing"])

    def test_ac2_guard_names_other_than_the_retired_one_stay_in_the_table(self):
        for name in ("gitleaks-precommit.sh", "kill-guard.py", "gitleaks-write-guard.sh", "destructive-guard.py"):
            self.assertIn(f"`hooks/{name}`", self.text)


class _RequirementsMixin:
    def test_ac2_requirements_section_names_neither_litellm_nor_vertex_review(self):
        section = markdown_section(self.text, "要件")
        self.assertIsNotNone(section)
        self.assertEqual(retired_terms_in(section), [])

    def test_ac2_requirements_section_keeps_the_agy_and_codex_bullets(self):
        section = markdown_section(self.text, "要件")
        self.assertIn("- Antigravity CLI（`agy`", section)
        self.assertIn("- Codex CLI（", section)

    def test_ac2_forged_requirements_section_with_vertex_review_is_rejected(self):
        section = markdown_section(self.text, "要件")
        forged = _forge(
            self.text,
            section,
            section.rstrip("\n") + "\n- `vertex-review` プラグイン + LiteLLM ハーネス（任意）\n\n",
        )
        self.assertEqual(
            retired_terms_in(markdown_section(forged, "要件")), ["vertex-review", "litellm", "vertex"]
        )


class TestEmWorkflowRequirements(_RequirementsMixin, _ReadmeCase):
    plugin = "em-workflow"


class TestEmReviewRequirements(_RequirementsMixin, _ReadmeCase):
    plugin = "em-review"


# ---------------------------------------------------------------------------
# AC-3: retired words in every user-facing file; the phrases that stay
# ---------------------------------------------------------------------------


class TestRetiredWordsAreAbsent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        marketplace = _load_json(MARKETPLACE_PATH)
        cls.targets = {}
        for plugin in ("em-workflow", "em-review"):
            cls.targets[f"{plugin} plugin.json description"] = _load_json(PLUGIN_JSON_PATHS[plugin])[
                "description"
            ]
            cls.targets[f"{plugin} marketplace entry"] = json.dumps(
                _marketplace_entry(marketplace, plugin), ensure_ascii=False
            )
            cls.targets[f"{plugin} README"] = _read(README_PATHS[plugin])
            cls.targets[f"{plugin} review skill"] = _read(SKILL_PATHS[plugin])

    def test_ac3_no_target_names_a_retired_word(self):
        for label, text in self.targets.items():
            with self.subTest(target=label):
                self.assertEqual(retired_terms_in(text), [])

    def test_ac3_the_target_set_is_not_vacuous(self):
        self.assertEqual(len(self.targets), 8)
        for label, text in self.targets.items():
            self.assertGreater(len(text), 200, label)

    def test_ac3_forged_description_with_litellm_is_rejected(self):
        forged = self.targets["em-workflow plugin.json description"] + " Reached through LiteLLM."
        self.assertEqual(retired_terms_in(forged), ["litellm"])

    def test_ac3_forged_description_with_vertex_ai_and_meta_muse_is_rejected(self):
        forged = self.targets["em-review marketplace entry"] + " Vertex AI MaaS / Meta Muse"
        self.assertEqual(retired_terms_in(forged), ["vertex", "muse"])

    def test_ac3_forged_readme_with_a_vertex_review_bullet_is_rejected(self):
        forged = self.targets["em-workflow README"] + "\n- `vertex-review` プラグイン\n"
        self.assertEqual(retired_terms_in(forged), ["vertex-review", "vertex"])

    def test_ac3_forged_skill_description_with_muse_is_rejected(self):
        forged = _forge(self.targets["em-review review skill"], "agy", "agy / Muse", )
        self.assertEqual(retired_terms_in(forged), ["muse"])

    def test_ac3_a_clean_text_is_accepted(self):
        self.assertEqual(retired_terms_in("agy → codex → claude fable"), [])


# Phrases the existing tests ask of the descriptions (task0008.md Design).
EM_WORKFLOW_DESCRIPTION_PHRASES = (
    "/em-workflow:develop drives",
    "integration worktree",
    "commit-docs.sh",
    "batch-policies.yaml",
    "batch-mode.md",
    "/em-workflow:merge",
    "requirements-analyst",
    "spec-writer",
    "implementation-planner",
    "rework-planner",
)
EM_WORKFLOW_MARKETPLACE_PHRASES = ("/em-workflow:develop drives a git-setup gate",)
EM_REVIEW_DESCRIPTION_PHRASES = ("/em-review:multi-review reviews the current git diff",)


def missing_phrases(text, phrases):
    return [phrase for phrase in phrases if phrase not in text]


class TestDescriptionPhrasesStay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        marketplace = _load_json(MARKETPLACE_PATH)
        cls.workflow_plugin = _load_json(PLUGIN_JSON_PATHS["em-workflow"])["description"]
        cls.review_plugin = _load_json(PLUGIN_JSON_PATHS["em-review"])["description"]
        cls.workflow_entry = _marketplace_entry(marketplace, "em-workflow")["description"]
        cls.review_entry = _marketplace_entry(marketplace, "em-review")["description"]

    def test_ac3_em_workflow_plugin_json_keeps_its_phrases(self):
        self.assertEqual(missing_phrases(self.workflow_plugin, EM_WORKFLOW_DESCRIPTION_PHRASES), [])

    def test_ac3_em_workflow_marketplace_entry_keeps_its_phrase(self):
        self.assertEqual(missing_phrases(self.workflow_entry, EM_WORKFLOW_MARKETPLACE_PHRASES), [])

    def test_ac3_em_review_descriptions_keep_their_phrase(self):
        self.assertEqual(missing_phrases(self.review_plugin, EM_REVIEW_DESCRIPTION_PHRASES), [])
        self.assertEqual(missing_phrases(self.review_entry, EM_REVIEW_DESCRIPTION_PHRASES), [])

    def test_ac3_a_description_without_its_phrase_is_rejected(self):
        forged = _forge(self.workflow_plugin, "commit-docs.sh", "the commit script")
        self.assertEqual(missing_phrases(forged, EM_WORKFLOW_DESCRIPTION_PHRASES), ["commit-docs.sh"])

    def test_ac3_the_chain_is_described_in_the_new_terms(self):
        for label, text in (
            ("em-workflow plugin.json", self.workflow_plugin),
            ("em-workflow marketplace", self.workflow_entry),
            ("em-review plugin.json", self.review_plugin),
            ("em-review marketplace", self.review_entry),
        ):
            with self.subTest(description=label):
                self.assertIn("Antigravity CLI", text)
                self.assertIn("Codex CLI", text)
                self.assertIn("Claude fable", text)


# ---------------------------------------------------------------------------
# AC-4: versions
# ---------------------------------------------------------------------------

VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def version_parts(version):
    """X.Y.Z as three ints; AssertionError when the string is of another
    shape, so a malformed version is never compared."""
    match = VERSION_RE.match(version or "")
    if match is None:
        raise AssertionError(f"version {version!r} is not of the form X.Y.Z")
    return tuple(int(part) for part in match.groups())


def assert_major_raised(test, version, base):
    """The major of `version` is greater than the major of `base`, compared
    as integers (never as strings)."""
    test.assertGreater(
        version_parts(version)[0],
        version_parts(base)[0],
        f"major of {version!r} is not greater than the major of {base!r}",
    )


def assert_versions_equal(test, version_a, version_b):
    test.assertEqual(version_a, version_b, f"registries disagree: {version_a!r} != {version_b!r}")


class TestVersions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.marketplace = _load_json(MARKETPLACE_PATH)
        cls.manifest_versions = {
            plugin: _load_json(path)["version"] for plugin, path in PLUGIN_JSON_PATHS.items()
        }
        cls.entry_versions = {
            plugin: _marketplace_entry(cls.marketplace, plugin)["version"]
            for plugin in PLUGIN_JSON_PATHS
        }

    def test_ac4_plugin_json_and_marketplace_entry_agree(self):
        for plugin in PLUGIN_JSON_PATHS:
            with self.subTest(plugin=plugin):
                assert_versions_equal(self, self.manifest_versions[plugin], self.entry_versions[plugin])

    def test_ac4_major_is_greater_than_the_base_commit_major(self):
        for plugin in PLUGIN_JSON_PATHS:
            with self.subTest(plugin=plugin):
                assert_major_raised(self, self.manifest_versions[plugin], BASE_VERSIONS[plugin])
                assert_major_raised(self, self.entry_versions[plugin], BASE_VERSIONS[plugin])

    def test_ac4_plugin_dev_version_is_the_base_value(self):
        entry = _marketplace_entry(self.marketplace, "plugin-dev")
        self.assertEqual(entry["version"], BASE_VERSIONS["plugin-dev"])

    def test_ac4_marketplace_top_level_description_is_the_base_value(self):
        self.assertEqual(self.marketplace["description"], BASE_MARKETPLACE_DESCRIPTION)

    def test_ac4_the_three_entries_are_found_by_name(self):
        names = [entry["name"] for entry in self.marketplace["plugins"]]
        for plugin in BASE_VERSIONS:
            self.assertIn(plugin, names)


class TestVersionMatchersDetectRegressions(unittest.TestCase):
    def test_ac4_a_patch_only_bump_is_rejected(self):
        with self.assertRaises(AssertionError):
            assert_major_raised(self, "0.6.6", BASE_VERSIONS["em-workflow"])

    def test_ac4_a_minor_bump_is_rejected(self):
        with self.assertRaises(AssertionError):
            assert_major_raised(self, "0.7.0", BASE_VERSIONS["em-workflow"])

    def test_ac4_the_base_version_itself_is_rejected(self):
        with self.assertRaises(AssertionError):
            assert_major_raised(self, BASE_VERSIONS["em-review"], BASE_VERSIONS["em-review"])

    def test_ac4_a_major_bump_is_accepted(self):
        assert_major_raised(self, "1.0.0", BASE_VERSIONS["em-workflow"])  # must not raise

    def test_ac4_the_comparison_is_integer_not_string(self):
        # As strings "10.0.0" sorts below "9.1.0"; as integers 10 > 9.
        self.assertLess("10.0.0", "9.1.0")
        assert_major_raised(self, "10.0.0", "9.1.0")  # must not raise

    def test_ac4_a_malformed_version_is_rejected(self):
        for malformed in ("1.0", "one.0.0", "", None):
            with self.subTest(version=malformed):
                with self.assertRaises(AssertionError):
                    assert_major_raised(self, malformed, BASE_VERSIONS["em-workflow"])

    def test_ac4_disagreeing_registries_are_rejected(self):
        with self.assertRaises(AssertionError):
            assert_versions_equal(self, "1.0.0", "1.0.1")


# ---------------------------------------------------------------------------
# AC-5: the deleted module
# ---------------------------------------------------------------------------

# Built from parts so that this module does not name the deleted one.
DELETED_MODULE = "test_muse_consent" + "_version_bump"


def modules_naming(name, modules):
    """The test modules (as {file name: text}) whose text contains `name`."""
    return sorted(file_name for file_name, text in modules.items() if name in text)


class TestDeletedModule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = {
            path.name: _read(path)
            for path in TESTS_DIR.glob("test_*.py")
            if path.name != Path(__file__).name
        }

    def test_ac5_the_module_does_not_exist(self):
        self.assertFalse((TESTS_DIR / f"{DELETED_MODULE}.py").exists())

    def test_ac5_no_test_module_names_it(self):
        self.assertEqual(modules_naming(DELETED_MODULE, self.modules), [])

    def test_ac5_the_scan_is_not_vacuous(self):
        self.assertGreater(len(self.modules), 100)

    def test_ac5_a_module_that_names_it_is_detected(self):
        forged = dict(self.modules, **{"test_forged.py": f"# see tests/{DELETED_MODULE}.py\n"})
        self.assertEqual(modules_naming(DELETED_MODULE, forged), ["test_forged.py"])


class TestOwnModuleStdlibOnly(unittest.TestCase):
    def test_only_standard_library_imports(self):
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        self.assertEqual(sorted(m for m in modules if m not in sys.stdlib_module_names), [])


if __name__ == "__main__":
    unittest.main()
