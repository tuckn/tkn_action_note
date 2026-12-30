---
name: create-action-note
description: まとまった作業（実装・設計・運用の変更・調査など）に着手するときと、本人が決めたとき・作業の段階が変わったときに使う（指示書に書いてなくても使う）。作業の決定・現状を記録するActionノート（Frontmatter付きのMarkdown。type action）を、探す・読む・新しく作る・Logに行を足す・現在地を直すときに使う。ノートを集めるフォルダ（Obsidianの保管庫など）でも、個別のプロジェクトの作業フォルダでも使う。置き場所は、本人の指示か、開いているフォルダの指示書（AGENTS.mdなど）に従い、なければ利用者共通の指示書（グローバルの指示書）が決める既定の置き場所を使う。Actionの書き方（ノートの形、Logの行、判断待ち、現在地、変えてよい範囲）の正本はこのSkillで、どの置き場所でも従う。置き場所のフォルダだけの事柄と作成コマンドがあれば、それも合わせて従う。まとまった作業に着手して対応するActionを探すとき、本人の決定や作業の段階の変化をActionに記録するとき、「Actionを作って」「Actionに記録して」「判断待ちに入れて」という依頼に使う。日次ログやCHANGELOGへの記録、AIの回答・助言そのものを残すノート、Action本文の大きな整理（置き場所に専用の手順があれば、それを使う）には使わない。
metadata:
  requires-cli-tkn-action-note: ">=0.10.0,<0.11.0"
---

# Create Action Note

Actionノートは、1つの作業の決定・現状の正本である。どのAIエージェントも、同じActionを読み書きする。このSkillは、Actionをどこに置き、どの形で作り、どう書き足すかを決める。いつ使うか（きっかけ）は、下の「いつ使うか」にある。

Actionの書き方の正本は、このSkillの次の資料にある。どのフォルダのActionでも、Actionを作る・変えるときに、要る所を読む。

- [references/action-format.md](references/action-format.md)：ファイル名、Frontmatter、本文の方針と区分、ContextとGoalのラベル、Gaps & Actions、作業のチェックの終えた日。
- [references/records.md](references/records.md)：読み方、名前が変わったActionの探し直し、`Log` の行の形と、何を1行にするか、会話の書き方、判断待ち、現在地、新しく作るときの `generator`・`reviewStatus`、既にあるActionでAIが変えてよい範囲、変えた場所の記録、確認の合図、本人が確かめる差分（Gitで管理する置き場所）。
- [references/unattended.md](references/unattended.md)：本人がその場にいない処理（バッチなど）と、差分案のブロック（`> [!ai-proposal]`）。ブロックのあるActionを読むときと、その処理として書くときに読む。

## いつ使うか（きっかけ）

AIエージェントの指示書（利用者共通の指示書や、開いているフォルダの指示書）が、Actionをいつ探し、いつ記録するかを決めていれば、それに従う。決めていなければ、次のときに使う。指示書がなくても、このSkillだけで動く。

- まとまった作業（実装・設計・運用の変更・調査など、1回のやり取りで終わらない作業）に着手するとき：対応するActionを探して、現在地を読む（「探して読む」）。見つからなければ、作るかを本人に確かめる。
- 本人が、選んだ・承認した・却下した・保留したとき：`Log` に `DECIDED (user)` の行を、理由を一言添えて足す。
- 作業の区切り（本人に結果を返す、会話を終える、作業を止める・終える）：その区切りの作業を `Log` に `DONE` の1行で書き、作業のチェックと `status` を合わせる。途中の作業ごとには足さない。
- 記録と実際の状態の違いを見つけたとき：`Log` に行を足し、今の状態に合わせる。
- 本人が「記録して」「Actionを作って」「判断待ちに入れて」と言ったとき。
- 作業を区切るとき（会話を終える、本人に判断を求める）：`nextBy`・`nextStep` を今の状態に合わせる。

1回のやり取りで終わる質問や、小さな直しでは、Actionを探さず、作らない。

## 置き場所と手順を決める

次の順に見て、最初に当たったものに従う。

1. 本人がchatで置き場所を言ったら、そこを使う。
2. 開いているフォルダの指示書（`AGENTS.md`・`CLAUDE.md`・`.github/copilot-instructions.md` など）にActionの置き場所が書いてあれば、そこを使う。
3. どちらもなければ、CLI `tkn-action-note` があるときは、開いているフォルダで `tkn-action-note where --json` を流す。設定（`~/.tkn/action_note/config.yaml` と、そのフォルダの `./.tkn/action_note/config.yaml`）に置き場所があれば、終了コード0で `actions_dir` が返るので、そこを使う。
4. それもなければ、利用者共通の指示書（グローバルの指示書）が、ほかに指定がないときの置き場所を決めていれば、そこを使う。
5. それもなければ、置き場所を本人に尋ねる。候補（`notes/actions/` など、そのフォルダのノートの置き方に合う所）を添える。決まった置き場所を、次から尋ねずに済むように残すかは、本人に提案するだけにする。残す先は、CLIがあればそのフォルダの設定 `./.tkn/action_note/config.yaml`、なければフォルダの指示書である。

置き場所が決まったら、その置き場所のあるフォルダ（リポジトリ、ノートを集めるフォルダなど）の指示書を読み、Actionについて、そのフォルダだけの事柄（置き方の細部、作った後の確認、別の作成コマンド、古い形のActionの読み方、commitの決まりなど）を書いた資料を指しているかを確かめる。開いているフォルダと別のフォルダでも読む（自動では読み込まれないため）。

- 指していれば、その資料も読んで従う。書き方は、このSkillの references に従う。そのフォルダが別の作成コマンドを決めていれば、「新しく作る」のスクリプトの代わりに、そのコマンドで作る。
- そのフォルダだけの事柄がなければ、このSkillだけに従う。

## 文章の言語

Actionに書く文章（`title`・`description`・本文・`Log` の行の結論と根拠・`nextStep`）の言語は、次の順に見て、最初に当たったものにする。

1. 置き場所のフォルダの指示書（`AGENTS.md` など）が決めている言語。
2. CLIの設定の `places.<名前>.language`（`where --json` の `language`。`ja`・`en` など）。
3. 本人との会話の言語。

- 既にあるActionに書き足すときは、そのActionが書かれている言語に合わせる。
- 3で決めたときは、その置き場所の言語として残すかを、本人に提案するだけにする（残す先は、CLIの設定の `places.<名前>.language` か、フォルダの指示書）。会話の言語を、黙って設定に書かない。
- 決まった形の部分は、references のとおりに書く。Frontmatterの項目名と値（`status` の `InProgress` など）、本文の区分の見出し（`## 1. Context …`）とラベル（`**Background**` など）、`Log` の行の種類（`DECIDED`・`DONE`・`CHECKED`）は、言語によらず同じである。`Log` の行の「根拠:」と小見出し「判断待ち」は、英語のActionでは `Basis:` と `Pending decisions` にする（references/records.md）。日本語・英語のほかの言語のActionでは、英語の形を使う。
- CLIが書く行の言語は、`--language ja`・`--language en`、そのActionの最新の記録の行、設定の `language`、日本語の順に決まる。会話の言語や指示書で英語に決めた新しいActionでは、`new` と最初の `log` に `--language en` を付ける。

## CLI `tkn-action-note`（あれば使う）

決まった形の処理（探す、現在地を読む、`Log` に行を足す、現在地を直す、判断待ちの項目を足す・消す、作業のチェックを付ける、形を検査する、本人が確かめる差分を出す、新しく作る）は、CLI `tkn-action-note` があれば、CLIで行う。日付の見出しの位置、`updated`・`reviewStatus`、終了のときの `completed`、ファイル名が変わったときの探し直しを、CLIが決まりどおりに行う。

- 使う前に、`tkn-action-note --version` で版を確かめる。求める版は、このファイルのFrontmatterの `metadata` の `requires-cli-tkn-action-note` にある（`>=` が下限、`<` が上限）。
  - 動かない、または下限より古いときは、CLIを使わずに、下の各節の手順を手で行う（新しく作るときは、このSkillのスクリプトを使う）。古いときは、CLIを新しくする必要を本人に伝える。CLIを入れる・新しくするかは、本人が決める。
  - 上限以上のときは、CLIを使い、このSkillの写しが古いかもしれないことを本人に伝える。引数の誤りで止まったら、手で行う。
  - 設定の版の誤りか未知の設定項目で止まったら（結果に `config_errors` がある）、設定を書き換えず、手で行う。`config_errors` の `path`・`schema_version`・`supported_schema_versions`・`key`（未知の項目の名前）と理由を本人に伝える。新しい設定にCLIが対応していなければ更新を案内する。版の欠落や書き方の誤り、項目名の書き間違いは、本人に修正を求める。`config migrate` は本人が移行を頼んだときだけ使う。
- 置き場所を、CLIの設定のほか（本人の指示、フォルダの指示書、利用者共通の指示書、本人に尋ねた答え）で決めたときは、`--dir "<置き場所>"` を付けて、その置き場所を渡す。CLIの設定で決めたときは、付けない。ただし、先に `where --json` の `places` を見て、その置き場所と同じ `actions_dir` の名前付きの置き場所があれば、`--dir` の代わりに `--place <名前>` で選ぶ（その置き場所のファイル名の形・フォルダの分け方・項目・ひな形が使われる）。なければ `--dir` で渡すが、`--dir` が変えるのは置き場所だけで、ファイル名の形・項目・ひな形は、選んだ置き場所の値を使う。選んでいなければCLIの既定値を使う。新しく作るときに、それがその置き場所に合わなければ、置き場所の指示書と既にあるActionに合わせて、`--standard-fields`・`--extra-field`・`--omit-field`・`--file-name-prefix`・`--body` で形を渡す。
- 設定が、名前付きの置き場所（`places`）を複数持つことがある。`where --json` の `place` が今使う置き場所の名前、`places` が全部の一覧である。本人や指示書が置き場所を名前で言ったときは、`--place <名前>` で選ぶ。省いたときは `default_place`、それもなければ唯一の置き場所を使う。決まらなければ未選択である。どの置き場所のActionか分からないときは、`find --all-places` で全部を探す（各行の `place` が置き場所の名前）。見つけたActionは、パスと `--note-id` で指定する。その行の `place` を `--place <名前>` で渡す（パスにファイルがなくなったときに、その置き場所を探し直すため）。結果の `unsearched` は、読めなかった置き場所（まだフォルダがない、など）の一覧である。
- 結果を読むときは `--json` を付ける。終了コードは、成功が0、止めたときが2で、理由は `errors` にある。止まったら、理由を読んで直す。別の書き方で無理に書かない。
- 既にあるActionを変えるコマンド（`log`・`set`・`decision`・`task check`）は、`--dry-run` を付けると、書かずに差分を見せる。
- ノートは、パスで指定する。`--note-id <noteId>` を一緒に渡すと、パスにファイルがないときに、置き場所を `noteId` で探し直す。
- CLIは、下の表にない本文の直し（作業の追加、文の書き換えなど）は行わない。下の節と references のとおりに、手で行う。
- 1つの編集で行うと決まっている変更は、1つのコマンドか、1回の手の編集で行い、分けない。判断待ちの決まった項目を消すことと、その決定の `Log` の行を足すこと（references/records.md の「判断待ち」）が、これに当たる。`decision resolve` は、両方を同じ書き込みで行う。`log` と手の編集に分けると、行を足した後で止まったときに、次に読んだAIが同じ決定をもう一度記録する。

| すること | コマンド |
| --- | --- |
| 対応するActionを探す | `tkn-action-note find --repo "<リポジトリ名>" --json`（終了していないものだけなら `--open`。`--next-by`・`--status`・`--text`・`--note-id` でも絞れる） |
| 現在地を読む | `tkn-action-note show "<パス>" --json`（`status`、`nextBy`・`nextStep`、判断待ち、未チェックの作業、`Log` の最新の行、差分案のブロックがあるか） |
| `Log` に行を足す | `tkn-action-note log "<パス>" --note-id <noteId> --kind DONE --actor "<AI名>" --text "<結論>" --basis "<根拠>"`（`--kind` は `DECIDED`・`DONE`・`CHECKED`。`--date` で日付を指定できる） |
| 現在地を直す | `tkn-action-note set "<パス>" --note-id <noteId> --next-by user --next-step "<求めること>"`（未設定にするときは、値を空文字にする） |
| `status` を変える | `tkn-action-note set "<パス>" --note-id <noteId> --status Completed --actor "<AI名>" --basis "<根拠>"`（`DONE` の行も、同じ書き込みで足される。`--text "<この区切りの結論>"` で、その行に作業の結論を書く。省くと、変えた項目と値だけの行になる） |
| 判断待ちに項目を足す | `tkn-action-note decision add "<パス>" --note-id <noteId> --question "<問い>" --recommend "<推奨案>" --reason "<理由>" --details "<リンク>"`（小見出しがなければ作り、`nextBy: user` と `nextStep` も同じ書き込みで合わせる） |
| 決まった判断待ちを記録する | `tkn-action-note decision resolve "<パス>" --note-id <noteId> --item "<問いの一部>" --text "<結論>" --basis "<根拠>"`（項目を消し、`DECIDED (user)` の行を足す。判断待ちが残らないときは、次の状態を `--next-by`・`--next-step` で渡す。待つものがなければ `--next-by=`） |
| 自分の提案を取り下げる | `tkn-action-note decision withdraw "<パス>" --note-id <noteId> --item "<問いの一部>" --actor "<AI名>" --text "<取り下げたことと理由>" --basis "<根拠>"`（項目を消し、`DONE` の行を足す。`--next-by` は `resolve` と同じ） |
| 区切りで、終えた作業にチェックを付ける | `tkn-action-note task check "<パス>" --note-id <noteId> --item "<作業の一部>" --item "<別の作業の一部>" --text "<この区切りの結論>" --actor "<AI名>" --basis "<根拠>"`（終えた日も添え、`DONE` の行を1つだけ足す。`status` も変えるなら、`--status Completed` を一緒に渡す。終えた日が今日でなければ `--done YYYY-MM-DD`、分からなければ `--done=`） |
| ノートの形を検査する | `tkn-action-note validate "<パス>" --json`（`issues` に、行と理由が出る。違いがあっても終了コードは0。古いActionの違いを、検査だけを理由に直さない） |
| 本人が確かめる差分を出す | `tkn-action-note review-diff "<パス>" --json`（`baseline` は、最後に `accepted` だったcommitとそのときのパス。`null` なら基準がない。references/records.md の「本人が確かめる差分」） |
| 新しく作る | `tkn-action-note new --meta … --body … --title …`（引数は「新しく作る」のスクリプトと同じ。`--dir` を省くと、設定の置き場所に作り、設定 `folder_pattern` が決めるフォルダ（`2026/`、`2026/12/` など）に置く。ファイル名の形も、設定 `file_name_prefix` に従う。置き場所そのものを、CLIの設定のほかで決めたとき（上の `--dir` の決まり）と、置き場所の指示書が設定と違うフォルダの分け方を決めているときは、作るフォルダそのもの（年や月のフォルダまで）を `--dir` で渡す。`--dir` を渡すと、設定のフォルダの分け方は使われない。置き場所の指示書が、設定と違うファイル名の形を決めているときは、`--file-name-prefix` でも渡す。） |

## 探して読む

- 置き場所（年のフォルダがあれば、その中も）から、対応するActionを探す。リポジトリでの作業なら、Frontmatterの `repositories` か `title` に、リポジトリのフォルダ名があるものを探す（例：`rg -l "<リポジトリ名>" "<置き場所>"`）。
- 候補が複数あれば、その作業をいちばん直接に扱うActionを選ぶ。リポジトリ名が `repositories` か `title` にあるActionを、話題や目的が近いだけのActionより優先する。
- 親のAction（関連するActionをまとめるもの）には、個々の作業の記録を書かない。見分け方と例外は、references/records.md の「記録するActionを選ぶ」にある。
- 現在地を、`status`、`nextBy`・`nextStep`、`Gaps & Actions` の判断待ちと未チェックの項目、`Log` の最新の行で確かめる。
- 読んだActionの `noteId` を、パスと一緒に覚えておく。本人が作業の途中でファイル名を変えることがある。
- 判断待ちに、チェックの付いた項目があれば、先に記録する（references/records.md の「判断待ち」）。差分案のブロックがあれば、その中身を現在地として扱わない（references/unattended.md）。
- 終了したAction（`Completed`・`Done`・`Closed`）しか見つからないときと、見つからないときは、新しく作るかを本人に確かめる。黙って作らない。

## Logに行を足す

- `Log` の、その日の見出しの下に、`- <種類> (<主体>): <結論>。根拠: <根拠>` の行を足す（形と、根拠に書く会話のIDとリンクは references/records.md の「Log」）。
- 覚えたパスにファイルがなければ、古いパスに書かずに、`noteId` で探し直す。書き足すときは、ファイルがなければ失敗する書き方（エディタの置き換えなど）を使い、新しいファイルを作らない（references/records.md の「名前が変わったActionを探し直す」）。
- 足すのは、決定（理由を一言添える）、作業の区切りごとの実施の1行、後の判断や作業に効く発見である。1つの区切りの作業を、何行にも分けない（references/records.md の「何を1行にするか」）。
- 行を足すだけなら、ほかの所は変えない。`updated` と `reviewStatus` は、references/records.md の「確認の合図」のとおりにする。
- 作業を区切るとき（会話を終える、本人に判断を求める）は、`nextBy`・`nextStep` を今の状態に合わせる。

## 新しく作る

本人に頼まれたとき、または「探して読む」で本人が作ると答えたときに作る。どの置き場所でも、下のスクリプトで作る。置き場所のフォルダが別の作成コマンドを決めているときだけ、そのコマンドの手順で作る（書く中身は、このSkillの形のまま）。「案だけ」「dry-run」と言われたら、ノートを書かずに、作る予定のパスと中身を見せる。

1. 置き場所に既にあるActionがあれば、1件読み、リンクの書き方と `description` の書き方を合わせる。まだ1件もなければ（作ったばかりの作業フォルダなど）、この手順を飛ばし、references/action-format.md のとおりに書く。
2. 下書きを、この実行だけの一時フォルダ（アプリが指定するscratchのフォルダ、なければOS標準一時領域）に書く。
   - 置き場所が、Frontmatterの項目を足している・外していることがある。CLIがあれば、`where --json` の `frontmatter.fields`（その置き場所の項目の並び）で確かめる。CLIがなければ、置き場所の指示書と、既にあるActionの項目で確かめ、スクリプトの `--extra-field`・`--omit-field` で同じ形にする。
   - `meta.json`：Frontmatterのうち、スクリプトが入れない項目。`generator` は必須。値のある項目だけを書く（`description`・`tags`・`priority`・`status`・`nextBy`・`nextStep`・`started`・`dueDate`・`actions`・`repositories`、置き場所が足した項目）。置き場所が外した項目は書かない。
   - `body.md`：本文（Frontmatterと `# タイトル` なし）。本文のひな形を写して書き始める。ひな形は、置き場所が決めていればそのファイル（CLIがあれば `where --json` の `body_template`。なければ、置き場所の指示書が示すファイル）、決めていなければ [templates/body.md](templates/body.md)、英語のActionなら [templates/body.en.md](templates/body.en.md)（任意の見出し・ラベル・案内文までそろえたフルセット）である。要らない見出し・ラベル・案内文（`{{…}}`）は消す。本人の言葉がない `Issue`・`To-Be` は、中身のないラベルとして残す。`Notes` には書かない。`Log` に、その日の見出しと、作った時点で書ける記録の行（本人の決定、調べて分かったこと）を書く。書ける行がなければ、`- DONE (<AI名>): このActionを作った。根拠: <アプリ名> <会話のID>` の行を書く（どの会話で作ったかを残すため。ほかの行があれば、この行は要らない）。根拠の会話には、開くリンクが得られれば添える（references/records.md の「会話の書き方」）。会話のIDを確かめられなければ、根拠には、実際に辿れるもの（依頼の元のノートへのリンク、commitなど）を書く。
3. スクリプトをdry-runで流し、作るパス・`errors` を確かめる。

    ```powershell
    uv run "<Skillのフォルダ>\scripts\create_note.py" --dir "<置き場所>" --meta "<一時フォルダ>\meta.json" --body "<一時フォルダ>\body.md" --title "<題>"
    ```

    `uv` がなければ `python` で流す（標準ライブラリだけで動く）。

4. 同じ引数に `--write` を付けて作る。同じ名前のファイルがあると止まり、上書きしない。
5. 作ったノートを読み直し、Frontmatterの値と、リンクが辿れることを確かめる。置き場所のフォルダが、作った後の確認を決めていれば、それも行う。

スクリプトの引数と結果：

| 引数 | 既定値 | 意味 |
| --- | --- | --- |
| `--dir` | なし（必須） | Actionを作るフォルダ。年のフォルダがある置き場所（`actions/<作った年>/` など）では、年のフォルダまで渡す。なければ、`--write` のときに作る |
| `--meta` | なし（必須） | メタデータのJSON |
| `--title` | なし（必須） | Actionの題（日付なし）。ファイル名は `<作った日> <題>.md` になる（`--file-name-prefix` で変えられる） |
| `--body` | 本文のひな形（`templates/body.md`） | 本文のMarkdown |
| `--created` | 今の時刻 | `created`・`updated` の日時（`2026-12-09T08:00:00+09:00` の形） |
| `--language` | `ja` | 同梱のひな形の言語（`ja` は `templates/body.md`、`en` は `templates/body.en.md`）。`--body` も `--body-template` もないときに使う。CLIは、省くと設定の `language` を使う |
| `--body-template` | 同梱のひな形 | 置き場所が決める、本文のひな形のファイル。`--body` がないときに使う。CLIは、省くと設定の `body_template` を使う |
| `--extra-field`（複数可） | なし | 置き場所が足す項目。`NAME:TYPE[:AFTER]` の形で、`TYPE` は `list` か `string`、`AFTER` は直前に置く項目（省くと `generator` の前）。足した項目は `meta.json` に書ける。CLIは、省くと設定の `frontmatter.extra_fields` を使う |
| `--omit-field`（複数可） | なし | 置き場所が使わない項目（`description`・`tags`・`priority`・`started`・`dueDate`・`actions` のどれか）。外した項目は、ノートに書かれず、`meta.json` にも書けない。CLIは、省くと設定の `frontmatter.omit_fields` を使う |
| `--standard-fields`（CLIだけ） | なし | 設定が足す・外す項目を使わず、既定の項目で作る。設定とは別の置き場所（`--dir`）に作り、その置き場所の指示書が既定の項目を求めるときに付ける。`--extra-field`・`--omit-field` と一緒に使うと、その回に渡したものだけが効く |
| `--file-name-prefix` | `"yyyyMMdd "` | ファイル名の、題の前の部分。置き場所のフォルダが、別の形のファイル名を決めているときに渡す。日付の形は、`yyyy`・`MM`・`dd`・`HH`・`mm`・`ss`・`Z`（時差。`+0900`）と `T`。例：`"yyyyMMddTHHmmssZ_"` は `20261209T080000+0900_<題>.md`。CLIは、省くと設定の `file_name_prefix` を使う。置き場所の指示書が、設定と違う形を決めているときは、CLIにも渡す |
| `--write` | なし（dry-run） | ノートを書く |
| `--report` | なし | 結果のJSONを書くファイル（まだないもの） |

- Frontmatterの文字列は、`type` と `noteId` のほかは、二重引用符で囲んで書く。YAMLの値として読み違えられず（`:`・`#`・日付に見える文字列など）、Frontmatterを整形する道具に掛けても変わりにくい形である。
- 結果のJSON（標準出力）は、`written`・`path`・`title`・`created`・`noteId`・`folderExists`・`bodyFromTemplate` を持つ。dry-runでは、作るノートの全文 `content` も出る。止めたときは `errors` に理由があり、終了コードは2。`--report` のファイルだけを書けなかったときも `errors` と終了コード2になるが、ノートは作ってあり、`written` は `true` である（`written` で確かめる）。
- 止める条件：
  - `--extra-field`・`--omit-field` が、決まった形でない（外せない項目を外す、既にある項目と同じ名前を足す、など）。メタデータに、置き場所が外した項目がある。
  - メタデータに、スクリプトが入れる項目（`type`・`schemaVersion`・`title`・`created`・`updated`・`noteId`・`completed`）か、知らない項目がある。
  - `generator` がない。
  - `status`・`priority`・`nextBy`・`reviewStatus` が、決まった値でない。`status` が終了の値（`Completed`・`Done`・`Closed`）である。
  - `tags` が6個以上か、大文字（ASCII以外の文字の大文字も）・空白・`/` を含む。
  - `repositories` にパスやURLがある。
  - 題が日付で始まる。
  - 本文にFrontmatterか `# タイトル` がある。
  - `--file-name-prefix` が空か、日付の形にない英字（引用符なし）・ファイル名に使えない文字がある。できるファイル名が、Windowsの予約された名前（`NUL`・`AUX`・`COM1` など）になる。
  - `--created`・`started`・`dueDate` が、決まった形でないか、実在しない日付・時差（`+09:60` など）である。
  - `--meta`・`--body` のファイルを読めない（UTF-8でない、`--meta` がJSONでない）。
  - ファイル名が200 bytesを超える。同じファイルがある。`--report` が、既にあるファイルか、作るノート自身である。

## 既にあるActionを変える

`Log` の行の追加より大きい変更（作業の追加、判断待ち、`status`、本文の直し）は、references/records.md の「既にあるActionでAIが変えてよい範囲」と「変えた場所の記録」に従う。変える前に、そのファイルに未commitの変更がないかを確かめ、本人やほかのsessionの編集を上書きしない。

## 返答

作った・変えたActionへのリンク、置き場所を決めた根拠（本人の指示・フォルダの指示書・利用者共通の指示書）、置き場所のフォルダだけの事柄や作成コマンドに従ったか、足した行、`nextBy`・`nextStep` の今の値を短く伝える。
