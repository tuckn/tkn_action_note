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


def matching(
    root: Path, *, repo=None, statuses=None, open_only=False, next_by=None, note_id=None, text=None
) -> tuple[list[dict], list[dict], list[dict]]:
    """The notes under root that pass the filters: those that name the repository in
    "repositories" (or all of them, without --repo), those that only have it in the title,
    and the files that could not be read."""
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
    return direct, indirect, skipped


def find(root: Path, **filters) -> dict:
    direct, indirect, skipped = matching(root, **filters)
    notes = direct + indirect
    return {"count": len(notes), "notes": notes, "skipped": skipped}


def find_everywhere(settings: Settings, **filters) -> dict:
    """find over the folder of every place, each note with the name of its place.

    A file reached through two places (the same folder written in two ways, or one folder
    inside another) is listed once, under the first of them. Notes that name the repository
    come before notes that only have it in the title, whatever place they are in. "root" is
    the folder a note was found under, and "unsearched" lists the folders that could not be read.
    """
    folders = settings.every_directory()
    if not settings.places:
        settings.directory()  # no place at all: raises with how to set one
    seen = set()
    direct, indirect, skipped = [], [], []
    unsearched = [
        {"place": name, "root": None, "reason": "actions_dir が未設定です"}
        for name, items in settings.places.items()
        if items["actions_dir"] is None
    ]
    for folder, place in folders.items():
        try:
            found = matching(folder, **filters)
        except OSError as exc:
            # A place whose folder is not there yet (no Action made in it) does not hide the rest.
            unsearched.append({"place": place, "root": str(folder), "reason": str(exc)})
            continue
        for rows, kept in zip(found, (direct, indirect, skipped), strict=True):
            for row in rows:
                try:
                    actual = Path(row["path"]).resolve()
                except (OSError, RuntimeError):  # a link that loops: keep the path as it is
                    actual = Path(row["path"]).absolute()
                if actual in seen:
                    continue
                seen.add(actual)
                kept.append(row if kept is skipped else {**row, "place": place, "root": str(folder)})
    notes = direct + indirect
    return {"count": len(notes), "notes": notes, "skipped": skipped, "unsearched": unsearched}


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
