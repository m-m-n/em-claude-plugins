# Feature: destructive-guard-grouping-deferred-fixes

## Overview

feature `destructive-guard-grouping-spec-drift` のレビュー round 2 で deferred のまま残った high 10 件を `em-workflow/hooks/destructive-guard.py` で直し、各再現コマンドが、同じコマンドを単体・通常の形で書いたときと同じ判定を受けるようにする。同じコード領域の medium 3 件（eval 本文の再走査、代替整形 2 件）と、前 feature `destructive-guard-write-target-scoping` の文書の食い違い 1 件も解消する。各 stable_id の再現コマンドは `em-workflow/hooks/tests/destructive-guard-cases.json` のケースで固定する。

要件の詳細は `feature-docs/destructive-guard-grouping-deferred-fixes/REQUIREMENTS.md` を参照する。

## Objectives

- destructive-guard-grouping-spec-drift のレビュー round 2 で deferred のまま残った high 10 件を直し、各再現コマンドが同じコマンドを単体・通常の形で書いたときと同じ判定を受けるようにする
- base で ask / deny だった形が allow に後退しない状態に戻す
- 引用・エスケープされた予約語や、データとしての括弧で誤爆しない
- 同じコード領域の medium 3 件（eval 本文の再走査、代替整形 2 件）と、前 feature の文書の食い違い 1 件も同じ feature で解消する

## User Stories

### US1: 再現コマンドが単体・通常の形と同じ判定を受ける

destructive-guard の利用者として、high 10 件の各再現コマンドが、同じコマンドを単体・通常の形で書いたときと同じ判定を受ける。

**Acceptance Criteria:**
- [ ] AC-1（FR1）: `\case x in || rm -rf $HOME/important`、`'time' case x in || rm -rf $HOME/x`、`command ! case x in || rm -rf $HOME/important`、`\case x in a || rm -rf $HOME/x` が deny を返す
- [ ] AC-2（FR2）: `case x in 'esac'|x) rm -rf $HOME/important;; esac` と、最初の選択肢を `"esac"` / `\esac` にした形が deny を返す
- [ ] AC-3（FR3）: `(</dev/null rm -rf $HOME/important)`、`(>/dev/null rm -rf $HOME/x)`、`(</dev/null git reset --hard HEAD~1)` が deny、`(>/dev/null cp /tmp/x ~/.claude/settings.json)` が ask、`case=1; ((case)); rm -rf $HOME/x` と `case=1; ((case)); git push --force origin main` が deny を返す
- [ ] AC-4（FR4）: `f ( ) { rm -rf $HOME/important; }; f`、`f() ( rm -rf $HOME/x ); f`、`x ( ) ( rm -rf $HOME/x )` が deny、`echo '()' { rm -rf $HOME/x` が allow を返す
- [ ] AC-5（FR5）: `clean-up() { rm -rf $HOME/x; }; clean-up`、`function clean-up { rm -rf $HOME/x; }; clean-up`、`function clean-up() { rm -rf $HOME/x; }; clean-up` が deny を返す
- [ ] AC-6（FR6）: `(bash -c 'rm -rf $HOME/x' 2$(printf '')>/dev/null)` が deny を返す
- [ ] AC-7（FR7）: `(echo x)>|~/.claude/settings.json` と `(echo x)>&~/.claude/settings.json` が ask、`(:)>& ~/.claude/projects/a/b.jsonl` が deny、`(echo x)>&2` が allow を返す
- [ ] AC-8（FR8）: `tar --extr -f /tmp/a.tar -C ~/.claude/hooks`、`tar --ext -C ~/.claude/hooks -f a.tar`、`TAR_OPTIONS=--extract tar -f /tmp/a.tar -C ~/.claude/hooks` が ask を返し、既存の tar allow ケースが allow のまま
- [ ] AC-9（FR9）: `tar --remove-files -cf /tmp/backup.tar -C ~/.claude/hooks .`、`tar -cf /dev/null -C ~/.claude/hooks --remove-files destructive-guard.py`、`tar -cf ~/.claude/settings.json --files-from /dev/null` が ask を返し、既存の tar allow ケースが allow のまま

### US2: medium 4 件を解消する

destructive-guard の利用者として、同じコード領域の medium 3 件と、前 feature の文書の食い違い 1 件が解消されている。

**Acceptance Criteria:**
- [ ] AC-10（FR10）: `eval >/dev/null rm -rf 123` が deny、`eval >/dev/null cp ~/.claude/projects/a/b.jsonl 123` が allow を返す
- [ ] AC-11（FR11）: `rm -rf done` / `rm -rf fi` の次の行に `echo "oops` が続くコマンドが deny を返す
- [ ] AC-12（FR12）: `time ( rm -rf $HOME/x )` の次の行に `echo "oops` が続くコマンドが deny を返す
- [ ] AC-13（FR13）: 前 feature の SPEC.md の図、REQUIREMENTS.md のリスク表と用語集で、cp / ln が (c)、(d) がコマンド固有の宛先だけになっており、FR2 の記述と一致する

### US3: 再発をケース表で検出する

destructive-guard の利用者として、各 stable_id の再現がケース表で固定され、既存の判定が後退していない。

**Acceptance Criteria:**
- [ ] AC-14（FR14）: ケース表に FR1〜FR12 の各 stable_id と b6b2b64d62e8983b / bb8b2d875885e255 のケースがあり、ラベルに stable_id を含む
- [ ] AC-15（NFR1, NFR3, NFR5）: `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests` が緑で、既存の deny / ask ケースの削除や期待値の変更がない
- [ ] AC-16（NFR2）: base コミットのフックと現行のフックで判定が変わった入力が全件列挙され、意図した変化であることが確かめられている

## Technical Requirements

### Functional Requirements

- **FR1:** 引数位置・エスケープ・引用された語で case 構文を開かない（1dae9f6060349c0c / 0dd489bfdec64271）。次の 4 点を満たす。
    1. バックスラッシュでエスケープされた語（`\case`、`\esac` など）は予約語として扱わない。
    2. 引用された `time`（`'time'`、`"time"`）は予約語ではなくコマンド名として扱い、その後ろの `case` は予約語として扱わない。
    3. ラッパー（command など）を読み飛ばした後は、同じ単純コマンドの残りで `!` や `case` を予約語として扱い直さない（`!` で case の抑止を解除しない）。
    4. case のパターン状態で、閉じる `)` の前に `||` / `&&` / `;` / `&` に達したら、パターン状態を破棄し、以降を通常のコマンド位置として読む。

    期待する判定: `\case x in || rm -rf $HOME/important`、`'time' case x in || rm -rf $HOME/x`、`command ! case x in || rm -rf $HOME/important`、`\case x in a || rm -rf $HOME/x` はいずれも deny。
- **FR2:** 引用された esac は case を閉じない（c0f203e8f68badee）。パターンのどの位置（最初の選択肢を含む）でも、引用またはエスケープされた esac は case 構文を閉じない。case を閉じるのは引用されていない予約語の esac だけとする。期待する判定: `case x in 'esac'|x) rm -rf $HOME/important;; esac` は deny。`"esac"` と `\esac` を最初の選択肢に置いた形も deny。
- **FR3:** 開き括弧に空白なしで続くリダイレクトがあってもサブシェル内を検査する（2424f565d83939e8）。引用されていない `(` で始まり、リダイレクト演算子が続く融合トークン（`(<`、`(>` など）を、開き括弧とリダイレクトに分けて読み、サブシェル内のコマンドを単体と同じく検査する。`((` の算術式と関数定義の `()` は分割しない。期待する判定: `(</dev/null rm -rf $HOME/important)`、`(>/dev/null rm -rf $HOME/x)`、`(</dev/null git reset --hard HEAD~1)` は deny、`(>/dev/null cp /tmp/x ~/.claude/settings.json)` は ask。`case=1; ((case)); rm -rf $HOME/x` と `case=1; ((case)); git push --force origin main` は deny のまま（bb8b2d875885e255 の退行を起こさない）。
- **FR4:** 関数定義を括弧の書き方によらず認識し、本体を検査する（76b8a0a7e655da11）。名前の後の括弧として、引用されていない `()` トークンと、分かれた `(` `)`（間の空白の有無を問わない）の両方を受け付ける。`()` と本体の開き（`{` / `(`）が引用されていないことを確認する。本体が `(` で始まる関数定義は、本体をサブシェルとして検査する。期待する判定: `f ( ) { rm -rf $HOME/important; }; f`、`f() ( rm -rf $HOME/x ); f`、`x ( ) ( rm -rf $HOME/x )` は deny。`echo '()' { rm -rf $HOME/x` は allow（引用された `()` を関数定義と誤認しない）。
- **FR5:** bash が受け付ける関数名（ハイフンを含む）で本体を検査する（2c2ff4b3757c4691）。関数定義の名前として、bash（POSIX モードでない既定）が受け付ける名前を認識する。少なくとも、引用されておらず、`$` を含まず、数字だけでなく、`NAME=` の代入語でない語を名前として受け付ける（ハイフンを含む名前を含む）。`NAME()` 形式と `function NAME` 形式（`()` の有無を問わない）の両方に適用する。期待する判定: `clean-up() { rm -rf $HOME/x; }; clean-up`、`function clean-up { rm -rf $HOME/x; }; clean-up`、`function clean-up() { rm -rf $HOME/x; }; clean-up` は deny。
- **FR6:** 並行するトークン列の語数が合わなくても本文の検査を続ける（ffa03e03e2976f59）。`_shape_parallel()` で、印付きの列と印を除いた列の語数が合わないときに未整形の語列を返して `(` をコマンドと誤認する経路をなくし、囲み構文を外した本文の検査を続ける。期待する判定: `(bash -c 'rm -rf $HOME/x' 2$(printf '')>/dev/null)` は、括弧を外した `bash -c 'rm -rf $HOME/x' 2$(printf '')>/dev/null` と同じ deny。
- **FR7:** 閉じ括弧に続く `>|` / `>&` のリダイレクト先を書き込み先にする（2484eb8e4f93e99d）。閉じ括弧 `)` に空白なしで `>|` または `>&` が続くとき、リダイレクト演算子として読み、リダイレクト先を書き込み先に加える（`|` を文の区切りとして扱わない）。リダイレクト先の前の空白の有無を問わない。`>&` の後ろが数字または `-` のときは fd の複製・クローズであり、パスとして扱わない。期待する判定: `(echo x)>|~/.claude/settings.json` と `(echo x)>&~/.claude/settings.json` は ask、`(:)>& ~/.claude/projects/a/b.jsonl` は deny、`(echo x)>&2` は allow。
- **FR8:** tar の展開モード判定で長いオプションの省略形と TAR_OPTIONS を扱う（2300ecaf383a620e）。
    1. `--` の後ろが `extract` または `get` の先頭からの部分文字列である長いオプション（`--ext`、`--extr`、`--ge` など。`=` 付きでないもの）を展開モードとして扱う。他の長いオプションとの間で一意でない前方一致も、展開モードとして扱う（安全側）。
    2. `-C` の値を取る長いオプション `--directory` も、一意な前方一致の省略形（`--dir=...`、`--dir ...` など）を同じく扱う。
    3. 同じコマンド文字列の中で TAR_OPTIONS を代入している場合（文頭の `VAR=value`、env の引数、export / declare など）、その後の tar 文はモードと `--remove-files` の有無を不明として扱い、`-C` / `--directory` の値と `-f` / `--file` の値を書き込み先に加える。

    期待する判定: `tar --extr -f /tmp/a.tar -C ~/.claude/hooks`、`tar --ext -C ~/.claude/hooks -f a.tar`、`TAR_OPTIONS=--extract tar -f /tmp/a.tar -C ~/.claude/hooks` は ask。
- **FR9:** tar の `--remove-files` と、作成系モードの `-f` の出力先を書き込み先にする（c85ea01ded12085f）。
    1. `--remove-files`（一意な前方一致の省略形を含む）を含む tar 文では、`-C` / `--directory` の値と、対象引数（相対パスは直前の `-C` の値に連結したもの）を書き込み先に加える。
    2. 作成（`c` / `--create`）・追記（`r` / `--append`）・更新（`u` / `--update`）モードでは、`-f` / `--file` の値（短いオプションのクラスタ、別トークン、`--file=`、ダッシュ無しの従来形を含む）を書き込み先に加える。モード判定の長いオプションは FR8 と同じく前方一致の省略形を受け付ける。

    期待する判定: `tar --remove-files -cf /tmp/backup.tar -C ~/.claude/hooks .`、`tar -cf /dev/null -C ~/.claude/hooks --remove-files destructive-guard.py`、`tar -cf ~/.claude/settings.json --files-from /dev/null` は ask。既存の allow ケース（`tar -cf /tmp/backup.tar -C ~/.claude/skills .`、`tar --create -f /tmp/b.tar -C ~/.claude/skills .`、`tar -cf - -C ~/.claude/skills . | tar -xf - -C /tmp/copy` など）は allow のまま。
- **FR10:** eval 本文の再走査で数値の引数を fd と誤読しない（41774f12f61e3cdc、medium）。eval 本文の抽出で、語とリダイレクトを連結してから再分離せず、別々に渡す。期待する判定: `eval >/dev/null rm -rf 123` は deny、`eval >/dev/null cp ~/.claude/projects/a/b.jsonl 123` は allow（それぞれ eval とリダイレクトを外した形と同じ判定）。
- **FR11:** 代替整形で、引数位置の fi / done を取り除かない（4d221c0832b2d238、medium）。字句解析に失敗したときの代替整形（`_shape_fallback()`）は、先頭で if / for / while / until / select を取り除いたときに限り、末尾の fi / done を取り除く。期待する判定: `rm -rf done` の次の行に引用の閉じていない `echo "oops` が続くコマンドは deny。`rm -rf fi` の同じ形も deny。
- **FR12:** 代替整形で、ラッパーの後ろの囲み構文も取り除く（c632163a87554a4c、medium）。代替整形でも、ラッパーの除去と囲み構文の除去を、どちらも進まなくなるまで交互に繰り返す。期待する判定: `time ( rm -rf $HOME/x )` の次の行に引用の閉じていない `echo "oops` が続くコマンドは deny。
- **FR13:** 前 feature の文書で cp / ln の区分をそろえる（8b3d2874bd08ba47、medium）。`feature-docs/destructive-guard-write-target-scoping/SPEC.md` の図（74〜77 行）と、`feature-docs/destructive-guard-write-target-scoping/REQUIREMENTS.md` のリスク表（355 行）と用語集（410 行）で、cp / ln の宛先を (c) に置き、(d) をコマンド固有の宛先（rsync / git clone / tar `-C`（extract モードのみ）/ unzip `-d` / curl `-o` / wget `-O`）だけにそろえ、FR2（SPEC.md 43 行、REQUIREMENTS.md 169〜170 行）と一致させる。
- **FR14:** 各 stable_id の再現コマンドをケース表で固定する。`em-workflow/hooks/tests/destructive-guard-cases.json` に、FR1〜FR12 の各 stable_id の再現コマンドと期待する判定のケースを追加する。ラベルに stable_id を含める。round 2 で修正済みだがケースが未追加の b6b2b64d62e8983b（`case x in x) echo ";&"; rm -rf $HOME/important;; esac`、`case x in x) printf '';;''; rm -rf $HOME/x;; esac`、`case x in a) echo \;\;; rm -rf $HOME/x;; esac` → deny）と bb8b2d875885e255（`case=1; ((case)); rm -rf $HOME/x`、`case=1; ((case)); git push --force origin main` → deny）のケースも追加する。再帰削除と他の check を組み合わせたケースには `rule` を付ける。ケースにマシン固有のパスやホームディレクトリの絶対パスを書かない（`$HOME/...` や `~/.claude/...` を使う）。ケースは修正より先に追加し、base での判定（red / green）を記録する。

### Non-Functional Requirements

- **NFR1 - 既存ケースの維持:** 既存の deny / ask ケースを削除せず、既存ケースの期待値を変えない。`python3 em-workflow/hooks/tests/run-destructive-guard.py` が全件緑になる。
- **NFR2 - 判定ロジック変更時の確認（.claude/rules/hook-tests.md）:** 計画の段階で、受け手・後続の文・予約語の直後など読み取り経路ごとにケースを列挙する。実装後、base コミットのフックと現行のフックに同じ入力を流し、判定が変わったものを全件確かめる。
- **NFR3 - 処理時間:** 追加・既存のどのケースも、ランナーの制限時間（1 評価 10 秒）を超えない。
- **NFR4 - 依存とバージョン:** Python 標準ライブラリだけを使う。em-workflow の version は変更しない（main への push で Actions が patch を上げる）。
- **NFR5 - リポジトリのテスト:** `python3 -m unittest discover -s tests` が緑のまま（test-docs の記録チェックを含む）。

## Implementation Approach

### Architecture

**System Architecture:**
```
コマンド文字列
  → destructive-guard.py（字句解析・整形・本文の再走査）
      ├─ 字句解析に成功: 整形（case 状態・関数定義・融合トークンの分割・_shape_parallel()）
      └─ 字句解析に失敗: 代替整形（_shape_fallback()）
  → 各 check（rm 再帰削除 / git / self-modification / transcript-write / tar の書き込み先）
  → 判定（allow / ask / deny）
```

**Component Diagram:**
```
em-workflow/hooks/destructive-guard.py              FR1〜FR12 の修正対象
em-workflow/hooks/tests/destructive-guard-cases.json FR14 のケース追加先
em-workflow/hooks/tests/run-destructive-guard.py    ケースのランナー（NFR1, NFR3）
feature-docs/destructive-guard-write-target-scoping/SPEC.md         FR13 の修正対象
feature-docs/destructive-guard-write-target-scoping/REQUIREMENTS.md FR13 の修正対象
```

FR ごとの対象:

| FR | 対象の処理 |
|----|------------|
| FR1, FR2 | case 構文の予約語の判定とパターン状態 |
| FR3 | `(` に続く融合トークンの分割（`_split_fused_closer_redirects()`） |
| FR4, FR5 | 関数定義の認識 |
| FR6 | `_shape_parallel()` |
| FR7 | `)` に続く `>\|` / `>&` のリダイレクト |
| FR8, FR9 | tar のモード判定と書き込み先 |
| FR10 | eval 本文の抽出 |
| FR11, FR12 | 代替整形（`_shape_fallback()`） |

エスケープされた語を予約語として扱わない情報を既存の `.quoted` に含めるか、別の属性にするかは、どちらでも既存ケースの判定を変えないことを条件とする（A6）。

### Data Flow

```
ケース（[期待する判定, ラベル, コマンド, {rule}]）
  → run-destructive-guard.py → destructive-guard.py → 判定と理由 ID
  → 期待する判定・rule と比較
```

### API Design

該当なし。

### Database Schema

該当なし。

### Dependencies

**Internal Dependencies:**
- `em-workflow/hooks/tests/run-destructive-guard.py`: ケース表を流すランナー
- `.claude/rules/hook-tests.md`: ケースの書式と、判定ロジック変更時の確認（NFR2）

**External Dependencies:**
- Python 標準ライブラリのみ（NFR4）

### File Structure

```
em-workflow/hooks/
├── destructive-guard.py              # 判定ロジック（FR1〜FR12）
└── tests/
    ├── destructive-guard-cases.json  # ケース表（FR14）
    └── run-destructive-guard.py      # ランナー
feature-docs/destructive-guard-write-target-scoping/
├── SPEC.md                           # FR13
└── REQUIREMENTS.md                   # FR13
```

## Declared Change Set

This section states the create-plan derivation instead of a hand-authored
list: the feature-specific paths above are derived at create-plan from
every task's `files` entries in `workflow.yaml`
(`references/phases/create-plan-phase.md`).

Every SPEC declares, by default, the following two workflow-generated
entries in addition to the feature-specific paths above:

- `feature-docs/destructive-guard-grouping-deferred-fixes/**`
- `test-docs/destructive-guard-grouping-deferred-fixes/**`

`feature-docs/destructive-guard-grouping-deferred-fixes/**` covers `REQUIREMENTS.md`, `SPEC.md`,
`IMPLEMENTATION.md`, `workflow.yaml`, `phase-state/`, `tasks/`,
`reviews/roundN.yaml`, `VERIFICATION.md`, `retrospect.yaml`, and the design
artifacts the design step produces. These are generated and owned by the
phase documents and by `references/phase-state.md`; this section cites them
and restates none of their rules.

`test-docs/destructive-guard-grouping-deferred-fixes/**` covers `test-docs/destructive-guard-grouping-deferred-fixes/{T}.tests.yaml`, the
per-task test record. It is generated and owned by `implement-phase.md`;
this section cites it and restates none of its rules.

These two default entries are part of the declaration unless the SPEC
author explicitly removes them; their absence is never assumed by
silence — removal is a deliberate, explicit narrowing.

This declaration is a SUPERSET assertion: the actual change set observed
at verification time must be CONTAINED IN the declared set, not equal to
it. A feature that produces no implement tasks generates no
`test-docs/{feature}/` directory at all; the declared
`test-docs/{feature}/**` entry is still correct in that case — a declared
path that never materializes is not a violation.

## Test Scenarios

### Unit Tests

- [ ] TS-1: 引数位置・エスケープ・引用された time の後の case と、パターン中の `||` を含む 4 形を deny 期待で追加する（FR1, FR14） - `\rm -rf $HOME/x` など既存のエスケープ形の判定が変わらないことを既存ケースで確かめる
- [ ] TS-2: 最初の選択肢に引用・エスケープされた esac を置いた形を deny 期待で追加する（FR2, FR14） - 既存の `case x in a|'esac'|x) ...` と `case x in esac`（項目なし）の判定は維持する
- [ ] TS-3: `(<` / `(>` 融合形 4 件と `((case))` 2 件を追加する（FR3, FR14） - `f() ((1<<2))` などの既存の算術式・関数定義のケースは緑のまま
- [ ] TS-4: 括弧の書き方（`()`、`( )`、`(` `)`）、本体の種類（`{`、`(`）、ハイフンを含む名前（NAME() / function NAME の両形式）の deny ケースと、`echo '()' { rm -rf $HOME/x` の allow ケースを追加する（FR4, FR5, FR14） - 各ケースが期待する判定を返す
- [ ] TS-5: 並行列の語数不一致を起こす `2$(printf '')>/dev/null` 付きのサブシェル形を deny 期待で追加する（FR6, FR14） - deny を返す
- [ ] TS-6: `)>|` / `)>&` の空白あり・なしの形を ask / deny 期待で、`(echo x)>&2` を allow 期待で追加する（FR7, FR14） - 各ケースが期待する判定を返す
- [ ] TS-7: tar の省略形・TAR_OPTIONS・--remove-files・作成モードの -f 出力先のケースを ask 期待で追加する（FR8, FR9, FR14） - 既存の tar allow ケース（作成・一覧・パイプライン）が allow のまま
- [ ] TS-8: eval 本文の数値引数 2 形（deny / allow）と、引用の閉じていない次の行を伴う代替整形 2 形（deny）を追加する（FR10, FR11, FR12, FR14） - 各ケースが期待する判定を返す
- [ ] TS-9: b6b2b64d62e8983b の引用・エスケープされた `;;` / `;&` 3 形を deny 期待で追加する（FR14） - deny を返す

### Integration Tests

- [ ] TS-10: ランナーと unittest を実行して全件緑を確かめ、base コミットのフックと現行のフックに同じ入力を流して判定の変化を全件確かめる（NFR1, NFR2, NFR3, NFR5） - `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests` が緑で、判定が変わった入力が全件列挙されている

### E2E Tests

**Existing E2E tests**: None
**Run command**: Not detected
- [ ] Existing E2E tests pass without regression

### Edge Cases

TS-1〜TS-9 に含まれる。

### Performance Tests

NFR3（1 評価 10 秒）は TS-10 のランナー実行で確かめる。

## Security Considerations

- **Authentication:** 該当なし
- **Authorization:** 該当なし
- **Input Validation:** コマンド文字列の静的解析で、FR1〜FR12 の各期待する判定を返す
- **Data Protection:** 自己設定への書き込みは ask（self-modification）、transcript への書き込みは deny（transcript-write）、rm の再帰削除と git reset --hard は deny とする（A2）
- **XSS Prevention:** 該当なし
- **SQL Injection Prevention:** 該当なし
- **CSRF Protection:** 該当なし

## Error Handling

### Error Codes

該当なし。

### Error Flow

```
字句解析に失敗 → 代替整形（_shape_fallback()、FR11 / FR12）→ 各 check → 判定
```

## Performance Optimization

### Performance Goals

- 追加・既存のどのケースも、ランナーの制限時間（1 評価 10 秒）を超えない（NFR3）

### Optimization Strategies

該当なし。

### Caching Strategy

該当なし。

## Success Criteria

- [ ] All functional requirements are implemented and tested
- [ ] All test scenarios pass
- [ ] Performance meets specified goals
- [ ] Security requirements are satisfied
- [ ] Documentation is complete
- [ ] Code review is completed
- [ ] AC-1〜AC-16 を満たす

## Assumptions

- A1: この分析ではフックを実行していないため、base_revision の時点で各再現がまだ起きるかは確かめていない。round 2 以降にフックは大きく変わっており（ケース表は 401 件から 1770 件、`_split_fused_closer_redirects()` は `((` と `()` を除いて `(` に続く融合トークンを既に分割し、`_shape_leading()` の pattern_first は引用された esac で閉じない判定を既に持つ）、2424f565d83939e8 と c0f203e8f68badee は既に解消している可能性がある。その場合もケースは追加し、base での red / green を記録する。
- A2: 期待する判定は、同じコマンドを単体・通常の形で書いたときの判定とする。既存の規則に従い、自己設定への書き込みは ask（self-modification）、transcript への書き込みは deny（transcript-write）、rm の再帰削除と git reset --hard は deny とする。
  - 判定の基準は、`CLAUDE_BATCH` を未設定にした base フックが、同じコマンドを単体・通常の形で書いた参照形に返す判定とする。未解決の `$HOME/x`・`$HOME/important` などを対象とする rm の再帰削除は、参照形が ask（`rm-unresolvable`）なので ask（`rule: "rm-unresolvable"`、`batch` は付けない）を期待する。この文書・REQUIREMENTS.md・IMPLEMENTATION.md・VERIFICATION.md・タスク計画でこれらの形に deny と書かれている箇所は、この規則で読み替える。
- A3: medium 4 件（41774f12f61e3cdc、4d221c0832b2d238、c632163a87554a4c、8b3d2874bd08ba47）を範囲に含める。前の 3 件は同じ整形・本文抽出の経路にあり、最後の 1 件は前 feature の文書の修正として扱う。
- A4: tar の `--remove-files` は書き込み先（self-modification / transcript-write の照合対象）として扱い、rm の再帰削除と同じ deny にはしない。保護対象外のパスを `--remove-files` で消す形は allow のまま（報告例が無い）。
- A5: 範囲外: tar 以外のコマンド（wget / curl / unzip など）の長いオプションの省略形、コマンド文字列の外で既に設定されている TAR_OPTIONS。いずれも報告された再現が無い。
- A6: エスケープされた語を予約語として扱わない情報を既存の `.quoted` に含めるか、別の属性にするかは SPEC で決める。どちらでも既存ケースの判定を変えない。
- A7: この feature は不具合修正であり、em-workflow の version の minor / major は上げない。

## Open Questions

> **Note**: 未解決の要件は workflow.yaml で `status: tbd` として管理されています。
> plan フェーズの実行前に解決してください。

なし。

## Implementation Phases (if applicable)

### Phase 1: ケースの追加

**Goals:** 修正より先にケースを追加し、base での判定（red / green）を記録する（FR14）。
**Deliverables:**
- `em-workflow/hooks/tests/destructive-guard-cases.json` への FR1〜FR12 と b6b2b64d62e8983b / bb8b2d875885e255 のケース
- base での red / green の記録

### Phase 2: 判定の修正と文書の修正

**Goals:** FR1〜FR13 を満たし、追加したケースを緑にする。
**Deliverables:**
- `em-workflow/hooks/destructive-guard.py` の修正（FR1〜FR12）
- 前 feature の SPEC.md / REQUIREMENTS.md の修正（FR13）

### Phase 3: 判定の変化の確認

**Goals:** NFR1〜NFR3 と NFR5 を満たす。
**Deliverables:**
- ランナーと unittest の全件緑
- base コミットのフックと現行のフックで判定が変わった入力の全件確認

## References

- 要件定義書: `feature-docs/destructive-guard-grouping-deferred-fixes/REQUIREMENTS.md`
- レビュー記録: `feature-docs/destructive-guard-grouping-spec-drift/reviews/round2.yaml`
- フックのテストの規則: `.claude/rules/hook-tests.md`
