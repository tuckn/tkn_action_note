"""Plan a whole edit in memory, including its record and review metadata."""

import re
from datetime import datetime

from .create_note import DATE_OR_TIME, is_real_time
from .markdown import DATE, Body, without_comments
from .notes import Note
from .search import FINISHED
from .storage import diff, replace_existing
from .wording import JA, Wording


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


def written_line(line: str) -> str:
    """The line, unless it opens a comment: that would hide the text of the note after it."""
    if without_comments(line, False)[1]:
        raise ValueError(f"閉じていない <!-- があります: {line.strip()}")
    return line


def record(
    kind: str, actor: str | None, text: str, basis: str | None, words: Wording = JA
) -> str:
    actor = one_line(actor, "--actor")
    if kind == "DECIDED" and not re.fullmatch(r"user(?:, via \S.*)?", actor):
        raise ValueError("DECIDED の --actor は user または user, via <処理名> です")
    text = one_line(text, "--text").removesuffix(words.stop)
    basis = one_line(basis, "--basis")
    return written_line(f"- {kind} ({actor}): {text}{words.basis}{basis}")


def set_fields(
    note: Note,
    now: str,
    *,
    words: Wording = JA,
    status=None,
    next_by=None,
    next_step=None,
    completed=None,
    actor=None,
    basis=None,
    text=None,
) -> tuple[dict, str | None]:
    """The fields to change and their record: `text` when given, or a list of the changes."""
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
        described = words.joiner.join(
            words.change.format(key=key, old=note.get(key) or words.unset, new=value or words.unset)
            for key, value in changes.items()
        )
        text = words.changes.format(changes=described) if text is None else text
        line = record("DONE", actor, text, basis, words)
    elif text is not None:  # dropping the conclusion in silence would lose it
        raise ValueError("--text で記録する状態の変更がありません。記録だけを足すには log を使ってください")
    return changes, line


def save(
    note: Note,
    changes: dict,
    body: str,
    line: str | None,
    *,
    day: str,
    now: str,
    dry_run: bool,
) -> dict:
    """Write the planned fields, body and record as one edit, or show it."""
    result = {"path": str(note.path), "written": False, "record": line}
    if not changes and not line and body == note.body:
        return {**result, "result": "unchanged", "diff": ""}
    if note.path.is_symlink():
        raise ValueError(f"リンク先のファイルを直接指定してください: {note.path}")
    changes = {**changes, "updated": now}
    if note.get("reviewStatus") not in ("draft", "unreviewed"):
        changes["reviewStatus"] = "unreviewed"
    if line:
        body = Body(body).append(day, line, note.newline, note.original.endswith(b"\n"))
    if body != note.body:
        Body(body).require_closed()  # a "<!--" in the new text would hide what follows it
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


def update(
    note: Note,
    *,
    dry_run: bool,
    now: str,
    words: Wording = JA,
    kind=None,
    actor=None,
    basis=None,
    text=None,
    date=None,
    **fields,
) -> dict:
    day = real_day(date if date is not None else now[:10], "--date")
    if kind:
        changes, line = {}, record(kind, actor, text, basis, words)
    else:
        changes, line = set_fields(
            note, now, words=words, actor=actor, basis=basis, text=text, **fields
        )
    return save(note, changes, note.body, line, day=day, now=now, dry_run=dry_run)


def real_day(value: str, flag: str) -> str:
    if not DATE.fullmatch(value) or not is_real_time(value):
        raise ValueError(f"{flag} は実在する YYYY-MM-DD にしてください")
    return value


def current_step(note: Note, body: str, words: Wording, next_by, next_step) -> dict:
    """nextBy and nextStep after a change to the pending decisions, as the rules ask for them.

    While an item is left the user is next. After the last one only the caller knows what
    comes next, so it has to say it (empty values for "nothing").
    """
    if note.field("status") in FINISHED:
        if next_by or next_step:
            raise ValueError("終了したActionに次の作業は指定できません")
        wanted = {"nextBy": None, "nextStep": None}
    elif questions := sorted(
        (i for i in Body(body).items() if i.decision), key=lambda i: i.checked
    ):  # a ticked one still waits for its record
        if next_by not in (None, "user"):
            raise ValueError("判断待ちが残っている間、--next-by は user です")
        step = one_line(next_step, "--next-step") if next_step else None
        wanted = {"nextBy": "user", "nextStep": step or words.pending(len(questions), questions[0].text)}
    elif next_by is None:
        raise ValueError(
            "判断待ちが残りません。次の状態を --next-by と --next-step で指定してください"
            "（待つものがなければ --next-by=）"
        )
    elif bool(next_by) != bool(next_step):
        raise ValueError("--next-by と --next-step は、両方を指定するか、両方を空にしてください")
    else:
        wanted = {
            "nextBy": next_by or None,
            "nextStep": one_line(next_step, "--next-step") if next_step else None,
        }
    return {key: value for key, value in wanted.items() if note.field(key) != value}


def add_decision(
    note: Note, *, words, now, dry_run, question, recommend, reason, details, next_step=None
) -> dict:
    if note.field("status") in FINISHED:
        raise ValueError("終了したActionに判断待ちは足せません")
    question = one_line(question, "--question")
    body = Body(note.body)
    if any(item.decision and item.text == question for item in body.items()):
        raise ValueError("同じ問いが判断待ちにあります")
    advice = words.advice.format(
        recommend=one_line(recommend, "--recommend").removesuffix(words.stop),
        reason=one_line(reason, "--reason"),
    )
    rows = [
        f"- [ ] {question}",
        f"    - {advice}",
        f"    - {words.details.format(details=one_line(details, '--details'))}",
    ]
    text = body.add_decision([written_line(row) for row in rows], words, note.newline)
    if not any(item.decision and item.text == question for item in Body(text).items()):
        raise ValueError("--question をチェックボックスの項目として書けません")
    changes = current_step(note, text, words, "user", next_step)
    return save(note, changes, text, None, day=now[:10], now=now, dry_run=dry_run)


def close_decision(
    note: Note, *, words, now, dry_run, item, kind, actor, text, basis, next_by=None, next_step=None
) -> dict:
    """Remove a pending decision and record its outcome in the same write."""
    line = record(kind, actor, text, basis, words)
    body = Body(note.body)
    after = body.remove_decision(body.find_item(one_line(item, "--item"), decision=True))
    changes = current_step(note, after, words, next_by, next_step)
    return save(note, changes, after, line, day=now[:10], now=now, dry_run=dry_run)


def check_tasks(
    note: Note, *, words, now, dry_run, items, done, actor, text, basis, status=None, completed=None
) -> dict:
    """Tick the tasks of one stretch of work, and set the status, under a single record."""
    body = Body(note.body)
    tasks = [body.find_item(one_line(item, "--item"), decision=False) for item in items]
    if len({task.line for task in tasks}) != len(tasks):
        raise ValueError("複数の --item が同じ作業に合います")
    if not text and (len(tasks) > 1 or status is not None):
        raise ValueError("複数の --item か --status を指定するときは、--text に結論を書いてください")
    changes = {}
    if status is not None or completed is not None:
        changes, _ = set_fields(
            note, now, words=words, status=status, completed=completed, actor=actor, basis=basis
        )
    day = real_day(now[:10] if done is None else done, "--done") if done != "" else None
    line = record("DONE", actor, text or words.checked.format(item=tasks[0].name), basis, words)
    for task in tasks:
        after = body.check(task, day)  # keeps the ticks of the tasks before it
    return save(note, changes, after, line, day=now[:10], now=now, dry_run=dry_run)


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
