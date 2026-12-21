import logging
import os
import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest import mock

from tkn_action_note import console, editing, storage
from tkn_action_note.create_note import TEMPLATE_FILES
from tkn_action_note.markdown import Body
from tkn_action_note.notes import Note

NOW = "2026-12-09T08:00:00+09:00"
FRONT = """---
type: action
schemaVersion: 1.0.0
title: 題
status: InProgress # 段階
nextBy: ai
nextStep: '試す'
completed:
other:
  nextBy: value
  unknown: "保持"
generator: Example # 作成
created: 2024-01-01
updated: 2024-01-01T18:00:00+09:00 # 更新
---
"""
LOG = {"kind": "DONE", "actor": "Example", "text": "試した", "basis": "試験 1"}
ROW = "- DONE (Example): 試した。根拠: 試験 1"
TOUCHED = FRONT.replace("created:", 'reviewStatus: "unreviewed"\ncreated:').replace(
    "updated: 2024-01-01T18:00:00+09:00", f'updated: "{NOW}"'
)


class EditingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "ノート.md"

    def edit(self, **args):
        return editing.update(Note.read(self.path), now=NOW, dry_run=False, **args)

    def test_byte_exact(self):
        for bom, ending, final in product(("", "\ufeff"), ("\n", "\r\n"), ("", "\n")):
            with self.subTest(bom=bom, ending=ending, final=final):

                def encode(text, bom=bom, ending=ending):
                    return (bom + text.replace("\n", ending)).encode()

                body = "\n## Notes\n\n前の行  \n~~~\n## 5. Log\n~~~"
                self.path.write_bytes(encode(FRONT + body + final))
                self.edit(**LOG)
                log = f"\n\n## Log\n\n### 2026-12-09\n\n{ROW}"
                self.assertEqual(self.path.read_bytes(), encode(TOUCHED + body + log + final))

                self.path.write_bytes(encode(FRONT + body + final))
                self.edit(next_by="", next_step='説明: "#1"')
                changed = TOUCHED.replace("nextBy: ai", "nextBy:").replace(
                    "nextStep: '試す'", 'nextStep: "説明: \\"#1\\""'
                )
                self.assertEqual(self.path.read_bytes(), encode(changed + body + final))

    def test_insert_record_and_preserve_order(self):
        first = "### 2026-12-08\n\n- 以前の行  "
        last = "### 2026-12-10\n\n- 後の行"
        middle = f"### 2026-12-09\n\n{ROW}"
        heading = "\n## 4. Notes\n\n記録\n\n## 5. Log\n\n"
        for a, b in ((first, last), (last, first)):
            self.path.write_bytes((FRONT + heading + a + "\n\n" + b + "\n").encode())
            self.edit(**LOG)
            self.assertEqual(
                self.path.read_bytes(),
                (TOUCHED + heading + a + "\n\n" + middle + "\n\n" + b + "\n").encode(),
            )
            self.edit(**{**LOG, "text": "次"}, date="2026-12-09")
            self.assertEqual(
                self.path.read_bytes(),
                (
                    TOUCHED
                    + heading
                    + a
                    + "\n\n"
                    + middle
                    + "\n"
                    + ROW.replace("試した", "次")
                    + "\n\n"
                    + b
                    + "\n"
                ).encode(),
            )

    def test_old_note_missing_keys_and_no_body(self):
        self.path.write_bytes(b"---\ntype: action\ncreated: 2020-01-01\n---")
        self.edit(**LOG)
        self.assertEqual(
            self.path.read_bytes(),
            (
                '---\ntype: action\nreviewStatus: "unreviewed"\ncreated: 2020-01-01\n'
                f'updated: "{NOW}"\n---\n## 5. Log\n\n### 2026-12-09\n\n{ROW}'
            ).encode(),
        )
        self.edit(next_by="user", next_step="検討")
        self.assertEqual(Note.read(self.path).get("nextBy"), "user")

    def test_status_and_review(self):
        for review in ("draft", "accepted"):
            for status in ("Completed", "Done", "Closed"):
                front = FRONT.replace("created:", f"reviewStatus: {review}\ncreated:")
                self.path.write_bytes(front.encode())
                result = self.edit(status=status, actor="Example", basis="試験")
                edited = (
                    TOUCHED.replace("InProgress", f'"{status}"')
                    .replace("nextBy: ai", "nextBy:")
                    .replace("nextStep: '試す'", "nextStep:")
                    .replace("completed:", f'completed: "{NOW}"')
                )
                if review == "draft":
                    edited = edited.replace('reviewStatus: "unreviewed"', "reviewStatus: draft")
                self.assertEqual(
                    self.path.read_bytes(),
                    (edited + "## 5. Log\n\n### 2026-12-09\n\n" + result["record"] + "\n").encode(),
                )
                self.assertIn(f"status を「InProgress」から「{status}」", result["record"])
                self.assertIn("completed", result["record"])
                stamp = self.path.stat().st_mtime_ns
                self.assertFalse(self.edit(status=status, completed="2020-12-24")["written"])
                self.assertEqual(self.path.stat().st_mtime_ns, stamp)
                self.assertEqual(Note.read(self.path).get("completed"), NOW)
                self.edit(status="Waiting", actor="Example", basis="再開")
                self.assertIsNone(Note.read(self.path).get("completed"))

    def test_stops_before_writing(self):
        self.path.write_bytes(FRONT.encode())
        for options in [
            {"kind": "DECIDED", "actor": "Example"},
            {"kind": "DECIDED", "actor": "user, via "},
            {"date": "2026-02-30"},
            {"actor": "user\n## Notes"},
            {"text": "改行\n行"},
            {"basis": ""},
        ]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.edit(**{**LOG, **options})
        for options in [
            {"actor": None},
            {"basis": None},
            {"next_by": "ai"},
            {"next_step": "続き"},
            {"completed": "2026-03-01T00:00:00+09:60"},
        ]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.edit(**{"status": "Closed", "actor": "Example", "basis": "試験", **options})
        self.assertEqual(self.path.read_bytes(), FRONT.encode())
        for actor in ("user", "user, via Example"):
            self.edit(**{**LOG, "kind": "DECIDED", "actor": actor})
            self.assertIn(f"DECIDED ({actor})", Note.read(self.path).body)

    def test_atomic_failure_and_external_edit(self):
        self.path.write_bytes(FRONT.encode())
        note = Note.read(self.path)
        self.path.write_bytes(b"other editor")
        with self.assertRaisesRegex(ValueError, "変更"):
            editing.update(note, dry_run=False, now=NOW, **LOG)
        self.assertEqual(self.path.read_bytes(), b"other editor")
        self.path.unlink()
        with self.assertRaises(FileNotFoundError):
            editing.update(note, dry_run=False, now=NOW, **LOG)
        self.assertFalse(self.path.exists())
        self.path.write_bytes(FRONT.encode())
        with (
            mock.patch.object(storage, "replace_file", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            self.edit(**LOG)
        self.assertEqual(self.path.read_bytes(), FRONT.encode())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_a_note_renamed_just_before_the_write_is_not_created_again(self):
        # Someone renames the note between the last check and the replace: the old name stays free.
        self.path.write_bytes(FRONT.encode())
        moved = self.path.with_name("改名した.md")
        temp = self.path.with_name("temp.tmp")
        temp.write_bytes(b"new content")
        self.path.rename(moved)
        with self.assertRaisesRegex(ValueError, "なくなりました"):
            storage.replace_file(temp, self.path)
        self.assertFalse(self.path.exists())
        self.assertEqual(moved.read_bytes(), FRONT.encode())
        # The usual case: the note is replaced and the temporary file is gone.
        storage.replace_file(temp, moved)
        self.assertEqual(moved.read_bytes(), b"new content")
        self.assertEqual(list(self.path.parent.iterdir()), [moved])

    def test_nested_fences_and_html_comments_are_not_read_as_the_note(self):
        body = (
            "\n## 3. Gaps & Actions\n\n- [ ] 本当の作業\n\n### 判断待ち\n\n- [ ] 本当の問い\n"
            "    - 例：\n\n      ```markdown\n      - [x] 例の中のチェック\n      ```\n\n"
            "<!-- - [x] コメントの中のチェック -->\n"
            "\n## 4. Notes\n\n<!--\n## 5. Log\n\n### 2026-01-01\n\n- DONE (x): 古い行。根拠: x\n-->\n"
        )
        shown = Body(body).show(5)
        self.assertEqual(shown["decisions"], {"unchecked": ["本当の問い"], "checked": []})
        self.assertEqual(shown["tasks"], ["本当の作業"])
        self.assertEqual(shown["log"], [])
        self.path.write_bytes((FRONT + body).encode())
        self.edit(**LOG, date="2025-12-31")
        text = self.path.read_text(encoding="utf-8")
        self.assertTrue(text.endswith("-->\n\n## 5. Log\n\n### 2025-12-31\n\n" + ROW + "\n"), text[-200:])
        self.path.write_bytes((FRONT + "\n## 5. Log\n\n<!-- 閉じていない\n").encode())
        with self.assertRaisesRegex(ValueError, "HTMLコメント"):
            self.edit(**LOG)

    def test_comment_marks_in_code_and_after_an_item_and_deep_backticks_in_a_fence(self):
        body = (
            "\n## 3. Gaps & Actions\n\n- [ ] 記号 `<!--` を説明する\n\n### 判断待ち\n\n"
            "- [x] 採用する <!--\n  注記\n-->\n- [ ] 次の問い <!-- 一行の注記 -->\n"
            "\n## 5. Log\n\n### 2026-01-01\n\n```markdown\n    ```\n## 5. Log\n- DONE (x): 例の行。根拠: x\n```\n\n"
            "- DONE (Example): 本当の行。根拠: 試験\n"
        )
        shown = Body(body).show(5)
        self.assertEqual(shown["tasks"], ["記号 `<!--` を説明する"])
        self.assertEqual(shown["decisions"], {"unchecked": ["次の問い"], "checked": ["採用する"]})
        self.assertEqual([row["line"] for row in shown["log"]], ["- DONE (Example): 本当の行。根拠: 試験"])
        self.path.write_bytes((FRONT + body).encode())
        self.edit(**LOG, date="2026-01-01")
        self.assertTrue(self.path.read_text(encoding="utf-8").endswith("本当の行。根拠: 試験\n" + ROW + "\n"))

    def test_the_end_of_a_comment_and_tabs_before_a_fence(self):
        body = (
            "\n## 5. Log\n\n<!--\n### 2026-01-03\n--> ### 2026-01-02\n\n"
            "<!--\n`-->`\n\n### 2026-01-05\n\n- DONE (Example): 見える行。根拠: 試験\n"
            "    - 例：\n\n\t\t```text\n\t\t- DONE (x): 例の行。根拠: x\n        ```\n\n"
            "- DONE (Example): 最後の行。根拠: 試験\n"
        )
        parsed = Body(body)
        self.assertFalse(parsed.unclosed)
        self.assertEqual([title for _, title in parsed.headings.values()], ["5. Log", "2026-01-05"])
        self.assertEqual([row["line"] for row in parsed.show(5)["log"]],
                         ["- DONE (Example): 見える行。根拠: 試験", "- DONE (Example): 最後の行。根拠: 試験"])
        self.path.write_bytes((FRONT + body).encode())
        self.edit(**LOG, date="2026-01-01")
        text = self.path.read_text(encoding="utf-8")
        self.assertIn("`-->`\n\n### 2026-01-01\n\n" + ROW + "\n\n### 2026-01-05\n", text)

    def test_a_failed_replace_keeps_the_note(self):
        self.path.write_bytes(FRONT.encode())
        temp = self.path.with_name("temp.tmp")
        temp.write_bytes(b"new content")
        if os.name != "nt":
            self.skipTest("ReplaceFileW is used on Windows only")
        # An open handle without delete sharing makes the replace fail.
        with open(self.path, "rb"), self.assertRaises(OSError):
            storage.replace_file(temp, self.path)
        self.assertEqual(self.path.read_bytes(), FRONT.encode())
        self.assertEqual(sorted(p.name for p in self.path.parent.iterdir()), sorted([self.path.name, "temp.tmp"]))

    def test_ambiguous_target(self):
        for text in (
            FRONT.replace("nextBy: ai", "nextBy: |\n  user\n  other"),
            FRONT.replace("nextBy: ai", "nextBy: ai\nnextBy: user"),
            FRONT.replace("nextBy: ai", "nextBy: [ai]"),
        ):
            self.path.write_bytes(text.encode())
            with self.assertRaises(ValueError):
                self.edit(next_by="user")
            self.assertEqual(self.path.read_bytes(), text.encode())

    def test_backfill_then_append(self):
        self.path.write_bytes((FRONT + "\n## 4. Notes\n\nメモ\n").encode())
        for day in ["2026-12-09", "2026-12-01", "2026-12-31", "2026-12-09"]:
            self.edit(date=day, **LOG)
        expected = (
            TOUCHED + "\n## 4. Notes\n\nメモ\n\n## 5. Log\n\n"
            f"### 2026-12-01\n\n{ROW}\n\n### 2026-12-09\n\n{ROW}\n{ROW}\n\n"
            f"### 2026-12-31\n\n{ROW}\n"
        )
        self.assertEqual(self.path.read_bytes(), expected.encode())

    def test_inline_comment_and_existing_completion_date(self):
        old = FRONT.replace("completed:", "completed: 2026-12-02 # 実績日").replace(
            "nextBy: ai", "nextBy: # 次に動く人"
        )
        self.path.write_bytes(old.encode())
        self.edit(next_by="user")
        self.assertIn('nextBy: "user" # 次に動く人', Note.read(self.path).front)
        self.edit(status="Done", completed="2026-12-03", actor="Example", basis="確認")
        note = Note.read(self.path)
        self.assertIn("nextBy: # 次に動く人", note.front)
        self.assertIn("completed: 2026-12-02 # 実績日", note.front)

    def test_fenced_code_and_recent_records(self):
        fence = chr(96) * 3
        body = Body(
            f"{fence}md\n> [!ai-proposal]\n## Log\n{fence}\n## Log\n"
            + "### 2026-12-10\n- 最新\n### 2026-12-01\n- 過去\n"
        )
        self.assertFalse(body.show(5)["hasProposal"])
        self.assertEqual(body.show(1)["log"][0]["line"], "- 最新")


class PackagingTests(unittest.TestCase):
    def test_same_files(self):
        root = Path(__file__).resolve().parents[1]
        skill = root / "skills/create-action-note"
        package = root / "src/tkn_action_note"
        self.assertEqual(
            (package / "create_note.py").read_bytes(),
            (skill / "scripts/create_note.py").read_bytes(),
        )
        for language, name in (("ja", "body.md"), ("en", "body.en.md")):
            self.assertEqual(TEMPLATE_FILES[language], skill / "templates" / name)
            self.assertTrue(TEMPLATE_FILES[language].is_file())

    def test_log_color(self):
        stream = mock.Mock()
        stream.isatty.return_value = True
        for env in ({"NO_COLOR": ""}, {"TERM": "dumb"}):
            with mock.patch.dict(os.environ, env):
                self.assertFalse(console.color_enabled(stream))
        stream.isatty.return_value = False
        self.assertFalse(console.color_enabled(stream))
        for level, code in ((console.SUCCESS, 32), (logging.ERROR, 31)):
            record = logging.LogRecord("test", level, "", 0, "message", (), None)
            self.assertTrue(console.Formatter(True).format(record).startswith(f"\033[{code}m"))
            self.assertNotIn("\033", console.Formatter(False).format(record))
