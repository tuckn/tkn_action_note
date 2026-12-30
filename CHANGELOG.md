# Changelog

## 0.10.0 - 2026-12-30

### 記録の細かさ

- Skillの決まりを変え、実施の記録（`DONE`）を、作業の区切り（本人に結果を返す、会話を終える、作業を止める・終える）ごとに1行にした。前は、作業のチェック、`status` の変更、本文の直しのたびに行を足していた。
  - 影響：`Log` が短くなる。ファイルごと・commitごとの細かい経過は書かれなくなるので、Gitの履歴で追う。Gitの履歴が残らない作業では、要る経過を書いてよい。
- 決定の記録（`DECIDED`）に、理由を一言添えることにした。本人が言った理由と、AIの案にあった理由を見分けて書き、分からない理由は書かない。
- 新しいActionに、ほかの記録の行があれば、「このActionを作った」の行を書かない。
- 前からある記録の行は、まとめ直さない。

### コマンド

- `task check`：`--item` を繰り返して、複数の作業に一度にチェックを付けられる。`--status`・`--completed` で、状態も同じ書き込みで変えられる。どちらも、足す `DONE` の行は1つで、`--text` に結論を書く（作業が1件で、`--status` を渡さないときは、前と同じく省ける）。
- `set`：`--text` で、状態を変えたときの `DONE` の行に結論を書ける。省くと、前と同じく、変えた項目と値を書く。
- Skillが求めるCLIの版は `>=0.10.0,<0.11.0`。
  - 影響：Skillを更新したら、CLIも0.10.0にする。0.10.0より古いCLIの環境では、Skillは手の手順と同梱のスクリプトを使う。前のコマンドの書き方は、そのまま使える。

### 記録の行の直し

- Skillの決まりを緩め、`Log` の記録の行を、事実を変えずに分かりやすく書き直してよいことにした。前は「書き換えも削除もしない」としていた。種類・主体・日付・決まった内容・結果・件数・根拠は変えず、事実の誤りと決定の変更は、これまでどおり新しい行で書く。行の削除もしない。
  - 影響：AIが、分かりにくい記録の行を、頼まれなくても読みやすく直すことがある。直したときは `Log` に `DONE` の行が残る。

## 0.9.0 - 2026-12-22

- 設定に未知の項目があって止まったときも、`--json` の結果に `config_errors` を出すようにした。`code` は `unknown_key` で、項目の名前が `key`、ファイルが `path` に入る。前は `errors` の文だけだった。`errors` の文は、`extra_fields` の中の項目の書き方（`….extra_fields.<項目>`）のほかは変わらない。
- Skillは、設定の誤りで手の手順に切り替えるかを、`errors` の文でなく `config_errors` があるかで見分ける。求めるCLIの版は `>=0.9.0,<0.10.0`。
  - 影響：Skillを更新したら、CLIも0.9.0にする。0.9.0より古いCLIの環境では、Skillは手の手順と同梱のスクリプトを使う。

## 0.8.0 - 2026-12-21

リポジトリを公開した。

### 英語のAction

- CLIがノートに書く行（`log`・`set` の記録、判断待ち）と、同梱の本文のひな形を、英語でも書けるようにした。英語の記録の行は `- DONE (Example): Tried it. Basis: test 1`、判断待ちの小見出しは `### Pending decisions` になる。ひな形は `templates/body.en.md`。
- `new` は `--language`、設定の `language`、日本語の順に決める。ほかのコマンドは `--language`、ノートの最新の記録の行、設定の `language`、日本語の順。
  - 影響：設定の `language` に `ja` のほかの値を書いている置き場所では、新しいActionのひな形と、まだ記録のないActionの記録の行が英語になる。日本語のままにするには `ja` にする。空欄の置き場所と、日本語の記録があるActionは変わらない。
- Skillのスクリプト `scripts/create_note.py` にも `--language` を足した。

### 判断待ち・作業のチェック・検査・差分のコマンド

- `decision add`・`decision resolve`・`decision withdraw`：判断待ちの項目を足す・決める・取り下げる。項目と `Log` の行と `nextBy`・`nextStep` を1回の書き込みで変える。
- `task check`：作業にチェックと終えた日を付け、`DONE` の行を足す。
- `validate`：Frontmatterと本文の形を検査する。書き込まず、違いがあっても終了コードは0。
- `review-diff`：最後に `reviewStatus` が `accepted` だったcommitからの差分を、名前の変更を辿って出す。Gitの履歴は読むだけ。
- Skillは、これらの処理をCLIがあればCLIで行う。求めるCLIの版は `>=0.8.0,<0.9.0`。更新するときは、CLIとSkillの両方を新しくする。

### 文書

- 公開に合わせて、README・CHANGELOG・`AGENTS.md`・Skillの `README.md` から、作者の環境だけの事情を外した。Skillの `README.md` の決まりの経緯は、使う人に要る理由だけにまとめた。

## 0.7.0 - 2026-12-21

### 置き場所ごとの設定と移行

- 設定の `schema_version` を `"2.0.0"` にした。最上位の置き場所の項目と `year_folders` をなくし、`places.<名前>` にまとめた。年ごとに分けるには `folder_pattern: "yyyy"` を使う。置き場所が1つなら名前の指定を省ける。
- 1.0.x〜1.4.x はそのまま読める。`config migrate --dry-run` で差分を確かめ、`config migrate` で控えを取って書き換えられる。
  - 影響：最上位の設定は同じファイル内の各場所と `default` に移る。別のファイルの場所にも使っていた値は、その場所にも書く必要がある。1.x の設定に `default` という名前の場所があると、`config migrate` は止まる（名前を変えてから移行する）。移行で実効値が変わるときも書き込まない。`find --all-places` から `place: null` の行がなくなり、すべて名前で選べる。
- `config list`・`where` に `supported_schema_versions` を追加した。設定の版で止まったときは `--json` の `config_errors` から理由とファイルを確認できる。
- Skillが求めるCLIの版を `>=0.7.0,<0.8.0` にした。0.7.0より古いCLIの環境では、Skillは手の手順と同梱のスクリプトを使う。

### 求めるCLIの版の宣言

- Skill `create-action-note` が前提にするCLIの版を、`SKILL.md` のFrontmatterの `metadata` に `requires-cli-tkn-action-note: ">=0.6.0,<0.7.0"` と書いた。AIエージェントも、版のずれを確かめる仕組みも、ここを読む。
- CLIの節の、0.2.0〜0.5.0の版ごとの違いの列挙をやめた。下限より古いCLIは、ないものとして、手の手順とスクリプトで行う。上限以上のCLIは使い、Skillの写しが古いかもしれないことを本人に伝える。設定の版の誤りか未知の設定項目で止まったときは、設定を書き換えずに手で行う（前と同じ条件）。
  - 影響：0.6.0より古いCLIを入れたPCでは、前はCLIで行えた処理も、手で行うようになる。CLIを入れ直せば、前と同じにCLIで行う。
- CLIの版を上げたら、同じ変更でこの範囲も直す。`pyproject.toml` の版が範囲に入ることを、テストで確かめる。

## 0.6.0 - 2026-12-20

### 文章の言語

- Actionに書く文章の言語の決め方を、`SKILL.md` の「文章の言語」に書いた。順番は、置き場所の指示書 → CLIの設定の `language` → 本人との会話の言語。既にあるActionには、そのActionの言語で書き足す。会話の言語で決めたときは、設定に黙って書かず、残すかを本人に提案する。
- 設定に `language`（`ja`・`en` など。最上位と、置き場所ごと）を足した。CLIは、値を `where`・`config list` に出すだけで、文章は変えない。設定の `schema_version` は `"1.4.0"`（前の設定はそのまま読める）。
- 決まった形の部分（項目名、区分の見出しとラベル、`Log` の行の種類と「根拠:」、小見出し「判断待ち」）は、言語によらず同じである。CLIが書く行と、同梱のひな形の案内文は、今は日本語だけである（英語には0.8.0で対応した）。

## 0.5.0 - 2026-12-20

### Skillだけで動く・既定の項目を減らす

- **既定の項目から、`activities`・`projects`・`objectives`・`roles` を外した**（非互換の変更）。新しく作るActionには、この4つの項目が入らなくなり、`--meta` のJSONに書くと、作らずに止まる。
  - 使う置き場所では、設定の `frontmatter.extra_fields`（スクリプトでは `--extra-field`）に、`activities:list:completed`・`projects:list:activities`・`objectives:list:actions`・`roles:list:objectives` の順に足すと、前と同じ項目と並びになる。
  - 既にあるActionは変わらない。探す・読む・記録するコマンドは、この項目を持つノートもそのまま扱う。
  - 設定の `omit_fields` にこの4つの名前を書いていた場合は、消す（項目でない名前として止まる）。
  - 作るノートの `schemaVersion` は `1.6.0` のままにした。
- きっかけ（いつActionを探し、いつ記録するか）を、Skillの中に持たせた。`SKILL.md` に「いつ使うか」を足し、説明（`description`）の先頭に書いた。指示書に何も書かなくても、Skillを置いた作業フォルダだけで動く。指示書に別の決まりがあれば、そちらが先。
- ライセンスをMITにした（直下の `LICENSE` と、Skillのフォルダの `LICENSE`。Skillだけを写して使うときも、ライセンスの文が一緒に付く）。文書は日本語にする、と決めた。
- `templates/body.md` と `references/action-format.md` の、「上位の願いは `objectives` で示す」を、「目標を指す項目があれば、そこで示す」に直した。

## 0.4.0 - 2026-12-20

### Frontmatterの項目とひな形

- 設定に、`frontmatter`（`extra_fields` で項目を足し、`omit_fields` で外す）と、`body_template`（本文のひな形のファイル）を足した。どちらも、最上位にも、置き場所（`places`）ごとにも書ける。
  - 項目は3つの層に分けた。核（`status`・`nextBy`・`noteId` など13個）は外せない。標準（`description`・`tags`・`priority`・`started`・`dueDate`・`activities`・`projects`・`actions`・`objectives`・`roles`）は外せる。独自の項目は、名前・型（`string` か `list`）・置く位置を決めて足せる。
  - 既定（何も書かないとき）の項目とひな形は、前と同じ。作るノートの `schemaVersion` も `1.6.0` のまま。`activities`・`projects`・`objectives`・`roles` を既定から外すかは、公開の前に決める（今は、設定で外せる）。
  - `new` と、Skillのスクリプト `scripts/create_note.py` に、引数 `--extra-field`・`--omit-field`・`--body-template` を足した。CLIは、省くと設定の値を使う。
  - `config list`・`where` の結果に、`body_template` と `frontmatter`（`extra_fields`・`omit_fields`・項目の並び `fields`）が足された。`places` の各置き場所にも同じ項目が出る。
  - 既にあるActionは変わらない。探す・読む・記録するコマンドは、どの項目を持つノートも扱う。
  - 設定の `schema_version` は `"1.3.0"`。前の `"1.0.x"`〜`"1.2.x"` の設定は、そのまま読める。
  - `references/action-format.md` に、置き場所が項目を足す・外すことと、外せない項目を書いた。

## 0.3.0 - 2026-12-20

### 複数の置き場所

- 設定に、名前付きの置き場所 `places` と、既定の置き場所 `default_place` を足した。置き場所ごとに `actions_dir`・`file_name_prefix`・`folder_pattern`・`year_folders` を持てる。書かなかった項目は、最上位の値を使う。
  - `--place <名前>` で選ぶ。省くと `default_place`、それもなければ、前と同じく最上位の値を使う。`places` を書かなければ、動きは変わらない。
  - `find --all-places` で、設定にあるすべての置き場所（最上位の `actions_dir` も）を探せる。各行に、置き場所の名前 `place` と、見つけたフォルダ `root` が付く。読めなかった置き場所は `unsearched` に出る。
  - `config list`・`where` の結果に、`place`（今使う置き場所）・`default_place`・`places`（全部の一覧）が足された。設定元 `sources` には、`place` と `default_place` が足され、置き場所から決まった値は `user:places.<名前>` のように出る。結果のJSONを読む処理は、項目が増えたことに合わせる。
  - 名前が `places` にないときは、別の置き場所で実行せずに止まる。
  - 設定の `schema_version` は `"1.2.0"`。前の `"1.0.x"`・`"1.1.x"` の設定は、そのまま読める。
  - `SKILL.md` に、置き場所を名前で選ぶ・全部を探す手順を足した。

## 0.2.0 - 2026-12-20

### ファイル名とフォルダの形

- 設定に、`file_name_prefix`（ファイル名の、題の前の部分）と `folder_pattern`（置き場所の下に作るフォルダ）を足した。日付の形（`yyyy`・`MM`・`dd`・`HH`・`mm`・`ss`・`Z`・`T`）で書く。例：`file_name_prefix: "yyyyMMddTHHmmssZ_"` は `20261209T080506+0900_<題>.md`、`folder_pattern: "yyyy/MM"` は `2026/12/` になる。
  - 既定は、前と同じ（`"yyyyMMdd "` と、置き場所の直下）。設定を変えなければ、動きは変わらない。
  - 設定の `schema_version` は `"1.1.0"` になった。前の `"1.0.x"` の設定は、そのまま読める（直さなくてよい）。`year_folders: true` は、`folder_pattern: "yyyy"` と同じ意味で残した。`folder_pattern` があれば、そちらを使う。
  - `new` と、Skillのスクリプト `scripts/create_note.py` に、引数 `--file-name-prefix` を足した。CLIは、省くと設定の値を使う。スクリプトは設定を読まないので、置き場所が別の形を決めているときは、この引数で渡す。
  - 既にあるActionのファイル名とフォルダは、変わらない。探す・読む・記録するコマンドは、どの名前・どのフォルダのノートも扱う。
  - `references/action-format.md` のファイル名の決まりを、「既定は `<yyyyMMdd> <title>.md`。置き場所が別の形を決めていれば、それに従う」に直した。

## 0.1.0 - 2026-12-20

### ActionノートのCLI

- `tkn-action-note` 0.1.0を追加した。Python 3.11以上とuvがあれば、リポジトリの直下で `uv tool install .` を実行して使える。既存のSkillはCLIを入れなくても使える。
- PCごと・作業フォルダごとに置き場所と年別の保存を設定できる。`config init` で `~/.tkn/action_note/config.yaml` を作り、`actions_dir` を設定する。`config list` と `where` で設定元を確認できる。未設定なら `--dir` を指定する。
- `new` でノートを作成し、`find`・`show` で現在地を確認できる。改名後も `noteId` で探せる。作成には従来のスクリプトと同じく `--write` が必要。自動処理で結果を受け取るときはCLIに `--json` を付ける。
- `log`・`set` で記録や状態を更新すると、更新日時と確認状態も反映する。状態を変えるときは主体と根拠を指定する。書き込み前に `--dry-run` で差分を確認できる。既存ノートの一括変換は不要。

### Skillと作成スクリプト

- `SKILL.md` に、CLI `tkn-action-note` を使う手順を足した（決定論的な処理を、Skillの手順からCLIへ移すため）。CLIがあれば、探す・現在地を読む・`Log` に行を足す・現在地を直す・新しく作る、をCLIで行う。CLIがなければ、前と同じく手順を手で行う（止めない）。
  - 置き場所の決め方に、設定（`~/.tkn/action_note/config.yaml` と、フォルダの `./.tkn/action_note/config.yaml`）を足した。順番は、本人の指示 → フォルダの指示書 → CLIの設定 → 利用者共通の指示書 → 本人に尋ねる。
  - 判断待ちの項目を足す・消す、作業のチェックを付ける、本文を直す、はCLIにない（手で行う）。判断待ちの項目を消すことと、その決定の行を足すことは、分けずに手で1回の編集で行う。
- Actionを作るスクリプト `scripts/create_note.py` は、パッケージの `src/tkn_action_note/create_note.py` と同じ内容にした（テストで確かめる）。引数・出力・止める条件は変わらない。書き込みは、同じフォルダの一時ファイルに書いてから名前を付ける形になった（書きかけのノートが見えない）。
- AIが読む手順（`SKILL.md`・`references/`・スクリプトの説明）から、作者の環境を名指しする記述を外した（特定の環境に頼らずに使えるようにするため）。
  - 置き場所：指示書に置き場所がないときは、作者の環境の置き場所ではなく、「利用者共通の指示書（グローバルの指示書）が決める既定の置き場所」を使う、と書いた。それもなければ、前と同じく本人に尋ねる。
  - きっかけ（いつ記録するか）は、「AIエージェントの指示書に従う」と書いた。
  - 影響：利用者共通の指示書に既定の置き場所を書いていない環境では、フォルダの指示書にもなければ、置き場所を尋ねられる。Skillの説明（`description`）が変わる。
- 本人が確かめる差分の基準（Actionが最後に `reviewStatus: accepted` だったcommit）を探すコマンドを直した（`references/records.md`）。
  - 前のコマンド（`-G"^reviewStatus: accepted"`）は、スクリプトが書く二重引用符付きの値（`reviewStatus: "accepted"`）に合わず、基準を見つけられなかった。`-G"^reviewStatus: .?accepted"` にした。
  - `--follow`・`--name-status`・`-c core.quotepath=false` を足し、本人がファイル名を変えた・移した前のcommitと、そのcommitでのパス（日本語の名前も、そのまま）が分かるようにした。比べ方は、`git diff "<基準>:<基準の時点のパス>" -- "<今のパス>"` にした。基準のcommitのファイルの中身と今のファイルを直接比べるので、名前が変わっていても、中身が大きく変わっていても比べられる。
- `scripts/create_note.py`：次の入力を、通す・例外で落ちる代わりに、`errors` と終了コード2で返すようにした。
  - 実在しない時差（`+09:60`、`+24:00` など）のある `--created`・`started`・`dueDate`。前は、そのままFrontmatterに書いていた。
  - ASCII以外の大文字を含むタグ（`Äpfel`、`ℂode` など）。前は通していた。
  - UTF-8でない `--meta`・`--body`（Windows PowerShell 5.1が書くUTF-16など）。前は、例外で落ち、結果のJSONが出なかった。
  - `--write` でノートを作った後に `--report` を書けなかった場合。前は、例外で落ち、ノートを作ったかどうかが結果から分からなかった。今は、`errors` に理由が入り、`written` は `true` のまま返る（終了コードは2）。ノートそのものを書けなかったときも、`errors` で返り、書きかけのファイルは残さない。
  - 影響：呼ぶ側は、終了コード2のときも `written` を見て、ノートができたかを確かめる。`SKILL.md` の「止める条件」に書いた。
- リポジトリを作った。Actionノートを作り記録するSkill `create-action-note` を、作者の別のリポジトリからここへ移した。移す前の履歴は持ち込んでいない。
  - 始めたときの中身：`SKILL.md`（置き場所の決め方、探す・読む・`Log` に行を足す・新しく作る・変える手順）、`references/`（Actionノートの書き方の正本。type `action`、schemaVersion `1.6.0`）、`templates/body.md`（本文のひな形）、`scripts/create_note.py`（Actionノートを作るスクリプト。Pythonの標準ライブラリだけで動く）。
  - 理由：Actionは、作業の進捗と結果を複数のAIエージェントの間で共有するためのもので、1つのAIハーネスのリポジトリに閉じ込めないため。
