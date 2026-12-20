"""Preserve the file exactly outside planned edits."""

import ctypes
import difflib
import os
import stat
import tempfile
import uuid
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


def replace_file(temp: Path, path: Path) -> None:
    """Put temp in the place of path, which must still be there.

    A note may be renamed by someone else at any moment. A plain replace would then create a
    second note under the old name. On Windows ReplaceFileW fails when the replaced file is gone
    (and keeps its attributes and ACL). Elsewhere the check and the replace are two steps.
    """
    if os.name == "nt":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.ReplaceFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                                          ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
        kernel32.ReplaceFileW.restype = ctypes.c_int

        def long_path(value: Path) -> str:
            text = str(value.resolve())
            return text if text.startswith("\\\\") else "\\\\?\\" + text

        # With a backup name the old note is never lost half way: it keeps its name, or it
        # sits under the backup name and is put back below.
        backup = path.with_name(f".{uuid.uuid4()}.bak")
        done = kernel32.ReplaceFileW(long_path(path), long_path(temp), long_path(backup),
                                     0, None, None)
        error = ctypes.get_last_error()
        if not done and backup.exists() and not path.exists():
            backup.rename(path)  # ERROR_UNABLE_TO_MOVE_REPLACEMENT_2
        if done:
            try:
                backup.unlink(missing_ok=True)
            except OSError:
                pass  # the note is written; a leftover .bak is only a copy of the old text
            return
        if not path.exists():
            raise ValueError(f"書き込む直前にファイルがなくなりました。探し直してください: {path}")
        raise OSError(error, f"{ctypes.FormatError(error)}: {path}")
    if not path.is_file():
        raise ValueError(f"書き込む直前にファイルがなくなりました。探し直してください: {path}")
    temp.replace(path)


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
        replace_file(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
