"""Plan a whole edit in memory, including its record and review metadata."""

import re
from datetime import datetime

from .create_note import DATE_OR_TIME, is_real_time
from .markdown import DATE, Body
from .notes import Note
from .search import FINISHED
from .storage import diff, replace_existing


def one_line(value: str | None, flag: str) -> str:
    if (
        not value
        or not value.strip()
        or len(value.splitlines(keepends=True)) != 1
        or "\n" in value
        or "\r" in value
    ):
        raise ValueError(f"{flag} に空でない1行を指定してください")
    return value.strip()


def record(kind: str, actor: str | None, text: str, basis: str | None) -> str:
    actor = one_line(actor, "--actor")
    if kind == "DECIDED" and not re.fullmatch(r"user(?:, via \S.*)?", actor):
        raise ValueError("DECIDED の --actor は user または user, via <処理名> です")
    text = one_line(text, "--text").removesuffix("。")
    basis = one_line(basis, "--basis")
    return f"- {kind} ({actor}): {text}。根拠: {basis}"


def set_fields(
    note: Note,
    now: str,
    *,
    status=None,
    next_by=None,
    next_step=None,
    completed=None,
    actor=None,
    basis=None,
) -> tuple[dict, str | None]:
    wanted = {}
    if status is not None:
        wanted["status"] = status
    if next_by is not None:
        wanted["nextBy"] = next_by or None
    if next_step is not None:
        wanted["nextStep"] = one_line(next_step, "--next-step") if next_step else None
    if completed is not None:
        if status not in FINISHED:
            raise ValueError("--completed は終了の --status と一緒に指定してください")
        if not DATE_OR_TIME.fullmatch(completed) or not is_real_time(completed):
            raise ValueError("--completed に日付か時差付きの日時を指定してください")
    if not wanted:
        raise ValueError("--status、--next-by、--next-step のいずれかを指定してください")
    if (status or note.field("status")) in FINISHED:
        if next_by or next_step:
            raise ValueError("終了したActionに次の作業は指定できません")
        if status:
            if not note.field("completed"):
                wanted["completed"] = completed or now
            wanted.update(nextBy=None, nextStep=None)
    elif status and note.field("status") in FINISHED and note.field("completed"):
        wanted["completed"] = None

    changes = {k: v for k, v in wanted.items() if note.field(k) != v}
    line = None
    if changes.keys() - {"nextBy", "nextStep"}:
        description = "、".join(
            f"{key} を「{note.get(key) or '未設定'}」から「{value or '未設定'}」へ"
            for key, value in changes.items()
        )
        line = record("DONE", actor, f"Frontmatterの {description}変更した", basis)
    return changes, line


def update(
    note: Note,
    *,
    dry_run: bool,
    now: str,
    kind=None,
    actor=None,
    basis=None,
    text=None,
    date=None,
    **fields,
) -> dict:
    day = date if date is not None else now[:10]
    if not DATE.fullmatch(day) or not is_real_time(day):
        raise ValueError("--date は実在する YYYY-MM-DD にしてください")
    if kind:
        changes, line = {}, record(kind, actor, text, basis)
    else:
        changes, line = set_fields(note, now, actor=actor, basis=basis, **fields)

    result = {"path": str(note.path), "written": False, "record": line}
    if not changes and not line:
        return {**result, "result": "unchanged", "diff": ""}
    if note.path.is_symlink():
        raise ValueError(f"リンク先のファイルを直接指定してください: {note.path}")
    changes["updated"] = now
    if note.get("reviewStatus") not in ("draft", "unreviewed"):
        changes["reviewStatus"] = "unreviewed"
    body = note.body
    if line:
        body = Body(body).append(day, line, note.newline, note.original.endswith(b"\n"))
    after = note.render(changes, body)
    encoded = after.encode("utf-8")
    if dry_run:
        return {
            **result,
            "result": "planned",
            "diff": diff(note.path, note.original.decode("utf-8"), after),
        }
    replace_existing(note.path, note.original, encoded)
    return {**result, "result": "updated", "written": True}


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
