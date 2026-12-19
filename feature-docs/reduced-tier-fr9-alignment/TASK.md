# Task Document: task0001 — reduced tier の IMPLEMENTATION.md 例外を task-tier-reduction の仕様側に明記する

## Change

`em-workflow/skills/develop/SKILL.md` の Tier 削減表の `reduced` 行（IMPLEMENTATION.md は複数タスクが同一ファイルを宣言しないときだけ削減し、宣言する場合は維持して `## Shared Components` 節を含める）を正とし、feature `task-tier-reduction` の仕様文書側をこれに揃える。SKILL.md の `reduced` 行、`em-workflow/references/phases/create-plan-phase.md`、`em-workflow/scripts/validate-worker-output.py` の判定は変えない。

1. `feature-docs/task-tier-reduction/SPEC.md`
    - FR9 の文に、複数タスクが同一ファイルを宣言する場合は IMPLEMENTATION.md を引かずに維持し、`## Shared Components` 節を含める例外を足す。例外の要件そのものは `em-workflow/references/phases/create-plan-phase.md` の Shared Components 節を参照先として示し、要件を書き写さない。
    - `### Tier Reduction Table` の `reduced` 行の IMPLEMENTATION.md に、同じ例外があることを示す（FR9 の参照で足りる形でよい）。
2. `feature-docs/task-tier-reduction/REQUIREMENTS.md`
    - `#### FR9: reduced の引き算` の本文と、`## 13. 用語定義` の `reduced` 行に、SPEC.md と同じ例外を足す。
3. `feature-docs/task-tier-reduction/IMPLEMENTATION.md`
    - 契約表の `Tier reduction table` 行で `reduced` が実装計画書を無条件に引くと読める記述に、同じ例外を足す（所有者は `skills/develop/SKILL.md` のまま、参照の形にする）。
4. `em-workflow/skills/develop/SKILL.md`
    - 「`reduced` から `full` への追加手順」で、実装計画書（IMPLEMENTATION.md）が reduced tier で未作成のままと断定している記述を、複数タスクが同一ファイルを宣言して IMPLEMENTATION.md を維持した場合は作成済みであることと矛盾しない言い方に直す。昇格手順の動作（create-spec・design・create-plan の再実行）は変えない。
5. `tests/test_tier_upgrade_authorization.py` のうち、4. で直す「未作成のまま」の文言を固定しているアサーションを、条件付きの説明に合わせて更新する。昇格手順の順序（認可記録 → create-spec → design → create-plan）を検査する意図は保つ。新しいテストファイルや新しい判定ロジックは足さない。

## Expected Result

- `feature-docs/task-tier-reduction/SPEC.md` の FR9 と Tier Reduction Table、`REQUIREMENTS.md` の FR9 と用語定義、`IMPLEMENTATION.md` の Tier reduction table 行のどれを読んでも、`reduced` の IMPLEMENTATION.md 削減に「複数タスクが同一ファイルを宣言する場合は維持し `## Shared Components` 節を含める」例外があると分かり、`em-workflow/skills/develop/SKILL.md` の Tier 削減表の `reduced` 行と食い違わない。
- `em-workflow/skills/develop/SKILL.md` の `reduced` から `full` への昇格手順に、IMPLEMENTATION.md が必ず未作成だと断定する記述が残っていない。
- `em-workflow/skills/develop/SKILL.md` の Tier 削減表、`em-workflow/references/phases/create-plan-phase.md`、`em-workflow/scripts/validate-worker-output.py` の判定内容は変わっていない。
- `tests/test_tier_upgrade_authorization.py` の昇格手順の帰属を固定するアサーションが条件付きの説明を固定し、旧文に対して偽を返す否定の証明（`TestAttributionMatcherCanFail`）が残っている。新しいテストファイル・テストケースは増えていない。
- `python3 -m unittest discover -s tests` が通る。
