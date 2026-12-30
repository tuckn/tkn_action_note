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

Python 3.11以上とuvを使います。Windowsを主な対象としています。ターミナルで次を実行します。

```shell
uv tool install git+https://github.com/tuckn/tkn_action_note
```

取得したリポジトリから入れるときは、そのフォルダの直下で `uv tool install .` を実行します。

別の作業フォルダからも、次のコマンドでバージョンと使い方を確認できます。
`tkn-action-note 0.10.0` と表示されれば、この版を使えます。

```shell
tkn-action-note --version
tkn-action-note --help
```

### 置き場所を決める

`config init`・`config migrate`・`log`・`set`・`decision`・`task check` は実行すると書き込みます。`--dry-run` を付ければ差分だけ確認できます。
**`new` でノートを作るときは `--write` が必要です。** `--report` を指定した場合、レポートは `--write` がなくても保存します。`--dry-run` があればどちらも書きません。

```shell
tkn-action-note config init
```

表示された `path` のファイルを開き、`places.notes.actions_dir` に置き場所を書きます。
次は設定ファイル全体の例です。ホームフォルダの下の `actions` を使い、年ごとに分けます。

```yaml
schema_version: "2.0.0"
places:
  notes:
    actions_dir: '~/actions'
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
| [設定を移行する](#設定を移行する) | `config migrate` | 1.x の控えを取り、2.0.0 に移行 |
| [設定元を調べる](#設定元を調べる) | `config list` | なし |
| [置き場所を確認する](#設定元を調べる) | `where` | なし |
| [Actionを作る](#actionを作る) | `new --meta … --title …` | `--write` で作成。`--report` で別途保存 |
| [候補を探す](#候補を探す) | `find` | なし |
| [現在地を読む](#現在地を読む) | `show <ノート>` | なし |
| [記録を足す](#記録を足す) | `log <ノート>` | 記録を1行追加 |
| [状態を変える](#状態を変える) | `set <ノート>` | 状態や次の作業を更新し、必要な場合は記録も追加 |
| [判断待ちを足す・決める・取り下げる](#判断待ちを扱う) | `decision add`・`decision resolve`・`decision withdraw` | 項目と次の作業を更新。決めた・取り下げたときは記録も追加 |
| [作業にチェックを付ける](#作業にチェックを付ける) | `task check <ノート>` | チェックと終えた日を付け、記録を追加 |
| [形を検査する](#形を検査する) | `validate <ノート>` | なし |
| [確かめた後の差分を見る](#確かめた後の差分を見る) | `review-diff <ノート>` | なし |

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

[見本](src/tkn_action_note/resources/config.example.yaml)を `~/.tkn/action_note/config.yaml` に作り、絶対パスを表示します。見本と同じなら `unchanged`、内容が違えば終了コード2で止まり、どちらも上書きしません。`--config`・`--dir`・`--place` は使えません。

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
5. 今回だけの `--place`・`--dir` などの引数

作業フォルダはコマンドを実行したフォルダです。親フォルダは探しません。ホームで実行すると2と3は1回だけ読みます。2と3はなければ省きます。通常の読み込みでは4を指定してファイルがなければ止まります。

各ファイルの版・項目名・型を個別に検証し、必要ならメモリー上で移行してから重ねます。未知の項目や重複、不正な型や版があれば、後の設定で上書きできる場合も止まります。`places` は名前ごとに、同じ名前の中は項目ごとに重ねます。別の名前の値は受け継ぎません。

### 置き場所を設定する

最上位には次の3項目だけを書けます。

| 項目 | 既定値と効果 |
| --- | --- |
| `schema_version` | ファイルごとに必須。引用符付きの `"2.0.0"` |
| `default_place` | 未設定。`--place` を省いたときの名前。空欄で指定を解除 |
| `places` | 未設定。英数字・`_`・`-` で付けた名前と、その置き場所の設定の組 |

`places.<名前>` の項目は、重ねた後も指定がなければCLIの既定値を使います。

| 項目 | 既定値と効果 |
| --- | --- |
| `actions_dir` | 未設定。空欄・`null` で解除できます。空文字は不可。`~` はホーム、相対パスは実行したフォルダが基準です。Windowsの例は `'C:\path\to\actions'` です |
| `file_name_prefix` | `"yyyyMMdd "`。`new` が作るファイル名の、題の前の部分です。下の日付の形で書きます。空欄・`null` は既定値に戻します。`new --file-name-prefix` で、その回だけ変えられます |
| `folder_pattern` | 未設定（置き場所の直下）。`new` が、置き場所の下に作るフォルダです。`/` で区切り、下の日付の形で書きます（`"yyyy"` は `2026/`、`"yyyy/MM"` は `2026/12/`）。検索範囲には影響しません |
| `language` | 未設定。Actionに書く文章の言語の符号です（`ja`・`en`・`pt-BR` など）。CLIは値を変えずに `where`・`config list` に出すだけで、AIエージェントがSkillの手順で読み、その言語で書きます。置き場所の指示書が言語を決めていれば、そちらが先です。未設定なら、会話の言語で書きます。CLIが書く行と同梱のひな形も、この値で変わります（[言語](#言語)） |
| `body_template` | 未設定（同梱のひな形）。`new` が `--body` のないときに使う、本文のひな形のファイルです。`~` はホーム、相対パスは実行したフォルダが基準です。ファイルがなければ、作るときに止まります |
| `frontmatter` | 両方とも空の一覧。`extra_fields`（足す項目）と `omit_fields`（外す項目）を書きます。下の「Frontmatterの項目を足す・外す」を見てください |

例えば、利用者の設定で次の2か所を使えます。

```yaml
schema_version: "2.0.0"
default_place: notes
places:
  notes:
    actions_dir: '~/notes/actions'
    folder_pattern: "yyyy"
  project-x:
    actions_dir: 'C:\path\to\project-x\actions'
    file_name_prefix: "yyyyMMddTHHmmssZ_"
```

作業フォルダの `./.tkn/action_note/config.yaml` に次の2行を書くと、このフォルダでは `project-x` が既定になります。

```yaml
schema_version: "2.0.0"
default_place: project-x
```

- `--place <名前>`、重ねた後の `default_place`、唯一の置き場所の順に選びます。指定した名前がなければ、名前と指定元、使える名前、読み込んだファイルのパス、直し方を表示して止まります。
- 選べなければ `place` は `null` です。`config list` は設定全体を返します。`where` は `actions_dir` が未設定なら同じ結果に `errors` を添えて終了コード2を返します。通常の `find`・`new` などには `--place`・`default_place`・`--dir` のいずれかで場所を指定してください。
- `--dir` は選んだ置き場所の `actions_dir` だけを今回だけ変更します。未選択ならほかの項目はCLIの既定値です。`new --dir` は指定したフォルダの直下に作ります。
- `find --all-places` は未選択でも全件を探します。各行の `place` は必ず名前で、`root` は検索したフォルダです。同じファイルは最初に見つけた場所で1回だけ返し、フォルダが未設定・未作成・読み取り不能の場所は `unsearched` に理由を添えます。`--dir`・`--place` とは併用できません。
- `show`・`log`・`set` が `--note-id` で探す範囲は選んだ置き場所です。既存のパスだけでも指定できます。

### 以前の設定を読む

1.0.x〜1.4.x はそのまま読めます。次の変換をファイルごとに行い、読み込むだけではファイルを書き換えません。

1. 最上位の置き場所の項目を同じファイル内の各場所に写し、その場所自身の指定で上書きします。
2. 最上位の項目は、1.x のどのファイルのものも同じ1つの場所として、ファイルの順に重ねます（0.6.0 の最上位どうしの上書きと同じ）。この場所は、どれかのファイルが最上位に `actions_dir` を書いたとき（空欄でも。下の設定のフォルダを消す指定です）か、2.0.0 のファイルがこの場所を書いたときだけ、場所として残ります（0.6.0 でも、フォルダのない最上位は置き場所になりませんでした）。名前は `default` です。1.x のファイルが `default` という場所を書いていれば、`default-2`（それもあれば `default-3`…）にします。2.0.0 のファイルが書く `places.default` は、この場所を指します。
3. `year_folders` は、全部の設定を重ねた後で換算します。場所の `folder_pattern` が空なら、`year_folders: true` のとき `folder_pattern: "yyyy"` にします（0.6.0 と同じく、`folder_pattern` があればそちらが先）。2.0.0 のファイルが場所の `folder_pattern` を書けば、下の設定の `year_folders` は使いません。
4. 場所の選び方は、0.6.0 と同じ重みで扱います。
   - `default_place` に書いた名前は、そのまま選びます。
   - 空欄の `default_place:` は、最上位の場所（2. の場所）を選び、下の設定の選択より優先します。最上位の場所がなければ、何も選びません（場所が1つだけでも、それを選びません）。2.0.0 のファイルの空欄の `default_place:` は、何も選ばない指定で、下の1.xのファイルの3つ目の選び方も消します。
   - `default_place` を書かず、最上位に `actions_dir` があるときは、どの設定も場所を選んでいないときだけ、最上位の場所を選びます。

**ファイルをまたぐ最上位からの受け継ぎは再現しません。** 例えば利用者設定の最上位の `language` を、作業フォルダだけにある場所にも使う場合は、その場所の `places.<名前>.language` にも書いてください。`config migrate` は、移行前後で実効値が変わるときは書き込みません（`year_folders` を `folder_pattern` に換算すると、別のファイルとの組み合わせで値が変わることがあります）。

### 設定を移行する

```shell
tkn-action-note config migrate --dry-run --json
tkn-action-note config migrate
tkn-action-note config list --json
```

利用者と作業フォルダの設定を対象にし、`--config <ファイル>` があればそれも含めます。`--dir`・`--place` は使えません。全対象を検証し、生成したYAMLを再度検証して、移行前後の実効値を比較します。検証に失敗したらどれも書きません。

`--dry-run` で差分を確認してから実行してください。元のコメントは移行後のファイルから消えます。元ファイルの控えを `~/.tkn/action_note/data/backups/<YYYYMMDDTHHMMSS>/` に設定元別の名前で保存し、各設定ファイルと同じフォルダに一時ファイルを作り、設定を1件ずつ原子的に置き換えます（Windowsでは、元のファイルの属性とアクセス権を保ちます）。控えは、持ち主だけが読める権限で作ります。上位の設定で値を解除する指定は `null` として残します。2.0.0 には「どの設定も場所を選ばないときだけ使う」選択がないので、上の 4. の3つ目は、その設定より下の設定が場所を選んでいなければ `default_place` として書き、選んでいれば書きません。実効値は、全部の設定、`--config` を除いた設定、利用者の設定だけ（作業フォルダの設定がないフォルダでの読み方）の3通りで比べます。1.x のファイルが `default` という名前の場所を書いていると、2.0.0 では最上位の場所と同じ名前になるので、移行せずに止まります。名前を変えてから移行してください。

`--json` の `files` は対象ごとの `source`・`path`・`from_schema_version`・`result` を返します。結果は `absent`（なし）、`unchanged`（2.0.x）、`planned`（移行予定）、`migrated`（移行済み）です。プレビューでは `diff`、移行済みなら `backup` に控えのパスが付きます。

### 設定の出力と版の誤り

`config list`・`where` はファイルやフォルダを作りません。`sources` は選択と各値の決定元、`loaded` は設定元・パス・元の `schema_version`・メモリー上で移行したかどうか（`migrated`）です。実効の `schema_version` は `"2.0.0"`、`user_config` は利用者の設定先です。

`supported_schema_versions` は `">=1.0.0,<2.1.0"` です。1.x は 1.4.x で終了したため、1.5.0 以降の 1.x は受け付けません。2.0.x のパッチ版は読めます。

設定を読むコマンドが版の誤りか未知の項目で止まると、終了コード2で、`--json` の `errors` に加えて `config_errors` の各要素に `code`・`path`・`schema_version`（値を読めなければ `null`）・`supported_schema_versions` が入ります。未知の項目のときは、項目の名前（例: `places.notes.colour`）が `key` にも入ります。最初に見つけた1つで止まります。ほかの設定の誤りは `errors` で確認できます。`--version` と `config init` は設定を解析しません。

| `code` | 理由 |
| --- | --- |
| `schema_version_missing` | 版の項目がない |
| `schema_version_invalid` | 引用符がない、数字が3要素でない、先頭に余分なゼロがあるなど |
| `schema_version_unsupported` | 対応していない版 |
| `unknown_key` | この版が知らない項目がある（書き間違い、新しい版の項目、2.0.0 でなくなった項目） |

### Frontmatterの項目を足す・外す

```yaml
schema_version: "2.0.0"
places:
  notes:
    actions_dir: '~/actions'
    body_template: '~/.tkn/action_note/body.md'
    frontmatter:
      omit_fields: [priority, dueDate]
      extra_fields:
        - name: customer
          type: string
          after: description
        - name: reviewers
          type: list
```

`name` は英数字と `_`、`type` は `string`（1行の文字列）か `list`（文字列の一覧）です。`after` を省くと `generator` の前に置きます。

| 層 | 項目 | 設定でできること |
| --- | --- | --- |
| 核 | `type`・`schemaVersion`・`title`・`status`・`nextBy`・`nextStep`・`completed`・`repositories`・`generator`・`reviewStatus`・`created`・`updated`・`noteId` | なし。コマンドが読み書きするので、外せません |
| 標準 | `description`・`tags`・`priority`・`started`・`dueDate`・`actions` | `omit_fields` で外せます |
| 独自 | `extra_fields` に書いた項目 | 足して、置く場所を決められます |

- 足した項目は、`new` の `--meta` のJSONに書けます。外した項目を書くと、作らずに止まります。値のない項目は、今までどおりキーだけ（一覧は `[]`）を書きます。
- 項目の並びは、`config list`・`where` の `frontmatter.fields` で確かめられます。
- `extra_fields` と `omit_fields` は、それぞれ一覧ごと置き換わります（上位の設定で書くと、下位の一覧は使われません）。空欄にすると、その置き場所では「足さない」「外さない」になります。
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

## ノートの操作

### Actionを作る

```shell
tkn-action-note new --dir ./actions --meta meta.json --title "説明を書く" --created 2026-12-09T08:00:00+09:00 --write --report result.json --json
```

`--dir` を渡すと `folder_pattern` にかかわらずその直下に作ります。省くと設定を使い、フォルダとファイル名の日付は `--created`（既定は現在）から決めます。作成時に足りないフォルダを作ります。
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
`--status` を変更する場合は、同時に追加する `DONE` のために `--actor` と `--basis` を指定します。`DONE` の結論は `--text` で書けます。省くと、変更した項目と前後の値を自動で記録します。状態が変わらないときに `--text` を渡すと、書かずに止まります。

- 未終了の状態は `NotStarted`・`Waiting`・`InProgress`・`OnHold` です。開始日は推測しません。
- `Completed`・`Done`・`Closed` にすると次の作業を解除します。終了した状態で次の作業を指定すると止まります。
- 終了時には既存の `completed` を優先し、未設定なら `--completed` の日付か時差付き日時、省略時は現在日時を入れます。未終了に戻すと `completed` を解除します。

### 判断待ちを扱う

利用者の判断が要る提案は、`Gaps & Actions` の末尾の小見出し「判断待ち」に置きます。

```shell
tkn-action-note decision add "<パス>" --question "公開するか" --recommend "公開する" --reason "準備ができた" --details "試験記録 123"
tkn-action-note decision resolve "<パス>" --item "公開するか" --text "公開する" --basis "会話 124" --next-by ai --next-step "公開の操作をする"
tkn-action-note decision withdraw "<パス>" --item "名前を変えるか" --actor Example --text "名前を変える案を取り下げた" --basis "会話 125" --next-by=
```

- `add` は項目を足し、小見出しがなければ作ります。同じ書き込みで `nextBy` を `user`、`nextStep` を `判断待ち1件：公開するか` の形にします。`--next-step` で文を変えられます。
- `resolve` は項目を消して `DECIDED (user)` の行を足します。`withdraw` は項目を消して `DONE` の行を足します。どちらも1回の書き込みなので、片方だけが残ることはありません。項目がなくなった小見出しも消します。
- `--item` は項目の文か、その一部です。1件に決まらなければ書かずに止まります。
- 判断待ちが残る間、`nextBy` は `user` のままです。残らないときは次の状態を `--next-by` と `--next-step` で指定します。待つものがなければ `--next-by=` とします。

### 作業にチェックを付ける

```shell
tkn-action-note task check "<パス>" --item "手順を試す" --actor Example --basis "試験記録 126"
tkn-action-note task check "<パス>" --item "手順を試す" --item "手順書を直す" --text "手順を試し、手順書を直して、終えた" --status Completed --actor Example --basis "試験記録 126"
```

未チェックの作業に `✅ YYYY-MM-DD`（終えた日。既定は今日）を付け、`DONE` の行を1つ足します。`--done` で日付を指定でき、分からなければ `--done=` で省けます。判断待ちの項目には使えません。

- `--item` を繰り返すと、複数の作業に、同じ書き込みでチェックを付けます。終えた日は同じになります。1件でも決まらなければ、どれも書かずに止まります。
- `--status`（と `--completed`）を渡すと、状態も同じ書き込みで変えます。状態だけの記録の行は足しません。`completed` の決まり方は、上の「状態を変える」と同じです（既にある値を優先します）。
- 行の結論は `--text` で書きます。作業が1件で `--status` もないときだけ省けて、その作業の名前を使います。

### 形を検査する

```shell
tkn-action-note validate "<パス>" --json
```

Frontmatterの項目と値、区分の順番、記録の行の形、判断待ちと `nextBy` の食い違い、残っているひな形の案内文などを調べます。`issues` に `code`・`line`・`message`、`count` に件数が入ります。違いが見つかっても終了コードは0です。文章の内容は判断しません。以前の形のActionでは、多くの違いが出ることがあります。

### 確かめた後の差分を見る

```shell
tkn-action-note review-diff "<パス>"
```

ノートをGitで管理しているとき、最後に `reviewStatus` が `accepted` だったcommitと今のファイルを比べます。途中でファイル名が変わっていても辿ります。`baseline` は基準のcommitとそのときのパスで、見つからなければ `null` です。`uncommitted` は未commitの変更の有無です。Gitの履歴は読むだけです。

### 言語

CLIがノートに書く行と、同梱の本文のひな形は、日本語と英語に対応しています。

| | 日本語 | 英語 |
| --- | --- | --- |
| 記録の行 | `- DONE (Example): 試した。根拠: 試験 1` | `- DONE (Example): Tried it. Basis: test 1` |
| 判断待ちの小見出し | `### 判断待ち` | `### Pending decisions` |
| 本文のひな形 | [body.md](skills/create-action-note/templates/body.md) | [body.en.md](skills/create-action-note/templates/body.en.md) |

- `new` は、`--language`、設定の `language`、日本語の順に決めます。ほかのコマンドは、`--language`、ノートの最新の記録の行、設定の `language`、日本語の順です。
- 設定の `language` が `ja` でも `en` でもない言語（`fr` など）のときは、英語で書きます。
- 読むときは、設定によらず両方の形を扱います。コマンドの説明とエラーは日本語です。

### 書き込みの保護と制限

`log`・`set`・`decision`・`task check` は変更時に `updated` を更新し、`reviewStatus` を `unreviewed` にします。`draft` は維持します。`record` には追加する行、`written` には書き込みの有無が入ります。

他の編集ツールによる書式を残すため、YAMLは項目の位置と値を読むために使い、対象の行だけを差し替えます。UTF-8のBOM、LF・CRLF、末尾改行の有無を保ちます。対象が複数行にまたがるなど、変更位置が曖昧な場合は止まります。
同じフォルダで一時ファイルを完成させ、元の内容を再照合した直後に置き換えます。競合で止まったら、最新のノートを読み直し、差分を確認してください。エディターをロックする機能はありません。

作業の追加や文の書き換えなどの本文の直しと、本人がその場にいない処理での差分案の作成は、CLIの対象外です。AIの編集範囲と根拠の書き方は[記録の決まり](skills/create-action-note/references/records.md)に従います。

## Skillだけを使う

`skills/create-action-note/` をエージェントのSkillの置き場所に写します。直下の `README.md` は配布不要です。同じフォルダの `LICENSE`（MIT）は、一緒に写してください。CLIを入れていない環境でも、同梱スクリプトはPython 3.11以上の標準ライブラリだけで動きます。
Skillは、指示書に何も書かなくても動きます。いつActionを探し、いつ記録するか（きっかけ）は、Skillの説明（`description`）と `SKILL.md` の「いつ使うか」にあり、まとまった作業に着手するときと、本人が決めたとき・作業の段階が変わったときに使われます。置き場所は、本人の指示、作業フォルダの指示書、CLIの設定、利用者共通の指示書の順に決め、どれにもなければ本人に尋ねます。

1つの作業フォルダだけで使うときは、そのフォルダの中の、エージェントがSkillを読む場所に写します（Claude Codeは `.claude/skills/`、Codexなどは `.agents/skills/`。場所は、エージェントの文書で確かめてください）。置き場所を毎回尋ねられないようにするには、CLIを入れて、そのフォルダの `./.tkn/action_note/config.yaml` に `schema_version` と `places.<名前>.actions_dir` を書くか、フォルダの指示書に置き場所を1行書きます。

エージェントは、依頼がSkillの説明に合うと判断したときにSkillを読みます。作業のたびに必ず使わせたいときは、エージェントの指示書に「まとまった作業では、Skill `create-action-note` でActionを探して記録する」と1行書くと、確実になります。

写したSkillは自動では更新されません。このリポジトリを更新したら、CLIとSkillの両方を新しくしてください。

## 更新と開発

CLIを入れ直します。既存ノートの一括移行は不要です。

```shell
uv tool install git+https://github.com/tuckn/tkn_action_note --reinstall
tkn-action-note --version
```

### 構成

| パス | 内容 |
| --- | --- |
| [src/tkn_action_note/](src/tkn_action_note/) | CLI、設定、検索、MarkdownとFrontmatterの編集、検査、Gitの履歴との比較、ファイル操作。YAMLの読み書きにはPyYAMLを使用 |
| [pyproject.toml](pyproject.toml)・[uv.lock](uv.lock) | コマンドの入口、依存関係と開発環境の固定 |
| [skills/create-action-note/](skills/create-action-note/) | Skillの正本。[手順](skills/create-action-note/SKILL.md)、[ノートの形](skills/create-action-note/references/action-format.md)、本文のひな形、単独で動く作成スクリプト |
| [SkillのREADME](skills/create-action-note/README.md) | ねらい、決まりの理由、処理の流れの図、依存するもの |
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
`src/tkn_action_note/create_note.py` を直したらSkillの `scripts/create_note.py` にも写します。両者のバイト一致をテストします。本文はSkillの `templates/` を正本とし、ビルド時にwheelの `resources/` に収録します。配布物は `dist/` にできます。

## ライセンス

[MIT License](LICENSE)
