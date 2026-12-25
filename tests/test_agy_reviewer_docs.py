"""The agy harness in both plugins: agent, registry, protocol and routes.

Text checks over whitespace-normalized documents.
"""

import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ("em-workflow", "em-review")


def read(*parts):
    return REPO_ROOT.joinpath(*parts).read_text(encoding="utf-8")


def norm(text):
    return re.sub(r"\s+", " ", text)


class TestAgyReviewerAgent(unittest.TestCase):
    def test_every_skip_object_is_valid_and_names_agy(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = read(plugin, "agents", "agy-reviewer.md")
                objects = [json.loads(m) for m in re.findall(r'\{"findings": .*?\}', text)]
                self.assertGreaterEqual(len(objects), 5)
                for obj in objects:
                    self.assertEqual(obj["source"], "agy")
                    self.assertIs(obj["skipped"], True)
                reasons = {o["skip_reason"] for o in objects}
                self.assertEqual(
                    reasons,
                    {"protocol_unresolved", "schema_unresolved", "skill_unresolved",
                     "harness_unavailable", "rate_limited"},
                )

    def test_exit_codes_decide_the_result(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = norm(read(plugin, "agents", "agy-reviewer.md"))
                self.assertIn("Decide from the exit code the task notification reports", text)
                for code in ("`0`", "`75`", "`124`"):
                    self.assertIn(code, text)

    def test_launch_goes_through_the_wrapper(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = read(plugin, "agents", "agy-reviewer.md")
                self.assertIn("/scripts/run_agy_exec.py", text)
                self.assertIn('--model "<model>"', text)
                self.assertNotRegex(text, r"(?m)^\s*agy -p")
        self.assertIn('--read "<diff_path>"', read("em-review", "agents", "agy-reviewer.md"))


    def test_prompt_carries_the_perspective_inputs(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = norm(read(plugin, "agents", "agy-reviewer.md"))
                task = text[text.index("- `<task>`"):text.index("- `<structured_output_contract>`")]
                self.assertIn("`spec_path`", task)
                self.assertIn("`round_context`", task)
        self.assertIn("`project_license`", read("em-workflow", "agents", "agy-reviewer.md"))

    def test_license_criteria_are_readable(self):
        self.assertIn(
            '--read "${CLAUDE_PLUGIN_ROOT}/references/license-compat.md"',
            read("em-workflow", "agents", "agy-reviewer.md"),
        )

    def test_grounding_rules_forbid_interactive_launches_and_repointing(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = norm(read(plugin, "agents", "agy-reviewer.md"))
                self.assertIn("Never launch an interpreter or shell in interactive mode", text)
        self.assertIn(
            "never re-pointed to an unrelated changed file",
            norm(read("em-workflow", "agents", "agy-reviewer.md")),
        )

    def test_shared_prompting_skill_pins_no_harness_source(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = read(plugin, "skills", "codex-prompting", "SKILL.md")
                self.assertNotIn('`"source": "codex"`', text)

    def test_failure_summary_carries_the_wrapper_message(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                self.assertIn(
                    '"summary": "skipped: agy failed: <message>"',
                    read(plugin, "agents", "agy-reviewer.md"),
                )


class TestAgyReviewerBackgroundLaunch(unittest.TestCase):
    def sections(self, plugin):
        text = norm(read(plugin, "agents", "agy-reviewer.md"))
        step5 = text[text.index("## Step 5: Execute"):text.index("## Step 6: Return")]
        step6 = text[text.index("## Step 6: Return"):]
        return step5, step6

    def test_step5_launches_in_the_background_and_waits(self):
        for plugin in ("em-workflow", "em-review"):
            with self.subTest(plugin=plugin):
                step5, _ = self.sections(plugin)
                self.assertIn(
                    "Run this Bash tool call with `run_in_background: true`.", step5
                )
                self.assertIn(
                    "End the turn and wait for its task notification; do not read "
                    "the output file, poll, or sleep before it arrives.", step5
                )
                self.assertIn("`[exited with code N]`", step5)
                self.assertNotIn("600000", step5)

    def test_step6_reads_the_exit_code_from_the_notification(self):
        for plugin in ("em-workflow", "em-review"):
            with self.subTest(plugin=plugin):
                _, step6 = self.sections(plugin)
                self.assertIn("the exit code the task notification reports", step6)
                self.assertNotIn("the exit code the Bash tool reports", step6)


class TestAgyProbesAndRegistry(unittest.TestCase):
    def test_every_agy_probe_checks_python3(self):
        files = [(p, "agents", "agy-reviewer.md") for p in PLUGINS]
        files += [(p, "references", "review-phase.md") for p in PLUGINS]
        files += [("em-workflow", "references", "question-resolution.md")]
        for parts in files:
            with self.subTest(file="/".join(parts)):
                text = read(*parts)
                for line in [l for l in text.splitlines() if "command -v agy" in l]:
                    self.assertIn("command -v python3", line)

    def test_rate_limit_skip_example_names_no_single_harness(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = read(plugin, "references", "review-protocol.md")
                self.assertNotIn('"summary": "skipped: codex rate limited"', text)

    def test_registry_states_no_reason_for_the_effort(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = read(plugin, "references", "reviewers.yaml")
                self.assertNotIn("has no effort above", text)


class TestEmReviewRecordSample(unittest.TestCase):
    def test_every_walk_in_the_sample_follows_the_chain_order(self):
        text = read("em-review", "references", "review-phase.md")
        block = text[text.index("perspective_runs:\n"):text.index("findings:", text.index("perspective_runs:\n"))]
        for perspective in ("security", "performance"):
            sources = re.findall(rf"perspective: {perspective}, source: (\w+)", block)
            walk = [s for s in sources if s != "claude"]
            # litellm left the chain in retire-muse-spark task0002 (FR6); the
            # claude fable row is filtered with every other claude source.
            self.assertEqual(walk, ["agy", "codex"][:len(walk)], perspective)


class TestHarnessVocabulary(unittest.TestCase):
    def test_schema_source_enum_has_agy(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                schema = json.loads(read(plugin, "references", "review-output-schema.json"))
                self.assertIn("agy", schema["properties"]["source"]["enum"])

    def test_review_phase_probes_and_dispatches_agy(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = norm(read(plugin, "references", "review-phase.md"))
                self.assertIn(
                    '`agy_available = [ -f "${CLAUDE_PLUGIN_ROOT}/scripts/run_agy_exec.py" ] '
                    "&& command -v python3 && command -v agy`", text)
                self.assertIn(f'`{{harness: agy}}` → `Task(subagent_type="{plugin}:agy-reviewer")`', text)

    def test_protocol_lists_the_agy_reviewer(self):
        for plugin in PLUGINS:
            with self.subTest(plugin=plugin):
                text = read(plugin, "references", "review-protocol.md")
                self.assertIn(f"`{plugin}:agy-reviewer`", text)
                # Refreshed by retire-muse-spark task0003 (FR6): the source
                # list of the output example ends at `codex`; `litellm` is gone.
                self.assertIn('"source": "claude|agy|codex"\n', text)
                self.assertNotIn("litellm", text)


# retire-muse-spark task0005 (FR5): the pre-survey step of the develop skill
# walks agy then codex (then the two sonnet entries of
# pre-survey-sonnet-fallback); the matcher is a plain predicate so a forged skill text
# that brings the retired third entry back is run through the same check.
PRE_SURVEY_ORDER_SENTENCE = (
    "ハーネスはagy→codex→agyのsonnet→Claudeのsonnetの順に試し、各エントリの"
    "モデルとeffortは`tier-rules.yaml`の`codex_output_schema`の"
    "`invocation.routes`に従う"
)


def pre_survey_walks_agy_then_codex(skill_text):
    compact = norm(skill_text).replace(" ", "")
    return PRE_SURVEY_ORDER_SENTENCE in compact and "litellm" not in compact.lower()


class TestNonReviewRoutes(unittest.TestCase):
    def test_consultation_leads_with_agy(self):
        text = norm(read("em-workflow", "references", "question-resolution.md"))
        self.assertIn("two harness entries, tried in this order — `agy`, then `codex`", text)
        self.assertNotIn("three harness entries", text)
        self.assertIn("scripts/run_agy_exec.py", text)

    def test_pre_survey_runs_on_agy(self):
        skill = norm(read("em-workflow", "skills", "develop", "SKILL.md"))
        rules = read("em-workflow", "references", "tier-rules.yaml")
        self.assertIn("run_agy_exec.py", skill)
        self.assertIn("run_agy_exec.py", rules)
        self.assertIn("references/pre-survey-output-schema.json", rules)
        self.assertIn("`--output-schema`", skill)
        self.assertIn("references/pre-survey-output-schema.json", skill)

    def test_pre_survey_walks_agy_then_codex(self):
        skill = norm(read("em-workflow", "skills", "develop", "SKILL.md"))
        rules = read("em-workflow", "references", "tier-rules.yaml")
        self.assertIn(PRE_SURVEY_ORDER_SENTENCE, skill.replace(" ", ""))
        self.assertTrue(pre_survey_walks_agy_then_codex(skill))
        self.assertIn("Codex consultation procedure の step 1（Availability probe）と step 2（Wrapper invocation）", skill)
        self.assertIn("非ゼロで終わったら次のエントリへ進む", skill)
        self.assertIn("すべてのエントリが使えないか非ゼロで終わったら、事前調査は使用不可として扱う", skill)
        for route in (
            '- "em-workflow/scripts/run_agy_exec.py"',
            '- "em-workflow/scripts/run_codex_exec.sh readonly -m gpt-6.3-astra --effort high"',
        ):
            self.assertIn(route, rules)
        self.assertNotIn("--litellm", rules)

    def test_pre_survey_order_check_rejects_the_third_entry_put_back(self):
        # Forged skill text: the order the step stated before the retirement.
        skill = norm(read("em-workflow", "skills", "develop", "SKILL.md"))
        forged = skill.replace("agy → codex → agy の sonnet", "agy → codex → litellm → agy の sonnet")
        self.assertNotEqual(forged, skill)
        self.assertFalse(pre_survey_walks_agy_then_codex(forged))

    def test_pre_survey_order_check_rejects_a_reversed_order(self):
        skill = norm(read("em-workflow", "skills", "develop", "SKILL.md"))
        forged = skill.replace("agy → codex → agy の sonnet", "codex → agy → agy の sonnet")
        self.assertNotEqual(forged, skill)
        self.assertFalse(pre_survey_walks_agy_then_codex(forged))

    def test_pre_survey_call_runs_in_the_background(self):
        skill = norm(read("em-workflow", "skills", "develop", "SKILL.md"))
        step = skill[skill.index("3. **Codex 事前調査**"):skill.index("4. **no-work 停止**")]
        self.assertIn("`run_in_background: true` で起動", step)
        self.assertIn("完了通知が来るまでターンを終えて待", step)
        # pre-survey-raw-output task0001: the orchestrator removes only the
        # known diagnostic lines (the wrapper's banner and the harness's
        # trailing exit line), keeps every other line unchanged, saves that
        # result to an uncommitted file and hands it to decide, which judges an
        # output that cannot be read as a JSON object unusable. It no longer
        # extracts the JSON object part.
        self.assertNotIn("JSON オブジェクトの部分だけ", step)
        self.assertNotIn("この JSON だけを保存したファイルを渡す", step)
        self.assertNotIn("除くのは、この 2 つの既知の診断行だけにする", step)
        self.assertIn("この診断出力のまとまり全体（複数行なら全行）", step)
        self.assertIn("の行だけにする", step)
        self.assertIn("削らず書き換えずにそのまま残す", step)
        self.assertIn("コミットしない一時ファイルに保存する", step)
        self.assertIn("この保存したファイルを `--pre-survey-output` として渡す", step)
        self.assertIn("JSON オブジェクトとして読めないとき", step)
        self.assertIn("その事前調査は使用不可として扱う", step)
        self.assertNotIn("600000", step)
        self.assertIn('python3 "${CLAUDE_PLUGIN_ROOT}/scripts/run_agy_exec.py"', step)

    def test_pre_survey_schema_requires_every_field_of_the_rules(self):
        schema = json.loads(read("em-workflow", "references", "pre-survey-output-schema.json"))
        rules = read("em-workflow", "references", "tier-rules.yaml")
        block = rules[rules.index("codex_output_schema:\n"):rules.index("\nfallback_matrix:")]
        plain, facts = block.split("  fact_fields:\n")
        names = re.findall(r"(?m)^    - (\w+)$", plain) + re.findall(r"(?m)^    (\w+):$", facts)
        self.assertEqual(len(names), 15)
        self.assertEqual(schema["required"], names)
        self.assertEqual(list(schema["properties"]), names)
        for name, values in re.findall(r"(?s)^    (\w+):\n(?:(?!^    \w).)*?      values: (\[.*?\])", facts, re.M):
            self.assertEqual(schema["properties"][name]["enum"], json.loads(values))


if __name__ == "__main__":
    unittest.main()
