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
# 1.1: file name, folders. 1.2: places. 1.3: frontmatter, body_template. 1.4: language
VERSION = "2.0.0"  # 2.0: named places only, no year_folders
SUPPORTED = ">=1.0.0,<2.1.0"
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


SCALAR_KEYS = ("actions_dir", "file_name_prefix", "folder_pattern", "language")
LANGUAGE = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*")
# Keys allowed at the top level only in 1.x.
LEGACY_KEYS = (*SCALAR_KEYS, "body_template", "frontmatter", "year_folders")
PLACE_NAME = re.compile(r"[\w-]+")


def place_value(name: str, node: yaml.Node):
    """Check a scalar, keeping paths as written for migration."""
    if not isinstance(node, yaml.ScalarNode):
        raise InvalidYaml(f"{name} は単一の値にしてください")
    value = node.value
    tag = node.tag.removeprefix("tag:yaml.org,2002:")
    if name == "actions_dir":
        if tag == "null":
            return None
        if tag == "str" and value.strip() and not re.search(r"[\0\r\n]", value):
            Path(value).expanduser()  # validate before another layer can replace it
            return value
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


class UnknownKey(ValueError):
    """A setting this version does not know. validate() adds the file and its schema_version."""

    def __init__(self, key: str, hint: str = ""):
        super().__init__(f"未知の設定項目です: {key}{hint}")
        self.key = key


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
                    raise UnknownKey(f"{where}.extra_fields.{min(unknown)}")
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
            raise UnknownKey(f"{where}.{key}")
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


def place_items(nodes: dict[str, yaml.Node], prefix: str = "", *, legacy: bool) -> dict:
    """The checked items a place can set, from the nodes of a place or of the top level."""
    values = {}
    for key, node in nodes.items():
        if key == "year_folders" and not legacy:
            raise UnknownKey(
                f"{prefix}{key}",
                "。folder_pattern を使ってください。1.x の設定は config migrate で移せます",
            )
        if key in SCALAR_KEYS or key == "year_folders":
            values[key] = place_value(key, node)
        elif key == "body_template":
            if isinstance(node, yaml.ScalarNode) and node.tag.endswith(":null"):
                values[key] = None
            else:
                value = text_of(node, f"{prefix}body_template")
                if not value.strip() or re.search(r"[\0\r\n]", value):
                    raise ValueError(f"{prefix}body_template は空欄かファイルのパスにしてください")
                Path(value).expanduser()
                values[key] = value
        elif key == "frontmatter":
            values.update(frontmatter_items(node, f"{prefix}frontmatter"))
        else:
            raise UnknownKey(f"{prefix}{key}")
    return values


class SchemaError(ValueError):
    """A file whose schema_version or keys this version cannot read; detail goes to config_errors."""

    def __init__(
        self, path: Path | None, code: str, version: str | None, message: str, key: str | None = None
    ):
        super().__init__(f"{path}: {message}" if path else message)
        self.detail = {
            "code": code, "path": str(path) if path else None,
            "schema_version": version, "supported_schema_versions": SUPPORTED,
        }
        if key is not None:
            self.detail["key"] = key


def schema_version(node: yaml.Node | None, path: Path | None) -> str:
    if node is None:
        raise SchemaError(path, "schema_version_missing", None,
                          f'設定に schema_version: "{VERSION}" を書いてください')
    value = node.value if isinstance(node, yaml.ScalarNode) else None
    part = r"(?:0|[1-9][0-9]*)"
    if (value is None or node.style not in ('"', "'") or not node.tag.endswith(":str")
            or not re.fullmatch(rf"{part}\.{part}\.{part}", value)):
        raise SchemaError(path, "schema_version_invalid", value,
                          f'schema_version は引用符付きの "{VERSION}" の形にしてください')
    if not re.match(r"(?:1\.[0-4]|2\.0)\.", value):
        raise SchemaError(path, "schema_version_unsupported", value,
                          f"schema_version {value} には対応していません（1.0.x〜1.4.x と 2.0.x に対応）")
    return value


# Not a valid place name: the top level of a 1.x file, until merge() names it once every file
# is read, so that it never merges with a place of the same name written in another file.
TOP = "<top>"


def top_label(layers) -> str:
    """The name for the top level of 1.x files: "default", or "default-2" and on when a 1.x
    file writes a place of that name. A 2.0.0 file that writes "default" means this place."""
    names = {name for layer in layers if layer.migrated
             for name in layer.values.get("places", {}) if name != TOP}
    name, number = "default", 2
    while name in names:
        name, number = f"default-{number}", number + 1
    return name


def migrate_v1(values: dict) -> dict:
    """Materialize only this file's inheritance, before layering it with any other file.

    The top-level items are written into this file's places, and also make the place TOP,
    which merges with TOP of the other 1.x files (top level over top level, as in 0.6.0).
    merge() keeps TOP only when some file gives it a folder.
    year_folders stays as it is written: merge() turns it into folder_pattern once every file
    is layered, as 0.6.0 weighed the two. How a 1.x file chose a place is kept in one of three
    keys, which merge() weighs as 0.6.0 did:
    - default_place: a name written in the file.
    - default_place_top: default_place written empty, which chose the top level whatever the
      files under it chose.
    - default_place_fallback: no default_place but a top-level folder, which was used only
      when no file chose a place.
    """
    top = {k: v for k, v in values.items() if k not in ("places", "default_place")}
    result = {}
    places = dict(values.get("places", {}))
    if values.get("default_place") is not None:
        result["default_place"] = values["default_place"]
    elif "default_place" in values:
        result["default_place_top"] = True
    elif top.get("actions_dir") is not None:
        result["default_place_fallback"] = True
    if top:
        places[TOP] = {}  # merge() drops it again if no file gives it a folder
    places = {name: {**top, **items} for name, items in places.items()}
    if places:
        result["places"] = places
    return result


def validate(text: str, path: Path | None = None) -> tuple[str, dict]:
    """Return the declared version and the checked, current-schema overrides of one file."""
    if all(not line.strip() or line.lstrip().startswith("#") for line in text.splitlines()):
        schema_version(None, path)
    entries = mapping(text)
    version = schema_version(entries.pop("schema_version", (None, None))[1], path)
    try:
        values = file_items(entries, legacy=version.startswith("1."))
    except UnknownKey as exc:
        raise SchemaError(path, "unknown_key", version, str(exc), exc.key) from exc
    # The fields to add and to leave out may come from different files: merge() checks them
    # together, once every file is read.
    return version, values


def file_items(entries: dict[str, tuple[yaml.ScalarNode, yaml.Node]], *, legacy: bool) -> dict:
    """The checked, current-schema overrides from the top-level entries of one file."""
    values = {}
    for name, (_, node) in entries.items():
        if name in LEGACY_KEYS:
            if not legacy:
                raise UnknownKey(
                    name,
                    "。2.0.0 では places.<名前> の中に書いてください"
                    "（year_folders は folder_pattern に変更）。1.x の設定は config migrate で移せます",
                )
            values.update(place_items({name: node}, legacy=True))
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
                    places[place] = place_items(
                        pairs(items, f"places.{place}"), f"places.{place}.", legacy=legacy
                    )
                except (InvalidYaml, UnknownKey):
                    raise
                except ValueError as exc:
                    text = str(exc)
                    raise ValueError(text if f"places.{place}" in text else f"places.{place}: {text}") from exc
            values[name] = places
        else:
            raise UnknownKey(name)
    return migrate_v1(values) if legacy else values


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
    file_name_prefix: str
    folder_pattern: str | None
    language: str | None  # the language of the text of new notes; None = not decided here
    body_template: Path | None
    extra_fields: list[str]
    omit_fields: list[str]
    place: str | None
    default_place: str | None
    places: dict[str, dict]
    sources: dict[str, str]
    loaded: list[dict]

    def describe(self) -> dict:
        return {
            "actions_dir": str(self.actions_dir) if self.actions_dir else None,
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
            "supported_schema_versions": SUPPORTED,
            "loaded": self.loaded,
            "user_config": str(user_config()),
        }

    def folder_for(self, moment: datetime) -> Path:
        pattern = self.folder_pattern
        return self.directory() / subfolder(pattern, moment) if pattern else self.directory()

    def every_directory(self) -> dict[Path, str]:
        """Each folder of Actions that the settings know, with the name of its (first) place."""
        found: dict[Path, str] = {}
        for name, items in self.places.items():
            if items["actions_dir"] is not None:
                found.setdefault(items["actions_dir"], name)
        return found

    def directory(self) -> Path:
        if self.actions_dir is None:
            known = "、".join(sorted(self.places)) or "なし"
            raise ValueError(
                (f"place {self.place!r} の " if self.place else "")
                + f"actions_dir が未設定です。使える名前: {known}。"
                "places.<名前>.actions_dir を設定し、--place または default_place で選ぶか、"
                "--dir を指定してください"
            )
        return self.actions_dir


def config_paths(config: str | None) -> list[tuple[str, Path]]:
    paths = [("user", user_config())]
    local = Path.cwd() / RELATIVE
    if local.resolve() != user_config().resolve():
        paths.append(("workspace", local))
    if config is not None:
        paths.append(("--config", Path(config).expanduser().absolute()))

    return paths


@dataclass
class Layer:
    source: str
    path: Path
    original: bytes
    version: str
    values: dict

    @property
    def migrated(self) -> bool:
        return self.version.startswith("1.")


def read_layer(source: str, path: Path) -> Layer | None:
    try:
        original = path.read_bytes()
        version, values = validate(original.decode("utf-8-sig"), path)
    except FileNotFoundError:
        return None
    except SchemaError:
        raise
    except (ValueError, RuntimeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return Layer(source, path, original, version, values)


def resolve(
    config: str | None = None, directory: str | None = None, place: str | None = None
) -> Settings:
    layers = []
    for source, path in config_paths(config):
        layer = read_layer(source, path)
        if layer:
            layers.append(layer)
        elif source == "--config":
            raise ValueError(f"--config が見つかりません: {path}")
    return merge(layers, directory, place)


def merge(layers: list[Layer], directory: str | None = None, place: str | None = None) -> Settings:
    defaults = {"actions_dir": None, "file_name_prefix": DEFAULT_FILE_NAME_PREFIX,
                "folder_pattern": None, "language": None, "body_template": None,
                "extra_fields": [], "omit_fields": []}
    sources = dict.fromkeys((*defaults, "default_place"), "default")
    chosen, top, fallback = None, False, False  # see migrate_v1 for the three ways to choose
    places: dict[str, dict] = {}
    place_sources: dict[str, dict] = {}
    loaded = []
    label = top_label(layers)
    for layer in layers:
        source, overrides = layer.source, layer.values
        loaded.append({"source": source, "path": str(layer.path),
                       "schema_version": layer.version, "migrated": layer.migrated})
        if "default_place" in overrides:
            chosen, top = overrides["default_place"], False
            sources["default_place"] = source
            if chosen is None:
                fallback = False  # a 2.0.0 file's empty default_place: no place is chosen
        elif "default_place_top" in overrides:
            chosen, top = None, True
            sources["default_place"] = source
        if "default_place_fallback" in overrides:
            fallback, fallback_source = True, source
        for name, items in overrides.get("places", {}).items():
            name = label if name == TOP else name
            places.setdefault(name, defaults.copy()).update(items)
            if not layer.migrated and "folder_pattern" in items:
                places[name]["year_folders"] = False  # a 2.0.0 file's own choice of folders
            place_sources.setdefault(name, {}).update(
                dict.fromkeys(items, f"{source}:places.{name}")
            )
    # The top level of 1.x files is a place only when some file writes its folder (even empty,
    # which cleared it) or a 2.0.0 file writes the place itself. Otherwise its items only
    # existed to be inherited, as 0.6.0 had no place without a folder there.
    if label in places and not any(
        "actions_dir" in layer.values.get("places", {}).get(TOP, {}) if layer.migrated
        else label in layer.values.get("places", {})
        for layer in layers
    ):
        del places[label], place_sources[label]
    if label not in places:
        label = None  # no file has the top level as a place: choosing it chooses nothing
    for name, items in places.items():
        # 0.6.0: folder_pattern, when set, wins; an empty one falls back to year_folders.
        where = place_sources[name].pop("year_folders", None)
        if items.pop("year_folders", False) and not items["folder_pattern"]:
            items["folder_pattern"] = "yyyy"
            place_sources[name]["folder_pattern"] = where
    default_place = label if top else chosen
    if default_place is None and not top and fallback:
        default_place, sources["default_place"] = label, fallback_source

    selected = default_place
    if place is not None:
        selected, sources["place"] = place, "--place"
    elif selected is None and len(places) == 1 and not top:  # 1.x: the empty top level was chosen
        selected, sources["place"] = next(iter(places)), "places"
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
    for name, items in places.items():
        for key in ("actions_dir", "body_template"):
            if items[key] is not None:
                items[key] = Path(items[key]).expanduser().absolute()
        check_shape(items["extra_fields"], items["omit_fields"], where=f"places.{name}.frontmatter")
    effective = defaults
    if selected is not None:
        effective = places[selected]
        sources.update(place_sources[selected])
    if directory is not None:
        if not directory.strip():
            raise ValueError("--dir にフォルダを指定してください")
        effective = {**effective, "actions_dir": Path(directory).expanduser().absolute()}
        sources["actions_dir"] = "--dir"
    return Settings(**effective, place=selected, default_place=default_place,
                    places=places, sources=sources, loaded=loaded)
