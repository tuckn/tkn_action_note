# tkn_action_note

作業の決定・現状を、Actionノート（Frontmatter付きのMarkdown）に記録するための、AIエージェント用のSkillを置くリポジトリです。

Actionノートは、1つの作業の決定・現状の正本です。
Claude Code・Codex・GitHub Copilot・Antigravityなど、どのAIエージェントも同じActionノートを読み書きします。
作業の進捗と結果を、1つのAIアプリの会話やメモリーに閉じ込めず、自分の手元のMarkdownとして持つための仕組みです。

- タスク管理のサービスやUIは要りません。要るのは、Markdownを置くフォルダと、Skillを読めるAIエージェントです。
- Actionノートは、ノートを集めるフォルダ（Obsidianの保管庫など）にも、個別のプロジェクトの作業フォルダにも置けます。置き場所は、作業フォルダの指示書（`AGENTS.md` など）で決めます。
- Actionノートには、次に動くのが本人かAIか（`nextBy`・`nextStep`）、本人の判断を待つこと（判断待ち）、決定・実施・確認の記録（`Log`。根拠の会話のIDを添える）を書きます。

今は非公開です。公開できる形に整えている途中です。AIエージェントが読む手順は、作者の環境を名指ししません。Skillの `README.md`（生い立ちと決まりの経緯）には、作者の環境（TknVault）の事情が残っています。

## 構成

| パス | 内容 |
| --- | --- |
| [skills/create-action-note/](skills/create-action-note/) | Skillの正本。`SKILL.md`（手順）、`references/`（Actionノートの書き方の正本）、`templates/body.md`（本文のひな形）、`scripts/create_note.py`（Actionノートを作るスクリプト） |
| [skills/create-action-note/README.md](skills/create-action-note/README.md) | Skillの生い立ち、決まりの経緯、処理の流れの図、依存するもの。AIエージェントへは配らない |
| [tests/](tests/) | スクリプトと、Skillの中のリンクのテスト |
| [CHANGELOG.md](CHANGELOG.md) | 変更の記録 |

## 使う

Skillのフォルダ `skills/create-action-note/` を、AIエージェントのSkillの置き場所へ写します（直下の `README.md` は写さなくてかまいません）。

作者の環境では、リポジトリ `tkn-agent-harness` の `tools/deploy.py` が、このリポジトリのcloneから各AIエージェントの置き場所へ配ります。
このリポジトリでSkillを直しても、配り直すまで、配った先の写しは前のままです。

AIエージェントがいつActionノートを探し、いつ記録するか（きっかけ）は、Skillではなく、AIエージェントの指示書に書きます。
作者の環境では、`tkn-agent-harness` のグローバルの指示書の節にあります。

Actionノートを作るスクリプトは、Python 3.11以上の標準ライブラリだけで動きます。引数と止める条件は、[SKILL.md](skills/create-action-note/SKILL.md) の「新しく作る」にあります。

## テスト

```powershell
python -m unittest discover -s tests
```

## これから

- 作者の環境（TknVault）への依存を減らす。AIが読む手順からは外した（2026-12-20）。残るのは、Skillの `README.md` の経緯と、Frontmatterの項目のうち作者のノートの体系に由来するもの（`activities`・`projects`・`objectives`・`roles`）。
- 決定論的な処理（探す、`Log` に行を足す、現在地を直すなど）を、CLIと設定ファイル（`~/.tkn/tkn_action_note/`）へ移す。今は、CLIも設定ファイルもない。
- 準備ができたら公開する。
