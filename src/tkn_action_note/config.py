"""Resolve each setting only after validating its source."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

import yaml

from .create_note import (
    DEFAULT_FILE_NAME_PREFIX,
    UNSAFE_CHARS,
    format_date_pattern,
    is_reserved_name,
    name_prefix,
    write_new,
)
from .storage import diff
from .yaml_nodes import InvalidYaml, mapping

RELATIVE = Path(".tkn/action_note/config.yaml")
VERSION = "1.1.0"  # 1.1: file_name_prefix, folder_pattern
SAMPLE_TIME = datetime(2026, 12, 9, 8, 0, 0, tzinfo=UTC)


def user_config() -> Path:
    return Path.home() / RELATIVE


def initialize(dry_run: bool) -> dict:
    path = user_config()
    sample = files(__package__).joinpath("resources/config.example.yaml").read_bytes()
    result = {"path": str(path), "written": False}
    try:
        existing = path.read_bytes()
    except FileNotFoundError:
        text = sample.decode("utf-8")
        if dry_run:
            return {**result, "result": "planned", "diff": diff(path, "", text)}
        write_new(path, text)
        return {**result, "result": "created", "written": True}
    if existing != sample:
        return {**result, "errors": ["既存の設定が見本と異なるため上書きしません"]}
    return {**result, "result": "unchanged"}


def validate(text: str) -> tuple[str, dict]:
    entries = mapping(text)
    values = {}
    version = None
    for name, (_, node) in entries.items():
        if not isinstance(node, yaml.ScalarNode):
            raise InvalidYaml(f"{name} は単一の値にしてください")
        value = node.value
        tag = node.tag.removeprefix("tag:yaml.org,2002:")
        if name == "schema_version":
            if (
                node.style in ('"', "'")
                and tag == "str"
                and re.fullmatch(r"1\.[01]\.(0|[1-9][0-9]*)", value)
            ):
                version = value
        elif name == "actions_dir":
            if tag == "null":
                values[name] = None
            elif tag == "str" and value.strip() and not re.search(r"[\0\r\n]", value):
                values[name] = Path(value).expanduser().absolute()
            else:
                raise ValueError("actions_dir は空欄かフォルダのパスにしてください")
        elif name == "year_folders":
            if tag != "bool" or value not in ("true", "false"):
                raise ValueError("year_folders は true または false にしてください")
            values[name] = value == "true"
        elif name == "file_name_prefix":
            if tag == "null":
                values[name] = DEFAULT_FILE_NAME_PREFIX
            elif tag == "str" and value.strip() and not re.search(r"[\0\r\n]", value):
                # ValueError when it cannot start a file name
                if is_reserved_name(name_prefix(value, SAMPLE_TIME) + "title.md"):
                    raise ValueError(f"file_name_prefix {value!r} は、Windowsの予約された名前になります")
                values[name] = value
            else:
                raise ValueError("file_name_prefix は日付の形の文字列にしてください（例: \"yyyyMMdd \"）")
        elif name == "folder_pattern":
            if tag == "null":
                values[name] = None
            elif tag == "str" and value.strip():
                subfolder(value, SAMPLE_TIME)  # ValueError when it cannot name folders
                values[name] = value
            else:
                raise ValueError("folder_pattern は空欄か、日付の形の文字列にしてください（例: \"yyyy/MM\"）")
        else:
            raise ValueError(f"未知の設定項目です: {name}")
    if not version:
        raise ValueError(
            'schema_version は引用符付きの "1.1.0" にしてください（1.0.x と 1.1.x に対応）'
        )
    return version, values


def subfolder(pattern: str, moment: datetime) -> Path:
    """The folders under actions_dir that folder_pattern names for moment, e.g. yyyy/MM -> 2026/12."""
    names = [format_date_pattern(part, moment) for part in pattern.split("/")]
    for name in names:
        if not name or name in (".", "..") or UNSAFE_CHARS.search(name) or name != name.strip(" .") or is_reserved_name(name):
            raise ValueError(f"folder_pattern {pattern!r} は、フォルダの名前にできません: {name!r}")
    return Path(*names)


@dataclass
class Settings:
    actions_dir: Path | None
    year_folders: bool
    file_name_prefix: str
    folder_pattern: str | None
    sources: dict[str, str]
    loaded: list[dict]

    def describe(self) -> dict:
        return {
            "actions_dir": str(self.actions_dir) if self.actions_dir else None,
            "year_folders": self.year_folders,
            "folder_pattern": self.folder_pattern,
            "file_name_prefix": self.file_name_prefix,
            "sources": self.sources,
            "schema_version": VERSION,
            "loaded": self.loaded,
            "user_config": str(user_config()),
        }

    def folder_for(self, moment: datetime) -> Path:
        """Where a note created at moment goes: folder_pattern, or the year when year_folders."""
        pattern = self.folder_pattern or ("yyyy" if self.year_folders else None)
        return self.directory() / subfolder(pattern, moment) if pattern else self.directory()

    def directory(self) -> Path:
        if self.actions_dir is None:
            raise ValueError(
                f"actions_dir が未設定です。config init 後に {user_config()} の actions_dir "
                "を設定するか、--dir を指定してください"
            )
        return self.actions_dir


def resolve(config: str | None = None, directory: str | None = None) -> Settings:
    paths = [("user", user_config())]
    local = Path.cwd() / RELATIVE
    if local.resolve() != user_config().resolve():
        paths.append(("workspace", local))
    if config is not None:
        paths.append(("--config", Path(config).expanduser().absolute()))

    values = {"actions_dir": None, "year_folders": False,
              "file_name_prefix": DEFAULT_FILE_NAME_PREFIX, "folder_pattern": None}
    sources = dict.fromkeys(values, "default")
    loaded = []
    for source, path in paths:
        try:
            text = path.read_bytes().decode("utf-8-sig")
            version, overrides = validate(text)
        except FileNotFoundError:
            if source == "--config":
                raise ValueError(f"--config が見つかりません: {path}") from None
            continue
        except (ValueError, RuntimeError) as exc:
            raise ValueError(f"{path}: {exc}") from exc
        loaded.append(
            {"source": source, "path": str(path), "schema_version": version, "migrated": False}
        )
        values.update(overrides)
        sources.update(dict.fromkeys(overrides, source))

    if directory is not None:
        if not directory.strip():
            raise ValueError("--dir にフォルダを指定してください")
        values["actions_dir"] = Path(directory).expanduser().absolute()
        sources["actions_dir"] = "--dir"
    return Settings(**values, sources=sources, loaded=loaded)
