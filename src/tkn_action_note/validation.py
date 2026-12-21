"""Compare a note with the form of the Skill's references. Reads only, and judges no content."""

import re
from uuid import UUID

import yaml

from .create_note import (
    CORE_KEYS,
    DATE_OR_TIME,
    KEY_ORDER,
    LEADING_DATE,
    LIST_KEYS,
    MAX_TAGS,
    NEXT_BY,
    PATH_LIKE,
    PRIORITIES,
    STATUSES,
    TIME_PATTERN,
    is_real_time,
)
from .markdown import DATE, Body
from .notes import Note
from .search import FINISHED
from .wording import DECISION_HEADINGS, RECORD

ALLOWED = {
    "status": STATUSES,
    "priority": PRIORITIES,
    "nextBy": NEXT_BY,
    "reviewStatus": ("draft", "unreviewed", "accepted"),
}
SECTIONS = ("Context", "Goal", "Gaps & Actions", "Notes", "Log")


def is_text(node: yaml.ScalarNode, *others: str) -> bool:
    """A date without quotes is common in older notes, and no reader takes it for another value."""
    return node.tag.removeprefix("tag:yaml.org,2002:") in ("str", "timestamp", *others)


def frontmatter(note: Note):
    for key in CORE_KEYS:
        if key not in note.entries:
            yield key, "missing_field", f"{key} がありません"
    for key, (_, node) in note.entries.items():
        if key in KEY_ORDER and key not in LIST_KEYS and not isinstance(node, yaml.ScalarNode):
            yield key, "not_a_value", f"{key} は単一の値にしてください"
        elif key in KEY_ORDER and isinstance(node, yaml.ScalarNode) and not is_text(node, "null"):
            yield key, "not_text", f"{key} は文字列にしてください（引用符で囲む）: {node.value}"
    for key in ("title", "status", "generator"):
        if key in note.entries and isinstance(note.entries[key][1], yaml.ScalarNode) and not note.get(key):
            yield key, "empty_field", f"{key} が空です"
    for key, allowed in ALLOWED.items():
        value = note.get(key)
        if value and value not in allowed:
            yield key, "invalid_value", f"{key} の値が決まった値ではありません: {value}"
    for key in ("started", "dueDate", "completed", "created", "updated"):
        value = note.get(key)
        pattern = TIME_PATTERN if key in ("created", "updated") else DATE_OR_TIME
        if value and not (pattern.match(value) and is_real_time(value)):
            yield key, "invalid_date", f"{key} の日時の形が違います: {value}"
    if LEADING_DATE.match(note.get("title") or ""):
        yield "title", "title_date", "title が日付で始まっています"
    if value := note.get("noteId"):
        try:
            UUID(value)
        except ValueError:
            yield "noteId", "invalid_value", f"noteId がUUIDではありません: {value}"
    values = {}
    for key in LIST_KEYS:
        if key not in note.entries:
            continue
        node = note.entries[key][1]
        if isinstance(node, yaml.SequenceNode):
            values[key] = [n.value for n in node.value if isinstance(n, yaml.ScalarNode)]
            if not all(isinstance(n, yaml.ScalarNode) and is_text(n) for n in node.value):
                yield key, "not_a_list", f"{key} は文字列の一覧にしてください"
        elif note.get(key) or not isinstance(node, yaml.ScalarNode):
            yield key, "not_a_list", f"{key} は一覧にしてください"
    tags = values.get("tags", [])
    if len(tags) > MAX_TAGS:
        yield "tags", "too_many_tags", f"tags は{MAX_TAGS}個までです"
    for tag in tags:
        if re.search(r"[\s/]", tag) or tag != tag.lower():
            yield "tags", "invalid_tag", f"タグは小文字で、空白と / を含めません: {tag}"
    for name in values.get("repositories", []):
        if PATH_LIKE.search(name):
            yield "repositories", "repository_path", f"repositories はフォルダ名だけにします: {name}"

    finished = note.get("status") in FINISHED
    if finished and not note.get("completed"):
        yield "completed", "completed_missing", "終了したActionに completed がありません"
    if not finished and note.get("completed"):
        yield "completed", "completed_early", "終了していないActionに completed があります"
    for key in ("nextBy", "nextStep"):
        if finished and note.get(key):
            yield key, "next_after_finish", f"終了したActionに {key} があります"


def content(note: Note, body: Body):
    if body.unclosed:
        yield None, "unclosed_block", "閉じていないコードブロックかHTMLコメントがあります"
    seen = []
    for i, (level, title) in body.headings.items():
        if level == 1:
            yield i, "title_heading", "本文に # の見出しがあります（題は Frontmatter の title に書きます）"
        if level != 2:
            continue
        name = re.sub(r"^\d+\.\s+", "", title)
        name = next((s for s in SECTIONS if name == s or name.startswith(s + " (")), None)
        if name in seen:
            yield i, "duplicate_section", f"{name} の区分が複数あります"
        elif name:
            if any(SECTIONS.index(name) < SECTIONS.index(s) for s in seen):
                yield i, "section_order", f"{name} の区分の順番が違います"
            seen.append(name)
    for i, line in body.visible.items():
        if "{{" in line and "}}" in line:
            yield i, "guide_text", "ひな形の案内文が残っています"

    start, end = body.section("Log")
    if start >= 0 and end != len(body.lines):
        yield end, "log_not_last", "Log の後に別の区分があります"
    day = None
    for i in range(start + 1, end) if start >= 0 else ():
        if i in body.headings and body.headings[i][0] == 3:
            label = body.headings[i][1]
            day = label if DATE.fullmatch(label) and is_real_time(label) else None
            if not day:
                yield i, "log_heading", f"Log の見出しが実在する日付ではありません: {label}"
        line = body.visible.get(i, "")
        if not re.match(r"^[-*+] ", line) or "{{" in line:
            continue
        match = RECORD.match(line)
        if not match:
            yield i, "record_form", "記録の行の形が違います"
        elif match["kind"] == "DECIDED" and not re.fullmatch(r"user(?:, via \S.*)?", match["actor"]):
            yield i, "decided_actor", "DECIDED の主体が user ではありません"
        if day is None:
            yield i, "record_without_day", "記録の行が日付の見出しの下にありません"

    finished = note.get("status") in FINISHED
    decisions = [item for item in body.items() if item.decision]
    for item in decisions:
        if item.checked:
            yield item.line, "decision_unrecorded", "チェックの付いた判断待ちを、Log に記録していません"
        elif finished:
            yield item.line, "decision_after_finish", "終了したActionに判断待ちがあります"
    if any(not item.checked for item in decisions) and not finished and note.get("nextBy") != "user":
        yield decisions[0].line, "decision_next_by", "判断待ちがあるので、nextBy は user にします"
    start, end = body.section("Gaps & Actions")
    heads = [i for i, (level, _) in body.headings.items() if start < i < end and level == 3]
    for i in heads if start >= 0 else ():
        if body.headings[i][1] in DECISION_HEADINGS and i != heads[-1]:
            yield i, "decision_not_last", "判断待ちは Gaps & Actions の末尾に置きます"


def validate(note: Note) -> dict:
    above = note.start.count("\n")
    issues = []
    for key, code, message in frontmatter(note):
        line = note.entries[key][0].start_mark.line + above + 1 if key in note.entries else None
        issues.append({"code": code, "line": line, "message": message})
    offset = (note.start + note.front + note.end).count("\n")
    for index, code, message in content(note, Body(note.body)):
        line = None if index is None else index + offset + 1
        issues.append({"code": code, "line": line, "message": message})
    issues.sort(key=lambda issue: issue["line"] or 0)
    return {"path": str(note.path), "count": len(issues), "issues": issues}
