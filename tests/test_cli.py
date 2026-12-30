import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from tkn_action_note import config, migration
from tkn_action_note.config import RELATIVE, validate

CURRENT = 'schema_version: "2.0.0"\n'
SCHEMA = 'schema_version: "1.0.0"\n'
WHEN = "2025-12-31T23:59:59-05:00"
UNSET = dict.fromkeys(("actions_dir", "file_name_prefix", "folder_pattern", "language",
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
        self.assertIn("0.10.0", self.run_cli("--version").stdout)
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
        for args in [("where",), ("find",), ("find", "--all-places"), (*NEW, "--write"),
                     ("show", "--note-id", str(uuid4()))]:
            self.assertIn("--dir", self.cli(*args, code=2)["errors"][0])
        self.cli("find", "--dir", "missing", code=2)
        self.assertIn("schema_version", self.cli("config", "init", "--dry-run")["diff"])
        self.assertEqual(snapshot(self.root), original)

    def test_init_and_five_layers(self):
        self.assertNotIn("year_folders", self.cli("config", "list"))
        self.assertEqual(self.cli("config", "init")["path"], str(self.user))
        self.assertTrue(self.user.read_bytes().startswith(CURRENT.encode()))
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
        self.assertEqual(where["folder_pattern"], "yyyy")
        self.assertEqual(where["schema_version"], "2.0.0")
        self.assertEqual(where["loaded"][1]["schema_version"], "1.0.9")
        self.assertEqual(where["sources"], {
            **UNSET, "actions_dir": "workspace:places.default", "folder_pattern": "user:places.default",
            "default_place": "workspace", "place": "workspace"})
        extra = self.root / "extra.yaml"
        extra.write_bytes((CURRENT + "places:\n  default:\n    actions_dir: extra\n    folder_pattern:\n").encode())
        where = self.cli("--config", extra, "where")
        self.assertEqual(where["actions_dir"], str(self.cwd / "extra"))
        self.assertIsNone(where["folder_pattern"])
        result = self.cli("config", "list", "--dir", "chosen", "--config", extra)
        self.assertEqual(result["actions_dir"], str(self.cwd / "chosen"))
        self.assertEqual(result["sources"], {
            **UNSET, "actions_dir": "--dir", "folder_pattern": "--config:places.default",
            "default_place": "workspace", "place": "workspace"})

    def test_validation_before_merge(self):
        self.cli("where", "--dir", "ok", "--config", "absent.yaml", code=2)
        self.user.parent.mkdir(parents=True)
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes((CURRENT + "places:\n  default:\n    actions_dir: good\n").encode())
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
            '"2.1.0"',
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
        self.assertEqual((where["file_name_prefix"], where["folder_pattern"]), ("yyyyMMdd ", "yyyy"))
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
        # As in 0.6.0, an empty folder_pattern falls back to year_folders of the file under it.
        self.assertEqual((where["file_name_prefix"], where["folder_pattern"]), ("yyyyMMdd ", "yyyy"))
        self.assertEqual(where["sources"]["folder_pattern"], "user:places.default")
        self.assertEqual(Path(self.cli(*NEW, *created)["path"]).parts[-3:-1], ("notes", "2026"))

    def test_places(self):
        created = ("--created", "2026-12-09T08:05:06+09:00")
        self.user.parent.mkdir(parents=True)
        self.user.write_bytes(
            b'schema_version: "2.0.0"\ndefault_place: notes\nplaces:\n'
            b"  notes:\n    actions_dir: notes\n    folder_pattern: yyyy\n"
            b'  project-x:\n    actions_dir: px\n    file_name_prefix: "yyyyMMddTHHmmssZ_"\n'
            b"    folder_pattern:\n")
        where = self.cli("where")
        self.assertEqual((where["place"], where["actions_dir"]), ("notes", str(self.cwd / "notes")))
        self.assertEqual(where["sources"]["actions_dir"], "user:places.notes")
        self.assertEqual(where["sources"]["place"], "user")
        self.assertEqual(where["places"]["project-x"], {
            "actions_dir": str(self.cwd / "px"),
            "file_name_prefix": "yyyyMMddTHHmmssZ_", "folder_pattern": None, "language": None,
            "body_template": None,
            "frontmatter": {"extra_fields": [], "omit_fields": [], "fields": list(KEYS)}})
        # Only notes uses year folders.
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
        # The migrated default is searched too, a file reached twice is listed once, and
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
                         [("default", named.name), ("notes", first.name), ("project-x", second.name)])
        self.assertEqual(everywhere["count"], 3)
        self.assertEqual({row["place"]: row["root"] for row in everywhere["notes"]},
                         {"default": str(old), "notes": str(self.cwd / "notes"), "project-x": str(self.cwd / "px")})
        self.assertEqual(everywhere["unsearched"], [])
        # The migrated default can be searched by name.
        self.assertEqual(self.cli("--config", overlap, "show", "--note-id",
                                  everywhere["notes"][0]["noteId"], "--place", "default")["path"], str(named))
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
        # A legacy file provides language only to places defined in that same file.
        self.local.write_bytes(
            b'schema_version: "1.4.0"\nlanguage: ja\nplaces:\n  project-x:\n    language: en\n'
            b'  extra:\n    actions_dir: extra\n')
        self.assertIsNone(self.cli("where")["language"])
        english = self.cli("where", "--place", "project-x")
        self.assertEqual((english["language"], english["sources"]["language"]),
                         ("en", "workspace:places.project-x"))
        self.assertIsNone(english["places"]["notes"]["language"])
        self.assertEqual(english["places"]["extra"]["language"], "ja")
        norwegian = self.root / "no.yaml"
        norwegian.write_bytes(b'schema_version: "1.4.0"\nplaces:\n  notes:\n    language: no\n')
        self.assertEqual(self.cli("--config", norwegian, "config", "list", "--place", "notes")["language"], "no")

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

    def test_current_schema_validation(self):
        for key in ("actions_dir", "file_name_prefix", "year_folders", "folder_pattern",
                    "language", "body_template", "frontmatter"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, r"places\.<名前>.*config migrate"):
                validate(CURRENT + key + ":")
        for item in ("year_folders: true", "language: [en]", "actions_dir: 0",
                     "frontmatter: {omit_fields: [title]}", "file_name_prefix: 'bad'",
                     "folder_pattern: ../yyyy", "body_template: []", "unknown: 2"):
            with self.subTest(item=item), self.assertRaises(ValueError) as error:
                validate(CURRENT + "places:\n  x:\n    " + item)
            if item.startswith("year_folders"):
                self.assertIn("config migrate", str(error.exception))
        self.assertEqual(validate('schema_version: "2.0.8"')[0], "2.0.8")

    def test_selection_and_place_defaults(self):
        self.user.parent.mkdir(parents=True)
        user = CURRENT + """places:
  one:
    actions_dir: one
    folder_pattern: yyyy
    file_name_prefix: "yyyy_"
    language: ja
    body_template: body.md
    frontmatter:
      omit_fields: [description]
"""
        self.user.write_bytes(user.encode())
        self.assertEqual(self.cli("where")["place"], "one")
        self.user.write_bytes((user + "  two: {}\n").encode())
        before = snapshot(self.root)
        result = self.cli("config", "list")
        self.assertEqual(snapshot(self.root), before)
        self.assertIsNone(result["place"])
        self.assertEqual(result["places"]["two"], {
            "actions_dir": None, "file_name_prefix": "yyyyMMdd ", "folder_pattern": None,
            "language": None, "body_template": None,
            "frontmatter": {"extra_fields": [], "omit_fields": [], "fields": list(KEYS)}})
        self.assertEqual(result["supported_schema_versions"], ">=1.0.0,<2.1.0")
        where = self.cli("where", code=2)
        self.assertEqual(where["places"], result["places"])
        self.assertEqual(where["supported_schema_versions"], result["supported_schema_versions"])
        for args in [("find",), NEW]:
            message = self.cli(*args, code=2)["errors"][0]
            for word in ("one", "two", "--place", "--dir", "default_place"):
                self.assertIn(word, message)
        all_places = self.cli("find", "--all-places")
        self.assertEqual({r["place"] for r in all_places["unsearched"]}, {"one", "two"})
        self.assertEqual(self.cli("where", "--dir", "x")["file_name_prefix"], "yyyyMMdd ")
        selected = self.cli("where", "--dir", "x", "--place", "one")
        self.assertEqual(selected["language"], "ja")
        self.assertEqual(selected["actions_dir"], str(self.cwd / "x"))
        self.assertEqual(selected["places"]["one"]["actions_dir"], str(self.cwd / "one"))
        self.assertEqual(selected["sources"]["actions_dir"], "--dir")
        self.user.write_bytes((CURRENT + "places:\n  unset: {}\n").encode())
        self.assertEqual(self.cli("find", "--all-places")["unsearched"][0]["place"], "unset")

    def test_legacy_overrides_by_version(self):
        def settle(*texts):
            layers = [config.Layer("user", self.root / f"{n}.yaml", b"", *validate(text))
                      for n, text in enumerate(texts)]
            return config.merge(layers)

        def view(settings, name, *keys):
            return {key: settings.places[name][key] for key in keys}

        cases = [
            ("1.0.0", "actions_dir: notes", {"actions_dir": Path.cwd() / "notes"}),
            ("1.1.0", "year_folders: true\nfolder_pattern: yyyy/MM\nfile_name_prefix: yyyy_",
             {"file_name_prefix": "yyyy_", "folder_pattern": "yyyy/MM"}),
            ("1.2.0", "year_folders: true", {"folder_pattern": "yyyy"}),
            ("1.3.0", "body_template: body.md\nfrontmatter:\n  omit_fields: [tags]",
             {"body_template": Path.cwd() / "body.md", "omit_fields": ["tags"]}),
            ("1.4.9", "language: no", {"language": "no"}),
        ]
        for version, text, expected in cases:
            with self.subTest(version=version):
                declared, values = validate(f'schema_version: "{version}"\n' + text)
                self.assertEqual(declared, version)
                self.assertNotIn("default_place", values)
                self.assertEqual(values.get("default_place_fallback"), "actions_dir" in expected or None)
                self.assertEqual(list(values["places"]), [config.TOP])
                settings = settle(f'schema_version: "{version}"\n' + text)
                if "actions_dir" not in expected:
                    # 0.6.0 had no place without a folder at the top level: none is listed.
                    self.assertEqual(settings.places, {})
                    continue
                self.assertEqual(list(settings.places), ["default"])
                self.assertEqual(view(settings, "default", *expected), expected)
                self.assertEqual(settings.default_place, "default")
        self.assertEqual(validate(SCHEMA + "default_place: x")[1], {"default_place": "x"})
        settings = settle("""schema_version: "1.2.0"
actions_dir: root
year_folders: true
default_place: x
places:
  x:
    folder_pattern:
  y:
    year_folders: false
  z:
    year_folders: true
  default:
    actions_dir: override
""")
        # 0.6.0 used folder_pattern when set and fell back to year_folders when it was empty.
        folders = {name: (items["actions_dir"].name, items["folder_pattern"])
                   for name, items in settings.places.items()}
        self.assertEqual(folders, {
            "x": ("root", "yyyy"), "y": ("root", None), "z": ("root", "yyyy"),
            "default": ("override", "yyyy"),
            # The top level names its own folder beside a place "default": it keeps a name.
            "default-2": ("root", "yyyy")})
        self.assertEqual(settings.default_place, "x")
        # Top-level items with no folder only fed this file's places: no empty place "default".
        settings = settle('schema_version: "1.4.0"\nfolder_pattern: yyyy\nplaces:\n  x:\n    actions_dir: x\n')
        self.assertEqual(list(settings.places), ["x"])
        self.assertEqual(settings.places["x"]["folder_pattern"], "yyyy")
        # Across files: a place written in a lower 1.x file keeps its name and its folder; the
        # upper file's year_folders: false still turns off the year folders of the same place.
        settings = settle(
            'schema_version: "1.2.0"\ndefault_place: default\nplaces:\n  default:\n'
            '    actions_dir: personal\n  x:\n    actions_dir: x\n    year_folders: true\n',
            'schema_version: "1.2.0"\nactions_dir: work\nplaces:\n  x:\n    year_folders: false\n')
        self.assertEqual(settings.place, "default")
        self.assertEqual(settings.actions_dir.name, "personal")
        self.assertEqual(settings.places["default-2"]["actions_dir"].name, "work")
        self.assertIsNone(settings.places["x"]["folder_pattern"])
        # An empty actions_dir at the top level still clears the folder of the files under it.
        settings = settle('schema_version: "1.0.0"\nactions_dir: personal\n',
                          'schema_version: "1.2.0"\nactions_dir:\nplaces:\n  other:\n    actions_dir: work\n')
        self.assertIsNone(settings.places["default"]["actions_dir"])
        # An empty default_place chose the top level, not a place that happens to be "default".
        settings = settle('schema_version: "1.2.0"\ndefault_place:\nplaces:\n'
                          '  default:\n    actions_dir: a\n  other:\n    actions_dir: b\n')
        self.assertIsNone(settings.place)
        # A 2.0.0 file that writes folder_pattern for a place sets it, year_folders under it or not.
        settings = settle('schema_version: "1.0.0"\nactions_dir: notes\nyear_folders: true\n',
                          CURRENT + "places:\n  default:\n    folder_pattern:\n")
        self.assertIsNone(settings.places["default"]["folder_pattern"])

    def test_legacy_choice_of_place_across_files(self):
        # 0.6.0 used a top-level folder only when no file chose a place, and an empty
        # default_place chose the top level over what the files under it chose.
        self.user.parent.mkdir(parents=True)
        self.local.parent.mkdir(parents=True)
        cases = [
            ("default_place: x\nplaces:\n  x: {actions_dir: x}\n", "actions_dir: local\n", "x"),
            ("actions_dir: top\nplaces:\n  x: {actions_dir: x}\n  y: {actions_dir: y}\n",
             None, "default"),
            ("actions_dir: top\ndefault_place:\nplaces:\n  x: {actions_dir: x}\n", None, "default"),
            ("actions_dir: top\ndefault_place: x\nplaces:\n  x: {actions_dir: x}\n",
             "default_place:\n", "default"),
        ]
        for user, local, selected in cases:
            with self.subTest(user=user, local=local):
                self.user.write_bytes((SCHEMA.replace("1.0.0", "1.2.0") + user).encode())
                if local is None:
                    self.local.unlink(missing_ok=True)
                else:
                    self.local.write_bytes((SCHEMA.replace("1.0.0", "1.2.0") + local).encode())
                self.assertEqual(self.cli("where")["place"], selected)
                # Writing the files keeps the choice, or refuses to write.
                preview = self.cli("config", "migrate", "--dry-run")
                self.assertTrue(all(r["result"] == "planned" for r in preview["files"]
                                    if r["result"] != "absent"))
        # A frontmatter shape that only holds once every file is merged is still accepted.
        self.user.write_bytes((CURRENT + "default_place: a\nplaces:\n  a:\n    actions_dir: a\n"
                               "    frontmatter:\n      omit_fields: [description]\n").encode())
        self.local.write_bytes((CURRENT + "places:\n  a:\n    frontmatter:\n      omit_fields: []\n"
                                "      extra_fields:\n        - {name: customer, type: string, "
                                "after: description}\n").encode())
        self.assertIn("customer", self.cli("where")["frontmatter"]["fields"])

    def test_legacy_top_level_across_files(self):
        self.user.parent.mkdir(parents=True)
        self.local.parent.mkdir(parents=True)
        v12 = SCHEMA.replace("1.0.0", "1.2.0")
        # The top level of an upper file still overrides the top level of a lower one, even
        # when the upper file also has places.
        self.user.write_bytes((v12 + "actions_dir: personal\nyear_folders: true\n").encode())
        self.local.write_bytes((v12 + "year_folders: false\nplaces:\n  p: {actions_dir: p}\n").encode())
        where = self.cli("where")
        self.assertEqual((where["place"], where["folder_pattern"]), ("default", None))
        # An empty default_place chose the top level; with no folder there, nothing is chosen,
        # even with a single place beside it.
        self.local.write_bytes((v12 + "default_place:\n").encode())
        self.user.write_bytes((v12 + "places:\n  only: {actions_dir: only}\n").encode())
        self.assertIsNone(self.cli("where", code=2)["place"])
        self.cli(*NEW, code=2)
        # An empty default_place in a 2.0.0 file also drops the top-level folder of a 1.x file.
        self.user.write_bytes((v12 + "actions_dir: personal\n").encode())
        self.local.write_bytes((CURRENT + "default_place:\nplaces:\n  other: {actions_dir: other}\n").encode())
        self.assertIsNone(self.cli("where", code=2)["place"])

    def test_migration_refusals(self):
        self.user.parent.mkdir(parents=True)
        self.local.parent.mkdir(parents=True)
        v11 = SCHEMA.replace("1.0.0", "1.1.0")
        # Values must also hold without --config: the workspace's year_folders: false only
        # matters when the extra file is left out.
        self.user.write_bytes((v11 + "actions_dir: notes\nyear_folders: true\n").encode())
        self.local.write_bytes((v11 + "year_folders: false\n").encode())
        extra = self.root / "extra.yaml"
        extra.write_bytes((v11 + "folder_pattern: yyyy/MM\n").encode())
        original = snapshot(self.root)
        self.assertIn("移行前後", self.cli("config", "migrate", "--config", extra, code=2)["errors"][0])
        self.assertEqual(snapshot(self.root), original)
        # A hand-written place "default" in a 1.x file would become the top level in 2.0.0.
        self.local.unlink()
        self.user.write_bytes((SCHEMA.replace("1.0.0", "1.2.0") + "default_place: default\n"
                               "places:\n  default: {actions_dir: personal}\n").encode())
        self.assertIn("default", self.cli("config", "migrate", code=2)["errors"][0])
        self.assertEqual(self.cli("where")["actions_dir"], str(self.cwd / "personal"))

    def test_migration_compares_a_file_given_twice(self):
        # The user file given again with --config is applied twice: dropping its empty
        # folder_pattern would let the workspace's "yyyy" through, so nothing is written.
        self.user.parent.mkdir(parents=True)
        self.local.parent.mkdir(parents=True)
        self.user.write_bytes((SCHEMA.replace("1.0.0", "1.4.0") + "default_place: a\n"
                               "places:\n  a:\n    actions_dir: a\n    folder_pattern:\n").encode())
        self.local.write_bytes((CURRENT + "places:\n  a:\n    folder_pattern: yyyy\n").encode())
        self.assertIsNone(self.cli("--config", str(self.user), "where")["folder_pattern"])
        original = snapshot(self.root)
        result = self.cli("config", "migrate", "--config", str(self.user), code=2)
        self.assertIn("移行前後", result["errors"][0])
        self.assertEqual(snapshot(self.root), original)

    def test_schema_errors_for_every_reader(self):
        self.user.parent.mkdir(parents=True)
        for value, code in [(None, "missing"), ("2.0.0", "invalid"), ('"1.2"', "invalid"),
                            ('"1.5.0"', "unsupported"), ('"1.99.9"', "unsupported"),
                            ('"2.1.0"', "unsupported"), ('"3.0.0"', "unsupported")]:
            with self.subTest(value=value):
                text = "other: unknown\n" + ("schema_version: " + value if value else "")
                self.user.write_bytes(text.encode())
                result = self.cli("config", "list", code=2)
                self.assertIn("schema_version", result["errors"][0])
                self.assertEqual(result["config_errors"], [{
                    "path": str(self.user), "schema_version": value.strip('"') if value else None,
                    "code": "schema_version_" + code, "supported_schema_versions": ">=1.0.0,<2.1.0"}])
        self.assertIn("0.10.0", self.run_cli("--version").stdout)
        for args in [("where",), ("find",), NEW, ("show", "a"), ("log", "a", *LOG),
                     ("set", "a"), ("config", "migrate")]:
            self.assertEqual(self.cli(*args, code=2)["config_errors"], result["config_errors"])

    def test_unknown_keys_in_config_errors(self):
        self.user.parent.mkdir(parents=True)
        extra = self.root / "extra.yaml"
        old = SCHEMA.replace("1.0.0", "1.4.0")
        field = "{name: a, type: string, "
        for text, key in [
            (CURRENT + "other: 1\n", "other"),
            (CURRENT + "actions_dir: notes\n", "actions_dir"),
            (CURRENT + "places: {x: {other: 1}}\n", "places.x.other"),
            (CURRENT + "places: {x: {year_folders: true}}\n", "places.x.year_folders"),
            (CURRENT + "places: {x: {frontmatter: {other: 1}}}\n", "places.x.frontmatter.other"),
            (CURRENT + "places: {x: {frontmatter: {extra_fields: [" + field + "other: 1}]}}}\n",
             "places.x.frontmatter.extra_fields.other"),
            (old + "other: 1\n", "other"),
            (old + "frontmatter: {other: 1}\n", "frontmatter.other"),
        ]:
            with self.subTest(text=text):
                extra.write_bytes(text.encode())
                result = self.cli("where", "--config", extra, code=2)
                self.assertEqual(len(result["errors"]), 1)
                self.assertTrue(result["errors"][0].startswith(f"{extra}: 未知の設定項目です: {key}"))
                self.assertEqual(result["config_errors"], [{
                    "code": "unknown_key", "path": str(extra), "schema_version": text.split('"')[1],
                    "supported_schema_versions": ">=1.0.0,<2.1.0", "key": key}])
        self.user.write_bytes(text.encode())
        for args in [("config", "list"), ("find",), NEW, ("log", "a", *LOG), ("config", "migrate")]:
            error = self.cli(*args, code=2)["config_errors"][0]
            self.assertEqual((error["code"], error["path"]), ("unknown_key", str(self.user)))
        # Another mistake in a value the settings know is only in errors.
        self.user.write_bytes((CURRENT + "places: {x: {language: [en]}}\n").encode())
        self.assertNotIn("config_errors", self.cli("where", code=2))

    def test_migration(self):
        self.user.parent.mkdir(parents=True)
        self.local.parent.mkdir(parents=True)
        self.user.write_bytes(b'\xef\xbb\xbfschema_version: "1.4.0"\r\n# original\r\n'
                              b"actions_dir: ~/notes\nyear_folders: true\nlanguage: ja\n"
                              b"places:\n  other:\n    actions_dir: it's here\n"
                              b"    body_template: body.md\n    file_name_prefix: yyyy_\n"
                              b"    frontmatter:\n      omit_fields: [tags]\n      extra_fields:\n"
                              b"        - {name: owner, type: string, after: description}\n")
        self.local.write_bytes(b'schema_version: "1.2.0"\ndefault_place: other\n')
        extra = self.root / "extra.yaml"
        extra.write_bytes(b'schema_version: "1.3.0"\nplaces:\n  other:\n    folder_pattern: yyyy/MM\n')
        options = ("--config", extra)
        original = snapshot(self.root)
        before = self.cli("config", "list", *options)
        self.assertTrue(all(r["migrated"] for r in before["loaded"]))
        self.assertEqual(before["place"], "other")
        self.assertEqual(before["folder_pattern"], "yyyy/MM")  # folder_pattern wins over year_folders
        self.assertEqual(before["places"]["default"]["folder_pattern"], "yyyy")
        preview = self.cli("config", "migrate", "--dry-run", *options)["files"]
        self.assertEqual(snapshot(self.root), original)
        for row in preview:
            self.assertEqual(row["result"], "planned")
            self.assertIn('+schema_version: "2.0.0"', row["diff"])
        rows = self.cli("config", "migrate", *options)["files"]
        self.assertEqual([r["source"] for r in rows], ["user", "workspace", "--config"])
        self.assertEqual([r["from_schema_version"] for r in rows], ["1.4.0", "1.2.0", "1.3.0"])
        self.assertEqual(len({r["backup"] for r in rows}), 3)
        for row in rows:
            self.assertEqual(row["result"], "migrated")
            path, backup = Path(row["path"]), Path(row["backup"])
            self.assertEqual(backup.parent.parent, self.user.parent / "data/backups")
            self.assertRegex(backup.parent.name, r"^\d{8}T\d{6}$")
            self.assertEqual(backup.read_bytes(), original[path][1])
            data = path.read_bytes()
            self.assertTrue(data.startswith(CURRENT.encode()))
            self.assertNotIn(b"\r", data)
        text = self.user.read_text(encoding="utf-8")
        for part in ("actions_dir: '~/notes'", "actions_dir: 'it''s here'", 'folder_pattern: "yyyy"',
                     'file_name_prefix: "yyyy_"', "body_template: 'body.md'"):
            self.assertIn(part, text)
        self.assertNotIn("# original", text)
        saved = snapshot(self.root)
        after = self.cli("config", "list", *options)
        before.pop("loaded")
        layers = after.pop("loaded")
        self.assertEqual(before, after)
        self.assertTrue(all(not r["migrated"] and r["schema_version"] == "2.0.0" for r in layers))
        self.assertEqual([r["result"] for r in self.cli("config", "migrate", *options)["files"]],
                         ["unchanged"] * 3)
        self.assertEqual(snapshot(self.root), saved)

    def test_backup_collision_and_round_trip_guard(self):
        layer = config.Layer("user", self.user, b"original", "1.0.0", {})
        first = migration.backup(self.root, layer)
        layer.original = b"another"
        second = migration.backup(self.root, layer)
        self.assertEqual(first.read_bytes(), b"original")
        self.assertEqual(second.read_bytes(), b"another")

        self.user.parent.mkdir(parents=True)
        self.user.write_bytes((SCHEMA + "actions_dir: notes\n").encode())
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes((CURRENT + "places:\n  default:\n    actions_dir: other\n").encode())
        before = snapshot(self.root)
        # Even a conversion error masked by the workspace override must stop all writes.
        wrong = CURRENT + "default_place: default\nplaces:\n  default:\n    actions_dir: wrong\n"
        with (patch.dict(os.environ, self.env), patch.object(Path, "cwd", return_value=self.cwd),
              patch.object(migration, "render", return_value=wrong),
              self.assertRaisesRegex(ValueError, "一致しません")):
            migration.migrate(None, False)
        self.assertEqual(snapshot(self.root), before)

    def test_migration_targets_and_failure(self):
        self.assertEqual([r["result"] for r in self.cli("config", "migrate", "--config", "absent")["files"]],
                         ["absent"] * 3)
        self.user.parent.mkdir(parents=True)
        self.user.write_bytes((SCHEMA + "actions_dir: a\n").encode())
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes((CURRENT + "actions_dir: bad\n").encode())
        original = snapshot(self.root)
        for args in [(), ("--dir", "."), ("--place", "a")]:
            self.cli("config", "migrate", *args, code=2)
        self.assertEqual(original, snapshot(self.root))
        self.local.write_bytes((CURRENT + "places:\n  b: {actions_dir: b}\n").encode())
        mixed = self.cli("config", "list")
        self.assertEqual([r["migrated"] for r in mixed["loaded"]], [True, False])
        self.assertEqual(mixed["place"], "default")
        for option in ("--place", "--dir"):
            self.assertIn(option, self.cli("config", "migrate", option, "a", code=2)["errors"][0])
        rows = self.cli("config", "migrate", cwd=self.home)["files"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["result"], "migrated")
        self.local.write_bytes((SCHEMA + "default_place: default\n").encode())
        self.assertEqual([r["migrated"] for r in self.cli("where")["loaded"]], [False, True])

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
        again = self.cli("set", path, "--status", "Closed", *REASON, "--text", "やめた")
        self.assertEqual(again["record"], "- DONE (Example): やめた。根拠: 試験 123")
        self.cli(*NEW, "--write", code=2)

    def test_language_of_the_place_and_of_the_note(self):
        self.user.parent.mkdir(parents=True)
        self.user.write_bytes((CURRENT + "places:\n  a:\n    actions_dir: notes\n    language: en\n").encode())
        path = self.cwd / self.cli(*NEW, "--write")["path"]
        self.assertIn("Why take this on?", path.read_text(encoding="utf-8"))
        self.assertIn("なぜ取り組むのか", self.cli(*NEW, "--title", "別", "--language", "ja")["content"])
        self.assertIn(". Basis: ", self.cli("log", path, *LOG)["record"])
        self.assertIn("。根拠: ", self.cli("log", path, *LOG, "--language", "ja")["record"])
        # The newest record decides, not the setting.
        self.assertIn("。根拠: ", self.cli("set", path, "--status", "OnHold", *REASON)["record"])

    def test_decisions_tasks_and_reading_commands(self):
        (self.cwd / "body.md").write_bytes("## 3. Gaps & Actions\n\n- [ ] 作業\n".encode())
        path = self.cwd / self.cli(*NEW, "--dir", ".", "--body", "body.md", "--write")["path"]
        ask = ("decision", "add", path, "--question", "公開するか", "--recommend", "する",
               "--reason", "準備ができた", "--details", "試験")
        before = snapshot(self.root)
        self.assertIn("+- [ ] 公開するか", self.cli(*ask, "--dry-run")["diff"])
        self.assertEqual(self.cli("validate", path)["count"], 0)
        self.cli("review-diff", path, code=2)  # not in a Git repository
        self.assertEqual(snapshot(self.root), before)
        self.cli(*ask)
        self.assertEqual(self.cli("show", path)["decisions"]["unchecked"], ["公開するか"])
        close = ("--item", "公開", "--text", "公開する", "--basis", "試験 1")
        self.cli("decision", "resolve", path, *close, code=2)
        self.cli("decision", "withdraw", path, *close, "--next-by=", code=2)  # who withdraws it?
        self.cli("decision", "resolve", path, *close, "--next-by=")
        tick = ("task", "check", path, "--item", "作業", "--done", "2026-01-02", *REASON)
        self.cli(*tick, "--item", "作業", "--text", "終えた", code=2)  # the same task twice
        self.cli(*tick, "--status", "Completed", "--text", "終えた", "--dry-run")
        self.cli(*tick)
        show = self.cli("show", path)
        self.assertEqual((show["decisions"]["unchecked"], show["tasks"], show["nextBy"]), ([], [], None))
        self.assertIn("- DECIDED (user): 公開する。根拠: 試験 1", [row["line"] for row in show["log"]])
        self.assertIn("- [x] 作業 ✅ 2026-01-02\n", path.read_text(encoding="utf-8"))
        self.assertEqual(self.cli("validate", path)["count"], 0)

    def test_check_several_tasks_and_finish(self):
        (self.cwd / "body.md").write_bytes("## 3. Gaps & Actions\n\n- [ ] 甲\n- [ ] 乙\n".encode())
        path = self.cwd / self.cli(*NEW, "--dir", ".", "--body", "body.md", "--write")["path"]
        result = self.cli("task", "check", path, "--item", "甲", "--item", "乙", "--text", "甲乙を終えた",
                          "--status", "Completed", "--completed", "2026-01-03", *REASON)
        self.assertEqual(result["record"], "- DONE (Example): 甲乙を終えた。根拠: 試験 123")
        show = self.cli("show", path)
        self.assertEqual((show["status"], show["tasks"], show["nextBy"]), ("Completed", [], None))
        self.assertEqual([row["line"] for row in show["log"]], [result["record"]])
        self.assertIn('completed: "2026-01-03"', path.read_text(encoding="utf-8"))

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
