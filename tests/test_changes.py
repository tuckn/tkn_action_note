"""Pending decisions, ticked tasks, languages, validation and the accepted baseline."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tkn_action_note import editing, review, validation
from tkn_action_note.markdown import Body
from tkn_action_note.notes import Note
from tkn_action_note.wording import EN, JA, wording

NOW = "2026-12-09T08:00:00+09:00"
ID = "12345678-1234-4234-8234-123456789abc"
FRONT = f"""---
type: action
schemaVersion: "1.6.0"
title: "題"
status: "InProgress"
nextBy: "ai"
nextStep: "試す"
completed:
repositories: []
generator: "Example"
reviewStatus: "accepted"
created: "{NOW}"
updated: "{NOW}"
noteId: {ID}
---
"""
BODY = """
## 3. Gaps & Actions

- [ ] 作業A ^a1
  - 注記
- [ ] 作業AB
- [x] 済み

## 4. Notes

## 5. Log

### 2026-12-08

- DONE (Example): 始めた。根拠: 試験
"""
ASK = {"question": "公開するか", "recommend": "する。", "reason": "準備ができた", "details": "試験 1"}
END = {"actor": "user", "text": "公開する。", "basis": "試験 2"}


class ChangeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "ノート.md"
        self.write(FRONT + BODY)

    def write(self, text, newline="\n"):
        self.path.write_bytes(text.replace("\n", newline).encode())

    def text(self):
        return self.path.read_bytes().decode()

    def call(self, name, words=JA, **options):
        options = {"now": NOW, "dry_run": False, "words": words, **options}
        return getattr(editing, name)(Note.read(self.path), **options)

    def close(self, item, kind="DECIDED", **options):
        return self.call("close_decision", item=item, kind=kind, **{**END, **options})

    def test_add_and_resolve_return_to_the_same_body(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=newline):
                self.write(FRONT + BODY, newline)
                self.call("add_decision", **ASK)
                text = self.text().replace("\r\n", "\n")
                self.assertIn(
                    "- [x] 済み\n\n### 判断待ち\n\n- [ ] 公開するか\n"
                    "    - 推奨：する。理由：準備ができた\n    - 詳細：試験 1\n\n## 4. Notes\n", text)
                self.assertIn('nextBy: "user"\nnextStep: "判断待ち1件：公開するか"\n', text)
                self.assertIn('reviewStatus: "unreviewed"', text)
                self.call("add_decision", **{**ASK, "question": "名前は"})
                text = self.text().replace("\r\n", "\n")
                self.assertIn("    - 詳細：試験 1\n- [ ] 名前は\n", text)
                self.assertIn("判断待ち2件：公開するか", text)

                self.close("公開")
                text = self.text().replace("\r\n", "\n")
                self.assertIn("### 判断待ち\n\n- [ ] 名前は\n", text)
                self.assertIn('nextStep: "判断待ち1件：名前は"', text)
                self.close("名前", next_by="ai", next_step="進める")
                expected = BODY + "\n### 2026-12-09\n\n" + "- DECIDED (user): 公開する。根拠: 試験 2\n" * 2
                self.assertEqual(self.text(), Note.read(self.path).render({}, expected.replace("\n", newline)))
                self.assertEqual(Note.read(self.path).get("nextStep"), "進める")
                self.assertEqual(self.text().count("\n"), self.text().count(newline))

    def test_the_last_decision_needs_the_next_step(self):
        self.call("add_decision", **ASK)
        before = self.text()
        for options in ({}, {"next_by": "ai"}, {"next_by": "", "next_step": "続き"}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.close("公開", **options)
        for item in ("ない", "", "作業A"):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.close(item, next_by="")
        with self.assertRaises(ValueError):
            self.close("公開", actor="Example", next_by="")
        self.assertEqual(self.text(), before)
        self.assertTrue(self.close("公開", next_by="", dry_run=True)["diff"])
        self.assertEqual(self.text(), before)
        self.close("公開", kind="DONE", actor="Example", text="取り下げた", next_by="")
        note = Note.read(self.path)
        self.assertEqual((note.get("nextBy"), note.get("nextStep")), (None, None))
        self.assertIn("- DONE (Example): 取り下げた。根拠: 試験 2", note.body)

    def test_remaining_decisions_keep_the_user_next(self):
        self.call("add_decision", **ASK)
        self.call("add_decision", **{**ASK, "question": "名前は"}, next_step="2件を見る")
        self.assertEqual(Note.read(self.path).get("nextStep"), "2件を見る")
        with self.assertRaises(ValueError):
            self.close("公開", next_by="ai", next_step="進める")
        with self.assertRaises(ValueError):
            self.call("add_decision", **ASK)  # the same question twice

    def test_what_belongs_to_a_decision(self):
        part = """### 判断待ち

前置き

- [x] 一つ目
続きの行

  段落

  ~~~
  ### 見出しではない
  ~~~
- [ ] 二つ目
  - 注記

後書き

### 別の見出し

- [ ] 作業Z

"""
        self.write(FRONT + BODY.replace("## 4. Notes", part + "## 4. Notes"))
        self.assertEqual([i.text for i in Body(Note.read(self.path).body).items() if i.decision],
                         ["一つ目", "二つ目"])
        self.close("一つ目")
        self.assertIn("前置き\n\n- [ ] 二つ目\n  - 注記\n\n後書き\n", self.text())
        self.close("二つ目", next_by="")
        self.assertIn("### 判断待ち\n\n前置き\n\n後書き\n\n### 別の見出し\n\n- [ ] 作業Z\n", self.text())

    def test_text_after_a_decision_is_kept(self):
        for after in ("***\n補足\n", "---\n補足\n", "\n補足\n", "\n 補足\n", "> 引用\n", "~~~\n例\n~~~\n",
                      "    ~~~\n    例\n    ~~~\n補足\n"):
            with self.subTest(after=after):
                part = f"### 判断待ち\n\n- [ ] 問い\n    - 推奨：する\n{after}\n"
                self.write(FRONT + BODY.replace("## 4. Notes", part + "## 4. Notes"))
                self.close("問い", next_by="")
                self.assertIn(after.rpartition("    ~~~\n")[2], self.text())
                self.assertNotIn("推奨", self.text())

    def test_what_is_not_an_item_or_not_the_only_one(self):
        done = {"done": None, "actor": "Example", "text": None, "basis": "試験"}
        code = "\n説明\n\n    - [ ] 例の作業\n\n- [ ] 親\n\n    - [ ] 子の作業\n\n続き\n\n    - [ ] 例の後\n"
        self.write(FRONT + BODY.replace("- [x] 済み\n", code))
        texts = [i.text for i in Body(Note.read(self.path).body).items()]
        self.assertEqual(texts, ["作業A ^a1", "作業AB", "親", "子の作業"])
        for body, item in (
            (BODY.replace("- [ ] 作業A ^a1", "- [x] 作業A ^a1"), "作業A"),  # ticked: not another item
            (BODY.replace("## 4. Notes", "## Gaps & Actions\n\n- [ ] 作業AB\n"), "作業AB"),
            (BODY.replace("- [ ] 作業AB", "- [ ] 作業AB <!-- 続く\n-->"), "作業AB"),
        ):
            self.write(FRONT + body)
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.call("check_tasks", items=[item], **done)
            self.assertEqual(self.text(), FRONT + body)

        self.write(FRONT + BODY)
        for item, ok in (("作業A", True), ("作業A", False), ("作業AB ^b2", False), ("作業AB", True)):
            with self.subTest(item=item, ok=ok):
                if ok:
                    self.call("check_tasks", items=[item], **done)
                else:
                    with self.assertRaises(ValueError):
                        self.call("check_tasks", items=[item], **done)
        for code in ("~~~\n例\n~~~\n\n    - [ ] 例の作業\n", "---\n\n    - [ ] 例の作業\n",
                     "\n%%\n- [ ] 隠した作業\n%%\n"):
            self.write(FRONT + BODY.replace("- [x] 済み\n", code))
            self.assertEqual(len(Body(Note.read(self.path).body).items()), 2)
        self.write(FRONT + BODY.replace("作業A ^a1", "作業 ^a1").replace("作業AB", "作業 ^a10"))
        self.call("check_tasks", items=["作業 ^a1"], **done)
        with self.assertRaises(ValueError):
            self.call("check_tasks", items=["作業 ^a1"], **done)

    def test_a_decision_inside_an_obsidian_comment(self):
        part = "### 判断待ち\n\n%%\n- [ ] 隠した問い\n%%\n\n- [ ] 問い 100%% か\n\n"
        self.write(FRONT + BODY.replace("## 4. Notes", part + "## 4. Notes"))
        with self.assertRaises(ValueError):
            self.close("隠した", next_by="")
        self.close("問い", next_by="")
        self.assertIn("%%\n- [ ] 隠した問い\n%%\n\n## 4. Notes", self.text())

    def test_a_ticked_decision_still_waits(self):
        part = "### 判断待ち\n\n- [x] 一つ目\n- [x] 二つ目\n\n"
        self.write(FRONT + BODY.replace("## 4. Notes", part + "## 4. Notes"))
        with self.assertRaises(ValueError):
            self.close("一つ目", next_by="ai", next_step="進める")
        self.close("一つ目")
        self.assertEqual(Note.read(self.path).get("nextStep"), "判断待ち1件：二つ目")
        self.close("二つ目", next_by="")

    def test_new_text_cannot_hide_the_rest(self):
        self.write(FRONT + BODY.replace("## 4. Notes", "## 4. Notes\n\n<!-- 注 -->"))
        with self.assertRaises(ValueError):
            self.call("add_decision", **{**ASK, "reason": "理由 <!-- 注"})
        self.write(FRONT + BODY)
        with self.assertRaises(ValueError):
            self.call("add_decision", **{**ASK, "reason": "理由 <!-- 注"})
        with self.assertRaises(ValueError):
            self.call("update", kind="DONE", actor="Example", text="済み <!-- 注", basis="試験")
        self.assertEqual(self.text(), FRONT + BODY)

    def test_decisions_without_a_place_for_them(self):
        for body in ("\n## Log\n", "\n## Gaps & Actions\n\n~~~\n"):
            self.write(FRONT + body)
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.call("add_decision", **ASK)
        self.write(FRONT.replace("InProgress", "Done") + BODY)
        with self.assertRaises(ValueError):
            self.call("add_decision", **ASK)
        self.write(FRONT + "\n## Gaps & Actions")
        self.call("add_decision", **ASK)
        self.assertIn("## Gaps & Actions\n\n### 判断待ち\n\n- [ ] 公開するか\n", self.text())
        self.close("公開", next_by="")
        self.assertIn("## Gaps & Actions\n\n## 5. Log\n", self.text())

    def test_check_a_task(self):
        done = {"actor": "Example", "text": None, "basis": "試験"}
        self.call("check_tasks", items=["作業A ^a1"], done="2026-12-07", **{**done, "text": "Aを終えた"})
        self.assertIn("- [x] 作業A ✅ 2026-12-07 ^a1\n  - 注記\n", self.text())
        self.assertIn("### 2026-12-09\n\n- DONE (Example): Aを終えた。根拠: 試験\n", self.text())
        result = self.call("check_tasks", items=["AB"], done="", **done)
        self.assertIn("- [x] 作業AB\n", self.text())
        self.assertIn("「作業AB」にチェックを付けた。根拠: 試験", result["record"])
        self.assertEqual(Note.read(self.path).get("nextStep"), "試す")
        self.write(FRONT + BODY)
        self.call("add_decision", **ASK)
        before = self.text()
        for item, day in (("作業", None), ("済み", None), ("公開", None), ("AB", "2026-02-30")):
            with self.subTest(item=item), self.assertRaises(ValueError):
                self.call("check_tasks", items=[item], done=day, **done)
        self.assertEqual(self.text(), before)
        self.call("check_tasks", items=["AB"], done=None, **done)
        self.assertIn("- [x] 作業AB ✅ 2026-12-09\n", self.text())

    def test_one_record_for_a_stretch_of_work(self):
        self.write(FRONT + BODY)
        records = self.text().count("\n- DONE (")
        why = {"done": None, "actor": "Example", "basis": "試験"}
        both = ["作業A ^a1", "作業AB"]
        for items, text, more in (
            (both, None, {}),  # the names of the tasks are not a conclusion
            (["作業AB"], None, {"status": "Completed"}),
            (["作業AB", "作業AB"], "終えた", {}),
            (["作業AB", "ない作業"], "終えた", {}),
            (["作業AB"], "終えた", {"completed": "2026-12-08"}),  # only with a finished status
        ):
            with self.subTest(items=items, more=more), self.assertRaises(ValueError):
                self.call("check_tasks", items=items, text=text, **why, **more)
        self.assertEqual(self.text(), FRONT + BODY)
        result = self.call(
            "check_tasks", items=both, text="AとABを終え、完了にした", status="Completed", **why
        )
        self.assertEqual(result["record"], "- DONE (Example): AとABを終え、完了にした。根拠: 試験")
        self.assertIn("- [x] 作業A ✅ 2026-12-09 ^a1\n", self.text())
        self.assertIn("- [x] 作業AB ✅ 2026-12-09\n", self.text())
        self.assertEqual(self.text().count("\n- DONE ("), records + 1)
        note = Note.read(self.path)
        self.assertEqual((note.field("status"), note.field("nextStep")), ("Completed", None))
        self.assertTrue(note.field("completed"))

    def test_the_conclusion_of_a_status_change(self):
        self.write(FRONT + BODY)
        why = {"actor": "Example", "basis": "試験"}
        result = self.call("update", status="OnHold", text="返事を待つため止めた", **why)
        self.assertEqual(result["record"], "- DONE (Example): 返事を待つため止めた。根拠: 試験")
        before = self.text()
        for fields in ({"status": "OnHold"}, {"next_by": "ai", "next_step": "進める"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):  # nothing to record
                self.call("update", text="止めた", **fields, **why)
        self.assertEqual(self.text(), before)

    def test_english(self):
        self.call("add_decision", words=EN, **ASK)
        self.assertIn("### Pending decisions\n\n- [ ] 公開するか\n    - Recommendation: する。. Reason: ", self.text())
        self.assertEqual(Note.read(self.path).get("nextStep"), "1 decision pending: 公開するか")
        self.call("add_decision", words=EN, **{**ASK, "question": "Name?"})
        self.assertIn("2 decisions pending: ", self.text())
        self.assertEqual(len(Body(Note.read(self.path).body).show(5)["decisions"]["unchecked"]), 2)
        self.close("Name", words=EN, text="Keep it.")
        self.assertIn("- DECIDED (user): Keep it. Basis: 試験 2\n", self.text())
        self.assertIs(Body(Note.read(self.path).body).wording(), EN)
        line = self.call("update", words=EN, status="OnHold", actor="Example", basis="test")["record"]
        self.assertEqual(line, '- DONE (Example): Changed in the frontmatter: '
                               'status from "InProgress" to "OnHold". Basis: test')

    def test_choice_of_language(self):
        for code, words in ((None, JA), ("ja", JA), ("ja-JP", JA), ("en-US", EN), ("fr", EN)):
            self.assertIs(wording(code), words)
        self.assertIs(Body(BODY).wording(), JA)
        self.assertIs(Body(BODY + "- DONE (X): Did it. Basis: a\n").wording(), EN)
        self.assertIsNone(Body("## Log\n\n- 行\n").wording())
        self.assertIs(Body("## Notes\n\n- DONE (X): した。根拠: a\n\n## Log\n").wording(), JA)
        old = "### 2026-12-08\n\n- DONE (X): Did it. Basis: a\n"
        new = "### 2026-12-09\n\n- DONE (Example (model)): した。根拠: a\n"
        for days in ((old, new), (new, old)):
            self.assertIs(Body("## Log\n\n" + "\n".join(days)).wording(), JA)

    def codes(self, text):
        self.write(text)
        before = self.path.stat().st_mtime_ns
        result = validation.validate(Note.read(self.path))
        self.assertEqual(self.path.stat().st_mtime_ns, before)
        self.assertEqual(result["count"], len(result["issues"]))
        return {i["code"]: i["line"] for i in result["issues"]}

    def test_validate(self):
        self.assertEqual(self.codes(FRONT + BODY), {})
        self.assertEqual(self.codes((FRONT + BODY).replace("(Example)", "(Example (model))")), {})
        self.write(FRONT + BODY)
        self.call("add_decision", **ASK)
        self.assertEqual(self.codes(self.text()), {})
        for old, new, code in (
            ("InProgress", "Doing", "invalid_value"), ('nextStep: "試す"\n', "", "missing_field"),
            ('title: "題"', "title:", "empty_field"), ('title: "題"', 'title: "20261209 題"', "title_date"),
            ("InProgress", "Done", "completed_missing"), ("completed:", "completed: 2026-12-09", "completed_early"),
            ("repositories: []", 'repositories: ["a/b"]', "repository_path"),
            ("repositories: []", "repositories: a", "not_a_list"),
            ("repositories: []", "repositories: {name: a}", "not_a_list"),
            ("repositories: []", "repositories: [[a]]", "not_a_list"),
            ("repositories: []", "repositories: [123]", "not_a_list"),
            ('generator: "Example"', "generator: false", "not_text"),
            ('nextBy: "ai"', "nextBy: [ai]", "not_a_value"),
            ('reviewStatus: "accepted"', "reviewStatus: [x]", "not_a_value"), (ID, "x", "invalid_value"),
            ("completed:", 'completed: "2026-02-30"', "invalid_date"),
            ("repositories: []", "repositories: []\ntags: [A, b, c, d, e, f]", "too_many_tags"),
            ("repositories: []", "repositories: []\ntags: [A]", "invalid_tag"),
            ("- [x] 済み", "- [x] 済み\n\n### 判断待ち\n\n- [ ] 問い", "decision_next_by"),
            ("- [x] 済み", "### 判断待ち\n\n- [x] 問い", "decision_unrecorded"),
            ("- [x] 済み", "### 判断待ち\n\n### 他", "decision_not_last"),
            ("## 4. Notes", "## 4. Notes\n\n{{案内}}", "guide_text"), ("## 4. Notes", "## 2. Goal", "section_order"),
            ("## 4. Notes", "## Log", "duplicate_section"), ("## 4. Notes", "# 題", "title_heading"),
            ("根拠: ", "", "record_form"), ("DONE", "DECIDED", "decided_actor"),
            ("### 2026-12-08", "### メモ", "log_heading"), ("### 2026-12-08\n", "", "record_without_day"),
            ("試験\n", "試験\n\n## 6. Other\n", "log_not_last"), ("試験\n", "試験\n~~~\n", "unclosed_block"),
        ):
            with self.subTest(code=code, new=new):
                self.assertEqual((FRONT + BODY).count(old), 1)
                self.assertIn(code, self.codes((FRONT + BODY).replace(old, new)))
        text = FRONT + BODY.replace("## 4. Notes", "## 4. Notes\n\n{{案内}}")
        self.assertEqual(self.codes(text)["guide_text"], text[: text.index("{{")].count("\n") + 1)

    def git(self, *args):
        done = subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=", *args],
            cwd=self.path.parent, capture_output=True, encoding="utf-8", check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.strip()

    def test_the_accepted_baseline(self):
        def look():
            return review.since_accepted(Note.read(self.path))

        outside = {"GIT_CEILING_DIRECTORIES": str(self.path.parent.parent)}
        with mock.patch.dict(os.environ, outside), self.assertRaises(ValueError):
            look()
        self.git("init", "-q", "-b", "main")
        self.assertIsNone(look()["baseline"])
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "accepted")
        first = self.git("rev-parse", "HEAD")
        result = look()
        self.assertEqual(result["baseline"], {"commit": first, "path": "ノート.md"})
        self.assertEqual((result["diff"], result["uncommitted"]), ("", False))
        # Renamed in the commit that leaves accepted, then quoted in a body: only the frontmatter counts.
        old, self.path = self.path, self.path.with_name("新しい [名前].md")
        self.git("mv", old.name, self.path.name)
        self.write((FRONT + BODY).replace('"accepted"', '"unreviewed"'))
        self.git("commit", "-q", "-a", "-m", "renamed")
        self.write(self.text() + "\n~~~\nreviewStatus: accepted\n~~~\n", "\r\n")
        self.git("commit", "-q", "-a", "-m", "quoted")
        result = look()
        self.assertEqual(result["baseline"], {"commit": first, "path": "ノート.md"})
        self.assertIn('-reviewStatus: "accepted"', result["diff"])
        self.assertNotIn("-title", result["diff"])
        self.write(self.text() + "続き\n")
        self.assertTrue(look()["uncommitted"])
        # Edited by the user while it stays accepted: the later commit is the baseline.
        self.write(FRONT + BODY)
        self.git("commit", "-q", "-a", "-m", "accepted again")
        self.write(FRONT + BODY + "本人の追記\n")
        self.git("commit", "-q", "-a", "-m", "edited by the user")
        self.assertEqual((look()["baseline"]["commit"], look()["diff"]), (self.git("rev-parse", "HEAD"), ""))
        # Another note that takes over the path has no baseline of its own.
        self.write((FRONT + BODY).replace(ID, ID[::-1]).replace('"accepted"', '"unreviewed"'))
        self.git("commit", "-q", "-a", "-m", "another note")
        self.assertIsNone(look()["baseline"])
        # An accepted version without a noteId counts when it was created on the same day.
        for created, found in ((NOW, True), (NOW[:10], True), (NOW.replace("T08", "T09"), False)):
            old = (FRONT + BODY).replace(f"noteId: {ID}\n", "").replace(f'created: "{NOW}"', f"created: {created}")
            self.write(old.replace('reviewStatus: "', 'reviewStatus :  "'))
            self.git("commit", "-q", "-a", "-m", "older form")
            self.write((FRONT + BODY).replace('"accepted"', '"unreviewed"'))
            self.git("commit", "-q", "-a", "-m", "newer form")
            if found:
                expected = self.git("rev-parse", "HEAD^")
            self.assertEqual(look()["baseline"]["commit"], expected)


if __name__ == "__main__":
    unittest.main()
