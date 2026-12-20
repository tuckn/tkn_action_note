# create-action-note — 作業の決定・現状を、どのフォルダでもActionノートに記録する

作業の決定・現状を記録するActionノートを、探す・読む・作る・書き足すSkill。
ノートの形（type `action`、版 `1.6.0`）と、Actionの書き方の正本は、このSkillにある。作者のVault（TknVault）のActionも、この形である。
AIが読む手順（`SKILL.md`・`references/`・`templates/`・`scripts/`）は、作者の環境を名指ししない（2026-12-20から）。作者の環境の事情は、このファイルにだけ書く。
このファイルは、正本を読む人のための説明で、配備先へはコピーしない。
AIが従う手順の正本は [SKILL.md](SKILL.md) と `references/` にある。

## 生い立ち

Actionの書き方は、TknVaultの Action Note Spec にだけあり、Vaultのない所では読めなかった。
会社のプロジェクトの作業フォルダ（Gitのリポジトリ）では、「リポジトリの中のファイルだけで完結させる」ために、Actionをその作業フォルダに置く（リポジトリ `tkn-agent-harness` の `docs/handoffs/project-workspace-template.md` にある、作業フォルダの型の案）。
そこで、Actionの置き場所は作業フォルダの `AGENTS.md` で決め、作り方・書き方は専用のSkillにする、と本人が決めた（2026-12-04〜05）。TknVaultも、1つのプロジェクトのように扱う。

最初の版（2026-12-09）は、Action Note Spec からVaultの外でも要る所を写し、置き場所のフォルダに手順や仕様があればそちらに従う形にした。書き方が2か所にあり、片方を変えるともう片方も合わせる必要があったため、同じ日に本人が「Actionノートの書き方については1つのSkillに統合したい。TknVaultはそのSkillを参照するようにしたい」と決めた。

- 書き方（どのフォルダでも要る決まり）の正本は、このSkillの `references/` にある。`action-format.md`（ノートの形）、`records.md`（記録の行・判断待ち・現在地・変えてよい範囲・本人が確かめる差分）、`unattended.md`（本人がその場にいない処理と差分案のブロック）。本文のひな形 `templates/body.md` は、任意の見出し・ラベル・案内文までそろえたフルセットである。Vaultには、ひな形を置かない（2026-12-20から）。
- Vaultの Action Note Spec には、Vaultだけの事柄（`working/actions/{year}` の置き方、Baseでの一覧、親から子へのリンク、古い形のActionの読み方）だけを残した（2026-12-16に、さらに薄くした。下の「決まりの経緯」）。ほかの仕様が節へのリンクで使う見出しは、このSkillを指す短い節として残した。
- Vaultでも、Actionを `scripts/create_note.py` で作る（2026-12-09に本人が決めた。このPCでは、ほとんどのActionをVaultに置くので、Skillの既定の処理だけでVaultに合うノートを作れるようにするため）。同じ日の前の版は、Vaultでは共通の作成コマンド `scripts/frontmatter/create.cjs` で作るとしていた。スクリプトは、Vaultの整形（`normalize`）が直さない形（`type` と `noteId` のほかの文字列を二重引用符で囲む）で書く。スクリプトはVaultのschemaを読まない。Vaultのschemaは、既にあるActionの整形と検査のために残っているもので、こちらで項目・順・値を変えたら、Vaultのschemaも合わせるかを本人に確かめる（Vaultの `scripts/frontmatter/operations.md` の「actionのschema」）。Vaultのschemaにだけある任意の項目（`aliases`・`cover`・`nouns`）は、スクリプトでは書けない（要るときは、作った後に足す）。`create.cjs` は、ほかのtypeのノートのためにVaultに残っているが、Actionは作れない（2026-12-20から）。
- 本文のひな形は、このSkillの `templates/body.md` だけにある。2026-12-20までは、QuickAddが使うVaultのひな形（`templates/bodies/template-body-action.md`）にも同じ内容を置き、両方を合わせていた。QuickAddの `Action` と一緒に消したので、ひな形を変えても、Vaultの側で合わせるものはない。
- いつ使うか（きっかけ）は、2026-12-20から、`SKILL.md` の「いつ使うか」と説明（`description`）にある（下の「決まりの経緯」）。それまでは、グローバルの指示書の節「作業の決定・現状の記録（Action）」にだけ書き、このSkillには写していなかった。この節の正本は、リポジトリ `tkn-agent-harness` にある。
- 2026-12-20に、このSkillの正本を、リポジトリ `tkn-agent-harness` の `user/skills/create-action-note/` から、このリポジトリ（`tkn_action_note`）へ移した。各AIの読む場所へ配るのは、前と同じく `tkn-agent-harness` の `tools/deploy.py` である。
- 決まりの経緯は、下の「決まりの経緯」に置く。`SKILL.md` と `references/` には、手順と決まりだけを書く。

## 決まりの経緯

Action Note Spec（2026-12-06の版）にあった、決まりの日付と理由を移した。日付は本人が決めた日。経緯のノートは、TknVaultのActionの名前で示す。

- 2026-10-25：Actionの決まりを、Vault全体仕様から Action Note Spec に分けた（意味は変えていない）。
- ファイル名を `<yyyyMMdd> <title>.md` にしたのは、Wikiリンクで呼ぶ名前を短く保つため。`title` にリポジトリ名を入れるのは、AIが作業対象のリポジトリからActionを探せるようにするため。
- `nextBy`・`nextStep` は版1.3.0で、`repositories` は版1.4.0で足した。`nextBy: ai` の意味（AIのsessionを始める必要がある）は、2026-11-07に明確にした。
- 決定・現状の記録：2026-11-03から試し、2026-11-07に本人の評価を経て正式に採った。同じ日に、本人がActionを読んだ後の動線（何をし、何を判断し、詳細がどこにあるか）を見直し、本人の判断が要る提案を `Gaps & Actions` の「判断待ち」に置き、記録の行を経緯の記録に絞った。
- 2026-11-05：現在地（`nextBy`・`nextStep`）を足し、2026-11-07に改めた。本人はBaseでこの2つを見て、次に何を頼むかを決める。
- 2026-11-07：判断待ちを `Gaps & Actions` の末尾に置くのは、ほかの作業・隔たりとの境に見出しを足さずに済み、消したときに跡が残らないため。チェックを付けた後にハブのsessionへ伝えること、本人に判断を求めるときの書き方も、この日に足した。
- 2026-11-07：Claude Codeの会話の根拠に、sessionを開くリンクを添えることにした。
- 2026-11-09：記録の行の形を今の形（`- <種類> (<主体>): …`）にした。種類を大文字の英語にするのは、決まった少数の語であることが本文と見分けやすく、検索しやすいため（TODO・FIXMEやログのINFO・ERRORと同じ慣習）。主体を `user` にするのは、Frontmatterの `nextBy: user` と同じ語で、書くのがAIでも処理でも意味が変わらないため。
- 2026-11-13：記録の行の置き場を `Notes` から新しい区分 `Log` に移し、`Notes` を本人のメモに戻した。本人の日記のような文と、AIが実施・確認した事実の行が混じり、本人が読みにくくなったため。
- 2026-11-13：隔たりは要るときだけ書くことにした。上位の願い（Vision）は本文に書かず、`objectives` で示すことにした。
- 2026-11-13：ContextとGoalを太字のラベルで分けた。本人がContextを手で書くときは、背景 → 現状 → 論点の順に書き、Why nowは思いついたら書く。AIが書くContextは細かい事実を並べた形になりやすく、本人の気持ちが入る論点・Why now・To-Beは、AIには分からないことが多い。ラベルで、本人が読むときに区切りを見分けやすくし、本人が書き足す場所を決めておくため。ラベルを見出しにしないのは、リンクしたり飛んだりする単位ではないためと、`###` に `### Sources`・`### 判断待ち`・Logの日付などの役目があるため。
- 2026-11-13：AIが、`Notes`・`Log` 以外の本文とFrontmatterを、今の状態に合わせて書き換え・削除してよいことにした（本人の文を含む）。本人の文だけでなく、AIが書いた文も古いまま残り、文量が膨大になることがあるため。変えてよい範囲は、2026-11-04・2026-11-07にも改めた。
- 2026-11-19：`Background`・`As-Is` は、対策にまだ何も手を付けていない時点の状態で書くことにした。なぜやるのかは、対策前の状態を読んで分かるため。
- 2026-11-05：本人がその場にいない処理の決まり（差分案のブロック）を改めた。判断待ちとの使い分けは、2026-11-07に足した。
- 2026-11-20：TknVaultでAIがActionを作るときに、共通の作成コマンドと本文のひな形を使うことにした（作成コマンドは、2026-12-09に、このSkillのスクリプトに替えた）。
- 2026-11-28：AIが作るActionに、`generator` と `reviewStatus` を必ず書くことにした。作ったAIが2項目を書かなかったAction（`20261125 文字起こしを生成AIで直す機能を作る tkn_audio_transcriber`）がきっかけ。
- 2026-12-06：AIが作業の項目にチェックを付けるときに、終えた日 `✅ YYYY-MM-DD` を添えることにした。Actionの完了より小さく、`Log` の行より大きい粒度で、終えた作業を日ごとに数えて見せるため（`20251103 TknFHSのデータで日々の完了をGitHubの草のように視覚化する`）。Dataviewは、この形をその項目の完了日（`completion`）として読む。
- 2026-12-09：Actionの書き方の正本を、このSkillの1か所にした（上の「生い立ち」）。同じ日に、会話の根拠を、Claude Codeだけでなく、Codex・Antigravityなども、開くリンクが得られれば添え、得られなくても後から辿れるように会話のIDを必ず書くことにした。本文のひな形は、Vaultのひな形と同じフルセット（必須の入力欄ではない）にした。
- 2026-12-12：`completed` の扱いを明確にした。過去のActionを後から完了・終了にする場合は、操作日時ではなく当時の完了日（想定でも近い日。時刻不明なら `YYYY-MM-DD` のみ）を入れ、推測に自信がないときは本人に確認する（リアルタイムで完了したときだけその日時を入れる）。あわせて、旧版 `schemaVersion` のActionでも宣言版を変えず `reviewStatus: "unreviewed"` を足してよい旨を `records.md` に補った。
- 2026-12-12：`priority` の `P0: Critical` を、このSkillとTknVaultのschemaが見落として拒んでいたのを修正し、版を1.6.0にした。この値は、Skillを作る前から運用されていた（TknVaultのActionの21件）（`20261212 Actionのpriorityの P0 Critical を見落としていたschemaとSkillを修正する tkn-agent-harness`）。
- 2026-12-16：Vaultの Action Note Spec を薄くした。本人が確かめる差分の基準（最後に `accepted` だったcommit）と、`accepted` の変更を先にcommitする決まりを、Vaultだけの事柄ではないので `records.md` に移した。Vaultで作った後の `audit` と `normalize --dry-run` の確認はやめた。スクリプトとVaultのschemaのずれを自動で見つける仕組みも足さない。依存関係を増やさず、TknVaultを知識・判断・記録の役割にし、処理はCLIやSkillに移す方針のため（`20261209 Actionノートを作り記録するSkill create-action-noteを作って配る tkn-agent-harness`）。
- 2026-12-18：作業の途中で本人がActionのファイル名を変えたときに、AIが `noteId` で探し直すことにした。本人はActionのファイル名を変えることがあり、AIは会話の中でActionをパスで覚えているため。古いパスに書くと、ファイルがないときに新しく作る書き方では、黙って別のActionができて記録が2つに分かれる。`noteId` はどの処理でも変えないので、ファイル名・`title`・フォルダが変わっても同じActionを指す（`20261209 Actionノートを作り記録するSkill create-action-noteを作って配る tkn-agent-harness`）。
- 2026-12-19：親のAction（関連するActionをまとめるもの）には、個々の作業の記録を書かず、その作業を直接に扱うActionに書くことにした（本人の決定）。目的の広い親のActionがどの作業にも当てはまって見え、AIが細かい実行記録をそこへ書くことが続いたため。

- 2026-12-20：Skillの正本を、専用のリポジトリ `tkn_action_note` に移した（本人の決定）。Actionは、作業の進捗と結果を複数のAIエージェントの間で共有するためのもので、1つのAIハーネスに閉じ込めないため。この後、TknVaultへの依存を減らし、決定論的な処理をCLIと設定ファイルへ移し、準備ができたら公開する（公開の優先度は高くない）。
- 2026-12-20：本人が確かめる差分の基準を探すコマンドを、値が二重引用符付き（`reviewStatus: "accepted"`。スクリプトが書く形）でも合い、ファイル名が変わる前のcommitも辿る形に直した。前のコマンドは、引用符付きの値に合わず、基準を見つけられなかった。スクリプトは、実在しない時差、ASCII以外の大文字のタグ、UTF-8でない入力、書けない `--report` を、黙って通す・例外で落ちる代わりに、`errors` で返すようにした（リポジトリを分けたときのCodexのレビューの指摘。本人が直すと決めた）。
- 2026-12-20：AIが読む手順から、作者の環境（TknVault、会社用のVault、共通規約、ほかのSkillの名前）を名指しする記述を外した（本人の決定。公開に向けて、TknVaultへの依存を減らすため）。指示書に置き場所がないときは、「利用者共通の指示書が決める既定の置き場所」を使う、と書いた。作者の環境では、グローバルの指示書の節が、記録用のVaultの `working/actions/` をその置き場所に決めているので、動きは変わらない。Vaultだけの事柄（年のフォルダ、Action Note Spec への行き方、整形との関係）は、Vaultの `AGENTS.md`・Action Note Spec・`scripts/frontmatter/operations.md` にある。名指しが戻らないことは、テストで確かめる。
- 2026-12-20：決まった形の処理（探す、現在地を読む、`Log` に行を足す、現在地を直す、新しく作る）を、CLI `tkn-action-note`（版0.1.0）に移し、置き場所を設定ファイルで持てるようにした（本人の決定。Skillを、CLIを包む薄い手順にする方針のため）。日付の見出しの位置、`updated`・`reviewStatus`、終了のときの `completed`、`noteId` での探し直しは、AIが手で行うと守り損ねることがあった。CLIを入れていないPC（会社のPCなど）でもSkillが止まらないように、CLIがないときの手順を残し、Actionを作るスクリプトはパッケージの中のファイルと同じ内容にした。下の図は、CLIでの置き場所の確認と、CLIがないときの記録の流れを示す。CLIがあるときは、図の「探す」「Logに行を足す」「作る」を、CLIのコマンドが行う。
- 2026-12-20：CLIの設定で、ファイル名の先頭の形（`file_name_prefix`）、フォルダの分け方（`folder_pattern`）、名前付きの複数の置き場所（`places`・`default_place`）を決められるようにした（本人の依頼。CLIの版0.2.0と0.3.0）。版0.4.0で、Frontmatterの項目を足す・外す設定（`frontmatter`）と、本文のひな形の差し替え（`body_template`）も足した。項目は、核（外せない）・標準（外せる）・独自（足せる）の3層に分けた。`activities`・`projects`・`objectives`・`roles` は作者のノートの体系に由来する項目だが、作者のVaultと会社のPCのSkillが今の形に頼っているので、既定には残し、設定で外せるようにした。置き場所ごとに形を変えられる。置き場所の指示書が形を決めているときは、設定より指示書を優先し、引数で渡す。どの置き場所のActionか分からないときは、`find --all-places` で全部を探す。
- 2026-12-20：きっかけ（いつActionを探し、いつ記録するか）を、Skillの中（`SKILL.md` の「いつ使うか」と `description`）に持たせた（本人の決定。「指示書でなく、作業フォルダにこのSkillがあれば動く」形にするため）。指示書に決まりがあれば、そちらが先である。作者の環境では、グローバルの指示書の節が今もきっかけを決めている。同じ日に、`activities`・`projects`・`objectives`・`roles` を既定の項目から外した（本人の決定。最近使っておらず、要るときは手かAIで足す。CLIの版0.5.0）。ライセンスはMIT、文書は日本語、と本人が決めた。
- 2026-12-20：Actionに書く文章の言語を、置き場所の指示書 → CLIの設定の `language` → 会話の言語、の順に決めることにした（本人の決定。CLIの版0.6.0）。会話の言語から自動で設定に書く案は採らず、残すかを本人に提案する形にした（1回の会話の言語で、置き場所の言語が固定されないようにするため。私の提案を本人が承認した）。CLIが書く行とひな形の案内文を、日本語のほかの言語にするのは、まだ作っていない。
- 2026-12-20：TknVaultから、Actionを作る・整える仕組み（QuickAddの `Action`、本文のひな形、`create.cjs` のaction、Vault用のSkill `format-action-note`・`fill-action-frontmatter`）を外した（本人の決定。TknVaultをActionの置き場所だけにするため）。Vaultのschemaは、既にあるActionの整形と検査のために残し、新しく作ることだけを止めた。
- 2026-12-21：このSkillが前提にするCLIの版を、`SKILL.md` のFrontmatterの `metadata` に `requires-cli-tkn-action-note: ">=0.6.0,<0.7.0"` と書いた（本人の決定）。前は、0.2.0〜0.5.0の版ごとに知らない設定と引数を文章で並べ、古いCLIでも使える処理はCLIで行っていた。版が上がるたびに列挙が伸び、読む量が増えるため、下限より古いCLIは、ないものとして手で行う形にした。上限以上なら、Skillの写しが古いかもしれないことを本人に伝える。形は、共通規約 `tkn-development-standards` の `docs/skill-and-cli.md`（SkillとCLIの組の規約）に従う。Skillの写しとCLIが別々の道で各PCに届き、版のずれを `tkn-agent-harness` の仕組みが、配った写しの `SKILL.md` から読むため（`20261221 SkillとCLIと設定を1つのモジュールとしてSkillに版の決まりを持たせる tkn-agent-harness`）。CLIの版を上げたら、同じ変更でこの範囲も直す（テストで確かめる）。
- 2026-12-21：CLI 0.7.0 で設定の形を 2.0.0 にし、置き場所の項目を `places` の中だけに書くようにした（本人の決定）。以前は最上位の値が、名前のない置き場所と、各場所が受け継ぐ値の2役を持ち、設定の形からどこで値が決まるかを読めなかった。作者の共通規約（設定とデータの規約）の項目の構造・項目の決め方に合わせた。同時に、SkillとCLIの組の規約に従い、CLIが読める設定の版の範囲 `supported_schema_versions` と版の誤りを示す `config_errors` をCLIの出力に足した。

## 流れ

図の枠は、推論するもの（AI）と、推論しないもの（スクリプト）と、データを分ける。

```mermaid
sequenceDiagram
    actor U as 本人
    box rgba(255, 88, 0, 0.12) 推論する
        participant A as AI（Claude Code・Codex・GitHub Copilot・Antigravity）
    end
    box rgba(0, 160, 80, 0.10) 推論しない
        participant C as tkn-action-note（使えるとき）
        participant S as scripts/create_note.py（置き場所が別の作成コマンドを決めていれば、それ）
    end
    box rgba(0, 120, 255, 0.10) データ
        participant R as このSkillの references（書き方の正本）
        participant I as 開いているフォルダの指示書
        participant P as 置き場所のフォルダの指示書と資料
        participant F as Actionの置き場所
    end

    U->>A: 作業の依頼、または「Actionに記録して」
    A->>I: Actionの置き場所が書いてあるか
    opt 指示書に指定がなく、CLIが使える
        A->>C: where --json
        C-->>A: 選んだ置き場所と全候補、または設定の誤り
        opt どの置き場所か分からない
            A->>C: find --all-places
            C-->>A: 各候補のパスと置き場所の名前、探せなかった場所
        end
    end
    opt 指示書にも設定にもない
        A->>A: 利用者共通の指示書が決める既定の置き場所を使う（作者の環境では、記録用のVault）
    end
    opt それもない
        A->>U: 置き場所を尋ねる
        U-->>A: 置き場所
    end
    A->>P: そのフォルダだけの事柄があるか（作者のVaultでは Action Note Spec）
    A->>R: 要る所を読む（形・記録の行・判断待ち・現在地・変えてよい範囲）
    A->>F: 対応するActionを探して、現在地を読む
    alt 見つかった
        A->>A: パスと noteId を覚える
        opt 作業の途中で、覚えたパスにファイルがない（本人が改名・移動した）
            A->>F: noteId で探し直して読み直す（古いパスに書いて新しく作らない）
        end
        A->>F: Logに行を足す。区切りで nextBy・nextStep を直す
    else 見つからない
        A->>U: 新しく作るかを確かめる
        U-->>A: 作る
        opt 置き場所に既にあるActionがある
            A->>F: 1件読み、リンクと description の書き方を合わせる
        end
        A->>A: 下書き（Frontmatterの一部と本文）を一時フォルダに書く
        A->>S: dry-run
        S-->>A: 作るパス・全文・errors
        A->>S: 書き込む
        S->>F: Actionを作る（上書きしない）
        A->>F: 読み直して、リンクが辿れることを確かめる（置き場所が決める確認があれば、それも）
    end
    A-->>U: Actionのリンク、置き場所の根拠、足した行、現在地
```

## 依存するもの

「ないとき」は、SKILL.mdに書いてある動きである。
書いていないものは、グローバルの指示書の既定に従い、その手順の前で止めて、何がないかを本人に伝える（「止めて伝える（既定）」）。

| 依存するもの | 種類・場所 | 使う処理 | ないとき |
| --- | --- | --- | --- |
| `tkn-action-note` | CLI（このリポジトリのパッケージ。`uv tool install` で入れる） | 探す、現在地を読む、`Log` に行を足す、現在地を直す、新しく作る。利用者と作業フォルダの設定の `places` から選び、設定の版の誤りは `config_errors` で確認する。求める版は `SKILL.md` のFrontmatterの `metadata` | 止めずに、同じ処理を手順のとおり手で行う。新しく作るときは `scripts/create_note.py` を使う。下限より古いとき、設定の版の誤りで止まるときも同じ。上限以上なら、使ったうえで、Skillの写しが古いかもしれないことを伝える |
| `uv` か `python`（3.11以上） | CLI | `scripts/create_note.py` を流す（標準ライブラリだけ） | `uv` がなければ `python` で流す。どちらもなければ、止めて伝える（既定） |
| 開いているフォルダの指示書 | `AGENTS.md`・`CLAUDE.md`・`.github/copilot-instructions.md` など | Actionの置き場所を決める | 利用者共通の指示書が決める既定の置き場所を使う |
| 利用者共通の指示書（グローバルの指示書） | AIエージェントごとの場所。作者の環境では、節「作業の決定・現状の記録（Action）」が、きっかけと、既定の置き場所（記録用のVaultの `working/actions/`）を決める | いつ記録するか。フォルダの指示書に置き場所がないときの置き場所 | 置き場所は、本人に尋ねる |
| 置き場所のフォルダの指示書と資料 | 置き場所のあるリポジトリ・Vaultの `AGENTS.md` など。作者のVaultでは Action Note Spec | そのフォルダだけの事柄と、作った後の確認を確かめる | このSkillだけに従う |
| `rg` | CLI | Actionを探す | 止めて伝える（既定） |

## 確かめ方

- `python -m unittest discover -s tests -p test_create_action_note.py`（このリポジトリの `tests/`）：dry-runで書かないこと、項目の順、空の項目、Frontmatterの全文がVaultの整形の直さない形であること、LF・BOMなし、上書きしないこと、本文のひな形（フルセット）、AIが読む手順が作者の環境を名指ししないこと、止める条件（実在しない日付と時差、大文字のタグ、UTF-8でない入力）、`--report` を書けなくてもノートを作ったことが結果で分かること、references の間のリンクが切れていないこと、差分の基準を探すコマンドが引用符付きの値と改名の前のcommitを見つけること、`SKILL.md` の求めるCLIの版の範囲に、このリポジトリのCLIの版が入ること。
