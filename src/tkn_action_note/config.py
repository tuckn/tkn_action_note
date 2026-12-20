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
    Shape,
    format_date_pattern,
    is_reserved_name,
    name_prefix,
    write_new,
)
from .storage import diff
from .yaml_nodes import InvalidYaml, mapping

RELATIVE = Path(".tkn/action_note/config.yaml")
VERSION = "1.4.0"  # 1.1: file name, folders. 1.2: places. 1.3: frontmatter, body_template. 1.4: language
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


SCALAR_KEYS = ("actions_dir", "year_folders", "file_name_prefix", "folder_pattern", "language")
LANGUAGE = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*")
# What a place can set. In a file, extra_fields and omit_fields sit under "frontmatter".
PLACE_KEYS = (*SCALAR_KEYS, "body_template", "extra_fields", "omit_fields")
PLACE_NAME = re.compile(r"[\w-]+")


def place_value(name: str, node: yaml.Node):
    """The checked value of one of PLACE_KEYS, at the top level or inside a place."""
    if not isinstance(node, yaml.ScalarNode):
        raise InvalidYaml(f"{name} は単一の値にしてください")
    value = node.value
    tag = node.tag.removeprefix("tag:yaml.org,2002:")
    if name == "actions_dir":
        if tag == "null":
            return None
        if tag == "str" and value.strip() and not re.search(r"[\0\r\n]", value):
            return Path(value).expanduser().absolute()
        raise ValueError("actions_dir は空欄かフォルダのパスにしてください")
    if name == "year_folders":
        if tag != "bool" or value not in ("true", "false"):
            raise ValueError("year_folders は true または false にしてください")
        return value == "true"
    if name == "language":
        if tag == "null":
            return None
        # YAML reads a bare "no" (Norwegian) as false: take the word as it is written.
        if (tag == "str" and LANGUAGE.fullmatch(value)) or (tag == "bool" and value.lower() == "no"):
            return value.lower() if tag == "bool" else value
        raise ValueError("language は空欄か、言語の符号にしてください（例: ja、en、pt-BR）")
    if name == "file_name_prefix":
        if tag == "null":
            return DEFAULT_FILE_NAME_PREFIX
        if tag == "str" and value.strip() and not re.search(r"[\0\r\n]", value):
            # ValueError when it cannot start a file name
            if is_reserved_name(name_prefix(value, SAMPLE_TIME) + "title.md"):
                raise ValueError(f"file_name_prefix {value!r} は、Windowsの予約された名前になります")
            return value
        raise ValueError(
            "file_name_prefix は日付の形の文字列にしてください（例: \"yyyyMMdd \"）。"
            "既定に戻すときは空欄にします"
        )
    if tag == "null":
        return None
    if tag == "str" and value.strip():
        subfolder(value, SAMPLE_TIME)  # ValueError when it cannot name folders
        return value
    raise ValueError("folder_pattern は空欄か、日付の形の文字列にしてください（例: \"yyyy/MM\"）")


def pairs(node: yaml.Node, where: str) -> dict[str, yaml.Node]:
    if not isinstance(node, yaml.MappingNode):
        raise InvalidYaml(f"{where} はマッピングにしてください")
    result = {}
    for key, value in node.value:
        if not isinstance(key, yaml.ScalarNode) or key.value in result:
            raise ValueError(f"{where} の項目名が不正または重複しています")
        result[key.value] = value
    return result


def sequence(node: yaml.Node, where: str) -> list[yaml.Node]:
    if isinstance(node, yaml.ScalarNode) and node.tag.endswith(":null"):
        return []
    if not isinstance(node, yaml.SequenceNode):
        raise InvalidYaml(f"{where} は一覧（- で始まる行）にしてください")
    return node.value


def text_of(node: yaml.Node, where: str) -> str:
    if not isinstance(node, yaml.ScalarNode) or not node.tag.endswith(":str") or not node.value:
        raise ValueError(f"{where} は文字列にしてください")
    return node.value


def frontmatter_items(node: yaml.Node, where: str) -> dict:
    """extra_fields as NAME:TYPE[:AFTER] strings and omit_fields as names, each checked alone."""
    values = {}
    if isinstance(node, yaml.ScalarNode) and node.tag.endswith(":null"):
        return values  # "frontmatter:" with nothing under it sets nothing
    for key, item in pairs(node, where).items():
        if key == "extra_fields":
            fields = []
            for n, entry in enumerate(sequence(item, f"{where}.extra_fields"), 1):
                field = pairs(entry, f"{where}.extra_fields の{n}番目")
                if unknown := set(field) - {"name", "type", "after"}:
                    raise ValueError(f"未知の設定項目です: {where}.extra_fields の {min(unknown)}")
                if "name" not in field or "type" not in field:
                    raise ValueError(f"{where}.extra_fields の{n}番目に name と type を書いてください")
                parts = [text_of(field[part], f"{where}.extra_fields の {part}")
                         for part in ("name", "type", "after") if part in field]
                if any(":" in part for part in parts):
                    raise ValueError(f"{where}.extra_fields の値に : は使えません")
                fields.append(":".join(parts if len(parts) == 3 else parts[:2]))
            values["extra_fields"] = fields
        elif key == "omit_fields":
            values["omit_fields"] = [
                text_of(entry, f"{where}.omit_fields") for entry in sequence(item, f"{where}.omit_fields")
            ]
        else:
            raise ValueError(f"未知の設定項目です: {where}.{key}")
    for part in ("extra_fields", "omit_fields"):
        if part in values:
            check_shape(**{part: values[part]}, where=where)
    return values


def check_shape(extra_fields=None, omit_fields=None, *, where: str) -> Shape:
    try:
        return Shape(extra_fields, omit_fields)
    except ValueError as exc:
        message = str(exc).replace("--extra-field:", "extra_fields:").replace("--omit-field:", "omit_fields:")
        raise ValueError(f"{where}: {message}") from exc


def place_items(nodes: dict[str, yaml.Node], prefix: str = "") -> dict:
    """The checked items a place can set, from the nodes of a place or of the top level."""
    values = {}
    for key, node in nodes.items():
        if key in SCALAR_KEYS:
            values[key] = place_value(key, node)
        elif key == "body_template":
            if isinstance(node, yaml.ScalarNode) and node.tag.endswith(":null"):
                values[key] = None
            else:
                value = text_of(node, f"{prefix}body_template")
                if not value.strip() or re.search(r"[\0\r\n]", value):
                    raise ValueError(f"{prefix}body_template は空欄かファイルのパスにしてください")
                values[key] = Path(value).expanduser().absolute()
        elif key == "frontmatter":
            values.update(frontmatter_items(node, f"{prefix}frontmatter"))
        else:
            raise ValueError(f"未知の設定項目です: {prefix}{key}")
    return values


def validate(text: str) -> tuple[str, dict]:
    """The schema version and the checked values of one settings file.

    The values hold the items given at the top level, and under "places" the items given for
    each named place. Nothing is merged or defaulted here.
    """
    entries = mapping(text)
    values = {}
    version = None
    for name, (_, node) in entries.items():
        if name == "schema_version":
            if (
                isinstance(node, yaml.ScalarNode)
                and node.style in ('"', "'")
                and node.tag.endswith(":str")
                and re.fullmatch(r"1\.[0-4]\.(0|[1-9][0-9]*)", node.value)
            ):
                version = node.value
        elif name in (*SCALAR_KEYS, "body_template", "frontmatter"):
            values.update(place_items({name: node}))
        elif name == "default_place":
            tag = node.tag.removeprefix("tag:yaml.org,2002:") if isinstance(node, yaml.ScalarNode) else ""
            if tag == "null":
                values[name] = None
            elif tag == "str" and PLACE_NAME.fullmatch(node.value):
                values[name] = node.value
            else:
                raise ValueError("default_place は空欄か、places にある名前にしてください")
        elif name == "places":
            places = {}
            for place, items in pairs(node, "places").items():
                if not PLACE_NAME.fullmatch(place):
                    raise ValueError(f"places の名前は、英数字・_・- にしてください: {place!r}")
                try:
                    places[place] = place_items(pairs(items, f"places.{place}"), f"places.{place}.")
                except InvalidYaml:
                    raise
                except ValueError as exc:
                    text = str(exc)
                    raise ValueError(text if f"places.{place}" in text else f"places.{place}: {text}") from exc
            values[name] = places
        else:
            raise ValueError(f"未知の設定項目です: {name}")
    if not version:
        raise ValueError(
            'schema_version は引用符付きの "1.4.0" にしてください（1.0.x〜1.4.x に対応）'
        )
    return version, values


def subfolder(pattern: str, moment: datetime) -> Path:
    """The folders under actions_dir that folder_pattern names for moment, e.g. yyyy/MM -> 2026/12."""
    names = [format_date_pattern(part, moment) for part in pattern.split("/")]
    for name in names:
        if not name or name in (".", "..") or UNSAFE_CHARS.search(name) or name != name.strip(" .") or is_reserved_name(name):
            raise ValueError(f"folder_pattern {pattern!r} は、フォルダの名前にできません: {name!r}")
    return Path(*names)


def frontmatter_view(extra_fields: list[str], omit_fields: list[str]) -> dict:
    """What config list and where show: the two lists as set, and the fields in their order."""
    return {
        "extra_fields": extra_fields,
        "omit_fields": omit_fields,
        "fields": Shape(extra_fields, omit_fields).order,
    }


@dataclass
class Settings:
    actions_dir: Path | None
    year_folders: bool
    file_name_prefix: str
    folder_pattern: str | None
    language: str | None  # the language of the text of new notes; None = not decided here
    body_template: Path | None
    extra_fields: list[str]
    omit_fields: list[str]
    place: str | None  # the selected place, None when the top-level items are used as they are
    default_place: str | None
    places: dict[str, dict]  # every place with its items filled in from the top level
    top_actions_dir: Path | None  # actions_dir of the top level, whatever place is selected
    sources: dict[str, str]
    loaded: list[dict]

    def describe(self) -> dict:
        return {
            "actions_dir": str(self.actions_dir) if self.actions_dir else None,
            "year_folders": self.year_folders,
            "folder_pattern": self.folder_pattern,
            "language": self.language,
            "file_name_prefix": self.file_name_prefix,
            "body_template": str(self.body_template) if self.body_template else None,
            "frontmatter": frontmatter_view(self.extra_fields, self.omit_fields),
            "place": self.place,
            "default_place": self.default_place,
            "places": {
                name: {
                    **{key: str(items[key]) if isinstance(items[key], Path) else items[key]
                       for key in (*SCALAR_KEYS, "body_template")},
                    "frontmatter": frontmatter_view(items["extra_fields"], items["omit_fields"]),
                }
                for name, items in self.places.items()
            },
            "sources": self.sources,
            "schema_version": VERSION,
            "loaded": self.loaded,
            "user_config": str(user_config()),
        }

    def folder_for(self, moment: datetime) -> Path:
        """Where a note created at moment goes: folder_pattern, or the year when year_folders."""
        pattern = self.folder_pattern or ("yyyy" if self.year_folders else None)
        return self.directory() / subfolder(pattern, moment) if pattern else self.directory()

    def every_directory(self) -> dict[Path, str | None]:
        """Each folder of Actions that the settings know, with the name of its (first) place."""
        found: dict[Path, str | None] = {}
        for name, items in self.places.items():
            if items["actions_dir"] is not None:
                found.setdefault(items["actions_dir"], name)
        if self.top_actions_dir is not None:
            found.setdefault(self.top_actions_dir, None)
        return found

    def directory(self) -> Path:
        if self.actions_dir is None:
            raise ValueError(
                (f"place {self.place!r} の " if self.place else "")
                + f"actions_dir が未設定です。config init 後に {user_config()} の actions_dir "
                "を設定するか、--dir を指定してください"
            )
        return self.actions_dir


def resolve(
    config: str | None = None, directory: str | None = None, place: str | None = None
) -> Settings:
    paths = [("user", user_config())]
    local = Path.cwd() / RELATIVE
    if local.resolve() != user_config().resolve():
        paths.append(("workspace", local))
    if config is not None:
        paths.append(("--config", Path(config).expanduser().absolute()))

    values = {"actions_dir": None, "year_folders": False,
              "file_name_prefix": DEFAULT_FILE_NAME_PREFIX, "folder_pattern": None,
              "language": None,
              "body_template": None, "extra_fields": [], "omit_fields": [],
              "default_place": None}
    sources = dict.fromkeys(values, "default")
    places: dict[str, dict] = {}
    place_sources: dict[str, dict] = {}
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
        # Places merge by name, and the items of one place merge one by one: a later file may
        # add a place, or change one item of a place an earlier file has.
        for name, items in overrides.pop("places", {}).items():
            places.setdefault(name, {}).update(items)
            place_sources.setdefault(name, {}).update(
                dict.fromkeys(items, f"{source}:places.{name}")
            )
        values.update(overrides)
        sources.update(dict.fromkeys(overrides, source))

    selected = values["default_place"]
    if place is not None:
        selected, sources["place"] = place, "--place"
    else:
        sources["place"] = sources["default_place"]
    if selected is not None and selected not in places:
        known = "、".join(sorted(places)) or "なし"
        files = "、".join(item["path"] for item in loaded) or "なし"
        raise ValueError(
            f"place {selected!r}（{sources['place']} の指定）が、設定にありません。"
            f"使える名前: {known}。読み込んだ設定: {files}。"
            f"places に足すか、名前を直してください（設定がなければ config init で {user_config()} に作れます）"
        )
    top = {key: values[key] for key in PLACE_KEYS}
    filled = {name: {**top, **items} for name, items in places.items()}
    effective = dict(top)
    if selected is not None:
        effective = filled[selected]
        sources.update(place_sources[selected])
    # The fields to add and to leave out may come from different files: check them together.
    check_shape(top["extra_fields"], top["omit_fields"], where="frontmatter")
    for name, items in filled.items():
        check_shape(items["extra_fields"], items["omit_fields"], where=f"places.{name}.frontmatter")
    if directory is not None:
        if not directory.strip():
            raise ValueError("--dir にフォルダを指定してください")
        effective = {**effective, "actions_dir": Path(directory).expanduser().absolute()}
        sources["actions_dir"] = "--dir"
    return Settings(**effective, place=selected, default_place=values["default_place"],
                    places=filled, top_actions_dir=top["actions_dir"], sources=sources,
                    loaded=loaded)
