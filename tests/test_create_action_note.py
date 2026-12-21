import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parents[1] / "skills" / "create-action-note"
SCRIPT = SKILL / "scripts" / "create_note.py"
BODY = "## 1. Context (Background / As-Is / Issue / Why now)\n\n- **Background**:\n  - 経緯。\n\n## 5. Log\n\n### 2026-12-09\n\n- DONE (Claude Code): このActionを作った。根拠: Claude Code abc\n"
META = {
    "description": "手順書を作る。",
    "status": "InProgress",
    "started": "2026-12-09",
    "nextBy": "user",
    "nextStep": "判断待ち1件：置き場所",
    "repositories": ["example-repo"],
    "generator": "Claude Code (Opus 5.5)",
}
KEYS = ["type", "schemaVersion", "title", "description", "tags", "priority", "status", "nextBy", "nextStep",
        "started", "dueDate", "completed", "actions",
        "repositories", "generator", "reviewStatus", "created", "updated", "noteId"]


class CreateActionNoteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.out = self.root / "notes" / "actions"

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, meta=META, body=BODY, *extra, title="手順書を作る: example-repo"):
        (self.root / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        args = [sys.executable, str(SCRIPT), "--dir", str(self.out), "--meta", str(self.root / "meta.json"),
                "--title", title, "--created", "2026-12-09T08:00:00+09:00", *extra]
        if body is not None:
            (self.root / "body.md").write_bytes(("\ufeff" + body.replace("\n", "\r\n")).encode("utf-8"))
            args += ["--body", str(self.root / "body.md")]
        proc = subprocess.run(args, check=False, capture_output=True, encoding="utf-8")
        return proc.returncode, json.loads(proc.stdout)

    def test_dry_run_prints_the_note_without_writing(self):
        code, result = self.run_script()
        self.assertEqual(code, 0)
        self.assertFalse(result["written"])
        self.assertFalse(self.out.exists())
        self.assertTrue(result["path"].endswith("20261209 手順書を作る_ example-repo.md"))
        front = result["content"].split("---\n")[1]
        self.assertEqual([line.split(":")[0] for line in front.splitlines() if not line.startswith(" ")], KEYS)
        for line in ("type: action", 'schemaVersion: "1.6.0"', "tags: []", "priority:", 'status: "InProgress"',
                     'nextBy: "user"', 'nextStep: "判断待ち1件：置き場所"', 'started: "2026-12-09"', "completed:",
                     "actions: []", 'repositories:\n  - "example-repo"', 'reviewStatus: "unreviewed"'):
            self.assertIn("\n" + line + "\n", "\n" + front)

    def test_the_whole_frontmatter_has_a_fixed_form(self):
        # Only `type` and `noteId` are written without quotes. The author's own frontmatter formatter
        # leaves this form unchanged (checked on 2026-12-09), so the form must not drift.
        meta = {"description": '説明: "引用" と # を含む', "tags": ["generative-ai"], "priority": "P2: Medium",
                "status": "Waiting", "nextBy": "ai", "nextStep": "次の一歩 [[リンク]]",
                "started": "2026-12-01T08:00:00+09:00", "dueDate": "2026-12-31", "actions": ["[[親のAction]]"],
                "repositories": ["example-repo"], "generator": "Codex", "reviewStatus": "draft"}
        code, result = self.run_script(meta, BODY, title="題")
        self.assertEqual(code, 0)
        expected = "\n".join([
            "type: action", 'schemaVersion: "1.6.0"', 'title: "題"', 'description: "説明: \\"引用\\" と # を含む"',
            "tags:", '  - "generative-ai"', 'priority: "P2: Medium"', 'status: "Waiting"', 'nextBy: "ai"',
            'nextStep: "次の一歩 [[リンク]]"', 'started: "2026-12-01T08:00:00+09:00"', 'dueDate: "2026-12-31"',
            "completed:", "actions:", '  - "[[親のAction]]"',
            "repositories:", '  - "example-repo"', 'generator: "Codex"', 'reviewStatus: "draft"',
            'created: "2026-12-09T08:00:00+09:00"', 'updated: "2026-12-09T08:00:00+09:00"',
            f"noteId: {result['noteId']}", ""])
        self.assertEqual(result["content"].split("---\n")[1], expected)

    def test_write_creates_an_lf_utf8_note_and_never_overwrites(self):
        code, result = self.run_script(META, BODY, "--write")
        self.assertEqual(code, 0)
        data = Path(result["path"]).read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r", data)
        self.assertTrue(data.decode("utf-8").endswith("---\n\n" + BODY))

        code, result = self.run_script(META, BODY, "--write")
        self.assertEqual(code, 2)
        self.assertIn("file already exists", " ".join(result["errors"]))

    def test_uses_the_body_template_and_defaults_when_only_the_generator_is_given(self):
        code, result = self.run_script({"generator": "Codex"}, None)
        self.assertEqual(code, 0)
        self.assertTrue(result["bodyFromTemplate"])
        self.assertIn('\nstatus: "NotStarted"\n', result["content"])
        self.assertIn('\nreviewStatus: "unreviewed"\n', result["content"])
        self.assertIn("\ndescription:\n", result["content"])
        template = (SKILL / "templates" / "body.md").read_text(encoding="utf-8")
        self.assertTrue(result["content"].endswith("---\n\n" + template))
        self.assertNotIn("Action Note Spec", template)

    def test_the_body_templates_are_the_full_set(self):
        for name in ("body.md", "body.en.md"):
            with self.subTest(name=name):
                self.check_body_template((SKILL / "templates" / name).read_text(encoding="utf-8"))

    def test_the_language_chooses_the_body_template(self):
        for args, name in (((), "body.md"), (("--language", "ja"), "body.md"), (("--language", "en"), "body.en.md")):
            code, result = self.run_script(META, None, *args)
            self.assertEqual(code, 0)
            self.assertIn((SKILL / "templates" / name).read_text(encoding="utf-8").strip(), result["content"])

    def check_body_template(self, text):
        for fence in ("```", "~~~"):
            self.assertNotIn(fence, text)  # no code fence that would hide the headings
        guide = re.compile(r"\{\{[^{}]*\S[^{}]*\}\}")
        # The full set: the five parts, Sources under Context, Visible output under Notes, in this order, once each.
        headings, parts, current = [""], {"": []}, ""
        for line in text.splitlines():
            if line.startswith("#"):
                current = line
                headings.append(line)
                parts[current] = []
            elif line.strip():
                parts[current].append(line)
        self.assertEqual(headings, [
            "", "## 1. Context (Background / As-Is / Issue / Why now)", "### Sources",
            "## 2. Goal (To-Be / End state / Desired outcome)", "## 3. Gaps & Actions", "## 4. Notes",
            "### Visible output", "## 5. Log"])
        # Each part, and the text before the first heading, starts with a guide text that is not empty.
        for heading, body in parts.items():
            self.assertTrue(body and guide.fullmatch(body[0]), f"no guide text under {heading or 'the top'}")
        # The labels sit in their own part, in order, each with a guide text nested under it.
        labelled = {"## 1. Context (Background / As-Is / Issue / Why now)": ["Background", "As-Is", "Issue", "Why now"],
                    "## 2. Goal (To-Be / End state / Desired outcome)": ["To-Be", "End state", "Constraints"]}
        for heading, body in parts.items():
            expected = labelled.get(heading, [])
            self.assertEqual([line for line in body if line.startswith("- **")], [f"- **{n}**:" for n in expected])
            for name in expected:
                nested = body[body.index(f"- **{name}**:") + 1]
                self.assertTrue(nested.startswith("  - ") and guide.fullmatch(nested[4:]), f"no guide under {name}")
        self.assertIn("- [ ]", [line.rstrip() for line in parts["## 3. Gaps & Actions"]])

    @staticmethod
    def md_links(text):
        """Targets of Markdown links to .md files outside inline code: plain or <angle-bracketed>,
        with a #fragment and a "title", 'title' or (title)."""
        # Blank out code spans (`x`, ``x``) with the same length, so no new link is made by joining text.
        text = re.sub(r"(`+)[^\n]*?\1", lambda m: " " * len(m.group(0)), text)
        pattern = (r"\[[^\]\n]*\]\((?:<([^>]+?\.md)(?:#[^>]*)?>|([^)\s]+?\.md)(?:#[^)\s]*)?)"
                   r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\)")
        return [a or b for a, b in re.findall(pattern, text)]

    def test_md_links_finds_every_link_form(self):
        self.assertEqual(
            self.md_links('[a](x.md "t") [b](<y z.md#c>) [c](r/w.md#d) [d](p.md \'t\') [e](q.md (t)) [f](https://e.com)'
                          ' `[g](code.md)` ``[h](code2.md)`` [i]`x`(no.md) j](no.md)'),
            ["x.md", "y z.md", "r/w.md", "p.md", "q.md"])

    def test_the_format_references_link_to_files_that_exist(self):
        for doc in [SKILL / "SKILL.md", SKILL / "README.md", *(SKILL / "references").glob("*.md")]:
            for target in self.md_links(doc.read_text(encoding="utf-8")):
                if "://" in target:
                    continue
                self.assertTrue((doc.parent / target).is_file(), f"{doc.name} links to a missing {target}")
        targets = self.md_links((SKILL / "SKILL.md").read_text(encoding="utf-8"))
        for name in ("action-format.md", "records.md", "unattended.md"):
            self.assertIn(f"references/{name}", targets)

    def test_no_tracked_text_names_the_authors_own_environment(self):
        # This repository is public and its Skill is to be used in any folder by anyone. The author's
        # other tools share a prefix; only this tool, its package and its settings folder may use it.
        root = SKILL.parents[1]
        docs = [p for p in root.glob("*.md")] + [root / "pyproject.toml"]
        for folder in ("skills", "src", "tests"):
            docs += [p for p in (root / folder).rglob("*") if p.suffix in (".md", ".py", ".yaml")]
        self.assertGreaterEqual(len(docs), 20)
        prefix = "tk" + "n"
        own = re.compile(rf"{prefix}([-_]action[-_]note|/action_note)|\.{prefix}\b|{prefix} action note", re.IGNORECASE)
        for doc in docs:
            text = own.sub("", doc.read_text(encoding="utf-8"))
            named = [line[:120] for line in text.splitlines() if prefix in line.lower()]
            self.assertEqual(named, [], f"{doc.name} names another tool of the author")
        # What an agent follows does not assume one kind of place either.
        for doc in [SKILL / "SKILL.md", *(SKILL / "references").glob("*.md"), *(SKILL / "templates").glob("*")]:
            text = doc.read_text(encoding="utf-8")
            for name in ("Vault", "Action Note Spec", "共通規約"):
                self.assertNotIn(name, text, f"{doc.name} names {name}")

    def test_the_skill_declares_a_cli_version_range_that_holds_this_cli(self):
        # The Skill names the CLI versions it was written for in its Frontmatter, as a flat string in
        # metadata: ">=X.Y.Z" and an optional ",<X.Y.Z". The version of the CLI in this repository
        # must fall inside it, so a version bump has to update the Skill in the same change.
        import tomllib

        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        front = text.split("\n---\n", 1)[0]
        match = re.search(r'^metadata:\n  requires-cli-tkn-action-note: "([^"\n]*)"$', front, re.MULTILINE)
        self.assertIsNotNone(match, "SKILL.md declares no requires-cli-tkn-action-note in metadata")
        spec = re.fullmatch(r">=(\d+)\.(\d+)\.(\d+)(?:,<(\d+)\.(\d+)\.(\d+))?", match.group(1))
        self.assertIsNotNone(spec, match.group(1))
        low = tuple(int(n) for n in spec.groups()[:3])
        high = tuple(int(n) for n in spec.groups()[3:]) if spec.group(4) else None
        project = tomllib.loads((SKILL.parents[1] / "pyproject.toml").read_text(encoding="utf-8"))
        version = tuple(int(n) for n in project["project"]["version"].split("."))
        self.assertLessEqual(low, version)
        self.assertIsNotNone(high, "a Skill in the same repository as its CLI declares an upper bound")
        self.assertLess(version, high)
        # The numbers live only in the Frontmatter: the body points to it instead of listing versions.
        self.assertNotRegex(text.split("\n---\n", 1)[1], r"版\d+\.\d+\.\d+")

    def test_the_skill_folder_carries_the_license(self):
        root = SKILL.parents[1] / "LICENSE"
        self.assertIn(b"MIT License", root.read_bytes())
        self.assertEqual((SKILL / "LICENSE").read_bytes(), root.read_bytes())

    def test_accepts_each_priority_and_stops_on_another(self):
        for value in ("P0: Critical", "P1: High", "P2: Medium", "P3: Low", "P4: Optional"):
            code, result = self.run_script({**META, "priority": value})
            self.assertEqual(code, 0, value)
            self.assertIn(f'\npriority: "{value}"\n', result["content"])
        for value in ("P0", "P5: Other"):
            code, result = self.run_script({**META, "priority": value})
            self.assertEqual(code, 2, value)
            self.assertIn("'priority' must be one of", " ".join(result["errors"]))

    def test_stops_on_bad_metadata(self):
        meta = {"noteId": "x", "status": "Completed", "priority": "High", "tags": ["Bad Tag"],
                "repositories": ["C:/path/to/repo"], "started": "12/9", "foo": 1}
        code, result = self.run_script(meta, "# 題\n\n本文\n", title="20261209 題")
        self.assertEqual(code, 2)
        errors = " ".join(result["errors"])
        for part in ("'noteId'", "cannot start as Completed", "'priority' must be one of", "'Bad Tag'",
                     "not paths or URLs", "'started' must look like", "unknown key 'foo'", "needs 'generator'",
                     "'# <title>'", "must not start with a date"):
            self.assertIn(part, errors)


    def test_stops_on_dates_that_do_not_exist_and_on_a_report_that_is_the_note(self):
        code, result = self.run_script({**META, "started": "2026-02-30", "dueDate": "2026-13-01"})
        self.assertEqual(code, 2)
        self.assertEqual(sum("must look like" in e for e in result["errors"]), 2)

        note = self.out / "20261209 手順書を作る_ example-repo.md"
        code, result = self.run_script(META, BODY, "--write", "--report", str(note))
        self.assertEqual(code, 2)
        self.assertIn("must not be the note itself", " ".join(result["errors"]))
        self.assertFalse(note.exists())
        code, result = self.run_script(META, BODY, "--write", "--report", str(note).upper() + ". ")
        self.assertEqual(code, 2)
        self.assertFalse(note.exists())

    def test_stops_on_a_time_offset_that_does_not_exist(self):
        for key, value in (("started", "2026-12-09T08:00:00+09:60"), ("dueDate", "2026-12-09T08:00:00+24:00")):
            code, result = self.run_script({**META, key: value})
            self.assertEqual(code, 2, value)
            self.assertIn(f"'{key}' must look like", " ".join(result["errors"]))
        code, result = self.run_script(META, BODY, "--created", "2026-12-10T08:00:00+09:60")
        self.assertEqual(code, 2)
        self.assertIn("--created must look like", " ".join(result["errors"]))
        code, result = self.run_script({**META, "started": "2026-12-09T08:00:00-03:30", "dueDate": "2026-12-09"})
        self.assertEqual(code, 0)

    def test_the_script_takes_a_file_name_prefix(self):
        code, result = self.run_script(META, BODY, "--file-name-prefix", "yyyyMMddTHHmmssZ_", "--write")
        self.assertEqual(code, 0)
        self.assertEqual(Path(result["path"]).name, "20261209T080000+0900_手順書を作る_ example-repo.md")
        self.assertTrue(Path(result["path"]).is_file())
        for bad in ("note ", "yyyy/MM ", "'open", "", "  ", "''", "' '", "'NUL.'", "'aux.'yyyy ", "'COM\u00b9.'",
                    "'conout$.'"):
            code, result = self.run_script(META, BODY, "--file-name-prefix", bad)
            self.assertEqual(code, 2, bad)
            self.assertFalse(result["written"])

    def test_the_script_adds_and_leaves_out_fields(self):
        meta = {**META, "owner": "山田", "watchers": ["a"]}
        code, result = self.run_script(meta, BODY, "--extra-field", "owner:string:title", "--extra-field",
                                       "watchers:list", "--omit-field", "priority", "--omit-field", "dueDate")
        self.assertEqual(code, 0, result)
        front = result["content"].split("---\n")[1]
        expected = [key for key in KEYS if key not in ("priority", "dueDate")]
        expected.insert(expected.index("title") + 1, "owner")
        expected.insert(expected.index("generator"), "watchers")
        self.assertEqual([line.split(":")[0] for line in front.splitlines() if not line.startswith(" ")], expected)
        self.assertIn('\nowner: "山田"\n', front)
        self.assertIn('\nwatchers:\n  - "a"\n', front)
        # Fields that follow the same field keep the order they are given in, whatever comes between.
        mixed = [x for name in ("a:string:description", "b:string:description", "c:string:a",
                                "d:string:description") for x in ("--extra-field", name)]
        code, result = self.run_script(META, BODY, *mixed)
        self.assertEqual(code, 0, result)
        front = result["content"].split("---\n")[1]
        self.assertIn("\na:\nc:\nb:\nd:\ntags:", front)
        nested = [x for name in ("a:string:description", "child:string:a", "b:string:description",
                                 "grand:list:child", "c:string:a") for x in ("--extra-field", name)]
        code, result = self.run_script(META, BODY, *nested)
        self.assertEqual(code, 0, result)
        self.assertIn("\na:\nchild:\ngrand: []\nc:\nb:\ntags:", result["content"].split("---\n")[1])
        for word in ("yes", "No", "true", "null", "on"):
            code, result = self.run_script(META, BODY, "--extra-field", f"{word}:string")
            self.assertEqual(code, 2, word)
            self.assertIn("read by YAML as a value", " ".join(result["errors"]))
        for extra, part in ((("--omit-field", "status"), "cannot be left out"), (("--omit-field", "x"), "not a field"),
                            (("--extra-field", "tags:list"), "already a field"),
                            (("--extra-field", "owner"), "must be list or string"),
                            (("--extra-field", "owner:string:priority", "--omit-field", "priority"), "not a field here"),
                            (("--extra-field", "9x:list"), "ASCII letters")):
            code, result = self.run_script(META, BODY, *extra)
            self.assertEqual(code, 2, extra)
            self.assertIn(part, " ".join(result["errors"]))
        code, result = self.run_script({**META, "tags": ["a"]}, BODY, "--omit-field", "tags")
        self.assertEqual(code, 2)
        self.assertIn("not used in this place", " ".join(result["errors"]))

    def test_the_four_fields_of_the_earlier_form_can_be_added_back_in_place(self):
        # Until 0.4.0 every Action had activities, projects, objectives and roles. A place that
        # keeps that form gives them as extra fields, and gets the earlier order.
        earlier = [x for name in ("activities:list:completed", "projects:list:activities",
                                  "objectives:list:actions", "roles:list:objectives")
                   for x in ("--extra-field", name)]
        code, result = self.run_script({**META, "roles": ["[[役割]]"]}, BODY, *earlier)
        self.assertEqual(code, 0, result)
        front = result["content"].split("---\n")[1]
        self.assertEqual([line.split(":")[0] for line in front.splitlines() if not line.startswith(" ")], [
            "type", "schemaVersion", "title", "description", "tags", "priority", "status", "nextBy", "nextStep",
            "started", "dueDate", "completed", "activities", "projects", "actions", "objectives", "roles",
            "repositories", "generator", "reviewStatus", "created", "updated", "noteId"])
        self.assertIn('\nactivities: []\nprojects: []\nactions: []\nobjectives: []\nroles:\n  - "[[役割]]"\n', front)
        code, result = self.run_script({**META, "roles": ["[[役割]]"]}, BODY)
        self.assertEqual(code, 2)
        self.assertIn("unknown key 'roles'", " ".join(result["errors"]))

    def test_stops_on_a_tag_with_any_uppercase_letter(self):
        for tag in ("Äpfel", "ΑΒΓ", "Tag", "ℂode"):  # ℂ is uppercase and has no lowercase form
            code, result = self.run_script({**META, "tags": [tag]})
            self.assertEqual(code, 2, tag)
            self.assertIn("must be lowercase", " ".join(result["errors"]))
        code, result = self.run_script({**META, "tags": ["äpfel", "生成ai", "agent-harness"]})
        self.assertEqual(code, 0)

    def test_reports_input_files_that_are_not_utf8_as_errors(self):
        args = [sys.executable, str(SCRIPT), "--dir", str(self.out), "--title", "題"]
        utf16 = self.root / "utf16.json"
        utf16.write_bytes(json.dumps(META, ensure_ascii=False).encode("utf-16"))
        good = self.root / "good.json"
        good.write_text(json.dumps(META, ensure_ascii=False), encoding="utf-8")
        cp932 = self.root / "cp932.md"
        cp932.write_bytes("本文\n".encode("cp932"))
        for meta, body, part in ((utf16, None, "cannot read --meta"), (good, cp932, "cannot read the body")):
            extra = ["--body", str(body)] if body else []
            proc = subprocess.run([*args, "--meta", str(meta), *extra, "--write"], check=False, capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 2, proc.stderr)
            result = json.loads(proc.stdout)
            self.assertIn(part, " ".join(result["errors"]))
            self.assertFalse(result["written"])
        self.assertFalse(self.out.exists())

    def test_a_report_that_cannot_be_written_still_tells_that_the_note_was(self):
        blocker = self.root / "blocker"
        blocker.write_text("a file, not a folder\n", encoding="utf-8")
        code, result = self.run_script(META, BODY, "--write", "--report", str(blocker / "report.json"))
        self.assertEqual(code, 2)
        self.assertIn("cannot write --report", " ".join(result["errors"]))
        self.assertTrue(result["written"])
        self.assertTrue(Path(result["path"]).is_file())

    def test_a_note_that_cannot_be_written_is_reported_and_leaves_no_partial_file(self):
        # A lone surrogate comes out of json.loads("\ud800") and cannot be written as UTF-8.
        (self.root / "meta.json").write_text('{"generator": "Codex", "description": "x\\ud800"}', encoding="utf-8")
        proc = subprocess.run([sys.executable, str(SCRIPT), "--dir", str(self.out), "--title", "題", "--meta",
                               str(self.root / "meta.json"), "--write"], check=False, capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 2, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertIn("cannot write the note", " ".join(result["errors"]))
        self.assertFalse(result["written"])
        self.assertFalse(Path(result["path"]).exists())

    def test_a_note_is_removed_when_writing_and_closing_it_both_fail(self):
        spec = importlib.util.spec_from_file_location("create_note", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        target = self.root / "full disk" / "note.md"

        class FullDisk:
            """A file that was created, then fails on write and again on close, as a full disk does."""
            def __init__(self, handle):
                self.handle = handle

            def write(self, text):
                raise OSError(28, "No space left on device")

            def close(self):
                self.handle.close()
                raise OSError(28, "No space left on device")

        real_open = Path.open
        with (
            mock.patch.object(Path, "open", lambda self, *a, **k: FullDisk(real_open(self, *a, **k))),
            self.assertRaises(OSError),
        ):
            module.write_new(target, "text\n")
        self.assertFalse(target.exists())
        module.write_new(target, "text\n")  # the name is free again
        self.assertEqual(target.read_bytes(), b"text\n")
        with self.assertRaises(FileExistsError):
            module.write_new(target, "other\n")
        self.assertEqual(target.read_bytes(), b"text\n")

    def test_the_review_baseline_commands_find_a_quoted_value_and_a_note_renamed_since(self):
        records = (SKILL / "references" / "records.md").read_text(encoding="utf-8")
        self.assertIn('git -c core.quotepath=false log -1 --follow --format=%h --name-status '
                      '-G"^reviewStatus: .?accepted" -- "<path>"', records)
        self.assertIn('git diff "<基準>:<基準の時点のパス>" -- "<今のパス>"', records)

        def git(*args):
            proc = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c",
                                   "core.autocrlf=false", *args], cwd=self.root, check=False, capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return proc.stdout

        def find(path):
            out = git("-c", "core.quotepath=false", "log", "-1", "--follow", "--format=%h", "--name-status",
                      "-G^reviewStatus: .?accepted", "--", path)
            commit, line = [part for part in out.splitlines() if part]
            return commit, line.split("\t")

        def note(status, *extra):
            return ("---\nreviewStatus: " + status + "\n---\n" + "".join(f"line {n}\n" for n in range(1, 11))
                    + "".join(extra)).encode("utf-8")

        old, new, last = "20261209 古い名前.md", "20261209 新しい名前.md", "20261209 最後の名前.md"
        git("init", "-q", "-b", "main")
        (self.root / old).write_bytes(note('"accepted"'))
        git("add", "-A")
        git("commit", "-q", "-m", "accepted")
        # The same commit renames the note and leaves accepted: the baseline is its parent, at the old path.
        git("mv", old, new)
        (self.root / new).write_bytes(note('"unreviewed"', "edited\n"))
        git("commit", "-q", "-a", "-m", "renamed and edited")
        commit, fields = find(new)
        self.assertEqual(commit, git("log", "-1", "--format=%h").strip())
        self.assertEqual((fields[0][0], fields[1:]), ("R", [old, new]))
        # Renamed again, then rewritten so much that rename detection in a diff would not pair the two files.
        git("mv", new, last)
        git("commit", "-q", "-m", "renamed again")
        (self.root / last).write_bytes(note('"unreviewed"', "edited\n", *(f"new {n}\n" for n in range(200))))
        git("commit", "-q", "-a", "-m", "rewritten")
        self.assertEqual(find(last)[0], commit)
        self.assertIn("-line 1", git("diff", "-M", f"{commit}^", "--", old, last))  # -M shows a delete and an add
        diff = git("diff", f"{commit}^:{old}", "--", last)
        self.assertIn('-reviewStatus: "accepted"', diff)
        self.assertIn("+edited", diff)
        self.assertNotIn("-line 1", diff)
        # The commit that set accepted is itself the baseline, at its own path.
        (self.root / last).write_bytes(note('"accepted"', "edited\n"))
        git("commit", "-q", "-a", "-m", "accepted again")
        commit, fields = find(last)
        self.assertEqual(commit, git("log", "-1", "--format=%h").strip())
        self.assertEqual(fields, ["M", last])
        self.assertEqual(git("diff", f"{commit}:{last}", "--", last), "")

if __name__ == "__main__":
    unittest.main()
