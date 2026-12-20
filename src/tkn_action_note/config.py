"""Resolve each setting only after validating its source."""

import re
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

import yaml

from .create_note import write_new
from .storage import diff
from .yaml_nodes import InvalidYaml, mapping

RELATIVE = Path(".tkn/action_note/config.yaml")
VERSION = "1.0.0"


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
                and re.fullmatch(r"1\.0\.(0|[1-9][0-9]*)", value)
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
        else:
            raise ValueError(f"未知の設定項目です: {name}")
    if not version:
        raise ValueError('schema_version は引用符付きの "1.0.0"（1.0.x 対応）にしてください')
    return version, values


@dataclass
class Settings:
    actions_dir: Path | None
    year_folders: bool
    sources: dict[str, str]
    loaded: list[dict]

    def describe(self) -> dict:
        return {
            "actions_dir": str(self.actions_dir) if self.actions_dir else None,
            "year_folders": self.year_folders,
            "sources": self.sources,
            "schema_version": VERSION,
            "loaded": self.loaded,
            "user_config": str(user_config()),
        }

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

    values = {"actions_dir": None, "year_folders": False}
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
