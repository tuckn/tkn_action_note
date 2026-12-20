# Changelog

## Unreleased

- リポジトリを作った（2026-12-20。本人の決定）。Actionノートを作り記録するSkill `create-action-note` の正本を、リポジトリ `tkn-agent-harness` の `user/skills/create-action-note/` から、このリポジトリの `skills/create-action-note/` へ移した。テスト `tests/test_create_action_note.py` も移した。
  - 始めたときの中身：`SKILL.md`（置き場所の決め方、探す・読む・`Log` に行を足す・新しく作る・変える手順）、`references/`（Actionノートの書き方の正本。type `action`、schemaVersion `1.6.0`）、`templates/body.md`（本文のひな形）、`scripts/create_note.py`（Actionノートを作るスクリプト。Pythonの標準ライブラリだけで動く）。
  - 理由：Actionは、作業の進捗と結果を複数のAIエージェントの間で共有するためのもので、1つのAIハーネスのリポジトリに閉じ込めないため。この後、作者の環境（TknVault）への依存を減らし、決定論的な処理をCLIと設定ファイルへ移し、準備ができたら公開する。
  - 影響：Skillの手順・書き方・スクリプトは、移す前と同じ（AIエージェントへ配る中身は変わらない）。Skillの `README.md`（配らない）は、ほかのリポジトリの文書へのリンクを文に直し、移したことを書き足した。各AIエージェントへ配るのは、前と同じく `tkn-agent-harness` の `tools/deploy.py` で、このリポジトリのcloneから読む。Skillを直すときは、このリポジトリで直す。
  - `tkn-agent-harness` での、移す前の変更の履歴は、そのリポジトリのGitの履歴とCHANGELOGにある（このリポジトリには持ち込んでいない）。
