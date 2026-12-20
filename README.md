# Tkn Action Note — 作業の決定と現在地をMarkdownに記録するCLIとSkill

`tkn-action-note` は、作業ごとに1つのActionノートを作り、現在地の検索や決定の追記を行うCLIです。
Actionは先頭にYAMLの項目（Frontmatter）を持つMarkdownです。Claude Code・Codex・GitHub Copilot・Antigravityなどで同じファイルを読み書きでき、会話を切り替えても、手元に決定と根拠が残ります。

例えば、`show` の出力から、次に動く人と作業を確認できます（抜粋）。

```text
status=InProgress
nextBy=ai
nextStep=手順を試す
```

初めて使うときは「使い方」を順に進めてください。詳しい条件は[コマンド一覧](#コマンド一覧)、変更点は[CHANGELOG](CHANGELOG.md)から確認できます。
AIエージェント用の[Skillだけを使う](#skillだけを使う)こともできます。

## 使い方

### インストールする

Python 3.11以上とuvを使います。Windowsを主な対象としています。ターミナルで、このリポジトリを取得したフォルダに移り、次を実行します。

```shell
uv tool install .
```

別の作業フォルダからも、次のコマンドでバージョンと使い方を確認できます。
`tkn-action-note 0.6.0` と表示されれば、この版を使えます。

```shell
tkn-action-note --version
tkn-action-note --help
```

### 置き場所を決める

`config init`・`log`・`set` は実行すると書き込みます。`--dry-run` を付ければ差分だけ確認できます。
**`new` でノートを作るときは `--write` が必要です。** `--report` を指定した場合、レポートは `--write` がなくても保存します。`--dry-run` があればどちらも書きません。

```shell
tkn-action-note config init
```

表示された `path` のファイルを開き、`actions_dir` に置き場所を書きます。
次は設定ファイル全体の例です。ホームフォルダの下の `actions` を使い、年ごとに分けます。

```yaml
schema_version: "1.4.0"
actions_dir: ~/actions
folder_pattern: "yyyy"
```

```shell
tkn-action-note where
```

`actions_dir` の絶対パスと `folder_pattern=yyyy` を確かめます。ここではまだActionのフォルダを作りません。

### 最初のノートを作る

作業フォルダに次の内容で `meta.json` をUTF-8で保存します。`generator` は作成者に合わせてください。

```json
{
  "generator": "Example",
  "status": "InProgress",
  "repositories": ["example-repo"],
  "nextBy": "ai",
  "nextStep": "手順を試す"
}
```

まず作成先と本文を確認し、次に同じ引数に `--write` を付けます。

```shell
tkn-action-note new --meta meta.json --title "手順を確認する" --dry-run
tkn-action-note new --meta meta.json --title "手順を確認する" --write
tkn-action-note find --repo example-repo --open
```

`written=true` と表示され、`~/actions/<作成した年>/<作成日8桁> 手順を確認する.md` が一覧に出れば成功です。
本文には[ひな形](skills/create-action-note/templates/body.md)の案内文が残ります。不要な案内文を消し、必要な項目を書いてください。

### 作業を再開して記録する

以下の例の `"<パス>"` は一覧の `path` に置き換えます。実際に確認した結果と、その根拠を記録し、次の作業を更新します。

```shell
tkn-action-note show "<パス>"
tkn-action-note log "<パス>" --kind CHECKED --actor Example --text "手順どおりに実行できた" --basis "試験記録 123"
tkn-action-note set "<パス>" --next-by user --next-step "公開の可否を決める"
tkn-action-note show "<パス>" --log-lines 1
```

最後に `nextBy=user` と、最新の `log[0].line` を確認します。
終了時は[状態を変える](#状態を変える)手順で、終了日と現在地を一緒に更新できます。

## コマンド一覧

| 目的 | コマンド | ファイルへの変更 |
| --- | --- | --- |
| [設定を作る](#設定を作る) | `config init` | ユーザー設定を新規作成 |
| [設定元を調べる](#設定元を調べる) | `config list` | なし |
| [置き場所を確認する](#設定元を調べる) | `where` | なし |
| [Actionを作る](#actionを作る) | `new --meta … --title …` | `--write` で作成。`--report` で別途保存 |
| [候補を探す](#候補を探す) | `find` | なし |
| [現在地を読む](#現在地を読む) | `show <ノート>` | なし |
| [記録を足す](#記録を足す) | `log <ノート>` | 記録を1行追加 |
| [状態を変える](#状態を変える) | `set <ノート>` | 状態や次の作業を更新し、必要な場合は記録も追加 |

### 共通の出力と安全条件

- 標準出力はUTF-8の `項目=値` の一覧です。本文と差分は複数行で表示します。自動処理には `--json` を指定します。成功・失敗とも結果は1つのJSONオブジェクトです。
- JSONではノートの項目にFrontmatterの名前（`nextBy`・`noteId` など）、設定にYAMLの名前（`actions_dir` など）を使います。未設定は `null`、件数は整数、`written` などは真偽値です。
- 終了コードは成功が0、停止が2です。停止理由は `errors` の文字列配列に入ります。ログは標準エラーに出ます。`-q` / `--quiet` はエラーのみ、`-v` / `--verbose` は診断も表示します。併用はできません。
- `--dry-run` は入力を読み、メモリー上で差分（`diff`）を計算します。設定・ノート・フォルダ・レポートを作成、更新しません。時刻や新規UUIDは実行ごとに決まります。
- CLIはファイルに直接アクセスし、外部APIや生成AIの呼び出し、認証、課金を行いません。同期フォルダやネットワーク上のファイルでは、OSや同期サービスが通信する場合があります。データベース、状態ファイル、検索キャッシュは持ちません。

## 設定

### 設定を作る

```shell
tkn-action-note config init --dry-run
tkn-action-note config init
```

[見本](src/tkn_action_note/resources/config.example.yaml)を `~/.tkn/action_note/config.yaml` に作り、絶対パスを表示します。見本と同じなら `unchanged`、内容が違えば終了コード2で止まり、どちらも上書きしません。`--config`・`--dir` は使えません。

### 設定元を調べる

```shell
tkn-action-note config list --json
tkn-action-note where --dir ./actions
tkn-action-note where --config ./other.yaml
```

最後の例では別途用意した `other.yaml` を重ねます。次の順で、後に指定した項目が優先されます。

1. CLIの既定値
2. ユーザーの `~/.tkn/action_note/config.yaml`
3. 実行したフォルダの `./.tkn/action_note/config.yaml`
4. `--config <ファイル>`
5. 今回だけの `--dir <フォルダ>`（作成スクリプトと共通の引数で、`actions_dir` に対応）

ホームで実行すると2と3はユーザー設定として1回だけ読みます。2と3はファイルがなければ省きます。4が見つからないときや、どれかのファイルに未知・重複した項目、不正な型や版があるときは止まります。
各ファイルを個別に検証し、指定のない項目を下位から引き継ぎます。

| 項目 | 既定値と効果 |
| --- | --- |
| `schema_version` | ファイルごとに必須。引用符付きの `"1.4.0"`。前の `1.0.x`〜`1.3.x` の設定もそのまま読め、足りない項目は既定値になります。`1.4.x` の新しいパッチ版も読めます。移行や自動書き換えは行いません |
| `actions_dir` | 未設定。空欄・`null` で解除できます。空文字は不可。`~` はホーム、相対パスは実行したフォルダが基準です。Windowsの例は `'C:\path\to\actions'` です |
| `file_name_prefix` | `"yyyyMMdd "`。`new` が作るファイル名の、題の前の部分です。下の日付の形で書きます。空欄・`null` は既定値に戻します。`new --file-name-prefix` で、その回だけ変えられます |
| `folder_pattern` | 未設定（置き場所の直下）。`new` が、置き場所の下に作るフォルダです。`/` で区切り、下の日付の形で書きます（`"yyyy"` は `2026/`、`"yyyy/MM"` は `2026/12/`）。検索範囲には影響しません |
| `year_folders` | `false`。前の形で、`true` は `folder_pattern: "yyyy"` と同じです。`folder_pattern` があれば、そちらを使います |

| `language` | 未設定。Actionに書く文章の言語の符号です（`ja`・`en`・`pt-BR` など）。CLIは値を変えずに `where`・`config list` に出すだけで、AIエージェントがSkillの手順で読み、その言語で書きます。置き場所の指示書が言語を決めていれば、そちらが先です。未設定なら、会話の言語で書きます。`places` の中にも書けます。CLIが書く行（`log` の「根拠:」、`set` が足す記録の行）と、同梱のひな形の案内文は、今は日本語です |
| `body_template` | 未設定（同梱のひな形）。`new` が `--body` のないときに使う、本文のひな形のファイルです。`~` はホーム、相対パスは実行したフォルダが基準です。ファイルがなければ、作るときに止まります |
| `frontmatter` | 未設定。`extra_fields`（足す項目）と `omit_fields`（外す項目）を書きます。下の「Frontmatterの項目を足す・外す」を見てください |
| `places` | 未設定。名前を付けた置き場所の一覧です。名前は英数字・`_`・`-`。それぞれに `actions_dir`・`file_name_prefix`・`folder_pattern`・`year_folders`・`body_template`・`frontmatter` を書けます。書かなかった項目は、最上位の値を使います |
| `default_place` | 未設定。`--place` を省いたときに使う置き場所の名前です。未設定なら、最上位の値をそのまま使います |

置き場所を複数持つ（`places`）：

```yaml
schema_version: "1.2.0"
folder_pattern: "yyyy"          # どの置き場所にも使う既定
default_place: notes
places:
  notes:
    actions_dir: ~/notes/actions
  project-x:
    actions_dir: 'C:\path\to\project-x\actions'
    file_name_prefix: "yyyyMMddTHHmmssZ_"
    folder_pattern:              # 空欄で、この置き場所だけ直下に置く
```

- `--place <名前>` は、どのコマンドにも付けられます（`config init` を除く）。省くと `default_place` を使います。
- 名前が `places` にないときは、別の置き場所で実行せずに止まり、使える名前と、読み込んだ設定のパスを示します。
- `find --all-places` は、設定にあるすべての置き場所（名前のない最上位の `actions_dir` も）を探し、各行に、置き場所の名前 `place`（最上位は `null`）と、見つけたフォルダ `root` を付けます。2つの置き場所から同じファイルに届くときは、1回だけ出します。フォルダがまだない置き場所や、`actions_dir` を書いていない置き場所は、`unsearched` に理由と一緒に出し、ほかの置き場所の結果はそのまま返します。`--dir`・`--place` とは一緒に使えません。
- 設定ファイルを重ねるとき、`places` は名前ごとに、1つの置き場所の中は項目ごとに重なります。違う名前は別の置き場所として残ります。作業フォルダの `./.tkn/action_note/config.yaml` に、`schema_version: "1.2.0"` と `default_place: project-x` の2行を書けば、そのフォルダでは `project-x` が既定になります。
- `--dir` は、選んだ置き場所の `actions_dir` だけを、その回だけ置き換えます（ファイル名の形は、選んだ置き場所のものを使います）。
- `show`・`log`・`set` を `--note-id` だけで呼ぶと、選んだ置き場所の中を探します。別の置き場所のノートは、`--place` を付けるか、パスで指定します。

Frontmatterの項目を足す・外す（`frontmatter`）：

```yaml
schema_version: "1.3.0"
actions_dir: ~/actions
body_template: ~/.tkn/action_note/body.md
frontmatter:
  omit_fields: [priority, dueDate]
  extra_fields:
    - name: customer        # 英数字と _
      type: string          # string（1行の文字列）か list（文字列の一覧）
      after: description    # どの項目の後に置くか。省くと generator の前
    - name: reviewers
      type: list
```

| 層 | 項目 | 設定でできること |
| --- | --- | --- |
| 核 | `type`・`schemaVersion`・`title`・`status`・`nextBy`・`nextStep`・`completed`・`repositories`・`generator`・`reviewStatus`・`created`・`updated`・`noteId` | なし。コマンドが読み書きするので、外せません |
| 標準 | `description`・`tags`・`priority`・`started`・`dueDate`・`actions` | `omit_fields` で外せます |
| 独自 | `extra_fields` に書いた項目 | 足して、置く場所を決められます |

- 足した項目は、`new` の `--meta` のJSONに書けます。外した項目を書くと、作らずに止まります。値のない項目は、今までどおりキーだけ（一覧は `[]`）を書きます。
- 項目の並びは、`config list`・`where` の `frontmatter.fields` で確かめられます。
- `extra_fields` と `omit_fields` は、それぞれ一覧ごと置き換わります（上位の設定で書くと、下位の一覧は使われません）。置き場所（`places`）の中にも書け、書かなかったほうは最上位の値を使います。空欄にすると、その置き場所では「足さない」「外さない」になります。
- その回だけ変えるときは、`new --extra-field NAME:TYPE[:AFTER]`・`--omit-field NAME`・`--body-template <ファイル>` を使います（設定の一覧を置き換えます）。設定が足す・外す項目を使わず、既定の項目で作るときは、`new --standard-fields` を付けます。
- 足した項目は、`after` に書いた項目のすぐ後ろに置きます。同じ項目の後ろに複数を足すと、書いた順に並びます。足した項目の後ろに、さらに別の項目を足すこともできます（その項目は、後ろに足した項目と一緒に動きます）。
- 既にあるActionは、設定を変えても変わりません。`find`・`show`・`log`・`set` は、どの項目を持つノートも扱い、知らない項目はそのまま残します。
- 版0.4.0までの既定にあった `activities`・`projects`・`objectives`・`roles`（作者のノートの体系に由来する項目）は、版0.5.0で既定から外しました。使う置き場所では、`extra_fields` に、`activities`（`type: list`、`after: completed`）、`projects`（`after: activities`）、`objectives`（`after: actions`）、`roles`（`after: objectives`）の順に書くと、前と同じ並びになります。

日付の形（`file_name_prefix` と `folder_pattern`）：

| 書き方 | 入るもの（作った日時が 2026-12-09 08:05:06、時差 +09:00 のとき） |
| --- | --- |
| `yyyy`・`MM`・`dd` | `2026`・`12`・`09` |
| `HH`・`mm`・`ss` | `08`・`05`・`06` |
| `Z` | `+0900`（時差） |
| `T`、英字のほかの文字（空白、`_`、`-` など） | そのまま |
| `'...'`（一重引用符で囲んだ文字） | 中の文字をそのまま（英字を入れるとき） |

例：`"yyyyMMdd "` は `20261209 <題>.md`、`"yyyyMMddTHHmmssZ_"` は `20261209T080506+0900_<題>.md`、`"yyyy-MM-dd_"` は `2026-12-09_<題>.md` になります。
上の表にない英字を引用符なしで書くと、設定の読み込みで止まります。日時は `created`（`--created`。既定は現在）の値で、時差もその値のものです。
既にあるActionのファイル名とフォルダは、設定を変えても変わりません（`find`・`show`・`log`・`set` は、どの名前・どのフォルダのノートも扱います）。

`config list` と `where` は解決値と決定元の `sources`、読み込んだファイルと各版の `loaded`、実効版の `schema_version`、ユーザー設定先の `user_config` を表示します。
`where` は置き場所が未設定なら直し方を示して停止します。フォルダの存在は検索時に確認します。

## ノートの操作

### Actionを作る

```shell
tkn-action-note new --dir ./actions --meta meta.json --title "説明を書く" --created 2026-12-09T08:00:00+09:00 --write --report result.json --json
```

`--dir` を渡すと `folder_pattern`・`year_folders` にかかわらずその直下に作ります。省くと設定を使い、フォルダとファイル名の日付は `--created`（既定は現在）から決めます。作成時に足りないフォルダを作ります。
`--body <ファイル>` でFrontmatterと先頭のタイトル見出しを含まない本文を指定できます。メタデータ、ファイル名、日時の制約は[Skillの「新しく作る」](skills/create-action-note/SKILL.md#新しく作る)と共通です。

`--json` で既存スクリプトと同じ `written`・`path`・`title`・`created`・`noteId`・`folderExists`・`bodyFromTemplate` を返します。作成予定の本文は `content` に入ります。明示的な `--dry-run` では差分と、レポート指定時の `reportDiff` も出ます。
ノートもレポートも既存ファイルを上書きしません。レポートの書き込みだけに失敗すると終了コード2でも `written=true` になります。再実行前にノートを確認してください。

### 候補を探す

```shell
tkn-action-note find --repo example-repo --status Waiting --status InProgress --next-by user --json
tkn-action-note find --open --text 手順
```

置き場所とその下の `.md` を検索します。`--repo` は `repositories` の要素と一致したものを先に、次に `title` に含むものを返します。各群ではフォルダごとにファイル名順で、直下からサブフォルダへ進みます。
`--text` は題か説明の部分一致です。どちらも英字の大小を区別しません。複数の `--status` はいずれかに一致、他の条件はすべてに一致するものを残します。`--open` は終了済みを除きます。`--note-id <UUID>` も使えます。

`count` は該当件数、`notes` は `path`・`title`・`status`・`nextBy`・`nextStep`・`updated`・`noteId`・`repositories` の一覧です。
読めないファイルや `type` が `action` 以外のファイルは `skipped` にパスと理由を残し、検索を続けます。0件や読み飛ばしがある場合も検索自体が完了すれば終了コードは0です。

### 現在地を読む

```shell
tkn-action-note show "<パス>" --log-lines 5
tkn-action-note show --note-id 12345678-1234-4234-8234-123456789abc --json
```

`show`・`log`・`set` はパス、`--note-id`、または両方を受け取ります。UUIDは `find` の値に置き換えます。既存のパスだけなら置き場所の設定は不要です。
指定したパスにファイルがなければ、併せて渡したIDで探し直し、1件に決まったファイルを読み直します。探し直すIDがない場合、該当が0件か複数件の場合、既存のパスとIDが一致しない場合は書きません。古いActionにIDがない場合は `find` でパスを確認します。

`show` は一覧の項目に加えて、判断待ちの未チェックとチェック済み（`decisions.unchecked`・`decisions.checked`）、他の未チェック作業（`tasks`）、最近の記録（`log` の `date` と `line`、既定5件、0で省略）を表示します。
差分案のブロックは `hasProposal` で存在を示し、引用やコードフェンス内の候補は現在地に含めません。

### 記録を足す

```shell
tkn-action-note log "<パス>" --kind DECIDED --actor user --text "公開を延期する" --basis "会話 123" --date 2026-12-09 --dry-run
```

`--dry-run` を外すと、`Log` の該当日（既定はローカルの今日）の末尾に1行足します。日付の見出しがなければ日付順に入れます。`Log` がなければ本文の最後に作ります。以前の記録は移動しません。
`--kind` は `DECIDED`・`DONE`・`CHECKED` です。本人の決定を表す `DECIDED` の主体は `user` または `user, via <処理名>` に限ります。結論・主体・根拠は各1行です。毎回追記するため、再試行前に `show` で重複を確認してください。

### 状態を変える

```shell
tkn-action-note set "<パス>" --next-by= --next-step=
tkn-action-note set "<パス>" --status Completed --completed 2026-12-10 --actor Example --basis "試験記録 124" --dry-run
```

`--next-by` は `user`・`ai`、`--next-step` は1行です。空を渡すと解除します。この2項目だけなら記録を足しません。値が同じなら `unchanged` で終了します。
`--status` を変更する場合は、同時に追加する `DONE` のために `--actor` と `--basis` を指定します。変更した項目と前後の値は自動で記録します。

- 未終了の状態は `NotStarted`・`Waiting`・`InProgress`・`OnHold` です。開始日は推測しません。
- `Completed`・`Done`・`Closed` にすると次の作業を解除します。終了した状態で次の作業を指定すると止まります。
- 終了時には既存の `completed` を優先し、未設定なら `--completed` の日付か時差付き日時、省略時は現在日時を入れます。未終了に戻すと `completed` を解除します。

### 書き込みの保護と制限

`log` と `set` は変更時に `updated` を更新し、`reviewStatus` を `unreviewed` にします。`draft` は維持します。`record` には追加する行、`written` には書き込みの有無が入ります。

他の編集ツールによる書式を残すため、YAMLは項目の位置と値を読むために使い、対象の行だけを差し替えます。UTF-8のBOM、LF・CRLF、末尾改行の有無を保ちます。対象が複数行にまたがるなど、変更位置が曖昧な場合は止まります。
同じフォルダで一時ファイルを完成させ、元の内容を再照合した直後に置き換えます。競合で止まったら、最新のノートを読み直し、差分を確認してください。エディターをロックする機能はありません。

Gitの履歴や未コミットの変更の確認、判断待ちの削除、本人がその場にいない処理での差分案の作成はCLIの対象外です。AIの編集範囲と根拠の書き方は[記録の決まり](skills/create-action-note/references/records.md)に従います。

## Skillだけを使う

`skills/create-action-note/` をエージェントのSkillの置き場所に写します。直下の `README.md` は配布不要です。同じフォルダの `LICENSE`（MIT）は、一緒に写してください。CLIを入れていない環境でも、同梱スクリプトはPython 3.11以上の標準ライブラリだけで動きます。
Skillは、指示書に何も書かなくても動きます。いつActionを探し、いつ記録するか（きっかけ）は、Skillの説明（`description`）と `SKILL.md` の「いつ使うか」にあり、まとまった作業に着手するときと、本人が決めたとき・作業の段階が変わったときに使われます。置き場所は、本人の指示、作業フォルダの指示書、CLIの設定、利用者共通の指示書の順に決め、どれにもなければ本人に尋ねます。

1つの作業フォルダだけで使うときは、そのフォルダの中の、エージェントがSkillを読む場所に写します（Claude Codeは `.claude/skills/`、Codexなどは `.agents/skills/`。場所は、エージェントの文書で確かめてください）。置き場所を毎回尋ねられないようにするには、CLIを入れて、そのフォルダの `./.tkn/action_note/config.yaml` に `actions_dir` を書くか、フォルダの指示書に置き場所を1行書きます。

エージェントは、依頼がSkillの説明に合うと判断したときにSkillを読みます。作業のたびに必ず使わせたいときは、エージェントの指示書に「まとまった作業では、Skill `create-action-note` でActionを探して記録する」と1行書くと、確実になります。

作者の環境では `tkn-agent-harness` の `tools/deploy.py` が各エージェントへ配ります。正本の修正は配り直すまで配布先に反映されません。

## 更新と開発

取得したリポジトリを更新後、直下でCLIを入れ直します。既存ノートの一括移行は不要です。

```shell
uv tool install . --reinstall
tkn-action-note --version
```

### 構成

| パス | 内容 |
| --- | --- |
| [src/tkn_action_note/](src/tkn_action_note/) | CLI、設定、検索、MarkdownとFrontmatterの編集、ファイル操作。YAMLの読み取りにはPyYAMLを使用 |
| [pyproject.toml](pyproject.toml)・[uv.lock](uv.lock) | コマンドの入口、依存関係と開発環境の固定 |
| [skills/create-action-note/](skills/create-action-note/) | Skillの正本。[手順](skills/create-action-note/SKILL.md)、[ノートの形](skills/create-action-note/references/action-format.md)、本文のひな形、単独で動く作成スクリプト |
| [SkillのREADME](skills/create-action-note/README.md) | 生い立ち、決まりの経緯、処理の流れの図、依存するもの |
| [tests/](tests/) | 既存スクリプト、Skillのリンク、単体・CLI・一連の操作のテスト |
| [CHANGELOG.md](CHANGELOG.md) | 変更の記録 |

### テストとビルド

リポジトリの直下で実行します。

```shell
uv sync --locked
uv run python -m unittest discover -s tests
uv run ruff check .
uv build
```

CLIのテストでは一時フォルダ内のホーム、作業フォルダ、架空のActionを使います。`config init` から作成・検索・読み取り・追記・状態更新までを確認します。
`src/tkn_action_note/create_note.py` を直したらSkillの `scripts/create_note.py` にも写します。両者のバイト一致をテストします。本文はSkillの `templates/body.md` を正本とし、ビルド時にwheelの `resources/body.md` に収録します。配布物は `dist/` にできます。

## これから

- CLIを利用できる環境向けに、Skillの手順をCLIと `~/.tkn/action_note/` の設定に合わせます。
- 作者の環境への依存をさらに減らします。SkillのREADMEにある経緯が残っています。
- 現在は非公開です。準備ができたら公開します。

## ライセンス

[MIT License](LICENSE)
