---
name: create-action-note
description: 作業の決定・現状を記録するActionノート（TknVaultのtype actionと同じ形のMarkdown）を、探す・読む・新しく作る・Logに行を足す・現在地を直すときに使う。TknVaultに限らず、個別のプロジェクトの作業フォルダでも使う。置き場所は、本人の指示か、開いているフォルダの指示書（AGENTS.mdなど）に従い、なければ記録用のVaultを使う。Actionの書き方（ノートの形、Logの行、判断待ち、現在地、変えてよい範囲）の正本はこのSkillで、TknVaultの中でも従う。置き場所のフォルダ（Vaultなど）だけの事柄と作成コマンドがあれば、それも合わせて従う。まとまった作業に着手して対応するActionを探すとき、本人の決定や作業の段階の変化をActionに記録するとき、「Actionを作って」「Actionに記録して」「判断待ちに入れて」という依頼に使う。日次ログやCHANGELOGへの記録、AIの回答を残すノート（create-ai-answer-note）、Action本文の大きな整理（Vaultのformat-action-note）には使わない。
---

# Create Action Note

Actionノートは、1つの作業の決定・現状の正本である。どのAIエージェントも、同じActionを読み書きする。このSkillは、Actionをどこに置き、どの形で作り、どう書き足すかを決める。いつ記録するか（きっかけ）は、グローバルの指示書に従う。

Actionの書き方の正本は、このSkillの次の資料にある。どのフォルダのActionでも、Actionを作る・変えるときに、要る所を読む。

- [references/action-format.md](references/action-format.md)：ファイル名、Frontmatter、本文の方針と区分、ContextとGoalのラベル、Gaps & Actions、作業のチェックの終えた日。
- [references/records.md](references/records.md)：読み方、名前が変わったActionの探し直し、`Log` の行と会話の書き方、判断待ち、現在地、新しく作るときの `generator`・`reviewStatus`、既にあるActionでAIが変えてよい範囲、変えた場所の記録、確認の合図、本人が確かめる差分（Gitで管理する置き場所）。
- [references/unattended.md](references/unattended.md)：本人がその場にいない処理（バッチなど）と、差分案のブロック（`> [!ai-proposal]`）。ブロックのあるActionを読むときと、その処理として書くときに読む。

## 置き場所と手順を決める

次の順に見て、最初に当たったものに従う。

1. 本人がchatで置き場所を言ったら、そこを使う。
2. 開いているフォルダの指示書（`AGENTS.md`・`CLAUDE.md`・`.github/copilot-instructions.md` など）にActionの置き場所が書いてあれば、そこを使う。
3. どちらもなければ、グローバルの指示書が決める記録用のVaultの `working/actions/` を使う。
4. Vaultもなければ、置き場所を本人に尋ねる。候補（`notes/actions/` など、そのフォルダのノートの置き方に合う所）を添える。決まった置き場所を指示書に書き足すかは、本人に提案するだけにする。

置き場所が決まったら、その置き場所のあるフォルダ（リポジトリ・Vault）の指示書を読み、Actionについて、そのフォルダだけの事柄（置き方の細部、作った後の確認、別の作成コマンド、古い形のActionの読み方、commitの決まりなど）を書いた資料を指しているかを確かめる。開いているフォルダと別のフォルダでも読む（自動では読み込まれないため）。

- 指していれば、その資料も読んで従う。書き方は、このSkillの references に従う。そのフォルダが別の作成コマンドを決めていれば、「新しく作る」のスクリプトの代わりに、そのコマンドで作る。TknVaultと会社用のVaultでは、`AGENTS.md` の「作業別の入口」から Action Note Spec に行き着く。Vaultでも、「新しく作る」のスクリプトで作る。
- そのフォルダだけの事柄がなければ、このSkillだけに従う。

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
- 行を足すだけなら、ほかの所は変えない。`updated` と `reviewStatus` は、references/records.md の「確認の合図」のとおりにする。
- 作業を区切るとき（会話を終える、本人に判断を求める）は、`nextBy`・`nextStep` を今の状態に合わせる。

## 新しく作る

本人に頼まれたとき、または「探して読む」で本人が作ると答えたときに作る。TknVaultを含め、どの置き場所でも、下のスクリプトで作る。置き場所のフォルダが別の作成コマンドを決めているときだけ、そのコマンドの手順で作る（書く中身は、このSkillの形のまま）。「案だけ」「dry-run」と言われたら、ノートを書かずに、作る予定のパスと中身を見せる。

1. 置き場所に既にあるActionがあれば、1件読み、リンクの書き方と `description` の書き方を合わせる。まだ1件もなければ（作ったばかりの作業フォルダなど）、この手順を飛ばし、references/action-format.md のとおりに書く。
2. 下書きを、この実行だけの一時フォルダ（アプリが指定するscratchのフォルダ、なければOS標準一時領域）に書く。
   - `meta.json`：Frontmatterのうち、スクリプトが入れない項目。`generator` は必須。値のある項目だけを書く（`description`・`tags`・`priority`・`status`・`nextBy`・`nextStep`・`started`・`dueDate`・`activities`・`projects`・`actions`・`objectives`・`roles`・`repositories`）。
   - `body.md`：本文（Frontmatterと `# タイトル` なし）。[templates/body.md](templates/body.md)（任意の見出し・ラベル・案内文までそろえたフルセット）を写して書き始め、要らない見出し・ラベル・案内文（`{{…}}`）は消す。本人の言葉がない `Issue`・`To-Be` は、中身のないラベルとして残す。`Notes` には書かない。`Log` に、その日の見出しと、`- DONE (<AI名>): このActionを作った。根拠: <アプリ名> <会話のID>` の行を書く（会話を開くリンクが得られれば添える。references/records.md の「会話の書き方」）。会話のIDを確かめられなければ、根拠には、実際に辿れるもの（依頼の元のノートへのリンク、commitなど）を書く。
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
| `--dir` | なし（必須） | Actionを作るフォルダ。年のフォルダがある置き場所（TknVaultの `working/actions/<作った年>/` など）では、年のフォルダまで渡す。なければ、`--write` のときに作る |
| `--meta` | なし（必須） | メタデータのJSON |
| `--title` | なし（必須） | Actionの題（日付なし）。ファイル名は `<作った日> <題>.md` になる |
| `--body` | 本文のひな形（`templates/body.md`） | 本文のMarkdown |
| `--created` | 今の時刻 | `created`・`updated` の日時（`2026-12-09T08:00:00+09:00` の形） |
| `--write` | なし（dry-run） | ノートを書く |
| `--report` | なし | 結果のJSONを書くファイル（まだないもの） |

- Frontmatterの文字列は、`type` と `noteId` のほかは、二重引用符で囲んで書く。TknVaultの整形（`normalize`）が直さない形である。
- 結果のJSON（標準出力）は、`written`・`path`・`title`・`created`・`noteId`・`folderExists`・`bodyFromTemplate` を持つ。dry-runでは、作るノートの全文 `content` も出る。止めたときは `errors` に理由があり、終了コードは2。`--report` のファイルだけを書けなかったときも `errors` と終了コード2になるが、ノートは作ってあり、`written` は `true` である（`written` で確かめる）。
- 止める条件：
  - メタデータに、スクリプトが入れる項目（`type`・`schemaVersion`・`title`・`created`・`updated`・`noteId`・`completed`）か、知らない項目がある。
  - `generator` がない。
  - `status`・`priority`・`nextBy`・`reviewStatus` が、決まった値でない。`status` が終了の値（`Completed`・`Done`・`Closed`）である。
  - `tags` が6個以上か、大文字（ASCII以外の文字の大文字も）・空白・`/` を含む。
  - `repositories` にパスやURLがある。
  - 題が日付で始まる。
  - 本文にFrontmatterか `# タイトル` がある。
  - `--created`・`started`・`dueDate` が、決まった形でないか、実在しない日付・時差（`+09:60` など）である。
  - `--meta`・`--body` のファイルを読めない（UTF-8でない、`--meta` がJSONでない）。
  - ファイル名が200 bytesを超える。同じファイルがある。`--report` が、既にあるファイルか、作るノート自身である。

## 既にあるActionを変える

`Log` の行の追加より大きい変更（作業の追加、判断待ち、`status`、本文の直し）は、references/records.md の「既にあるActionでAIが変えてよい範囲」と「変えた場所の記録」に従う。変える前に、そのファイルに未commitの変更がないかを確かめ、本人やほかのsessionの編集を上書きしない。

## 返答

作った・変えたActionへのリンク、置き場所を決めた根拠（本人の指示・指示書・Vault）、置き場所のフォルダだけの事柄や作成コマンドに従ったか、足した行、`nextBy`・`nextStep` の今の値を短く伝える。
