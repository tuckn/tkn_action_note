import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from tkn_action_note.config import RELATIVE, validate

SCHEMA = 'schema_version: "1.0.0"\n'
WHEN = "2025-12-31T23:59:59-05:00"
UNSET = dict.fromkeys(("actions_dir", "year_folders", "file_name_prefix", "folder_pattern", "language",
                       "body_template",
                       "extra_fields", "omit_fields", "default_place", "place"), "default")
KEYS = ("type", "schemaVersion", "title", "description", "tags", "priority", "status", "nextBy", "nextStep",
        "started", "dueDate", "completed", "actions",
        "repositories", "generator", "reviewStatus", "created", "updated", "noteId")
NEW = ("new", "--meta", "meta.json", "--title", "日本語の題", "--created", WHEN)
REASON = ("--actor", "Example", "--basis", "試験 123")
LOG = ("--kind", "CHECKED", "--text", "確認した。", *REASON)


def snapshot(root):
    return {
        p: (p.stat().st_mtime_ns, p.read_bytes()) if p.is_file() else None for p in root.rglob("*")
    }


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.cwd = self.root / "work"
        self.cwd.mkdir()
        self.home.mkdir()
        self.user = self.home / RELATIVE
        self.local = self.cwd / RELATIVE
        self.env = {**os.environ, "USERPROFILE": str(self.home), "HOME": str(self.home)}
        self.exe = Path(sys.executable).with_name(
            "tkn-action-note.exe" if os.name == "nt" else "tkn-action-note"
        )
        (self.cwd / "meta.json").write_bytes(
            '{"generator":"Example","repositories":["見本"],"nextBy":"ai","nextStep":"確認"}'.encode()
        )

    def run_cli(self, *args, code=0, cwd=None):
        proc = subprocess.run(
            [self.exe, *args],
            cwd=cwd or self.cwd,
            env=self.env,
            encoding="utf-8",
            capture_output=True,
            check=False,
            timeout=20,
        )
        self.assertEqual(proc.returncode, code, (args, proc.stdout, proc.stderr))
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn("\033", proc.stderr)
        return proc

    def cli(self, *args, **options):
        return json.loads(self.run_cli(*args, "--json", **options).stdout)

    def test_entry_point_and_output(self):
        self.assertIn("--json", self.run_cli("--help").stdout)
        self.assertIn("0.6.0", self.run_cli("--version").stdout)
        proc = self.run_cli("config", "list")
        self.assertIn(f"user_config={self.user}", proc.stdout)
        self.assertIn("[INFO]", proc.stderr)
        self.assertEqual(self.run_cli("-q", "config", "list").stderr, "")
        self.assertIn("[DEBUG]", self.run_cli("config", "-v", "list").stderr)
        self.assertIn("errors", self.cli("--quiet", "where", "-v", code=2))
        self.assertIn("errors", self.cli("set", "--bad", code=2))
        self.assertIn("[SUCCESS]", self.run_cli("config", "init").stderr)
        self.assertIn("[ERROR]", self.run_cli("where", "-q", code=2).stderr)
        self.assertIn("actions_dir", json.loads(self.run_cli("--json", "config", "list").stdout))

    def test_no_implicit_writes(self):
        original = snapshot(self.root)
        self.assertIsNone(self.cli("config", "list")["actions_dir"])
        for args in [("where",), ("find",), (*NEW, "--write"), ("show", "--note-id", str(uuid4()))]:
            self.assertIn("--dir", self.cli(*args, code=2)["errors"][0])
        self.cli("find", "--dir", "missing", code=2)
        self.assertIn("schema_version", self.cli("config", "init", "--dry-run")["diff"])
        self.assertEqual(snapshot(self.root), original)

    def test_init_and_five_layers(self):
        self.assertFalse(self.cli("config", "list")["year_folders"])
        self.assertEqual(self.cli("config", "init")["path"], str(self.user))
        self.assertTrue(self.user.read_bytes().startswith(b'schema_version: "1.4.0"\n'))
        self.assertEqual(self.cli("config", "init")["result"], "unchanged")
        self.user.write_bytes((SCHEMA + "actions_dir: ~/notes\nyear_folders: true\n").encode())
        orig = snapshot(self.root)
        self.cli("config", "init", code=2)
        self.assertEqual(snapshot(self.root), orig)
        where = self.cli("where", cwd=self.home)
        self.assertEqual(len(where["loaded"]), 1)
        self.assertEqual(where["loaded"][0]["source"], "user")
        self.assertEqual(where["actions_dir"], str(self.home / "notes"))
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes(b'actions_dir: relative\nschema_version: "1.0.9"\n')
        where = self.cli("where")
        self.assertEqual(where["actions_dir"], str(self.cwd / "relative"))
        self.assertTrue(where["year_folders"])
        self.assertEqual(where["schema_version"], "1.4.0")
        self.assertEqual(where["loaded"][1]["schema_version"], "1.0.9")
        self.assertEqual(where["sources"], {**UNSET, "actions_dir": "workspace", "year_folders": "user"})
        extra = self.root / "extra.yaml"
        extra.write_bytes((SCHEMA + "actions_dir: extra\nyear_folders: false\n").encode())
        where = self.cli("--config", extra, "where")
        self.assertEqual(where["actions_dir"], str(self.cwd / "extra"))
        self.assertFalse(where["year_folders"])
        result = self.cli("config", "list", "--dir", "chosen", "--config", extra)
        self.assertEqual(result["actions_dir"], str(self.cwd / "chosen"))
        self.assertEqual(result["sources"], {**UNSET, "actions_dir": "--dir", "year_folders": "--config"})

    def test_validation_before_merge(self):
        self.cli("where", "--dir", "ok", "--config", "absent.yaml", code=2)
        self.user.parent.mkdir(parents=True)
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes((SCHEMA + "actions_dir: good\n").encode())
        for bad in (
            "other: value",
            "actions_dir: [bad]",
            "year_folders: yes",
            "actions_dir: 3",
            "year_folders: 'false'",
            "actions_dir: ''",
            "year_folders: true\nyear_folders: false",
            "file_name_prefix: 'date '",
            "file_name_prefix: 'yyyy/MM '",
            "file_name_prefix: ' yyyyMMdd '",
            "file_name_prefix: 3",
            "folder_pattern: '../yyyy'",
            "folder_pattern: 'yyyy//MM'",
            "folder_pattern: 'year'",
            "folder_pattern: ''",
            "folder_pattern: \"'aux'/yyyy\"",
            "file_name_prefix: ''",
            "file_name_prefix: \"'NUL.'\"",
            "file_name_prefix: \"''\"",
            "places: [a]",
            "places:\n  'bad name': {}",
            "places:\n  a:\n    other: 1",
            "places:\n  a:\n    folder_pattern: year",
            "places:\n  a: {}\n  a: {}",
            "default_place: [a]",
            "language: 日本語",
            "language: [ja]",
            "language: j",
            "frontmatter: [a]",
            "frontmatter:\n  other: 1",
            "frontmatter:\n  omit_fields: [status]",
            "frontmatter:\n  omit_fields: [nothing]",
            "frontmatter:\n  omit_fields: tags",
            "frontmatter:\n  extra_fields:\n    - name: tags\n      type: list",
            "frontmatter:\n  extra_fields:\n    - name: a b\n      type: list",
            "frontmatter:\n  extra_fields:\n    - name: owner\n      type: number",
            "frontmatter:\n  extra_fields:\n    - name: owner",
            "frontmatter:\n  extra_fields:\n    - name: owner\n      type: string\n      after: nowhere",
            "frontmatter:\n  extra_fields:\n    - name: owner\n      type: string\n      color: red",
            "frontmatter:\n  extra_fields:\n    - name: owner\n      type: string\n    - name: owner\n      type: list",
            "body_template: ''",
            "frontmatter:\n  extra_fields:\n    - name: 'yes'\n      type: string",
            "frontmatter:\n  extra_fields:\n    - name: 'True'\n      type: list",
            "body_template: [a]",
            "places:\n  a:\n    frontmatter:\n      omit_fields: [noteId]",
            "default_place: missing",
            "folder_pattern: \"'LPT\u00b2'\"",
        ):
            self.user.write_bytes((SCHEMA + bad).encode())
            self.assertIn(str(self.user), self.cli("find", "--dir", ".", code=2)["errors"][0])
        for bad in (
            "",
            "1.0.0",
            '"1.0"',
            '"0.9.0"',
            '"1.5.0"',
            '"2.0.0"',
            '"1.0.01"',
            '"1.0.0-rc"',
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate("schema_version: " + bad if bad else "actions_dir: missing")
        self.user.write_bytes(b"actions_dir: missing\n")
        self.cli("config", "list", code=2)

    def test_file_name_prefix_and_folder_pattern(self):
        created = ("--created", "2026-12-09T08:05:06+09:00")
        self.user.parent.mkdir(parents=True)
        # A settings file of the earlier schema keeps working, with the defaults for the new items.
        self.user.write_bytes((SCHEMA + "actions_dir: notes\nyear_folders: true\n").encode())
        where = self.cli("where")
        self.assertEqual((where["file_name_prefix"], where["folder_pattern"]), ("yyyyMMdd ", None))
        self.assertEqual(Path(self.cli(*NEW, *created)["path"]).parts[-3:-1], ("notes", "2026"))
        self.user.write_bytes(
            b'schema_version: "1.1.0"\nactions_dir: notes\nyear_folders: true\n'
            b"folder_pattern: yyyy/MM\nfile_name_prefix: \"yyyyMMddTHHmmssZ_\"\n")
        result = self.cli(*NEW, *created, "--write")
        path = Path(result["path"])
        self.assertEqual(path.parts[-4:-1], ("notes", "2026", "12"))  # folder_pattern wins over year_folders
        self.assertTrue(path.name.startswith("20261209T080506+0900_"), path.name)
        self.assertTrue(path.is_file())
        self.assertEqual(self.cli("find")["count"], 1)
        # An option of the run wins over the settings; quoted text is literal; --dir takes no pattern.
        other = self.cli(*NEW, *created, "--file-name-prefix", "'d'yyyy-MM-dd ")
        self.assertTrue(Path(other["path"]).name.startswith("d2026-12-09 "))
        direct = self.cli(*NEW, *created, "--dir", "direct")
        self.assertEqual(Path(direct["path"]).parent.name, "direct")
        self.assertTrue(Path(direct["path"]).name.startswith("20261209T080506+0900_"))
        self.assertIn("--file-name-prefix", self.cli(*NEW, "--file-name-prefix", "Date ", code=2)["errors"][0])
        self.assertIn("--file-name-prefix", self.cli(*NEW, "--file-name-prefix", "", code=2)["errors"][0])
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes(b'schema_version: "1.1.0"\nfolder_pattern:\nfile_name_prefix:\n')
        where = self.cli("where")
        self.assertEqual((where["file_name_prefix"], where["folder_pattern"]), ("yyyyMMdd ", None))
        self.assertEqual(where["sources"]["folder_pattern"], "workspace")
        self.assertEqual(Path(self.cli(*NEW, *created)["path"]).parts[-3:-1], ("notes", "2026"))

    def test_places(self):
        created = ("--created", "2026-12-09T08:05:06+09:00")
        self.user.parent.mkdir(parents=True)
        self.user.write_bytes(
            b'schema_version: "1.2.0"\nfolder_pattern: yyyy\ndefault_place: notes\nplaces:\n'
            b"  notes:\n    actions_dir: notes\n"
            b'  project-x:\n    actions_dir: px\n    file_name_prefix: "yyyyMMddTHHmmssZ_"\n'
            b"    folder_pattern:\n")
        where = self.cli("where")
        self.assertEqual((where["place"], where["actions_dir"]), ("notes", str(self.cwd / "notes")))
        self.assertEqual(where["sources"]["actions_dir"], "user:places.notes")
        self.assertEqual(where["sources"]["place"], "user")
        self.assertEqual(where["places"]["project-x"], {
            "actions_dir": str(self.cwd / "px"), "year_folders": False,
            "file_name_prefix": "yyyyMMddTHHmmssZ_", "folder_pattern": None, "language": None,
            "body_template": None,
            "frontmatter": {"extra_fields": [], "omit_fields": [], "fields": list(KEYS)}})
        # The default place takes what it does not give from the top level.
        first = Path(self.cli(*NEW, *created, "--write")["path"])
        self.assertEqual(first.parts[-3:-1], ("notes", "2026"))
        self.assertTrue(first.name.startswith("20261209 "))
        second = Path(self.cli(*NEW, *created, "--place", "project-x", "--write")["path"])
        self.assertEqual(second.parent, self.cwd / "px")
        self.assertTrue(second.name.startswith("20261209T080506+0900_"))
        self.assertEqual(self.cli("find")["count"], 1)
        self.assertEqual(self.cli("find", "--place", "project-x")["notes"][0]["path"], str(second))
        everywhere = self.cli("find", "--all-places")
        self.assertEqual({row["place"]: row["path"] for row in everywhere["notes"]},
                         {"notes": str(first), "project-x": str(second)})
        for extra in (("--dir", "px"), ("--place", "notes")):
            self.cli("find", "--all-places", *extra, code=2)
        # The folder of the top level is searched too, a file reached twice is listed once, and
        # a note that names the repository comes before one that only has it in the title.
        old = self.cwd / "old"
        (self.cwd / "meta2.json").write_text('{"generator": "x", "repositories": ["日本語の題"]}',
                                             encoding="utf-8")
        named = Path(self.cli("new", "--meta", "meta2.json", "--title", "別の題", *created,
                              "--dir", old, "--write")["path"])
        overlap = self.root / "overlap.yaml"
        overlap.write_bytes(
            b'schema_version: "1.2.0"\nactions_dir: old\nplaces:\n'
            b"  again:\n    actions_dir: notes/../notes\n  inside:\n    actions_dir: notes/2026\n")
        everywhere = self.cli("--config", overlap, "find", "--all-places", "--repo", "日本語の題")
        self.assertEqual([(row["place"], Path(row["path"]).name) for row in everywhere["notes"]],
                         [(None, named.name), ("notes", first.name), ("project-x", second.name)])
        self.assertEqual(everywhere["count"], 3)
        self.assertEqual({row["place"]: row["root"] for row in everywhere["notes"]},
                         {None: str(old), "notes": str(self.cwd / "notes"), "project-x": str(self.cwd / "px")})
        self.assertEqual(everywhere["unsearched"], [])
        # A note of the top level is found again by its id with the folder it was found under.
        self.assertEqual(self.cli("--config", overlap, "show", "--note-id",
                                  everywhere["notes"][0]["noteId"], "--dir", old)["path"], str(named))
        # A place whose folder is not there yet is reported, and the others are still searched.
        overlap.write_bytes(
            b'schema_version: "1.2.0"\nplaces:\n  later:\n    actions_dir: not-yet\n  unset: {}\n')
        partly = self.cli("--config", overlap, "find", "--all-places")
        self.assertEqual(partly["count"], 2)
        self.assertEqual([(row["place"], row["root"]) for row in partly["unsearched"]],
                         [("unset", None), ("later", str(self.cwd / "not-yet"))])

        # A workspace file changes one item of a place and the default; the rest stays.
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes(
            b'schema_version: "1.2.0"\ndefault_place: project-x\nplaces:\n  project-x:\n'
            b'    file_name_prefix: "yyyy-MM-dd_"\n  extra:\n    actions_dir: extra\n')
        where = self.cli("where")
        self.assertEqual((where["place"], where["actions_dir"]), ("project-x", str(self.cwd / "px")))
        self.assertEqual(where["file_name_prefix"], "yyyy-MM-dd_")
        self.assertEqual(where["sources"]["file_name_prefix"], "workspace:places.project-x")
        self.assertEqual(where["sources"]["actions_dir"], "user:places.project-x")
        self.assertEqual(sorted(where["places"]), ["extra", "notes", "project-x"])
        # --dir keeps the file name rule of the place; a note is found again by its id in the place.
        direct = Path(self.cli(*NEW, *created, "--dir", "direct")["path"])
        self.assertEqual((direct.parent.name, direct.name[:11]), ("direct", "2026-12-09_"))
        note_id = self.cli("show", second)["noteId"]
        self.assertEqual(self.cli("show", "--note-id", note_id)["path"], str(second))
        self.cli("show", "--note-id", note_id, "--place", "notes", code=2)
        # The language of a place: its own, or the one of the top level.
        self.local.write_bytes(
            b'schema_version: "1.4.0"\nlanguage: ja\nplaces:\n  project-x:\n    language: en\n'
            b'  extra:\n    actions_dir: extra\n')
        self.assertEqual(self.cli("where")["language"], "ja")
        english = self.cli("where", "--place", "project-x")
        self.assertEqual((english["language"], english["sources"]["language"]),
                         ("en", "workspace:places.project-x"))
        self.assertEqual(english["places"]["notes"]["language"], "ja")
        norwegian = self.root / "no.yaml"
        norwegian.write_bytes(b'schema_version: "1.4.0"\nlanguage: no\n')
        self.assertEqual(self.cli("--config", norwegian, "where")["language"], "no")

        # A name that is not there: nothing is guessed.
        error = self.cli("where", "--place", "nowhere", code=2)["errors"][0]
        for part in ("'nowhere'", "--place", "extra、notes、project-x", str(self.user), str(self.local)):
            self.assertIn(part, error)
        self.local.write_bytes(b'schema_version: "1.2.0"\ndefault_place: gone\n')
        error = self.cli("find", code=2)["errors"][0]
        self.assertIn("'gone'（workspace の指定）", error)
        self.cli("config", "init", "--place", "notes", code=2)
        # A place without a folder says which place it is.
        self.local.write_bytes(b'schema_version: "1.2.0"\nplaces:\n  empty: {}\n')
        self.assertIn("place 'empty'", self.cli("find", "--place", "empty", code=2)["errors"][0])

    def test_frontmatter_fields_and_body_template(self):
        created = ("--created", "2026-12-09T08:05:06+09:00")
        self.user.parent.mkdir(parents=True)
        (self.cwd / "body.md").write_text("## 自分のひな形\n", encoding="utf-8")
        self.user.write_bytes(
            b'schema_version: "1.3.0"\nactions_dir: notes\nbody_template: body.md\nfrontmatter:\n'
            b"  omit_fields: [started, dueDate]\n  extra_fields:\n"
            b"    - name: customer\n      type: string\n      after: description\n"
            b"    - name: reviewers\n      type: list\n"
            b"    - name: ticket\n      type: string\n      after: description\n"
            b"places:\n  plain:\n    actions_dir: plain\n    body_template:\n    frontmatter:\n"
            b"      extra_fields:\n      omit_fields: [priority]\n")
        where = self.cli("where")
        self.assertEqual(where["frontmatter"]["extra_fields"],
                         ["customer:string:description", "reviewers:list", "ticket:string:description"])
        self.assertEqual(where["frontmatter"]["fields"], [
            "type", "schemaVersion", "title", "description", "customer", "ticket", "tags", "priority", "status",
            "nextBy", "nextStep", "completed", "actions", "repositories", "reviewers",
            "generator", "reviewStatus", "created", "updated", "noteId"])
        self.assertEqual(where["body_template"], str(self.cwd / "body.md"))
        self.assertEqual(where["places"]["plain"]["frontmatter"], {
            "extra_fields": [], "omit_fields": ["priority"], "fields": [k for k in KEYS if k != "priority"]})
        self.assertIsNone(where["places"]["plain"]["body_template"])
        (self.cwd / "meta3.json").write_text(json.dumps(
            {"generator": "x", "customer": "例の会社", "reviewers": ["a", "b"]}, ensure_ascii=False), encoding="utf-8")
        own = ("new", "--meta", "meta3.json", "--title", "独自の項目", *created)
        result = self.cli(*own, "--write")
        text = Path(result["path"]).read_text(encoding="utf-8")
        self.assertTrue(result["bodyFromTemplate"])
        self.assertTrue(text.endswith("---\n\n## 自分のひな形\n"))
        self.assertIn('\ndescription:\ncustomer: "例の会社"\nticket:\ntags: []\n', text)
        self.assertIn('\nrepositories: []\nreviewers:\n  - "a"\n  - "b"\ngenerator: "x"\n', text)
        self.assertNotIn("dueDate", text)
        # The note is read and changed like any other.
        self.assertEqual(self.cli("find")["count"], 1)
        self.cli("log", result["path"], *LOG)
        self.assertIn('customer: "例の会社"', Path(result["path"]).read_text(encoding="utf-8"))
        # A field that is left out, or is not a field of the place, stops the creation.
        for key, value in (("dueDate", "2026-12-31"), ("unknown", "x"), ("reviewers", "one"), ("customer", ["x"])):
            (self.cwd / "bad.json").write_text(json.dumps({"generator": "x", key: value}), encoding="utf-8")
            self.assertIn(key, self.cli("new", "--meta", "bad.json", "--title", "題", code=2)["errors"][0])
        # A place sets its own fields and template: here the bundled template and the usual fields.
        plain = self.cli(*own, "--place", "plain", code=2)["errors"][0]
        self.assertIn("customer", plain)
        usual = self.cli(*NEW, "--place", "plain")["content"]
        self.assertIn("\ndueDate:\n", usual)
        self.assertNotIn("priority", usual.split("---")[1])
        self.assertIn("## 1. Context", usual)
        # Options of the run replace the settings.
        once = self.cli(*NEW, "--omit-field", "tags", "--extra-field", "owner:string", "--body-template",
                        self.cwd / "body.md", "--place", "plain")["content"]
        self.assertIn('\nowner:\ngenerator: "Example"\n', once)
        self.assertNotIn("\ntags:", once)
        self.assertIn("\npriority:\n", once)
        # --standard-fields sets the fields of the settings aside, here for another folder.
        standard = self.cli(*NEW, "--dir", "elsewhere", "--standard-fields")["content"].split("---")[1]
        self.assertEqual([line.split(":")[0] for line in standard.strip().splitlines()
                          if not line.startswith(" ")], list(KEYS))
        only = self.cli(*NEW, "--standard-fields", "--omit-field", "tags")["content"].split("---")[1]
        self.assertNotIn("customer", only)
        self.assertNotIn("\ntags:", only)
        self.assertIn("\ndueDate:", only)
        # Fields from two files are checked together; a template that is not there stops the creation.
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes(b'schema_version: "1.3.0"\nfrontmatter:\n  omit_fields: [description]\n')
        self.assertIn("customer", self.cli("where", code=2)["errors"][0])
        self.local.write_bytes(b'schema_version: "1.3.0"\nbody_template: missing.md\n')
        self.assertIn("missing.md", self.cli(*own, code=2)["errors"][0])

    def test_end_to_end(self):
        self.cli("config", "init")
        self.user.write_bytes((SCHEMA + "actions_dir: notes\nyear_folders: true").encode())
        self.assertFalse(self.cli(*NEW)["written"])
        self.assertFalse((self.cwd / "notes").exists())
        new = self.cli(*NEW, "--write")
        path = self.cwd / "notes" / "2025" / "20251231 日本語の題.md"
        self.assertEqual(new["path"], str(path))
        self.assertTrue(new["bodyFromTemplate"])
        note_id = new["noteId"]
        self.assertEqual(self.cli("find", "--repo", "見本")["notes"][0]["noteId"], note_id)
        self.assertEqual(self.cli("show", "--note-id", note_id)["nextStep"], "確認")
        self.cli("log", path, *LOG)
        self.assertEqual(
            self.cli("show", path)["log"][0]["line"],
            "- CHECKED (Example): 確認した。根拠: 試験 123",
        )
        self.cli("set", path, "--status", "Completed", *REASON, "--completed", "2026-01-01")
        show = self.cli("show", path)
        self.assertEqual(
            (show["status"], show["nextBy"], show["nextStep"]), ("Completed", None, None)
        )
        self.assertIn('completed: "2026-01-01"', path.read_text(encoding="utf-8"))
        self.assertIn("DONE (Example)", show["log"][-1]["line"])
        self.assertEqual(self.cli("find", "--open")["count"], 0)
        self.cli("set", path, "--next-by", "ai", code=2)
        self.cli(*NEW, "--write", code=2)

    def test_dry_run_and_report(self):
        args = (*NEW, "--dir", "direct", "--write", "--report", "out/result.json")
        self.user.parent.mkdir(parents=True)
        self.user.write_bytes((SCHEMA + "year_folders: true\n").encode())
        original = snapshot(self.root)
        preview = self.cli(*args, "--dry-run")
        self.assertIn("+type: action", preview["diff"])
        self.assertIn('"written": true', preview["reportDiff"])
        self.assertEqual(snapshot(self.root), original)
        result = self.cli(*args)
        self.assertEqual(json.loads((self.cwd / "out/result.json").read_bytes()), result)
        path = self.cwd / result["path"]
        self.assertEqual(path.parent, self.cwd / "direct")
        original = snapshot(self.root)
        self.cli("show", path)
        self.cli("find", "--dir", "direct")
        self.assertIn("+- CHECKED", self.cli("log", path, *LOG, "--dry-run")["diff"])
        self.assertIn(
            '+status: "Done"',
            self.cli("set", path, "--status", "Done", *REASON, "--dry-run")["diff"],
        )
        self.assertEqual(snapshot(self.root), original)

    def test_change_current_step_and_validate_actor(self):
        path = self.cwd / self.cli(*NEW, "--dir", ".", "--write")["path"]
        original = snapshot(self.root)
        self.cli("set", path, "--status", "OnHold", "--basis", "試験", code=2)
        self.cli("log", path, "--kind", "DECIDED", *REASON, "--text", "結論", code=2)
        self.assertEqual(snapshot(self.root), original)
        result = self.cli("set", path, "--next-by=", "--next-step=")
        self.assertIsNone(result["record"])
        show = self.cli("show", path)
        self.assertEqual((show["nextBy"], show["nextStep"], show["log"]), (None, None, []))

    def test_report_errors_and_no_write_compatibility(self):
        args = (*NEW, "--dir", "notes")
        result = self.cli(*args, "--report", "plan.json")
        self.assertFalse(result["written"])
        self.assertIn("content", result)
        self.assertFalse((self.cwd / "notes").exists())
        self.assertNotIn("content", json.loads((self.cwd / "plan.json").read_bytes()))
        self.assertFalse(self.cli(*args, "--report", "plan.json", "--write", code=2)["written"])
        result = self.cli(*args, "--write", "--report", "meta.json/result.json", code=2)
        self.assertTrue(result["written"])
        self.assertTrue((self.cwd / result["path"]).is_file())

    def test_rename_or_ambiguous(self):
        note_id = self.cli(*NEW, "--dir", ".", "--write")["noteId"]
        original = self.cwd / "20251231 日本語の題.md"
        renamed = original.rename(self.cwd / "改名.md")
        args = ("log", original, "--dir", ".", *LOG)
        self.assertEqual(self.cli(*args, "--note-id", note_id)["path"], str(renamed))
        self.assertFalse(original.exists())
        duplicate = self.cwd / "複製.md"
        duplicate.write_bytes(renamed.read_bytes())
        before = snapshot(self.root)
        self.cli(*args, code=2)
        self.cli(*args, "--note-id", str(uuid4()), code=2)
        self.cli(*args, "--note-id", note_id, code=2)
        self.cli("set", renamed, "--note-id", str(uuid4()), "--next-by", "user", code=2)
        self.assertEqual(snapshot(self.root), before)

    def test_find_and_show_legacy(self):
        year = self.cwd / "2020"
        year.mkdir()
        body = """## Gaps & Actions
- [ ] 作業
- [x] 終了
~~~md
## Log
- [ ] 例
~~~
### 判断待ち
- [ ] 問い
- [X] 回答
> [!ai-proposal]
> - [ ] 候補
## Notes
- [ ] メモ
## Log
### 2020-01-01
- DONE (Example): 先
- DONE (Example): 後
"""
        front = "---\ntype: action\nstatus: Waiting\nnextBy: user\ndescription: 説明\n"
        path = year / "日本語.md"
        path.write_bytes((front + "title: 題\nrepositories: [例]\n---\n" + body).encode())
        (self.cwd / "別名.md").write_bytes((front + "title: 例の調査\n---\n").encode())
        (year / "別種.md").write_bytes(b"---\ntype: other\n---\n")
        (year / "不正.md").write_bytes(b"---\ntype: [\n---\n")
        (year / "文字.md").write_bytes(b"\xff")
        args = (
            "find",
            "--dir",
            ".",
            "--repo",
            "例",
            "--next-by",
            "user",
            "--open",
            "--status",
            "Waiting",
            "--status",
            "InProgress",
            "--text",
            "説明",
        )
        result = self.cli(*args)
        self.assertEqual([item["title"] for item in result["notes"]], ["題", "例の調査"])
        self.assertEqual(len(result["skipped"]), 3)
        self.assertIn("[WARNING]", self.run_cli(*args).stderr)
        self.assertEqual(self.cli("find", "--dir", ".", "--text", "調査")["count"], 1)
        self.assertEqual(self.cli("find", "--dir", ".", "--note-id", str(uuid4()))["count"], 0)
        shown = self.cli("show", path, "--log-lines", "1")
        self.assertIsNone(shown["noteId"])
        self.assertEqual(shown["decisions"], {"unchecked": ["問い"], "checked": ["回答"]})
        self.assertEqual(shown["tasks"], ["作業"])
        self.assertTrue(shown["hasProposal"])
        self.assertEqual(shown["log"], [{"date": "2020-01-01", "line": "- DONE (Example): 後"}])
        self.assertEqual(self.cli("show", path, "--log-lines", "0")["log"], [])
