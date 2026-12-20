# AGENTS.md

このリポジトリは、Actionノートを作り記録するSkill `create-action-note` の正本を置く。全体は [README.md](README.md) を参照する。

- 公開する予定がある（今は非公開）。個人の絶対パス、ホスト名、実在のノートの中身を、Gitで管理するファイルに書かない。例のパスは `C:\path\to\...` の形にする。
- AIが読む手順（`skills/create-action-note/` の `SKILL.md`・`references/`・`templates/`・`scripts/`）に、作者の環境（TknVault、作者のほかのリポジトリやSkillの名前、共通規約の場所）を書かない（`tests/` で確かめる）。置き場所のフォルダだけの事柄は、その置き場所の資料に書く。作者の環境の事情を書いてよいのは、Skillの `README.md` だけ。
- `SKILL.md` と `references/` には、手順と決まりだけを書く。決まりの日付と理由は、Skillの `README.md` の「決まりの経緯」に書く。Skillの手順や依存するものを変えたら、同じ `README.md` の図と表も直す。
- いつ使うか（きっかけ）は、`SKILL.md` の「いつ使うか」と説明（`description`）に書く（2026-12-20に本人が決めた。指示書に何も書かなくても、Skillだけで動くようにするため）。指示書に別の決まりがあれば、そちらが先、と書いておく。commit、回答の言語など、Actionに関わらない決まりは、このSkillに書かない。
- 文書（README、CHANGELOG、Skill）は日本語で書く（2026-12-20に本人が決めた）。ライセンスはMIT。Skillのフォルダだけを写して使う人のために、`skills/create-action-note/LICENSE` に、直下の `LICENSE` と同じものを置く（テストで確かめる）。
- Actionノートの形（項目・順・値）を変えるときは、`scripts/create_note.py`、`references/action-format.md`、`templates/body.md`、テストを合わせる。TknVaultには、既にあるActionの整形と検査のためのschemaだけが残っている（本文のひな形は、2026-12-20にVaultから消した）。項目・順・値を変えたら、Vaultのschemaも合わせるかを本人に確かめる。
- 各AIエージェントの置き場所へ配るのは、リポジトリ `tkn-agent-harness` の `tools/deploy.py` である。配った先のSkillのフォルダを直接編集しない。ここで直してcommitしたら、配り直すかを本人に確かめる。
- `skills/create-action-note/scripts/create_note.py` と `src/tkn_action_note/create_note.py` は、バイト単位で同じにする（テストで確かめる）。CLIを入れていないPCでもSkillがActionを作れるように、このファイルは標準ライブラリだけで動かす。直すときは、両方を同じにする。
- コマンドの引数・出力を変えたら、`SKILL.md` の「CLI `tkn-action-note`（あれば使う）」と、`README.md` を合わせる。CLIがないときの手順（手で行う）を、`SKILL.md` から消さない。
- スクリプトかSkillの文書を変えたら、`uv run python -m unittest discover -s tests` と `uv run ruff check .` を流す。
- テキストは、LF・BOMなしのUTF-8。
- 作業ファイルは `.local/`（Git管理外）に置く。
- 変更をcommitするときは、同じcommitで [CHANGELOG.md](CHANGELOG.md) に書く。pushは、本人に頼まれたときだけ行う。
