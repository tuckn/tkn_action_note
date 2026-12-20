# Changelog

## Unreleased

- AIが読む手順（`SKILL.md`・`references/`・スクリプトの説明）から、作者の環境を名指しする記述を外した（本人の決定。公開に向けて、TknVaultへの依存を減らすため）。
  - 置き場所：指示書に置き場所がないときは、「記録用のVaultの `working/actions/`」ではなく、「利用者共通の指示書（グローバルの指示書）が決める既定の置き場所」を使う、と書いた。それもなければ、前と同じく本人に尋ねる。
  - 外したもの：TknVaultと会社用のVaultでの Action Note Spec への行き方、TknVaultの年のフォルダの例、TknVaultの整形（`normalize`）への言及、共通規約のMarkdown記述規約の場所、作者のほかのSkill（`search-genai-chats`・`create-ai-answer-note`・`format-action-note`）とリポジトリの名前。きっかけ（いつ記録するか）は、「AIエージェントの指示書に従う」と書いた。
  - 影響：作者の環境では、グローバルの指示書の節が既定の置き場所（記録用のVault）を決めているので、動きは変わらない。利用者共通の指示書に既定の置き場所を書いていない環境では、フォルダの指示書にもなければ、置き場所を尋ねられる。Skillの説明（`description`）が変わる。
  - 作者の環境の事情は、Skillの `README.md`（配らない）にだけ残した。名指しが戻らないことを、テストで確かめる。
- 本人が確かめる差分の基準（Actionが最後に `reviewStatus: accepted` だったcommit）を探すコマンドを直した（`references/records.md`。本人の決定）。
  - 前のコマンド（`-G"^reviewStatus: accepted"`）は、スクリプトが書く二重引用符付きの値（`reviewStatus: "accepted"`）に合わず、基準を見つけられなかった。`-G"^reviewStatus: .?accepted"` にした。
  - `--follow`・`--name-status`・`-c core.quotepath=false` を足し、本人がファイル名を変えた・移した前のcommitと、そのcommitでのパス（日本語の名前も、そのまま）が分かるようにした。比べ方は、`git diff "<基準>:<基準の時点のパス>" -- "<今のパス>"` にした。基準のcommitのファイルの中身と今のファイルを直接比べるので、名前が変わっていても、中身が大きく変わっていても比べられる。
- `scripts/create_note.py`：次の入力を、通す・例外で落ちる代わりに、`errors` と終了コード2で返すようにした（本人の決定）。
  - 実在しない時差（`+09:60`、`+24:00` など）のある `--created`・`started`・`dueDate`。前は、そのままFrontmatterに書いていた。
  - ASCII以外の大文字を含むタグ（`Äpfel`、`ℂode` など）。前は通していた。
  - UTF-8でない `--meta`・`--body`（Windows PowerShell 5.1が書くUTF-16など）。前は、例外で落ち、結果のJSONが出なかった。
  - `--write` でノートを作った後に `--report` を書けなかった場合。前は、例外で落ち、ノートを作ったかどうかが結果から分からなかった。今は、`errors` に理由が入り、`written` は `true` のまま返る（終了コードは2）。ノートそのものを書けなかったときも、`errors` で返り、書きかけのファイルは残さない。
  - 影響：呼ぶ側は、終了コード2のときも `written` を見て、ノートができたかを確かめる。`SKILL.md` の「止める条件」に書いた。
- リポジトリを作った（2026-12-20。本人の決定）。Actionノートを作り記録するSkill `create-action-note` の正本を、リポジトリ `tkn-agent-harness` の `user/skills/create-action-note/` から、このリポジトリの `skills/create-action-note/` へ移した。テスト `tests/test_create_action_note.py` も移した。
  - 始めたときの中身：`SKILL.md`（置き場所の決め方、探す・読む・`Log` に行を足す・新しく作る・変える手順）、`references/`（Actionノートの書き方の正本。type `action`、schemaVersion `1.6.0`）、`templates/body.md`（本文のひな形）、`scripts/create_note.py`（Actionノートを作るスクリプト。Pythonの標準ライブラリだけで動く）。
  - 理由：Actionは、作業の進捗と結果を複数のAIエージェントの間で共有するためのもので、1つのAIハーネスのリポジトリに閉じ込めないため。この後、作者の環境（TknVault）への依存を減らし、決定論的な処理をCLIと設定ファイルへ移し、準備ができたら公開する。
  - 影響：Skillの手順・書き方・スクリプトは、移す前と同じ（AIエージェントへ配る中身は変わらない）。Skillの `README.md`（配らない）は、ほかのリポジトリの文書へのリンクを文に直し、移したことを書き足した。各AIエージェントへ配るのは、前と同じく `tkn-agent-harness` の `tools/deploy.py` で、このリポジトリのcloneから読む。Skillを直すときは、このリポジトリで直す。
  - `tkn-agent-harness` での、移す前の変更の履歴は、そのリポジトリのGitの履歴とCHANGELOGにある（このリポジトリには持ち込んでいない）。
