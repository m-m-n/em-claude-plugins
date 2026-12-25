# Feature: e2e-dedicated-emulator

## Overview

接続端末テストの `e2e_test_command` を、呼び出しごとに起動する専用のエミュレーターで実行するスクリプトを em-workflow に追加します。merge スキルの手順 10 と develop の verify フェーズは、`e2e_test_command` が接続端末テストのときだけ、このスクリプトを呼びます。要件の全体は `feature-docs/e2e-dedicated-emulator/REQUIREMENTS.md` に記載しています。

この文書の「接続端末テスト」は、`connected` で始まり `AndroidTest` で終わる Gradle タスク名を含む `e2e_test_command` のことです。`:app:connectedDebugAndroidTest` のようなタスクパスの末尾の名前も含みます。

## Objectives

- 端末テストを持つ feature を、無人のマージで base ブランチへ取り込めるようにします。
- 無人のマージと develop の verify フェーズの端末テストを、同じ条件（専用のエミュレーター）で動かします。
- つながっている実機に、開発中のアプリを入れません。

## User Stories

該当なし

受け入れ基準は「Success Criteria」に記載します。

## Technical Requirements

### Functional Requirements

- **FR1:** 端末テストの実行スクリプト
  - `em-workflow/scripts/` に、接続端末テストを実行するスクリプトを 1 本追加します。
  - 1 回の呼び出しで、承認の確認、エミュレーターの起動、起動完了の待機、端末の固定、承認済み文字列の実行、エミュレーターの停止までを行います。
  - スクリプトはコマンド文字列を引数で受け取りません。`workflow.yaml` の component 名を受け取り、その component の `e2e_test_command` を読みます。
  - 対象は接続端末テストだけです。それ以外の `e2e_test_command` は、実行せずに失敗とします。
- **FR2:** 承認と禁止パターンの確認
  - スクリプトは、`bash_guard.py` と同じ承認一覧（リポジトリの git common dir をキーにしたもの）、同じ前後の空白の扱い、同じ禁止パターンで `e2e_test_command` を判定します。
  - 承認済みで、かつ禁止パターンに当たらないコマンドだけを実行します。
  - スクリプトは、`destructive-guard.py` にも、integration worktree を作業ディレクトリとして `e2e_test_command` を判定させます。判定が `allow` のコマンドだけを実行します。`deny`、`ask`、判定の出力なし、異常終了、読めない出力は、どれも実行しません。
  - 先頭にある環境変数代入に `ANDROID_SERIAL` があるコマンドは実行しません。
  - 未承認、禁止パターンに該当、承認一覧を読めない、`destructive-guard.py` の判定が `allow` ではない、先頭に `ANDROID_SERIAL` の代入がある、のどれかなら、エミュレーターを起動せず、コマンドも実行せずに失敗とし、理由を出力します。
  - スクリプトは承認を記録しません。
- **FR3:** Android SDK の場所の決定
  - スクリプトは、承認済み文字列の先頭にある環境変数代入の `ANDROID_HOME` が指す SDK を使います。
  - 先頭に `ANDROID_HOME` の代入が無ければ、実行環境の `ANDROID_HOME` を使います。
  - 代入の値はシェルや eval を使わずに読みます。展開するのは `$HOME` と `${HOME}` だけです。
  - エミュレーターの実行ファイルは、その SDK の `emulator/emulator` とします。
  - `ANDROID_HOME` が決まらない、または実行ファイルが見つからないときは、端末テストを実行せずに失敗とし、理由を出力します。
- **FR4:** AVD の選択
  - スクリプトは、`emulator -list-avds` が返す AVD のうち、名前順で最初のものを使います。
  - AVD が 1 つも無ければ、端末テストを実行せずに失敗とし、理由を出力します。
  - `workflow.yaml` に AVD を指定する項目は足しません。
- **FR5:** 専用エミュレーターの起動と待機
  - スクリプトは、呼び出しごとに、空いているポートを指定して自分のエミュレーターを `-read-only` と `-no-window` で起動します。
  - 既に動いているエミュレーターは、同じ AVD でも使いません。
  - 起動したエミュレーターの起動完了を待ってからテストを実行します。
  - 待機には上限時間を設けます。上限までに起動が完了しない、またはエミュレーターが途中で終了したときは、端末テストを実行せずに失敗とし、理由を出力します。
- **FR6:** 端末の固定と承認済み文字列の実行
  - スクリプトは、承認済み文字列を 1 バイトも変えず、integration worktree を作業ディレクトリとする子プロセスで 1 回だけ実行します。
  - 環境変数 `ANDROID_SERIAL` に自分が起動したエミュレーターの serial を入れ、子プロセスの環境として渡します。`ANDROID_SERIAL` をコマンド文字列に書き足しません。
  - コマンドの出力は、呼び出し元が読めるように出します。
  - スクリプトの終了コードは、コマンドが終了コード 0 で終わったときだけ 0 とします。コマンドの失敗と FR1〜FR5 の失敗では 0 以外とします。
- **FR7:** 自分が起動したエミュレーターの停止
  - スクリプトは、端末テストの成否にかかわらず、また起動完了の待機に失敗したときも、終了する前に自分が起動したエミュレーターを停止します。
  - 自分が起動していないエミュレーターと実機は、停止も操作もしません。
- **FR8:** merge スキルの手順 10 での使用
  - `em-workflow/skills/merge/SKILL.md` の手順 10 は、`commands` の要素が `e2e_test_command` で、かつ接続端末テストのときだけ、`command` を直接実行する代わりに FR1 のスクリプトをその component 名で呼びます。
  - それ以外の要素は、これまでどおり承認された文字列のまま直接実行します。
  - スクリプトの終了コードは検証コマンドの終了コードとして扱い、0 以外なら `internal_error` ではなく `verification_failed` とします。
  - `detail` には `component.field` と出力の要点を書きます。
  - timeout を超えてバックグラウンドへ移された場合の扱いも、検証コマンドと同じにします。
  - 結果の `reason` の種類は増やしません。
- **FR9:** develop の verify フェーズでの使用
  - `em-workflow/skills/develop/SKILL.md` の verify フェーズは、`e2e_test_command` が接続端末テストのときだけ、FR1 のスクリプトをその component 名で呼びます。
  - 自分で選んだ端末や、`adb` と `am instrument` などの別の形では実行しません。
  - それ以外の `e2e_test_command` は、これまでどおり承認された文字列のまま直接実行します。
  - 作業ディレクトリの移動とプロジェクトのルートへの戻りは、承認済みコマンドの既存の規律に従います。
  - スクリプトが未承認を理由に失敗したときは、hook の deny と同じく、戻りを済ませてから Step A.5 を再実行します。
- **FR10:** 直接実行の規則の例外の明記
  - 次の 2 つの文書に、接続端末テストに限った例外を書きます。
    - `em-workflow/skills/merge/SKILL.md` の「検証コマンドをスクリプトに隠さない」規則と、スクリプトの出力・失敗の扱いの規則
    - `em-workflow/references/command-execution-protocol.md` の直接実行の規則
  - 例外の内容は次の 3 点です。
    1. 接続端末テストの `e2e_test_command` は、FR1 のスクリプトが実行します。
    2. 承認と禁止パターンの判定は、スクリプトが `bash_guard.py` と同じ基準で行います。あわせて `destructive-guard.py` の判定を使い、`allow` のコマンドだけを実行します。それ以外の hook は、この文字列を検査しません。
    3. `ANDROID_SERIAL` は子プロセスの環境として渡し、文字列は変えません。
  - hook による強制を説明している `em-workflow/references/workflow-schema.md` と `em-workflow/README.md` の記述は、この例外と矛盾しないようにします。
  - `em-workflow/references/merge-result.md` の `verification_failed` の条件には、端末テストの端末を用意できなかった場合が含まれることを書きます。

### Non-Functional Requirements

- **NFR1 - 承認の仕組みを弱めない:** スクリプトを経由しても、承認されていない文字列と、禁止パターンに当たる文字列、`destructive-guard.py` が `allow` としない文字列は実行されません。コマンド文字列をスクリプトの引数で渡す手段を作りません。`bash_guard.py` と `destructive-guard.py` の hook としての判定は変えません。
- **NFR2 - 既存の feature との互換:** `workflow.yaml` の項目、既存の `e2e_test_command` の文字列、記録済みの承認は、変更も再承認もせずにそのまま使えます。
- **NFR3 - 再発を検出する自動テスト:** 再発を検出するテストを `tests/` に置き、`python3 test/run-tests.py` で実行できるようにします。テストは標準ライブラリだけを使い、偽の SDK（`emulator` と `adb`）と偽のテストコマンドを使います。実機、実際のエミュレーター、実際の承認一覧には触れず、CPU に負荷をかける条件を使いません。

## Assumptions

どの前提も後から変更できます。

| ID | 前提 | 理由 | 影響 |
|----|------|------|------|
| A1 | 対象のプロジェクトの Android Gradle plugin は、環境変数 `ANDROID_SERIAL` で指定された端末だけで connected 系のタスクを実行します。 | 使用中の Android Gradle plugin 9.2.1 のクラスに `ANDROID_SERIAL` の参照があることは確かめ済みです。実際の Gradle と実機をつないだ状態での動作は、自動テストの範囲に入りません。 | 成り立たないと、端末の固定が効かず、実機でもテストが動きます。 |
| A2 | 起動完了の確認に使う `adb` は、FR3 で決めた SDK の `platform-tools/adb` とします。 | 回答で決まっているのは `emulator` の場所だけで、同じ SDK の `adb` を使えば探索の決まりを増やさずに済みます。 | `adb` が別の場所にしか無い環境では、起動完了を確かめられずに失敗します。 |
| A3 | 起動完了の待機の上限時間の具体値は、計画の段階で決めます。 | 回答は待機を行うことだけを決めており、値の指定はありません。 | 短すぎると起動の遅い環境で失敗し、長すぎると失敗の報告が遅れます。 |
| A4 | implementer は対象に含めません。スクリプトを呼ぶのは merge の手順 10 と develop の verify フェーズだけです。 | implementer の手順は build、test、format のコマンドを扱い、`e2e_test_command` の記述はありません。 | implementer の手順と承認済み文字列の実行の形は変わりません。 |
| A5 | スクリプト自体が外から強制終了された場合の後片付けは、対象に含めません。 | 実際に起きた事例がありません。merge では、timeout を超えた呼び出しはバックグラウンドへ移されて完了を待つ決まりが既にあります。 | 強制終了されると、起動したエミュレーターが残る可能性があります。 |

## Implementation Approach

### Architecture

```
merge スキルの手順 10 ─────┐
                           ├─ component 名 ─→ 端末テストの実行スクリプト
develop の verify フェーズ ─┘                    │
                                                ├─ 読む:   workflow.yaml の e2e_test_command
                                                ├─ 読む:   承認一覧（bash_guard.py と同じもの）
                                                ├─ 起動・停止: 自分のエミュレーター
                                                └─ 実行:   承認済み文字列（子プロセス、ANDROID_SERIAL 付き）
```

### Data Flow

1. component 名を受け取り、`workflow.yaml` からその component の `e2e_test_command` を読みます（FR1）。
2. 接続端末テストであること、承認済みであること、禁止パターンに当たらないこと、`destructive-guard.py` の判定が `allow` であること、先頭に `ANDROID_SERIAL` の代入が無いことを確かめます（FR1、FR2）。
3. Android SDK の場所を決めます（FR3）。
4. 名前順で最初の AVD を選びます（FR4）。
5. 空いているポートを指定し、自分のエミュレーターを `-read-only` と `-no-window` で起動します（FR5）。
6. 上限時間の範囲で起動完了を待ちます（FR5）。
7. `ANDROID_SERIAL` を子プロセスの環境に入れ、承認済み文字列を 1 回だけ実行します（FR6）。
8. 自分が起動したエミュレーターを停止します（FR7）。
9. コマンドの成否に合わせた終了コードで終わります（FR6）。

### API Design

HTTP の API は該当なしです。スクリプトの入出力は次のとおりです。

| 区分 | 内容 | 要件 |
|------|------|------|
| 引数 | `workflow.yaml` の component 名を受け取ります。コマンド文字列は受け取りません。 | FR1、NFR1 |
| 参照する環境変数 | 承認済み文字列の先頭に `ANDROID_HOME` の代入が無いときに、実行環境の `ANDROID_HOME` を使います。 | FR3 |
| 子プロセスへ渡す環境変数 | `ANDROID_SERIAL` に、自分が起動したエミュレーターの serial を入れます。 | FR6 |
| 子プロセスの作業ディレクトリ | integration worktree とします。 | FR6 |
| 出力 | コマンドの出力を、呼び出し元が読めるように出します。FR2〜FR5 の失敗では理由を出力します。 | FR2、FR3、FR4、FR5、FR6 |
| 終了コード | コマンドが 0 で終わったときだけ 0 とし、コマンドの失敗と FR1〜FR5 の失敗では 0 以外とします。 | FR6 |

### Database Schema

該当なし

### Dependencies

**Internal Dependencies:**
- `bash_guard.py`: 承認一覧、前後の空白の扱い、禁止パターンの基準を合わせます（FR2）。
- `destructive-guard.py`: `e2e_test_command` の判定に使います（FR2）。
- `workflow.yaml`: component の `e2e_test_command` を読みます（FR1）。

**External Dependencies:**
- Android SDK の `emulator/emulator`: AVD の一覧の取得と、エミュレーターの起動に使います（FR3、FR4、FR5）。
- Android SDK の `platform-tools/adb`: 起動完了の確認に使います（A2）。
- 対象のプロジェクトの Android Gradle plugin: `ANDROID_SERIAL` で指定された端末でテストを実行します（A1）。

### File Structure

要件が名指ししている変更先は次のとおりです。スクリプトとテストのファイル名は、要件では定めていません。

```
em-workflow/
├── scripts/                             # 端末テストの実行スクリプトを 1 本追加（FR1）
├── skills/
│   ├── merge/SKILL.md                   # 手順 10 と例外（FR8、FR10）
│   └── develop/SKILL.md                 # verify フェーズ（FR9）
├── references/
│   ├── command-execution-protocol.md    # 直接実行の規則の例外（FR10）
│   ├── workflow-schema.md               # hook による強制の説明（FR10）
│   └── merge-result.md                  # verification_failed の条件（FR10）
└── README.md                            # hook による強制の説明（FR10）
tests/                                   # 再発を検出するテスト（NFR3）
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/e2e-dedicated-emulator/**`
- `test-docs/e2e-dedicated-emulator/**`

`feature-docs/e2e-dedicated-emulator/**` covers `REQUIREMENTS.md`, `SPEC.md`, `TASK.md`,
`IMPLEMENTATION.md`, `THREAT-MODEL.md`, `workflow.yaml`, `phase-state/`,
`tasks/`, `reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the
design artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/e2e-dedicated-emulator/**` covers `test-docs/e2e-dedicated-emulator/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/e2e-dedicated-emulator/` directory at all; the declared
`test-docs/e2e-dedicated-emulator/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### スクリプトのテスト

- [ ] TS-1: 実機がつながっていても専用のエミュレーターに固定する（FR1、FR5、FR6、NFR3）
  - 前提: 偽の `adb` が実機 1 台を接続中として返し、エミュレーターは起動しておらず、承認済みの `e2e_test_command` が接続端末テストです。
  - 操作: component 名を渡してスクリプトを 1 回呼びます。
  - 期待する結果: 偽のテストコマンドが記録した `ANDROID_SERIAL` は、スクリプトが起動したエミュレーターの serial と一致し、実機の serial とは異なります。
- [ ] TS-2: エミュレーターが無い状態から最後まで進む（FR1、FR5、FR7）
  - 前提: エミュレーターが 1 つも起動しておらず、偽のエミュレーターは起動完了までに数回の確認を要します。
  - 操作: スクリプトを 1 回呼びます。
  - 期待する結果: 起動、起動完了の確認、テストの実行、停止の順に進み、終了コードは 0 になります。
- [ ] TS-3: 接続端末テストかどうかを見分ける（FR1）
  - 前提: `connectedDebugAndroidTest`、`connectedAndroidTest`、`:app:connectedDebugAndroidTest` を含む承認済みコマンドと、`testDebugUnitTest` や `make e2e` のような承認済みコマンドがあります。
  - 操作: それぞれの component でスクリプトを呼びます。
  - 期待する結果: 前の 3 つはエミュレーター上で実行され、後の 2 つはエミュレーターもコマンドも起動せずに 0 以外で終わります。
- [ ] TS-4: 承認されていないコマンドを実行しない（FR2、NFR1）
  - 前提: 未承認の接続端末テスト、承認一覧にあるが禁止パターンに当たる接続端末テスト、壊れた承認一覧、`destructive-guard.py` が `deny` とする承認済みの接続端末テスト、`destructive-guard.py` が判定を出力しない承認済みの接続端末テスト、先頭に `ANDROID_SERIAL` の代入がある承認済みの接続端末テストの 6 通りを用意します。
  - 操作: それぞれでスクリプトを呼びます。
  - 期待する結果: エミュレーターもコマンドも起動せず、承認一覧のファイルは変わらず、理由を出力して 0 以外で終わります。
- [ ] TS-5: SDK の場所を決める（FR3）
  - 前提: 先頭に `ANDROID_HOME` の代入がある文字列（`$HOME` と `${HOME}` を使う形を含む）、代入の無い文字列、コマンド置換を含む代入、存在しない SDK を指す代入を用意します。
  - 操作: それぞれでスクリプトを呼びます。
  - 期待する結果: 代入があればその SDK、無ければ実行環境の `ANDROID_HOME` の SDK が使われます。コマンド置換は実行されません。SDK か `emulator` が見つからない場合は、テストを実行せずに 0 以外で終わります。
- [ ] TS-6: AVD を名前順で選ぶ（FR4）
  - 前提: 偽の `emulator -list-avds` が、名前順でない複数の AVD を返す場合と、何も返さない場合を用意します。
  - 操作: それぞれでスクリプトを呼びます。
  - 期待する結果: 複数あるときは名前順で最初の AVD が起動され、無いときはテストを実行せずに 0 以外で終わります。
- [ ] TS-7: 動いているエミュレーターを使わず、止めない（FR5、FR7）
  - 前提: 同じ AVD の偽のエミュレーターが、別の持ち主によって既定のポートで動いています。
  - 操作: スクリプトを呼びます。
  - 期待する結果: 別のポートで `-read-only` と `-no-window` を付けて新しいエミュレーターが起動され、テストはそこに固定されます。終了後、既に動いていたエミュレーターは動いたままで、新しいものだけが止まっています。
- [ ] TS-8: 文字列を変えずに実行し、終了コードを伝える（FR6）
  - 前提: 環境変数の代入と引用符を含む承認済みの接続端末テストがあり、偽のテストコマンドは終了コード 0 と 0 以外の両方を返せます。
  - 操作: スクリプトを呼びます。
  - 期待する結果: 実行された文字列は承認済み文字列とバイト単位で一致し、作業ディレクトリは integration worktree で、スクリプトの成否はコマンドの成否と一致します。
- [ ] TS-9: 失敗しても自分のエミュレーターを止める（FR5、FR7）
  - 前提: テストコマンドが失敗する場合、起動完了にならない場合、エミュレーターが途中で終了する場合を用意し、待機の上限はテスト用に短くします。
  - 操作: それぞれでスクリプトを呼びます。
  - 期待する結果: どの場合も 0 以外で終わり、自分が起動したエミュレーターは残りません。後の 2 つではテストコマンドは実行されません。

### 文書の契約テスト

- [ ] TS-10: merge スキルの文書の契約（FR8、FR10）
  - 前提: 変更後の `em-workflow/skills/merge/SKILL.md` と `em-workflow/references/merge-result.md` があります。
  - 操作: 文書の契約テストを実行します。
  - 期待する結果: 手順 10 に、直接実行の形とスクリプトの呼び出し形、使い分けの条件、`verification_failed` の扱いがあります。許可されたスクリプト呼び出しの一覧に新しいスクリプトがあり、役割の節に例外があり、`reason` は 28 個のままです。
- [ ] TS-11: develop と規則の文書の契約（FR9、FR10）
  - 前提: 変更後の `em-workflow/skills/develop/SKILL.md`、`em-workflow/references/command-execution-protocol.md`、`em-workflow/references/workflow-schema.md`、`em-workflow/README.md` があります。
  - 操作: 文書の契約テストを実行します。
  - 期待する結果: verify フェーズに使い分けの条件と別の形で実行しない規則があり、`command-execution-protocol.md` に接続端末テストに限った例外があり、既存の一字一句そのままの実行と `cd` の規則は残っています。

### 既存のテスト

- [ ] TS-12: 既存のテストが通る（NFR1、NFR2、NFR3）
  - 前提: 実機も実際のエミュレーターも無い環境です。
  - 操作: `python3 test/run-tests.py` を実行します。
  - 期待する結果: `bash_guard.py` と `merge-preflight.py` の既存のテストを含め、全件が成功します。

### E2E Tests

該当なし

### Performance Tests

該当なし

## Security Considerations

- **Authorization:** 承認済みで、禁止パターンに当たらず、`destructive-guard.py` の判定が `allow` のコマンドだけを実行します。承認と禁止パターンの基準は `bash_guard.py` と同じです。スクリプトは承認を記録しません（FR2、NFR1）。
- **Input Validation:** スクリプトはコマンド文字列を引数で受け取りません（FR1、NFR1）。`ANDROID_HOME` の代入の値はシェルや eval を使わずに読み、`$HOME` と `${HOME}` 以外は展開しません（FR3）。

## Error Handling

### Error Codes

どの失敗でも、スクリプトは 0 以外の終了コードで終わります。失敗の種類ごとの値は、要件では定めていません。

| 条件 | エミュレーターの起動 | コマンドの実行 | 要件 |
|------|----------------------|----------------|------|
| `e2e_test_command` が接続端末テストではない | しません | しません | FR1 |
| 未承認、禁止パターンに該当、承認一覧を読めない、`destructive-guard.py` の判定が `allow` ではない、または先頭に `ANDROID_SERIAL` の代入がある | しません | しません | FR2 |
| `ANDROID_HOME` が決まらない、または `emulator/emulator` が見つからない | しません | しません | FR3 |
| AVD が 1 つも無い | しません | しません | FR4 |
| 上限時間までに起動が完了しない、またはエミュレーターが途中で終了した | します。終了する前に停止します | しません | FR5、FR7 |
| コマンドが 0 以外で終わった | します。終了する前に停止します | します | FR6、FR7 |

### Error Flow

- merge スキルの手順 10 は、スクリプトの 0 以外の終了コードを `verification_failed` とします（FR8）。
- develop の verify フェーズは、スクリプトが未承認を理由に失敗したとき、プロジェクトのルートへ戻ってから Step A.5 を再実行します（FR9）。

## Performance Optimization

該当なし

## Success Criteria

- [ ] **AC-1**（FR1、FR5、FR6）: 実機がつながっている状態でスクリプトを呼ぶと、承認済み文字列の子プロセスが受け取る `ANDROID_SERIAL` は、その呼び出しが起動したエミュレーターの serial であり、実機の serial ではありません。
- [ ] **AC-2**（FR1、FR5）: エミュレーターが 1 つも起動していない状態から、1 回の呼び出しだけで、起動、起動完了の待機、テストの実行、停止まで進みます。テストは起動完了を確かめた後に始まります。
- [ ] **AC-3**（FR1）: 接続端末テストのタスク名を含まない `e2e_test_command` の component を指定すると、エミュレーターを起動せず、コマンドも実行せずに、0 以外の終了コードで終わります。
- [ ] **AC-4**（FR2、NFR1）: `e2e_test_command` が未承認、禁止パターンに該当、承認一覧を読めない、`destructive-guard.py` の判定が `allow` ではない、または先頭に `ANDROID_SERIAL` の代入があるとき、エミュレーターを起動せず、コマンドも実行せず、承認一覧も変えずに、理由を出力して 0 以外の終了コードで終わります。
- [ ] **AC-5**（FR3）: 承認済み文字列の先頭の `ANDROID_HOME` の代入が、実行環境の `ANDROID_HOME` より優先されます。代入が無ければ実行環境の値が使われます。値の `$HOME` と `${HOME}` は展開され、コマンド置換などのそれ以外の構文は評価されません。SDK か `emulator` の実行ファイルが見つからなければ、テストを実行せずに 0 以外の終了コードで終わります。
- [ ] **AC-6**（FR4）: AVD が複数あるときは名前順で最初のものが起動されます。AVD が無ければ、テストを実行せずに 0 以外の終了コードで終わります。
- [ ] **AC-7**（FR5、FR7）: 同じ AVD のエミュレーターが既に動いていても、別のポートで自分のエミュレーターを `-read-only` と `-no-window` で起動して使い、既に動いていたものは終了後も動いたままになります。
- [ ] **AC-8**（FR6）: 実行された文字列は承認済み文字列とバイト単位で一致し、作業ディレクトリは integration worktree です。コマンドが 0 で終わればスクリプトも 0 で終わり、0 以外で終わればスクリプトも 0 以外で終わります。
- [ ] **AC-9**（FR5、FR7）: テストの成功、テストの失敗、起動完了の待機の失敗のどの場合でも、スクリプトが終わった時点で自分が起動したエミュレーターは停止しています。起動完了の待機が上限に達したときは、テストを実行せずに 0 以外の終了コードで終わります。
- [ ] **AC-10**（FR8）: merge スキルの手順 10 に、接続端末テストの `e2e_test_command` だけをスクリプトの呼び出しに置き換えること、それ以外は承認された文字列のまま直接実行すること、スクリプトの 0 以外の終了コードを `verification_failed` とすることが書かれています。スクリプトの呼び出し形は 600000 以下の timeout を持ちます。`reason` の種類は 28 個のままです。
- [ ] **AC-11**（FR9）: develop の verify フェーズに、接続端末テストの `e2e_test_command` は同じスクリプトで実行し、別の端末や別の形では実行しないこと、それ以外は承認された文字列のまま直接実行すること、未承認で失敗したら Step A.5 を再実行することが書かれています。
- [ ] **AC-12**（FR10）: merge スキルと `command-execution-protocol.md` に、接続端末テストに限った例外が FR10 の 3 点とともに書かれ、merge スキルのスクリプト失敗の規則、`merge-result.md` の `verification_failed` の条件、`workflow-schema.md`、`README.md` の記述がその例外と矛盾しません。
- [ ] **AC-13**（NFR1、NFR2）: `bash_guard.py` と `destructive-guard.py` の hook としての判定、`workflow.yaml` のスキーマの項目、承認一覧の形式が変わらず、`bash_guard.py` と `merge-preflight.py` の既存のテストが通ります。
- [ ] **AC-14**（NFR3）: 端末の固定、または専用エミュレーターの起動を外すと失敗するテストが `tests/` にあり、`python3 test/run-tests.py` が、実機も実際のエミュレーターも無い環境で全件成功します。

## Open Questions

`status: tbd` の要件は該当なしです。起動完了の待機の上限時間の具体値は、計画の段階で決めます（A3）。

## Implementation Phases (if applicable)

該当なし

## References

- 要件定義書: `feature-docs/e2e-dedicated-emulator/REQUIREMENTS.md`
