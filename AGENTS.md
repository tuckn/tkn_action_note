# AGENTS.md

このリポジトリは、Actionノートを作り記録するSkill `create-action-note` の正本を置く。全体は [README.md](README.md) を参照する。

- 公開する予定がある（今は非公開）。個人の絶対パス、ホスト名、実在のノートの中身を、Gitで管理するファイルに書かない。例のパスは `C:\path\to\...` の形にする。
- 作者の環境（TknVault）だけの事柄を、新しく `SKILL.md`・`references/` に書き足さない。依存を減らす途中のため。置き場所のフォルダだけの事柄は、その置き場所の資料に書く。
- `SKILL.md` と `references/` には、手順と決まりだけを書く。決まりの日付と理由は、Skillの `README.md` の「決まりの経緯」に書く。Skillの手順や依存するものを変えたら、同じ `README.md` の図と表も直す。
- いつ記録するか（きっかけ）、commit、回答の言語など、どの作業にも効く決まりは、このSkillに書かない（AIエージェントの指示書に書く）。
- Actionノートの形（項目・順・値）を変えるときは、`scripts/create_note.py`、`references/action-format.md`、`templates/body.md`、テストを合わせる。TknVaultのschemaと本文のひな形は、Vaultの側で合わせる必要があるので、本人に伝える。
- 各AIエージェントの置き場所へ配るのは、リポジトリ `tkn-agent-harness` の `tools/deploy.py` である。配った先のSkillのフォルダを直接編集しない。ここで直してcommitしたら、配り直すかを本人に確かめる。
- スクリプトかSkillの文書を変えたら、`python -m unittest discover -s tests` を流す。
- テキストは、LF・BOMなしのUTF-8。
- 作業ファイルは `.local/`（Git管理外）に置く。
- 変更をcommitするときは、同じcommitで [CHANGELOG.md](CHANGELOG.md) に書く。pushは、本人に頼まれたときだけ行う。
