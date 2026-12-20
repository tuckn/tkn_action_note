"""Preserve the file exactly outside planned edits."""

import difflib
import os
import stat
import tempfile
from pathlib import Path


def diff(path: Path, before: str, after: str) -> str:
    lines = difflib.unified_diff(
        before.splitlines(keepends=True),
        after.splitlines(keepends=True),
        fromfile=str(path) if before else "/dev/null",
        tofile=str(path),
    )
    return "".join(
        line if line.endswith("\n") else line + "\n\\ No newline at end of file\n" for line in lines
    )


def replace_existing(path: Path, original: bytes, content: bytes) -> None:
    if path.is_symlink():
        raise ValueError(f"リンク先のファイルを直接指定してください: {path}")
    mode = stat.S_IMODE(path.stat().st_mode)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(content)
        if os.name != "nt":
            temp.chmod(mode)
        if path.read_bytes() != original:
            raise ValueError(f"読み取り後に変更されました。読み直してください: {path}")
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
