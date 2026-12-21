"""What changed in a note since the user last accepted it, from the history of its Git repository."""

import os
import subprocess
from pathlib import Path

from .notes import Note
from .storage import diff


def git(folder: Path, *args: str) -> bytes:
    command = ["git", "--literal-pathspecs", "-C", str(folder), *args]
    try:
        done = subprocess.run(
            command, capture_output=True, check=False, stdin=subprocess.DEVNULL,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},  # reading must not refresh the index
        )
    except FileNotFoundError as exc:
        raise ValueError("git が見つかりません") from exc
    if done.returncode:
        reason = done.stderr.decode("utf-8", "replace").strip()
        raise ValueError(f"git {args[0]} が失敗しました: {reason}")
    return done.stdout


def history(folder: Path, name: str, *options: str):
    """Commits that changed the note, newest first, with its paths before and after each."""
    out = git(
        folder, "log", "--follow", "--no-show-signature", "--no-ext-diff", "--no-textconv",
        "--no-relative", "-z", "--format=%x01%H", "--name-status", *options, "--", name,
    ).decode("utf-8", "surrogateescape")
    for chunk in out.split("\x01")[1:]:
        commit, *fields = [part.strip("\n") for part in chunk.split("\0")]
        fields = [part for part in fields if part]
        if len(fields) >= 2:
            yield commit, fields[1], fields[-1]


def version(folder: Path, commit: str, path: str) -> bytes | None:
    try:
        return git(folder, "cat-file", "blob", f"{commit}:{path}")
    except ValueError:  # the commit has no parent, or the note was not there yet
        return None


def accepted(raw: bytes | None, note: Note) -> bool:
    """Whether this version of the same note was accepted. Only the frontmatter counts, and a
    note with another noteId that once had this path is another note."""
    if raw is None:
        return False
    try:
        old = Note.parse(Path(), raw)
    except ValueError:
        return False
    if old.get("reviewStatus") != "accepted":
        return False
    # Versions from before the noteId was added are told apart by when they were created.
    key = "noteId" if old.get("noteId") and note.get("noteId") else "created"
    values = [n.get(key).lower() for n in (old, note) if n.get(key)]
    if key == "created":
        size = min((len(value) for value in values), default=0)  # one may have only the day
        values = [value[: min(size, 19)] for value in values]
    return len(set(values)) < 2


def versions(folder: Path, name: str):
    """The versions that can be the last accepted one, newest first: the last commit of the note,
    then both sides of each commit that added or removed an accepted line."""
    for commit, _, after in history(folder, name, "--max-count=1"):
        yield commit, after
    for commit, before, after in history(folder, name, "-G^reviewStatus *: *.?accepted"):
        yield commit, after
        yield f"{commit}^", before


def since_accepted(note: Note) -> dict:
    folder, name = note.path.parent, note.path.name
    git(folder, "rev-parse", "--show-toplevel")
    result = {
        "path": str(note.path),
        "reviewStatus": note.get("reviewStatus"),
        "uncommitted": bool(git(folder, "status", "--porcelain", "--", name).strip()),
        "baseline": None,
        "diff": "",
    }
    if not git(folder, "rev-list", "--all", "--max-count=1").strip():
        return result
    for revision, path in versions(folder, name):
        raw = version(folder, revision, path)
        if accepted(raw, note):
            full = git(folder, "rev-parse", revision).decode("ascii").strip()
            old, new = (text.decode("utf-8").replace("\r\n", "\n") for text in (raw, note.original))
            return {**result, "baseline": {"commit": full, "path": path},
                    "diff": diff(note.path, old, new)}
    return result
