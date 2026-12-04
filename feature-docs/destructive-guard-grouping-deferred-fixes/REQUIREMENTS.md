---
title: "destructive-guard-grouping-deferred-fixes"
created_date: 2026-12-04
status: draft
---

# destructive-guard-grouping-deferred-fixes - 要件定義書

## 1. 概要

### 1.1 背景

feature `destructive-guard-grouping-spec-drift` のレビュー round 2 で high と判定された 10 件が、`deferred` のまま未修正で残っている。同じコード領域には medium 3 件（eval 本文の再走査、代替整形 2 件）が未解決で残り、前 feature（`destructive-guard-write-target-scoping`）の文書には cp / ln の区分の食い違いが 1 件残っている。

### 1.2 目的

- destructive-guard-grouping-spec-drift のレビュー round 2 で deferred のまま残った high 10 件を直し、各再現コマンドが同じコマンドを単体・通常の形で書いたときと同じ判定を受けるようにする
- base で ask / deny だった形が allow に後退しない状態に戻す
- 引用・エスケープされた予約語や、データとしての括弧で誤爆しない
- 同じコード領域の medium 3 件（eval 本文の再走査、代替整形 2 件）と、前 feature の文書の食い違い 1 件も同じ feature で解消する

### 1.3 スコープ

対象:

- `em-workflow/hooks/destructive-guard.py` の判定の修正（FR1〜FR12）
- 前 feature の文書 `feature-docs/destructive-guard-write-target-scoping/SPEC.md` と `feature-docs/destructive-guard-write-target-scoping/REQUIREMENTS.md` の cp / ln の区分の修正（FR13）
- `em-workflow/hooks/tests/destructive-guard-cases.json` へのケースの追加（FR14）

範囲外（A5）:

- tar 以外のコマンド（wget / curl / unzip など）の長いオプションの省略形
- コマンド文字列の外で既に設定されている TAR_OPTIONS

## 2. ビジネス要件

### 2.1 ビジネス目標

1.2 の目的と同じ。

### 2.2 対象ユーザー

| ユーザータイプ | 説明 |
|----------------|------|
| destructive-guard の利用者 | em-workflow の destructive-guard フックを通してコマンドを実行する Claude Code 利用者 |

### 2.3 期待される効果

- 各再現コマンドが、同じコマンドを単体・通常の形で書いたときと同じ判定を受ける
- base で ask / deny だった形が allow に後退しない
- 引用・エスケープされた予約語や、データとしての括弧で誤爆しない

## 3. ユースケース

### 3.1 ユースケース一覧

| ID | ユースケース名 | アクター | 優先度 |
|----|----------------|----------|--------|
| UC01 | コマンドの判定を受ける | destructive-guard の利用者 | 高 |

### 3.2 ユースケース詳細

#### UC01: コマンドの判定を受ける

**アクター**: destructive-guard の利用者

**事前条件**:
- destructive-guard フックが有効になっている

**基本フロー**:
1. 利用者がコマンドを実行しようとする
2. destructive-guard がコマンド文字列を静的に解析する
3. destructive-guard が allow / ask / deny のいずれかを返す

**代替フロー**:
- 字句解析に失敗したときは、代替整形（`_shape_fallback()`）で整形したうえで判定する

**事後条件**:
- 返る判定は、同じコマンドを単体・通常の形で書いたときの判定と同じになっている（A2）

## 4. 機能要件

### 4.1 機能一覧

区分は、レビューでの重大度（high / medium）を表す。

| ID | 機能名 | 区分 |
|----|--------|------|
| FR1 | 引数位置・エスケープ・引用された語で case 構文を開かない（1dae9f6060349c0c / 0dd489bfdec64271） | high |
| FR2 | 引用された esac は case を閉じない（c0f203e8f68badee） | high |
| FR3 | 開き括弧に空白なしで続くリダイレクトがあってもサブシェル内を検査する（2424f565d83939e8） | high |
| FR4 | 関数定義を括弧の書き方によらず認識し、本体を検査する（76b8a0a7e655da11） | high |
| FR5 | bash が受け付ける関数名（ハイフンを含む）で本体を検査する（2c2ff4b3757c4691） | high |
| FR6 | 並行するトークン列の語数が合わなくても本文の検査を続ける（ffa03e03e2976f59） | high |
| FR7 | 閉じ括弧に続く `>\|` / `>&` のリダイレクト先を書き込み先にする（2484eb8e4f93e99d） | high |
| FR8 | tar の展開モード判定で長いオプションの省略形と TAR_OPTIONS を扱う（2300ecaf383a620e） | high |
| FR9 | tar の `--remove-files` と、作成系モードの `-f` の出力先を書き込み先にする（c85ea01ded12085f） | high |
| FR10 | eval 本文の再走査で数値の引数を fd と誤読しない（41774f12f61e3cdc、medium） | medium |
| FR11 | 代替整形で、引数位置の fi / done を取り除かない（4d221c0832b2d238、medium） | medium |
| FR12 | 代替整形で、ラッパーの後ろの囲み構文も取り除く（c632163a87554a4c、medium） | medium |
| FR13 | 前 feature の文書で cp / ln の区分をそろえる（8b3d2874bd08ba47、medium） | medium |
| FR14 | 各 stable_id の再現コマンドをケース表で固定する | — |

### 4.2 機能詳細

#### FR1: 引数位置・エスケープ・引用された語で case 構文を開かない（1dae9f6060349c0c / 0dd489bfdec64271）

**説明**: 次の 4 点を満たす。

1. バックスラッシュでエスケープされた語（`\case`、`\esac` など）は予約語として扱わない。
2. 引用された `time`（`'time'`、`"time"`）は予約語ではなくコマンド名として扱い、その後ろの `case` は予約語として扱わない。
3. ラッパー（command など）を読み飛ばした後は、同じ単純コマンドの残りで `!` や `case` を予約語として扱い直さない（`!` で case の抑止を解除しない）。
4. case のパターン状態で、閉じる `)` の前に `||` / `&&` / `;` / `&` に達したら、パターン状態を破棄し、以降を通常のコマンド位置として読む。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `\case x in \|\| rm -rf $HOME/important` | deny |
| `'time' case x in \|\| rm -rf $HOME/x` | deny |
| `command ! case x in \|\| rm -rf $HOME/important` | deny |
| `\case x in a \|\| rm -rf $HOME/x` | deny |

#### FR2: 引用された esac は case を閉じない（c0f203e8f68badee）

**説明**: パターンのどの位置（最初の選択肢を含む）でも、引用またはエスケープされた esac は case 構文を閉じない。case を閉じるのは引用されていない予約語の esac だけとする。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `case x in 'esac'\|x) rm -rf $HOME/important;; esac` | deny |
| 上の形で最初の選択肢を `"esac"` にした形 | deny |
| 上の形で最初の選択肢を `\esac` にした形 | deny |

#### FR3: 開き括弧に空白なしで続くリダイレクトがあってもサブシェル内を検査する（2424f565d83939e8）

**説明**: 引用されていない `(` で始まり、リダイレクト演算子が続く融合トークン（`(<`、`(>` など）を、開き括弧とリダイレクトに分けて読み、サブシェル内のコマンドを単体と同じく検査する。`((` の算術式と関数定義の `()` は分割しない。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `(</dev/null rm -rf $HOME/important)` | deny |
| `(>/dev/null rm -rf $HOME/x)` | deny |
| `(</dev/null git reset --hard HEAD~1)` | deny |
| `(>/dev/null cp /tmp/x ~/.claude/settings.json)` | ask |
| `case=1; ((case)); rm -rf $HOME/x` | deny のまま（bb8b2d875885e255 の退行を起こさない） |
| `case=1; ((case)); git push --force origin main` | deny のまま（bb8b2d875885e255 の退行を起こさない） |

#### FR4: 関数定義を括弧の書き方によらず認識し、本体を検査する（76b8a0a7e655da11）

**説明**: 名前の後の括弧として、引用されていない `()` トークンと、分かれた `(` `)`（間の空白の有無を問わない）の両方を受け付ける。`()` と本体の開き（`{` / `(`）が引用されていないことを確認する。本体が `(` で始まる関数定義は、本体をサブシェルとして検査する。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `f ( ) { rm -rf $HOME/important; }; f` | deny |
| `f() ( rm -rf $HOME/x ); f` | deny |
| `x ( ) ( rm -rf $HOME/x )` | deny |
| `echo '()' { rm -rf $HOME/x` | allow（引用された `()` を関数定義と誤認しない） |

#### FR5: bash が受け付ける関数名（ハイフンを含む）で本体を検査する（2c2ff4b3757c4691）

**説明**: 関数定義の名前として、bash（POSIX モードでない既定）が受け付ける名前を認識する。少なくとも、引用されておらず、`$` を含まず、数字だけでなく、`NAME=` の代入語でない語を名前として受け付ける（ハイフンを含む名前を含む）。`NAME()` 形式と `function NAME` 形式（`()` の有無を問わない）の両方に適用する。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `clean-up() { rm -rf $HOME/x; }; clean-up` | deny |
| `function clean-up { rm -rf $HOME/x; }; clean-up` | deny |
| `function clean-up() { rm -rf $HOME/x; }; clean-up` | deny |

#### FR6: 並行するトークン列の語数が合わなくても本文の検査を続ける（ffa03e03e2976f59）

**説明**: `_shape_parallel()` で、印付きの列と印を除いた列の語数が合わないときに未整形の語列を返して `(` をコマンドと誤認する経路をなくし、囲み構文を外した本文の検査を続ける。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `(bash -c 'rm -rf $HOME/x' 2$(printf '')>/dev/null)` | deny（括弧を外した `bash -c 'rm -rf $HOME/x' 2$(printf '')>/dev/null` と同じ） |

#### FR7: 閉じ括弧に続く `>|` / `>&` のリダイレクト先を書き込み先にする（2484eb8e4f93e99d）

**説明**: 閉じ括弧 `)` に空白なしで `>|` または `>&` が続くとき、リダイレクト演算子として読み、リダイレクト先を書き込み先に加える（`|` を文の区切りとして扱わない）。リダイレクト先の前の空白の有無を問わない。`>&` の後ろが数字または `-` のときは fd の複製・クローズであり、パスとして扱わない。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `(echo x)>\|~/.claude/settings.json` | ask |
| `(echo x)>&~/.claude/settings.json` | ask |
| `(:)>& ~/.claude/projects/a/b.jsonl` | deny |
| `(echo x)>&2` | allow |

#### FR8: tar の展開モード判定で長いオプションの省略形と TAR_OPTIONS を扱う（2300ecaf383a620e）

**説明**:

1. `--` の後ろが `extract` または `get` の先頭からの部分文字列である長いオプション（`--ext`、`--extr`、`--ge` など。`=` 付きでないもの）を展開モードとして扱う。他の長いオプションとの間で一意でない前方一致も、展開モードとして扱う（安全側）。
2. `-C` の値を取る長いオプション `--directory` も、一意な前方一致の省略形（`--dir=...`、`--dir ...` など）を同じく扱う。
3. 同じコマンド文字列の中で TAR_OPTIONS を代入している場合（文頭の `VAR=value`、env の引数、export / declare など）、その後の tar 文はモードと `--remove-files` の有無を不明として扱い、`-C` / `--directory` の値と `-f` / `--file` の値を書き込み先に加える。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `tar --extr -f /tmp/a.tar -C ~/.claude/hooks` | ask |
| `tar --ext -C ~/.claude/hooks -f a.tar` | ask |
| `TAR_OPTIONS=--extract tar -f /tmp/a.tar -C ~/.claude/hooks` | ask |
| 既存の tar の allow ケース | allow のまま |

#### FR9: tar の `--remove-files` と、作成系モードの `-f` の出力先を書き込み先にする（c85ea01ded12085f）

**説明**:

1. `--remove-files`（一意な前方一致の省略形を含む）を含む tar 文では、`-C` / `--directory` の値と、対象引数（相対パスは直前の `-C` の値に連結したもの）を書き込み先に加える。
2. 作成（`c` / `--create`）・追記（`r` / `--append`）・更新（`u` / `--update`）モードでは、`-f` / `--file` の値（短いオプションのクラスタ、別トークン、`--file=`、ダッシュ無しの従来形を含む）を書き込み先に加える。モード判定の長いオプションは FR8 と同じく前方一致の省略形を受け付ける。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `tar --remove-files -cf /tmp/backup.tar -C ~/.claude/hooks .` | ask |
| `tar -cf /dev/null -C ~/.claude/hooks --remove-files destructive-guard.py` | ask |
| `tar -cf ~/.claude/settings.json --files-from /dev/null` | ask |
| `tar -cf /tmp/backup.tar -C ~/.claude/skills .` | allow のまま |
| `tar --create -f /tmp/b.tar -C ~/.claude/skills .` | allow のまま |
| `tar -cf - -C ~/.claude/skills . \| tar -xf - -C /tmp/copy` | allow のまま |

上に挙げたもの以外の既存の tar の allow ケースも allow のままとする。

#### FR10: eval 本文の再走査で数値の引数を fd と誤読しない（41774f12f61e3cdc、medium）

**説明**: eval 本文の抽出で、語とリダイレクトを連結してから再分離せず、別々に渡す。

**期待する判定**（それぞれ eval とリダイレクトを外した形と同じ判定）:

| コマンド | 判定 |
|----------|------|
| `eval >/dev/null rm -rf 123` | deny |
| `eval >/dev/null cp ~/.claude/projects/a/b.jsonl 123` | allow |

#### FR11: 代替整形で、引数位置の fi / done を取り除かない（4d221c0832b2d238、medium）

**説明**: 字句解析に失敗したときの代替整形（`_shape_fallback()`）は、先頭で if / for / while / until / select を取り除いたときに限り、末尾の fi / done を取り除く。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `rm -rf done` の次の行に引用の閉じていない `echo "oops` が続くコマンド | deny |
| `rm -rf fi` の次の行に引用の閉じていない `echo "oops` が続くコマンド | deny |

#### FR12: 代替整形で、ラッパーの後ろの囲み構文も取り除く（c632163a87554a4c、medium）

**説明**: 代替整形でも、ラッパーの除去と囲み構文の除去を、どちらも進まなくなるまで交互に繰り返す。

**期待する判定**:

| コマンド | 判定 |
|----------|------|
| `time ( rm -rf $HOME/x )` の次の行に引用の閉じていない `echo "oops` が続くコマンド | deny |

#### FR13: 前 feature の文書で cp / ln の区分をそろえる（8b3d2874bd08ba47、medium）

**説明**: `feature-docs/destructive-guard-write-target-scoping/SPEC.md` の図（74〜77 行）と、`feature-docs/destructive-guard-write-target-scoping/REQUIREMENTS.md` のリスク表（355 行）と用語集（410 行）で、cp / ln の宛先を (c) に置き、(d) をコマンド固有の宛先（rsync / git clone / tar `-C`（extract モードのみ）/ unzip `-d` / curl `-o` / wget `-O`）だけにそろえ、FR2（SPEC.md 43 行、REQUIREMENTS.md 169〜170 行）と一致させる。

#### FR14: 各 stable_id の再現コマンドをケース表で固定する

**説明**: `em-workflow/hooks/tests/destructive-guard-cases.json` に、FR1〜FR12 の各 stable_id の再現コマンドと期待する判定のケースを追加する。

**ビジネスルール**:
- ラベルに stable_id を含める。
- round 2 で修正済みだがケースが未追加の次の 2 件のケースも追加する。
    - b6b2b64d62e8983b（いずれも deny）
        - `case x in x) echo ";&"; rm -rf $HOME/important;; esac`
        - `case x in x) printf '';;''; rm -rf $HOME/x;; esac`
        - `case x in a) echo \;\;; rm -rf $HOME/x;; esac`
    - bb8b2d875885e255（いずれも deny）
        - `case=1; ((case)); rm -rf $HOME/x`
        - `case=1; ((case)); git push --force origin main`
- 再帰削除と他の check を組み合わせたケースには `rule` を付ける。
- ケースにマシン固有のパスやホームディレクトリの絶対パスを書かない（`$HOME/...` や `~/.claude/...` を使う）。
- ケースは修正より先に追加し、base での判定（red / green）を記録する。

## 5. 非機能要件

### 5.1 パフォーマンス要件

- NFR3 処理時間: 追加・既存のどのケースも、ランナーの制限時間（1 評価 10 秒）を超えない。

### 5.2 セキュリティ要件

- 4 章の各 FR の期待する判定に従う。

### 5.3 可用性要件

該当なし。

### 5.4 保守性要件

- NFR1 既存ケースの維持: 既存の deny / ask ケースを削除せず、既存ケースの期待値を変えない。`python3 em-workflow/hooks/tests/run-destructive-guard.py` が全件緑になる。
- NFR2 判定ロジック変更時の確認（.claude/rules/hook-tests.md）: 計画の段階で、受け手・後続の文・予約語の直後など読み取り経路ごとにケースを列挙する。実装後、base コミットのフックと現行のフックに同じ入力を流し、判定が変わったものを全件確かめる。
- NFR5 リポジトリのテスト: `python3 -m unittest discover -s tests` が緑のまま（test-docs の記録チェックを含む）。

### 5.5 互換性要件

- NFR4 依存とバージョン: Python 標準ライブラリだけを使う。em-workflow の version は変更しない（main への push で Actions が patch を上げる）。

## 6. UI/UX要件

該当なし。

## 7. データ要件

該当なし。

## 8. 外部連携

該当なし。

## 9. 制約条件

### 9.1 技術的制約

- Python 標準ライブラリだけを使う（NFR4）。
- 既存の deny / ask ケースを削除せず、既存ケースの期待値を変えない（NFR1）。

### 9.2 ビジネス上の制約

- em-workflow の version は変更しない。minor / major も上げない（NFR4、A7）。

### 9.3 スケジュール制約

- ケースは修正より先に追加し、base での判定（red / green）を記録する（FR14）。

### 9.4 宣言された変更集合

このフィーチャー固有のパスは手動で列挙せず、create-plan で `workflow.yaml` の各タスクの `files` から導出する（`references/phases/create-plan-phase.md`）。

**デフォルトメンバー**（SPEC作成者が明示的に除外しない限り、常に宣言に含まれる）:
- `feature-docs/destructive-guard-grouping-deferred-fixes/**`
- `test-docs/destructive-guard-grouping-deferred-fixes/**`

`feature-docs/destructive-guard-grouping-deferred-fixes/**` に含まれるもの: `REQUIREMENTS.md`、`SPEC.md`、`IMPLEMENTATION.md`、`workflow.yaml`、`phase-state/`、`tasks/`、`reviews/roundN.yaml`、`VERIFICATION.md`、`retrospect.yaml`、およびデザインステップが生成するデザイン成果物。生成主体は各フェーズドキュメントおよび `references/phase-state.md` を参照（引用のみ、ルールは再掲しない）。

`test-docs/destructive-guard-grouping-deferred-fixes/**` に含まれるもの: `{T}.tests.yaml`（パス形式: `test-docs/destructive-guard-grouping-deferred-fixes/{T}.tests.yaml`）。生成主体は `implement-phase.md` を参照（引用のみ、ルールは再掲しない）。

**意味論**:
- デフォルトのメンバーは、SPEC作成者が明示的に除外しない限り宣言に含まれる。除外は意図的な絞り込みであり、記載漏れによる省略ではない。
- この宣言はスーパーセット（superset）の主張であり、実際の変更集合は宣言に含まれる（CONTAINED IN）必要がある。実際には生成されないパスが宣言されていても違反にはならない。implementタスクを1つも生成しないフィーチャーは `test-docs/{feature}/` ディレクトリを生成しないが、宣言された `test-docs/{feature}/**` は依然として正しい。

## 10. 想定される課題とリスク

### 10.1 技術的課題

| 課題 | 影響度 | 対応策 |
|------|--------|--------|
| base_revision の時点で各再現がまだ起きるかは確かめていない。2424f565d83939e8 と c0f203e8f68badee は既に解消している可能性がある（A1） | — | その場合もケースは追加し、base での red / green を記録する |

### 10.2 ビジネスリスク

該当なし。

## 11. 成功基準

### 11.1 受け入れ基準

- [ ] AC-1（FR1）: `\case x in || rm -rf $HOME/important`、`'time' case x in || rm -rf $HOME/x`、`command ! case x in || rm -rf $HOME/important`、`\case x in a || rm -rf $HOME/x` が deny を返す
- [ ] AC-2（FR2）: `case x in 'esac'|x) rm -rf $HOME/important;; esac` と、最初の選択肢を `"esac"` / `\esac` にした形が deny を返す
- [ ] AC-3（FR3）: `(</dev/null rm -rf $HOME/important)`、`(>/dev/null rm -rf $HOME/x)`、`(</dev/null git reset --hard HEAD~1)` が deny、`(>/dev/null cp /tmp/x ~/.claude/settings.json)` が ask、`case=1; ((case)); rm -rf $HOME/x` と `case=1; ((case)); git push --force origin main` が deny を返す
- [ ] AC-4（FR4）: `f ( ) { rm -rf $HOME/important; }; f`、`f() ( rm -rf $HOME/x ); f`、`x ( ) ( rm -rf $HOME/x )` が deny、`echo '()' { rm -rf $HOME/x` が allow を返す
- [ ] AC-5（FR5）: `clean-up() { rm -rf $HOME/x; }; clean-up`、`function clean-up { rm -rf $HOME/x; }; clean-up`、`function clean-up() { rm -rf $HOME/x; }; clean-up` が deny を返す
- [ ] AC-6（FR6）: `(bash -c 'rm -rf $HOME/x' 2$(printf '')>/dev/null)` が deny を返す
- [ ] AC-7（FR7）: `(echo x)>|~/.claude/settings.json` と `(echo x)>&~/.claude/settings.json` が ask、`(:)>& ~/.claude/projects/a/b.jsonl` が deny、`(echo x)>&2` が allow を返す
- [ ] AC-8（FR8）: `tar --extr -f /tmp/a.tar -C ~/.claude/hooks`、`tar --ext -C ~/.claude/hooks -f a.tar`、`TAR_OPTIONS=--extract tar -f /tmp/a.tar -C ~/.claude/hooks` が ask を返し、既存の tar allow ケースが allow のまま
- [ ] AC-9（FR9）: `tar --remove-files -cf /tmp/backup.tar -C ~/.claude/hooks .`、`tar -cf /dev/null -C ~/.claude/hooks --remove-files destructive-guard.py`、`tar -cf ~/.claude/settings.json --files-from /dev/null` が ask を返し、既存の tar allow ケースが allow のまま
- [ ] AC-10（FR10）: `eval >/dev/null rm -rf 123` が deny、`eval >/dev/null cp ~/.claude/projects/a/b.jsonl 123` が allow を返す
- [ ] AC-11（FR11）: `rm -rf done` / `rm -rf fi` の次の行に `echo "oops` が続くコマンドが deny を返す
- [ ] AC-12（FR12）: `time ( rm -rf $HOME/x )` の次の行に `echo "oops` が続くコマンドが deny を返す
- [ ] AC-13（FR13）: 前 feature の SPEC.md の図、REQUIREMENTS.md のリスク表と用語集で、cp / ln が (c)、(d) がコマンド固有の宛先だけになっており、FR2 の記述と一致する
- [ ] AC-14（FR14）: ケース表に FR1〜FR12 の各 stable_id と b6b2b64d62e8983b / bb8b2d875885e255 のケースがあり、ラベルに stable_id を含む
- [ ] AC-15（NFR1, NFR3, NFR5）: `python3 em-workflow/hooks/tests/run-destructive-guard.py` と `python3 -m unittest discover -s tests` が緑で、既存の deny / ask ケースの削除や期待値の変更がない
- [ ] AC-16（NFR2）: base コミットのフックと現行のフックで判定が変わった入力が全件列挙され、意図した変化であることが確かめられている

### 11.2 KPI

該当なし。

## 12. テストシナリオ

### 12.1 テスト観点

- [ ] TS-1（FR1, FR14）: 引数位置・エスケープ・引用された time の後の case と、パターン中の `||` を含む 4 形を deny 期待で追加する。`\rm -rf $HOME/x` など既存のエスケープ形の判定が変わらないことを既存ケースで確かめる
- [ ] TS-2（FR2, FR14）: 最初の選択肢に引用・エスケープされた esac を置いた形を deny 期待で追加する。既存の `case x in a|'esac'|x) ...` と `case x in esac`（項目なし）の判定は維持する
- [ ] TS-3（FR3, FR14）: `(<` / `(>` 融合形 4 件と `((case))` 2 件を追加する。`f() ((1<<2))` などの既存の算術式・関数定義のケースは緑のまま
- [ ] TS-4（FR4, FR5, FR14）: 括弧の書き方（`()`、`( )`、`(` `)`）、本体の種類（`{`、`(`）、ハイフンを含む名前（NAME() / function NAME の両形式）の deny ケースと、`echo '()' { rm -rf $HOME/x` の allow ケースを追加する
- [ ] TS-5（FR6, FR14）: 並行列の語数不一致を起こす `2$(printf '')>/dev/null` 付きのサブシェル形を deny 期待で追加する
- [ ] TS-6（FR7, FR14）: `)>|` / `)>&` の空白あり・なしの形を ask / deny 期待で、`(echo x)>&2` を allow 期待で追加する
- [ ] TS-7（FR8, FR9, FR14）: tar の省略形・TAR_OPTIONS・--remove-files・作成モードの -f 出力先のケースを ask 期待で追加し、既存の tar allow ケース（作成・一覧・パイプライン）が allow のままであることを確かめる
- [ ] TS-8（FR10, FR11, FR12, FR14）: eval 本文の数値引数 2 形（deny / allow）と、引用の閉じていない次の行を伴う代替整形 2 形（deny）を追加する
- [ ] TS-9（FR14）: b6b2b64d62e8983b の引用・エスケープされた `;;` / `;&` 3 形を deny 期待で追加する
- [ ] TS-10（NFR1, NFR2, NFR3, NFR5）: ランナーと unittest を実行して全件緑を確かめ、base コミットのフックと現行のフックに同じ入力を流して判定の変化を全件確かめる

## 13. 用語定義

| 用語 | 定義 |
|------|------|
| stable_id | レビュー指摘の識別子（例: `1dae9f6060349c0c`） |
| allow / ask / deny | destructive-guard が返す判定 |
| self-modification | 自己設定への書き込みに対する判定の理由。判定は ask |
| transcript-write | transcript への書き込みに対する判定の理由。判定は deny |
| 書き込み先 | self-modification / transcript-write の照合対象 |
| 代替整形 | 字句解析に失敗したときの整形（`_shape_fallback()`） |
| 融合トークン | `(` に空白なしでリダイレクト演算子が続くトークン（`(<`、`(>` など） |
| base | このフィーチャーの変更を入れる前のコミット |

## 14. 確認事項

### 14.1 確認済み事項

- [x] A1: この分析ではフックを実行していないため、base_revision の時点で各再現がまだ起きるかは確かめていない。round 2 以降にフックは大きく変わっており（ケース表は 401 件から 1770 件、`_split_fused_closer_redirects()` は `((` と `()` を除いて `(` に続く融合トークンを既に分割し、`_shape_leading()` の pattern_first は引用された esac で閉じない判定を既に持つ）、2424f565d83939e8 と c0f203e8f68badee は既に解消している可能性がある。その場合もケースは追加し、base での red / green を記録する。
- [x] A2: 期待する判定は、同じコマンドを単体・通常の形で書いたときの判定とする。既存の規則に従い、自己設定への書き込みは ask（self-modification）、transcript への書き込みは deny（transcript-write）、rm の再帰削除と git reset --hard は deny とする。
- [x] A3: medium 4 件（41774f12f61e3cdc、4d221c0832b2d238、c632163a87554a4c、8b3d2874bd08ba47）を範囲に含める。前の 3 件は同じ整形・本文抽出の経路にあり、最後の 1 件は前 feature の文書の修正として扱う。
- [x] A4: tar の `--remove-files` は書き込み先（self-modification / transcript-write の照合対象）として扱い、rm の再帰削除と同じ deny にはしない。保護対象外のパスを `--remove-files` で消す形は allow のまま（報告例が無い）。
- [x] A5: 範囲外: tar 以外のコマンド（wget / curl / unzip など）の長いオプションの省略形、コマンド文字列の外で既に設定されている TAR_OPTIONS。いずれも報告された再現が無い。
- [x] A6: エスケープされた語を予約語として扱わない情報を既存の `.quoted` に含めるか、別の属性にするかは SPEC で決める。どちらでも既存ケースの判定を変えない。
- [x] A7: この feature は不具合修正であり、em-workflow の version の minor / major は上げない。

### 14.2 未確認・保留事項

なし。

## 15. 参考資料

- レビュー記録: `feature-docs/destructive-guard-grouping-spec-drift/reviews/round2.yaml`
- フックのテストの規則: `.claude/rules/hook-tests.md`
