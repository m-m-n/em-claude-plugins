---
title: "interrupted-planner-plan-repair"
created_date: 2026-12-25
status: draft
---

# interrupted-planner-plan-repair - 要件定義書

## 1. 概要

### 1.1 背景

create-plan の planner が途中で中断すると、`--batch` の再開で、その planner 自身が書いた計画が `preserve`（上書き禁止）で渡される。引き継いだ計画に検証の書式違反があると、planner は直せずに `blocked` を返し、何度再実行しても同じ箇所で止まる（`stop_step: create-plan` / `stop_reason: unmapped_stop`）。

再現手順は次のとおり。

1. `--batch` で create-plan を実行し、planner が `IMPLEMENTATION.md` と `tasks/*.md` の一部を書いた時点で中断する。`phase-state/create-plan.yaml` の `artifacts` は空のまま、書かれたファイルは未追跡で残る。
2. 残った計画の Files の箇条書きに、バッククォートの部分が 2 つある行を含める。
3. `--batch` で再開する。
4. 記録された digest が無いので `create-plan.artifact-overwrite` の `preserve_and_reuse` が選ばれ、planner が `blocked` を返して中断する。
5. もう一度 `--batch` で再開しても、同じ箇所で止まる。

### 1.2 目的

- 中断した planner 自身が書いた計画に書式違反があっても、`--batch` の再開で直して create-plan を完了できるようにする。
- planner 以外が書いた・変更したファイルは、これまでどおり無断で上書きしない。

### 1.3 スコープ

- 対象: `--batch` の再開で create-plan に入ったときの、中断した planner の計画の引き取り。引き取ってよいファイルの判定スクリプト、手順を定める文書（`create-plan-phase.md`、`phase-state.md`）、テストを含む。
- 対象外: 対話実行の扱い、`phase-state/create-plan.yaml` が無いときの扱い（Legacy feature compatibility）、`create-plan-phase.md` の 13 節の訂正 dispatch、NFR1 に挙げる既存の判定規則。

## 2. ビジネス要件

### 2.1 ビジネス目標

- create-plan の planner が途中で中断しても、`--batch` の再開で create-plan を完了できるようにする。
- planner 以外が書いた・変更したファイルを無断で上書きしない保護を保つ。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| em-workflow の利用者 | `--batch` で create-plan を実行し、中断後に再開する |

### 2.3 期待される効果

- 中断した計画に書式違反があっても、`--batch` の再開が同じ箇所で止まり続けない。
- planner 以外が書いた・変更したファイルは、`--batch` で上書きされない。

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター |
|----|----------------|----------|
| UC01 | 未追跡で残った計画からの再開 | em-workflow の利用者 |
| UC02 | 記録なしで引き継ぎ済みの計画からの再開 | em-workflow の利用者 |

### 3.2 ユースケース詳細

#### UC01: 未追跡で残った計画からの再開

**アクター**: em-workflow の利用者

**事前条件**:
- 中断した planner が書いた計画が未追跡で残っている。
- `artifacts` が空で、最後の run の status が `dispatched` である。

**基本フロー**:
1. 利用者が `--batch` で再開する。
2. オーケストレーターが判定スクリプトを実行し、認められたファイルを得る（FR2、FR7）。
3. オーケストレーターが引き取りを 1 つのコミットで行う（FR4）。
4. 既存の planning-lineage の規則が `replace_own` を与え、planner が新しい request_id で dispatch される。
5. planner が書式違反を直し、create-plan を完了する。

**代替フロー**:
- 認めた未追跡ファイル以外に未コミットの変更または未追跡ファイルがあるときは、何も引き取らず、何もコミットせず、dispatch せずに中止してそのパスを報告する（FR6）。
- 判定スクリプトが失敗したときは、何も引き取らず、既存の処理を続ける（FR7）。

**事後条件**:
- 引き取ったファイルの内容が、書き直しの前にコミットされている。

#### UC02: 記録なしで引き継ぎ済みの計画からの再開

**アクター**: em-workflow の利用者

**事前条件**:
- 中断した計画がすでにコミットされ、`artifacts` に記録が無い（直前の `worker_runs` が `blocked` のものを含む）。

**基本フロー**:
1. 利用者が `--batch` で再開する。
2. オーケストレーターが判定スクリプトを実行し、認められたファイルを得る（FR3、FR7）。
3. 以降は UC01 の基本フロー 3 から 5 と同じである。

**代替フロー**:
- 認められなかった追跡済みのファイルには、`create-plan.artifact-overwrite` の決定（`--batch` では `preserve_and_reuse`）を使う（FR6）。

**事後条件**:
- planner 以外が書いた・変更したファイルの内容が変わっていない。

## 4. 機能要件

### 4.1 機能一覧

| ID | 機能名 | 状態 |
|----|--------|------|
| FR1 | 中断した planner の計画の引き取りと書き直し | ok |
| FR2 | 未追跡で残った計画を認める条件 | ok |
| FR3 | 記録なしで引き継ぎ済みの計画を認める条件 | ok |
| FR4 | 引き取りの記録とコミット | ok |
| FR5 | 引き取りの対象パス | ok |
| FR6 | planner 以外のファイルの保護 | ok |
| FR7 | 引き取りの判定スクリプト | ok |
| FR8 | 手順を定める文書の更新 | ok |
| FR9 | 再発を検出するテスト | ok |

### 4.2 機能詳細

#### FR1: 中断した planner の計画の引き取りと書き直し

- `--batch` の再開で create-plan に入ったとき、中断した planner の run が書いたと認められる計画ファイル（FR2 または FR3 の条件を満たすもの）を引き取る。
- 引き取りとは、`phase-state/create-plan.yaml` の `artifacts` に、`path`、現在の digest、`produced_by`（中断した run の request_id）を記録することをいう。
- 書き直しの許可は、`spec-writer-contract.md` の planning-lineage の規則（`artifacts` の最後の記録と digest が一致すれば `replace_own`）がそのまま出す。新しい action や、`replace_own` を与える別の条件は足さない。
- planner は引き取られた計画の書式違反を直し、create-plan を完了できる。
- 対話実行では引き取りを行わず、未追跡ファイルの検査による中止と `create-plan.artifact-overwrite` の質問をこれまでどおり使う。

#### FR2: 未追跡で残った計画を認める条件

未追跡で残ったファイルは、次のすべてを満たすときだけ引き取りの対象と認める。

- (a) `phase-state/create-plan.yaml` の `worker_runs` の最後の run の status が `dispatched` である（結果が記録されていない）。
- (b) その run に `dispatch_digest_inputs` があり、そこにそのパスが無い。
- (c) git の未追跡ファイルで、通常ファイルである。
- (d) FR5 の対象パスである。

中断した run は、この最後の run とする。この状態では、すでに追跡済みで記録の無いファイルを、この条件では認めない（FR3 の条件だけで判定する）。

#### FR3: 記録なしで引き継ぎ済みの計画を認める条件

中断した計画がすでにコミットされ、`artifacts` に記録が無い状態（直前の `worker_runs` が `blocked` のものを含む）では、追跡済みのファイルのうち次のすべてを満たすものだけを引き取りの対象と認める。

- (a) 中断した run が定まる。中断した run は、`worker_runs` のうち `dispatch_digest_inputs` にそのパスが無い最後の run で、status が `failed` または `dispatched` のものとする。
- (b) その run より後のすべての run の `dispatch_digest_inputs` に、そのパスが現在の digest と同じ値である。
- (c) `phase-state/create-plan.yaml` の `artifacts` にそのパスの記録が無い。
- (d) そのファイルを最後に追加したコミットが、同じコミットで `phase-state/create-plan.yaml` も変えている。
- (e) 現在の内容が、(d) のコミットで追加された内容と同じである。
- (f) 通常ファイルで、FR5 の対象パスである。

1 つでも欠けるか、確かめるのに必要な記録（`dispatch_digest_inputs` など）が無いときは認めない。

#### FR4: 引き取りの記録とコミット

- オーケストレーターは、認めたファイルの引き取りを planner の dispatch より前に、`commit-docs.sh` の 1 つのコミットで行う。
- そのコミットには次を入れる。
    - 認めたファイルのうち未追跡のもの
    - `artifacts` の記録
    - 中断した run の status を `dispatched` から `failed` にする変更（まだ `dispatched` のとき）
    - その run を指す `active_request_id` を null に戻す変更
- `artifacts` と `worker_runs` の記録は `phase-state.py` を通して書く。
- 中断した run に `self_write_set` は書かない。
- 記録が `protocol_error` になるか、終了コードが 0 でないときは、コミットせずにフェーズを止めて報告する。
- コミットが exit 4 を返したときは、`phase-state.md` の Phase-state exit-4 recovery に従う。
- コミットの後は Resume decision table と `create-spec-phase.md` の Dispatch order に従い、新しい request_id で planner を dispatch する。

#### FR5: 引き取りの対象パス

引き取りの対象は、その feature の feature-docs ディレクトリにある通常の計画成果物、すなわち次のものだけとする。

- `IMPLEMENTATION.md`
- `VERIFICATION.md`
- `THREAT-MODEL.md`
- `tasks/` 直下の task の計画（`tasks/taskNNNN.md`）

`TASK.md`、`SPEC.md`、`REQUIREMENTS.md`、他の feature の文書、その他のファイルは対象にしない。

#### FR6: planner 以外のファイルの保護

- 判定はファイルごとに行う。
- integration worktree に、引き取りを認めた未追跡ファイル以外の未コミットの変更または未追跡ファイル（`.gitignore` の対象を除く）が 1 つでもあるときは、何も引き取らず、何もコミットせず、これまでどおり dispatch せずに中止し、そのパスを報告する。
- worktree がこの条件に当たらないとき、認められなかった追跡済みのファイルには、これまでどおり `create-plan.artifact-overwrite` の決定（`--batch` では `preserve_and_reuse`）を使う。
- 引き取った後に人が変えてコミットしたファイルは、`artifacts` の記録と digest が一致しないので、既存の規則で `preserve` になる。

#### FR7: 引き取りの判定スクリプト

- FR2、FR3、FR5、FR6 の、引き取ってよいファイルの判定を 1 つのスクリプトで行う。
- スクリプトは読み取り専用で、ファイル、index、ref、phase-state を変えない。
- 結果として次を返す。
    - 認めたファイルごとの path、現在の digest、中断した run の request_id
    - 引き取りを妨げる未コミットの変更・未追跡ファイルのパス
- 入力が不正なとき（phase-state が読めない、phase が create-plan でない、feature が一致しないなど）、または git の実行や読み取りが失敗したときは、認めたファイルを 1 つも返さずに失敗を返す。
- コミット、phase-state の書き込み、dispatch はオーケストレーターが行う。
- スクリプトが失敗したとき、オーケストレーターは何も引き取らず、既存の処理（clean 検査による中止、または `create-plan.artifact-overwrite` の決定）を続ける。

#### FR8: 手順を定める文書の更新

- `create-plan-phase.md` の 3 節に、`--batch` の再開で `phase-state/create-plan.yaml` があるときの引き取りの手順（スクリプトの呼び出し、記録、コミット、認めないときと失敗したときの扱い）を定める。
- 実行の位置は、このフェーズの他のコミット（3 節の `in_progress` の戻しを含む）、4 節の action の決定、Dispatch order の Precheck のどれよりも前とする。2 節の clean の前提条件との順序も分かるようにする。
- `phase-state.md` には次を定める。
    - `artifacts` のエントリが、layer 5 の記録のほかに引き取りでも書かれること
    - その run に `self_write_set` が無いこと
    - `worker_runs` の `dispatched` から `failed` への遷移に、引き取りの契機があること
    - `active_request_id` がそのとき null に戻ること
- `phase-state/create-plan.yaml` が無いときの扱い（Legacy feature compatibility）と、`create-plan-phase.md` の 13 節の訂正 dispatch は変えない。

#### FR9: 再発を検出するテスト

- 判定スクリプトのテストは、一時ディレクトリに実際の git リポジトリを作り、次の状態を再現してスクリプトを実行し、判定結果を確かめる。
    - 未追跡で残った状態
    - 記録なしで引き継ぎ済みの状態
    - planner 以外がファイルを書いた・変更した状態
- FR8 の文書が呼び出し手順を定めていることは、これまでの文書テストの形で確かめる。

### 4.3 エッジケース

- 中断した run に `dispatch_digest_inputs` が無い古い記録では、認めずに既存の処理で扱う。
- 再計画の途中で中断し、起動時に存在した計画が書きかけになっている場合は、再開時の refresh が追跡対象ファイルの未コミットの変更を破棄するので、既存の判定で扱う。同じ中断で新しく作られた未追跡の計画には FR2 を使う。
- 引き取った後の planner が再び中断した場合は、引き取ったファイルへの未コミットの変更が refresh で破棄されて記録と一致し、新しい未追跡の計画には FR2 を使う。
- planner が結果を返した後、記録の前に止まった場合も、最後の run は `dispatched` のままなので FR2 で扱う。
- FR3 で、中断した run より後に run が無いときは、(b) は満たされたものとし、残りの条件で判定する。

## 5. 非機能要件

### 5.1 パフォーマンス要件

該当なし

### 5.2 セキュリティ要件

**NFR2: パスと入力の安全な扱い**

- phase-state、計画ファイル、git から得たパスは信頼できないデータとして扱う。
- スクリプトは git をシェルを介さずに呼び、判定に使うパスが feature のディレクトリの中にあり、途中の要素を含めて symlink でないことを確かめる。
- オーケストレーターがパスをコマンドに入れるときは `artifact-digest.md` の引用規則に従う。
- 書き直しを許す範囲は、create-plan の planner にすでに許されている書き込み先より広げない。

セキュリティ上の制約は次のとおり。

- phase-state と計画ファイルの内容は信頼できないデータとして扱い、そこから得たパスを検査せずにコマンドへ組み込まない。
- 書き直しを許す範囲は、create-plan の planner にすでに許されている書き込み先より広げない。
- 書き直しの前に、引き取るファイルの内容が必ずコミットされている。

### 5.3 可用性要件

該当なし

### 5.4 保守性要件

**NFR3: digest の計算方法の一致**

- 判定と記録に使う digest は、`artifact-digest.md` の定義（ファイルの生バイトの sha256）と、その計算手段である `artifact-digest.py` の計算を使い、別の定義や別の計算を作らない。

**NFR4: 既存テストの通過**

- 既存のテストスイート全体が通る。
- 文書の規則が増えることで既存の文書テストが成り立たなくなるときは、増えた規則に対応する箇所だけを直し、他の検査は弱めない。

### 5.5 互換性要件

**NFR1: 既存の判定規則の維持**

次は変えない。

- planning-lineage の規則
- `batch-policies.yaml` の `create-plan.artifact-overwrite` の決定
- 固定された action を持つ target（`TASK.md` の `extend_only`、`amend_other_feature`）
- create-spec と design の action の決定
- `validate-worker-output.py` の計画の書式の検証

## 6. UI/UX要件

該当なし

## 7. データ要件

### 7.1 データモデル概要

データベースは該当なし。既存の `phase-state/create-plan.yaml` を使う。

### 7.2 データ項目

引き取りで書く項目は次のとおり。

| エンティティ | 項目名 | 説明 |
|--------------|--------|------|
| `artifacts` のエントリ | `path` | 認めたファイルのパス |
| `artifacts` のエントリ | digest | 認めたファイルの現在の digest |
| `artifacts` のエントリ | `produced_by` | 中断した run の request_id |
| `worker_runs` の中断した run | `status` | `dispatched` のとき `failed` にする |
| phase-state | `active_request_id` | 中断した run を指すとき null に戻す |

### 7.3 データ保持期間

該当なし

## 8. 外部連携

該当なし

## 9. 制約条件

### 9.1 技術的制約

- 判定スクリプトは読み取り専用とし、コミット、phase-state の書き込み、dispatch はオーケストレーターが行う。
- `artifacts` と `worker_runs` の記録は `phase-state.py` を通して書く。

### 9.2 ビジネス上の制約

該当なし

### 9.3 スケジュール制約

該当なし

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/interrupted-planner-plan-repair/**`
- `test-docs/interrupted-planner-plan-repair/**`

`feature-docs/interrupted-planner-plan-repair/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`TASK.md`、`IMPLEMENTATION.md`、`THREAT-MODEL.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/interrupted-planner-plan-repair/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/interrupted-planner-plan-repair/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/interrupted-planner-plan-repair/` ディレクトリを生成しないが、宣言された `test-docs/interrupted-planner-plan-repair/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 仮定

| ID | 仮定 | 理由 | 影響度 | 取り消し |
|----|------|------|--------|----------|
| A-1 | 未追跡の計画を、最初の再開より前（手で引き継ぐ場合は引き継ぎのコミットより前）に人が直していた場合は、planner が書いたものと見分けられず、引き取りの対象になる。書き直しの前に必ずコミットするので、直した内容は git の履歴から戻せる。 | 起動時の記録だけを根拠にするため、未追跡の間の変更は記録に残らない。 | 中 | 可 |
| A-2 | FR3 の (e)（現在の内容が、追加したコミットの内容と同じ）は、回答の 4 条件に加えた条件である。 | 回答の 4 条件だけでは、引き継ぎのコミットの後、次の dispatch の前に人が直してコミットしたファイルも認めてしまい、完了の定義の「planner 以外が変更したファイルは `--batch` で上書きされない」を満たせない。完了の定義の 2 つ目の状態は、この条件を加えても満たせる。 | 中 | 可 |
| A-3 | FR3 の中断した run は、`dispatch_digest_inputs` にそのパスが無い最後の run として特定する。 | 中断した run の `dispatch_digest_inputs` にパスが無く、その後のすべての run にあるという回答の条件を満たせる run は、この run だけである。 | 低 | 可 |
| A-4 | 引き取りは `--batch` の再開だけに適用し、対話実行は変えない。 | 回答で決まった範囲である。 | 低 | 可 |

### 10.2 ビジネスリスク

該当なし

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] AC-1（FR1、FR2、FR4）: 書式違反（Files の箇条書き 1 行にバッククォートの部分が 2 つ）を含む計画が未追跡で残り、`artifacts` が空で、最後の run が `dispatched` の状態から `--batch` で再開すると、その計画が dispatch の前に引き取られ、`replace_own` で渡され、create-plan を完了できる。
- [ ] AC-2（FR1、FR3、FR4）: 同じ計画をコミットして引き継いだ後の状態（`artifacts` が空、中断した run が `failed`、直前の run が `blocked`）から `--batch` で再開すると、その計画が引き取られ、`replace_own` で渡され、create-plan を完了できる。
- [ ] AC-3（FR2）: FR2 の (a) から (d) のどれか 1 つが欠けた未追跡ファイルは認められない。
- [ ] AC-4（FR3）: FR3 の (a) から (f) のどれか 1 つが欠けた追跡済みファイルは認められない。
- [ ] AC-5（FR4、FR8）: 引き取りの手順は、認めた未追跡ファイル、`artifacts` の記録、中断した run の `failed` への変更、`active_request_id` の null への変更を 1 つのコミットに入れ、そのコミットを planner の dispatch より前に行うと定めている。
- [ ] AC-6（FR5）: 対象パスでないファイル（`TASK.md`、`SPEC.md`、`tasks/` の下のディレクトリにあるファイル、他の feature の文書など）は認められない。
- [ ] AC-7（FR6）: 認めた未追跡ファイルのほかに未コミットの変更または未追跡ファイルがあるとき、引き取りもコミットも行われず、そのパスを報告して中止する。
- [ ] AC-8（FR6、FR3）: planner 以外が書いてコミットしたファイル、または引き継ぎのコミットの後に planner 以外が変えてコミットしたファイルは認められず、`--batch` では `preserve` として渡され、内容が変わらない。
- [ ] AC-9（FR6）: 認められる追跡済みファイルと認められない追跡済みファイルが混ざっているとき、ファイルごとに判定が決まる。
- [ ] AC-10（FR7）: スクリプトの実行の前後で、作業ツリー、index、ref、phase-state が変わらない。
- [ ] AC-11（FR7）: 入力が不正なとき、または git や読み取りが失敗したとき、スクリプトは認めたファイルを返さずに失敗を返す。文書は、その場合に何も引き取らず既存の処理を続けると定めている。
- [ ] AC-12（FR1、FR8）: 文書は、引き取りが `--batch` の再開だけに適用され、対話実行の扱いが変わらないことを定めている。
- [ ] AC-13（FR8）: `create-plan-phase.md` と `phase-state.md` が FR8 の手順、実行の位置、記録の規則を定めている。
- [ ] AC-14（FR9）: FR9 のテストがあり、修正前には失敗し、修正後には通る。
- [ ] AC-15（NFR1）: planning-lineage の規則、`create-plan.artifact-overwrite` の決定、固定された action、計画の書式の検証が変更前と同じである。
- [ ] AC-16（NFR2）: symlink である候補や、途中の要素が symlink である候補は認められない。シェルの特殊文字を含むファイル名があっても、コマンドとして解釈されない。
- [ ] AC-17（NFR3）: スクリプトが返す digest は、同じファイルに `artifact-digest.py` を実行した結果と一致する。
- [ ] AC-18（NFR4）: `python3 test/run-tests.py` が通る。

### 11.2 KPI

該当なし

## 12. テストシナリオ

### 12.1 テスト観点

- [ ] TS-1（FR1、FR2、FR9）: 最後の run が `dispatched` で、書式違反を含む未追跡の計画（`IMPLEMENTATION.md` と `tasks/` の一部）がある git リポジトリでスクリプトを実行すると、それらすべてが、現在の digest と中断した run の request_id 付きで認められる。
- [ ] TS-2（FR1、FR3、FR9）: 計画の追加と、中断した run の `dispatched` から `failed` への変更が同じコミットにあり、その後の run が `blocked` で、その `dispatch_digest_inputs` に現在の digest がある状態で実行すると、計画が認められ、request_id は中断した run のものになる。
- [ ] TS-3（FR2）: 未追跡の計画があり、最後の run の status が `dispatched` 以外のとき、`dispatch_digest_inputs` が無いとき、`dispatch_digest_inputs` にそのパスがあるときは、それぞれ認められない。
- [ ] TS-4（FR3）: 引き継ぎ済みの状態から条件を 1 つずつ欠けさせる（中断した run の status が `failed` でも `dispatched` でもない、後の run の digest が違う、後の run に `dispatch_digest_inputs` が無い、`artifacts` に記録がある、追加したコミットが phase-state を変えていない）と、それぞれ認められない。
- [ ] TS-5（FR3、FR6）: 引き継ぎのコミットの後、次の dispatch の前に人が計画を直してコミットし、その後の run の `dispatch_digest_inputs` に直した後の digest がある状態では、認められない。
- [ ] TS-6（FR5）: 未追跡または追跡済みの `TASK.md`、`tasks/` の下のディレクトリにあるファイル、task の計画の名前でない `tasks/` 直下のファイル、他の feature の計画は認められない。
- [ ] TS-7（FR6）: 認められる未追跡の計画と、無関係な未追跡ファイルまたは追跡済みファイルの未コミットの変更があるとき、引き取りは成り立たず、妨げたパスが返る。
- [ ] TS-8（FR6）: clean な worktree に、FR3 の条件を満たすファイルと、人が別のコミットで追加したファイルがあるとき、前者だけが認められる。
- [ ] TS-9（FR7）: 各状態でスクリプトを実行した前後の git の状態とファイルの内容が同じである。
- [ ] TS-10（FR7）: phase-state が壊れている、phase や feature が一致しない、対象が git の worktree でないとき、スクリプトは失敗を返し、認めたファイルを返さない。
- [ ] TS-11（NFR2）: 候補のパスが symlink である、または `tasks/` が symlink であるときは認められない。シェルの特殊文字を含む未追跡のファイル名があっても、副作用なく、妨げたパスとして返る。
- [ ] TS-12（NFR3）: スクリプトが返した digest が `artifact-digest.py` の出力と一致する。
- [ ] TS-13（FR4、FR8）: 文書テストで、`create-plan-phase.md` が、スクリプトの呼び出し、`--batch` だけへの適用、実行の位置、1 つのコミットに入れるもの、認めないときと失敗したときの扱いを定めていることを確かめる。
- [ ] TS-14（FR4、FR8）: 文書テストで、`phase-state.md` が、引き取りによる `artifacts` の記録、`dispatched` から `failed` への遷移の契機、`active_request_id` を null に戻すことを定めていることを確かめる。
- [ ] TS-15（FR1、FR4）: スクリプトの結果から作った `artifacts` と `worker_runs` の記録を `phase-state.py` で書くと受け付けられ、書いた後の `artifacts` の最後の記録が現在の digest と一致し、中断した run が `failed` になる。
- [ ] TS-16（NFR1、NFR4）: 既存のテストスイート全体が通る。

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| 引き取り | `phase-state/create-plan.yaml` の `artifacts` に、`path`、現在の digest、`produced_by`（中断した run の request_id）を記録すること |
| 中断した run | FR2 では `worker_runs` の最後の run、FR3 では `dispatch_digest_inputs` にそのパスが無い最後の run（FR2、FR3 の条件を満たすもの） |

## 14. 確認事項

### 14.1 確認済み事項

- [x] 中断した planner が書いたファイルの見分け方: 起動時の記録（`dispatch_digest_inputs`）で判断する。認めたファイルは `artifacts` に記録し、書き直しの許可は既存の規則が出す。
- [x] 適用範囲: `--batch` の再開だけに適用する。対話実行では、未追跡ファイルの検査による中止と `create-plan.artifact-overwrite` の質問をこれまでどおり使う。
- [x] 判定の手段とテスト: 引き取ってよいファイルの判定だけを読み取り専用のスクリプトで行う。テストは、一時ディレクトリの実際の git リポジトリに状態を作ってスクリプトを実行し、判定結果を確かめる。文書が呼び出し手順を定めていることも、これまでの文書テストの形で確かめる。
- [x] デザインステップ: 行わない。画面を持たないワークフロー文書とスクリプトの修正であり、視覚的な設計判断が無い。

### 14.2 未確認・保留事項

なし

## 15. 参考資料

- `em-workflow/references/contracts/spec-writer-contract.md`: 「How the orchestrator chooses each target's action before dispatch」
- `em-workflow/references/batch-policies.yaml`: `create-plan.artifact-overwrite`
- `em-workflow/references/phase-state.md`: 「Resume decision table」
- `em-workflow/references/phases/create-plan-phase.md`
- `em-workflow/references/phases/create-spec-phase.md`: Dispatch order
- `em-workflow/references/artifact-digest.md`
- `em-workflow/scripts/validate-worker-output.py`: `extract_task_plan_files`
