# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Create an Action note (type action) from a metadata JSON and an optional body Markdown.

The script decides what must not vary between notes: the key order and quoting of the
frontmatter, type/schemaVersion/title/created/updated/noteId/reviewStatus, the empty
keys every Action has, and the file name `<yyyyMMdd> <title>.md` taken from the
created date (or as --file-name-prefix says). Without --body it uses the body template next to this script.
It never overwrites a file. Without --write it only prints what it would create.

Usage:
    uv run create_note.py --dir <folder> --meta <meta.json> --title "<title>"
        [--body <body.md>] [--created <YYYY-MM-DDTHH:MM:SS+09:00>]
        [--file-name-prefix <pattern>] [--body-template <body.md>] [--language ja|en]
        [--extra-field NAME:TYPE[:AFTER]]... [--omit-field NAME]...
        [--write] [--report <report.json>]

Exit codes: 0 = done (or would be done), 2 = stopped (see "errors" in the JSON; "written" still tells
whether the note was created, which it is when only the report could not be written).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path

SCHEMA_VERSION = "1.6.0"
MAX_FILE_NAME_BYTES = 200
MAX_TAGS = 5
HERE = Path(__file__).resolve().parent
if HERE.name == "scripts":  # standalone Skill
    TEMPLATES = HERE.parent / "templates"
elif HERE.parent.name == "src":  # source checkout / editable installation
    TEMPLATES = HERE.parents[1] / "skills" / "create-action-note" / "templates"
else:  # wheel
    TEMPLATES = HERE / "resources"
# language of the guide text in the body template -> file
TEMPLATE_FILES = {"ja": TEMPLATES / "body.md", "en": TEMPLATES / "body.en.md"}
STATUSES = ("NotStarted", "Waiting", "InProgress", "OnHold", "Completed", "Done", "Closed")
PRIORITIES = ("P0: Critical", "P1: High", "P2: Medium", "P3: Low", "P4: Optional")
NEXT_BY = ("user", "ai")
# key -> allowed values (None = any non-empty string)
STRING_KEYS: dict[str, tuple[str, ...] | None] = {
    "description": None, "generator": None, "priority": PRIORITIES, "status": STATUSES,
    "nextBy": NEXT_BY, "nextStep": None, "started": None, "dueDate": None, "reviewStatus": ("unreviewed", "draft"),
}
LIST_KEYS = ("tags", "actions", "repositories")
REQUIRED_KEYS = ("generator",)
SET_BY_SCRIPT = ("type", "schemaVersion", "title", "created", "updated", "noteId", "completed")
KEY_ORDER = (
    "type", "schemaVersion", "title", "description", "tags",
    "priority", "status", "nextBy", "nextStep", "started", "dueDate", "completed",
    "actions", "repositories",
    "generator", "reviewStatus", "created", "updated", "noteId",
)
# The script and the commands that read a note rely on these: a place cannot leave them out.
CORE_KEYS = (
    "type", "schemaVersion", "title", "status", "nextBy", "nextStep", "completed", "repositories",
    "generator", "reviewStatus", "created", "updated", "noteId",
)
FIELD_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
# A YAML reader turns these keys into true, false or null: two such fields would become one.
YAML_WORDS = {"y", "n", "yes", "no", "true", "false", "on", "off", "null"}
# Written without quotes. Every other string is quoted, so that YAML reads it as a string
# whatever it holds, and a formatter of frontmatter has nothing to change.
BARE_KEYS = ("type", "noteId")
TIME_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")
DATE_OR_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2})?$")
TAG_PATTERN = re.compile(r"^[^\s/]+$")
OFFSET = re.compile(r"[+-](\d{2}):(\d{2})$")
UNSAFE_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
LEADING_DATE = re.compile(r"^\d{8}\b")
DEFAULT_FILE_NAME_PREFIX = "yyyyMMdd "
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
                  *(f"{port}{n}" for port in ("COM", "LPT") for n in "123456789\u00b9\u00b2\u00b3")}
DATE_TOKEN = re.compile(r"'[^']*'|yyyy|MM|dd|HH|mm|ss|Z|.", re.DOTALL)
PATH_LIKE = re.compile(r"[\\/:]")


def is_real_time(value: str) -> bool:
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    # fromisoformat reads +09:60 as +10:00, but the text is what goes into the note.
    offset = OFFSET.search(value)
    return not offset or (int(offset.group(1)) <= 23 and int(offset.group(2)) <= 59)


def same_file(a: Path, b: Path) -> bool:
    """True when both paths would name one file, also on Windows (case, trailing dots and spaces)."""
    def key(path: Path) -> str:
        resolved = path.resolve()
        return str(resolved.parent / resolved.name.rstrip(". ")).casefold()
    return key(a) == key(b)


def write_new(path: Path, text: str) -> None:
    """Create path with text (UTF-8, LF). Never overwrites, and leaves no partial file behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{uuid.uuid4()}.tmp")
    handle = temp.open("x", encoding="utf-8", newline="\n")
    try:
        try:
            handle.write(text)
        finally:
            handle.close()  # may fail too (a full disk): the file is removed below either way
        # Publish only complete files. Windows rename and POSIX link both fail
        # if another writer has already taken the name.
        if os.name == "nt":
            temp.rename(path)
        else:
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def format_date_pattern(pattern: str, moment: datetime) -> str:
    """Fill a date pattern such as "yyyyMMdd " or "yyyyMMddTHHmmssZ_" with the parts of moment.

    yyyy MM dd HH mm ss are the parts of the date and time, Z is the offset as +0900. T and
    every character that is not an ASCII letter stand for themselves; other text goes in
    single quotes ('draft-'). Raises ValueError for an ASCII letter that is none of these.
    """
    parts = {"yyyy": "%Y", "MM": "%m", "dd": "%d", "HH": "%H", "mm": "%M", "ss": "%S", "Z": "%z"}
    out = []
    for token in DATE_TOKEN.findall(pattern):
        if token in parts:
            out.append(moment.strftime(parts[token]))
        elif len(token) >= 2 and token.startswith("'") and token.endswith("'"):
            out.append(token[1:-1])
        elif token == "'" or (token.isascii() and token.isalpha() and token != "T"):
            raise ValueError(
                f"{token!r} in {pattern!r}: use yyyy MM dd HH mm ss Z T, or put other letters in single quotes")
        else:
            out.append(token)
    return "".join(out)


def is_reserved_name(name: str) -> bool:
    """True for a name Windows keeps for a device (NUL, aux.txt, COM1.md ...), whatever the case."""
    return name.partition(".")[0].rstrip(" ").upper() in RESERVED_NAMES


def name_prefix(pattern: str, created: datetime) -> str:
    """The start of a file name from --file-name-prefix. Raises ValueError when it cannot be one."""
    if not pattern.strip():
        raise ValueError("it is empty; leave it out to use the default")
    prefix = format_date_pattern(pattern, created)
    if not prefix.strip():
        raise ValueError(f"{pattern!r} gives nothing; leave it out to use the default")
    if UNSAFE_CHARS.search(prefix) or prefix != prefix.lstrip():
        raise ValueError(f"{pattern!r} gives {prefix!r}, which cannot start a file name")
    return prefix


def file_name(created: datetime, title: str, prefix: str = DEFAULT_FILE_NAME_PREFIX) -> str:
    safe = UNSAFE_CHARS.sub("_", title).strip().rstrip(". ")
    name = f"{name_prefix(prefix, created)}{safe}.md"
    if is_reserved_name(name):
        raise ValueError(f"{name!r} is a name Windows keeps for a device")
    return name


class Shape:
    """The fields of the notes of one place: the usual ones, less --omit-field, plus --extra-field."""

    def __init__(self, extra: list[str] | None = None, omit: list[str] | None = None):
        self.order = list(KEY_ORDER)
        self.list_keys = list(LIST_KEYS)
        self.string_keys = dict(STRING_KEYS)
        self.omitted: list[str] = []
        for name in omit or []:
            if name in CORE_KEYS:
                raise ValueError(f"--omit-field: {name!r} cannot be left out ({', '.join(CORE_KEYS)} stay)")
            if name not in KEY_ORDER:
                raise ValueError(f"--omit-field: {name!r} is not a field (the others: "
                                 f"{', '.join(k for k in KEY_ORDER if k not in CORE_KEYS)})")
            if name in self.omitted:
                raise ValueError(f"--omit-field: {name!r} is given twice")
            self.omitted.append(name)
            self.order.remove(name)
        follows: dict[str, str] = {}  # extra field -> the field it was put after
        for item in extra or []:
            name, _, rest = item.partition(":")
            kind, _, after = rest.partition(":")
            if not FIELD_NAME.fullmatch(name):
                raise ValueError(f"--extra-field: {name!r} must be ASCII letters, digits and _ (NAME:TYPE[:AFTER])")
            if name.lower() in YAML_WORDS:
                raise ValueError(f"--extra-field: {name!r} is read by YAML as a value, not as a name")
            if name in KEY_ORDER or name in self.order:
                raise ValueError(f"--extra-field: {name!r} is already a field")
            if kind not in ("list", "string"):
                raise ValueError(f"--extra-field: the type of {name!r} must be list or string, not {kind!r}")
            if after and after not in self.order:
                raise ValueError(f"--extra-field: {name!r} cannot come after {after!r}, which is not a field here")
            if after:
                # Fields that name the same field come in the order they are given.
                # After that field and after everything already hung on it, directly or through
                # another extra field: a field stays next to the one it follows, and fields that
                # follow the same one keep the order they are given in.
                hung = 0
                for field in list(follows):
                    parent = follows.get(field)
                    while parent is not None and parent != after:
                        parent = follows.get(parent)
                    hung += parent == after
                at = self.order.index(after) + 1 + hung
                follows[name] = after
            else:
                at = self.order.index("generator")
            self.order.insert(at, name)
            if kind == "list":
                self.list_keys.append(name)
            else:
                self.string_keys[name] = None
        self.list_keys = [key for key in self.list_keys if key in self.order]


def render_frontmatter(fields: dict, order: tuple[str, ...] | list[str] = KEY_ORDER) -> str:
    lines = ["---"]
    for key in order:
        value = fields.get(key)
        if isinstance(value, list):
            if value:
                lines.append(f"{key}:")
                lines.extend(f"  - {quote(item)}" for item in value)
            else:
                lines.append(f"{key}: []")
        elif value is None:
            lines.append(f"{key}:")
        elif key in BARE_KEYS:
            lines.append(f"{key}: {value}")
        else:
            lines.append(f"{key}: {quote(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def check_meta(meta: object, errors: list[str], shape: Shape | None = None) -> dict:
    shape = shape or Shape()
    if not isinstance(meta, dict):
        errors.append("meta must be a JSON object")
        return {}
    fields: dict = {}
    for key, value in meta.items():
        if key in SET_BY_SCRIPT:
            errors.append(f"meta must not have {key!r}; the script sets it")
        elif key in shape.omitted:
            errors.append(f"{key!r} is not used in this place (it is left out with --omit-field)")
        elif key in shape.string_keys:
            allowed = shape.string_keys[key]
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{key!r} must be a non-empty string (leave the key out when there is no value)")
            elif allowed and value.strip() not in allowed:
                errors.append(f"{key!r} must be one of: {', '.join(allowed)}")
            elif "\n" in value.strip():
                errors.append(f"{key!r} must be one line")
            else:
                fields[key] = value.strip()
        elif key in shape.list_keys:
            if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
                errors.append(f"{key!r} must be a list of non-empty strings")
            else:
                fields[key] = [v.strip() for v in value]
        else:
            allowed_keys = [k for k in shape.order if k in shape.string_keys or k in shape.list_keys]
            errors.append(f"unknown key {key!r} (allowed: {', '.join(allowed_keys)})")
    for key in REQUIRED_KEYS:
        if key not in meta:
            errors.append(f"meta needs {key!r}")
    tags = fields.get("tags", [])
    if len(tags) > MAX_TAGS:
        errors.append(f"tags may have at most {MAX_TAGS} items")
    for tag in tags:
        if not TAG_PATTERN.match(tag) or tag != tag.lower() or any(c.isupper() for c in tag):
            errors.append(f"tag {tag!r} must be lowercase, without spaces or '/'")
    for key in ("started", "dueDate"):
        if key in fields and not (DATE_OR_TIME.match(fields[key]) and is_real_time(fields[key])):
            errors.append(f"{key!r} must look like 2026-12-09 or 2026-12-09T08:00:00+09:00")
    for name in fields.get("repositories", []):
        if PATH_LIKE.search(name):
            errors.append(f"repositories takes folder names, not paths or URLs: {name!r}")
    if fields.get("status") in ("Completed", "Done", "Closed"):
        errors.append("a new Action cannot start as Completed, Done or Closed")
    return fields


def check_body(body: str, errors: list[str]) -> str:
    body = body.lstrip("\n").rstrip() + "\n"
    if body.startswith("---\n"):
        errors.append("body must not have frontmatter; put the fields in --meta")
    elif body.startswith("# "):
        errors.append("body must not start with '# <title>'; the title goes in the frontmatter")
    return body


def build(args: argparse.Namespace) -> tuple[dict, str | None]:
    errors: list[str] = []
    title = args.title.strip()
    if not title:
        errors.append("--title is empty")
    elif LEADING_DATE.match(title):
        errors.append("--title must not start with a date; the script puts the created date in the file name")
    created_text = args.created or datetime.now().astimezone().replace(microsecond=0).isoformat()
    created = None
    if TIME_PATTERN.match(created_text) and is_real_time(created_text):
        created = datetime.fromisoformat(created_text)
    else:
        errors.append(f"--created must look like 2026-12-09T08:00:00+09:00: {created_text!r}")

    try:
        meta = json.loads(read_text(Path(args.meta)))
    except (OSError, ValueError) as exc:  # ValueError: not JSON, or not UTF-8
        errors.append(f"cannot read --meta (a JSON file in UTF-8): {exc}")
        meta = {}
    try:
        shape = Shape(getattr(args, "extra_field", None), getattr(args, "omit_field", None))
    except ValueError as exc:
        errors.append(str(exc))
        shape = Shape()
    fields = check_meta(meta, errors, shape)

    body_path = Path(args.body or getattr(args, "body_template", None)
                     or TEMPLATE_FILES[getattr(args, "language", None) or "ja"])
    try:
        body = check_body(read_text(body_path), errors)
    except (OSError, ValueError) as exc:  # ValueError: not UTF-8
        errors.append(f"cannot read the body (a Markdown file in UTF-8) ({body_path}): {exc}")
        body = ""

    folder = Path(args.dir)
    path = None
    if created and title:
        try:
            prefix = getattr(args, "file_name_prefix", None)
            name = file_name(created, title, DEFAULT_FILE_NAME_PREFIX if prefix is None else prefix)
        except ValueError as exc:
            errors.append(f"--file-name-prefix: {exc}")
        else:
            if len(name.encode("utf-8")) > MAX_FILE_NAME_BYTES:
                errors.append(f"file name is longer than {MAX_FILE_NAME_BYTES} bytes; shorten --title")
            path = folder / name
            if path.exists():
                errors.append(f"file already exists: {path}")

    result: dict = {"written": False, "path": str(path) if path else None, "title": title}
    if errors:
        result["errors"] = errors
        return result, None

    note_id = str(uuid.uuid4())
    for key in shape.list_keys:
        fields.setdefault(key, [])
    fields.setdefault("status", "NotStarted")
    fields.setdefault("reviewStatus", "unreviewed")
    fields.update({
        "type": "action",
        "schemaVersion": SCHEMA_VERSION,
        "title": title,
        "created": created_text,
        "updated": created_text,
        "noteId": note_id,
    })
    result.update({
        "created": created_text, "noteId": note_id, "folderExists": folder.is_dir(),
        "bodyFromTemplate": args.body is None,
    })
    return result, render_frontmatter(fields, shape.order) + "\n" + body


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--meta", required=True, help="JSON with generator, description, status, repositories, ...")
    parser.add_argument("--title", required=True, help="title of the note (no date); also the file name")
    parser.add_argument("--body", help="Markdown body without frontmatter; default is the body template")
    parser.add_argument("--body-template", help="the body template of this place, used when --body is not given; "
                        "default is the template next to this script")
    parser.add_argument("--language", choices=tuple(TEMPLATE_FILES),
                        help="language of the body template next to this script, used when neither --body nor "
                        "--body-template is given (default: ja)")
    parser.add_argument("--extra-field", action="append", metavar="NAME:TYPE[:AFTER]",
                        help="a field of this place to add to the frontmatter and to allow in --meta: TYPE is "
                        "list or string, AFTER the field it follows (default: before generator); may be repeated")
    parser.add_argument("--omit-field", action="append", metavar="NAME",
                        help="a field this place does not use (description, tags, priority, started, dueDate, "
                        "actions); may be repeated")
    parser.add_argument("--created", help="created/updated time, e.g. 2026-12-09T08:00:00+09:00; default is now")
    parser.add_argument("--file-name-prefix", help='what the file name starts with, before the title: a date '
                        'pattern of yyyy MM dd HH mm ss Z (offset, +0900) and T; default is "yyyyMMdd " '
                        '(e.g. "yyyyMMddTHHmmssZ_" gives 20261209T080000+0900_<title>.md)')
    parser.add_argument("--write", action="store_true", help="write the note; without this, only print the plan")
    parser.add_argument("--report", help="also write the result JSON here (a file that does not exist yet)")


def create(args: argparse.Namespace, *, dry_run: bool = False) -> dict:
    result, content = build(args)
    report = Path(args.report) if args.report else None
    if report and report.exists():
        result.setdefault("errors", []).append(f"report already exists: {report}")
        report, content = None, None
    elif report and result["path"] and same_file(report, Path(result["path"])):
        result.setdefault("errors", []).append("--report must not be the note itself")
        report, content = None, None
    if content is not None and args.write and not dry_run:
        path = Path(result["path"])
        try:
            write_new(path, content)
            result["written"] = True
        except (OSError, ValueError) as exc:  # ValueError: text that is not valid Unicode (a lone surrogate)
            result.setdefault("errors", []).append(f"cannot write the note: {exc}")
    if report and not dry_run:
        # The note may already be written: say so in the printed result even when the report cannot be.
        try:
            write_new(report, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        except (OSError, ValueError) as exc:
            result.setdefault("errors", []).append(f"cannot write --report: {exc}")
    printed = dict(result)
    if content is not None and (not args.write or dry_run):
        printed["content"] = content
    return printed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", required=True, help="folder to create the note in")
    add_arguments(parser)
    printed = create(parser.parse_args(argv))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(printed, ensure_ascii=False, indent=2))
    return 2 if "errors" in printed else 0


if __name__ == "__main__":
    sys.exit(main())
