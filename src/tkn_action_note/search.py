"""Search the configured tree without maintaining an on-disk index."""

import os
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path
from uuid import UUID

from .config import Settings
from .notes import Note

FINISHED = ("Completed", "Done", "Closed")


def matches_id(note: Note, note_id: UUID) -> bool:
    try:
        return UUID(note.get("noteId") or "") == note_id
    except ValueError:
        return False


def markdown_paths(root: Path):
    def fail(error):
        raise error

    seen = set()
    for folder, dirs, names in os.walk(root, onerror=fail):
        base = Path(folder)
        # Junctions can lead back to an already visited folder on Windows.
        actual = base.resolve()
        if actual in seen:
            dirs.clear()
            continue
        seen.add(actual)
        dirs.sort()
        for name in sorted(names):
            if not name.lower().endswith(".md"):
                continue
            yield base / name


def read_candidate(path: Path) -> Note | str:
    try:
        return Note.read(path)
    except (ValueError, OSError) as exc:
        return str(exc)


def scan(root: Path, skipped: list[dict]):
    # Overlap file opens, preserving traversal order. Bound the number of
    # complete notes retained by Executor.map on Python 3.11.
    paths = markdown_paths(root)
    with ThreadPoolExecutor(max_workers=6) as pool:
        while batch := list(islice(paths, 48)):
            for path, note in zip(batch, pool.map(read_candidate, batch), strict=True):
                if isinstance(note, str):
                    skipped.append({"path": str(path), "reason": note})
                else:
                    yield note


def find(
    root: Path, *, repo=None, statuses=None, open_only=False, next_by=None, note_id=None, text=None
) -> dict:
    skipped = []
    direct, indirect = [], []
    for note in scan(root, skipped):
        if note_id and not matches_id(note, note_id):
            continue
        status = note.get("status")
        if (statuses and status not in statuses) or (open_only and status in FINISHED):
            continue
        if next_by and note.get("nextBy") != next_by:
            continue
        title = note.get("title") or ""
        if text and not any(
            text.casefold() in s.casefold() for s in (title, note.get("description") or "")
        ):
            continue
        row = note.summary()
        if not repo or repo.casefold() in (name.casefold() for name in row["repositories"]):
            direct.append(row)
        elif repo.casefold() in title.casefold():
            indirect.append(row)
    notes = direct + indirect
    return {"count": len(notes), "notes": notes, "skipped": skipped}


def find_everywhere(settings: Settings, **filters) -> dict:
    """find over the folder of every place, each note with the name of its place."""
    folders = settings.every_directory()
    if not folders:
        settings.directory()  # raises with how to set a place
    total = {"count": 0, "notes": [], "skipped": []}
    for folder, place in folders.items():
        found = find(folder, **filters)
        for row in found["notes"]:
            row["place"] = place
        total["notes"] += found["notes"]
        total["skipped"] += found["skipped"]
    total["count"] = len(total["notes"])
    return total


def locate(settings: Settings, path: str | None, note_id: UUID | None) -> Note:
    if path:
        target = Path(path).expanduser().absolute()
        try:
            note = Note.read(target)
        except FileNotFoundError:
            if not note_id:
                raise
        else:
            if note_id and not matches_id(note, note_id):
                raise ValueError(f"指定した noteId と一致しません: {target}")
            return note
    if not note_id:
        raise ValueError("ノートのパスか --note-id を指定してください")
    skipped = []
    paths = [note.path for note in scan(settings.directory(), skipped) if matches_id(note, note_id)]
    if len(paths) != 1:
        raise ValueError(f"noteId {note_id} の候補は {len(paths)} 件です。find で確認してください")
    note = Note.read(paths[0])
    if not matches_id(note, note_id):
        raise ValueError(f"検索後に noteId が変わりました: {note.path}")
    return note
