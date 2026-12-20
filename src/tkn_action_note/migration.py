"""Prepare and check the complete migration before creating any files."""

import os
from dataclasses import replace
from datetime import datetime
from itertools import count
from pathlib import Path

import yaml

from . import config, storage


class PathText(str):
    pass


class DatePattern(str):
    pass


class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True  # each place should be independently editable

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


Dumper.add_representer(PathText, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, "'"))
Dumper.add_representer(DatePattern, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, '"'))


def place_yaml(items: dict) -> dict:
    result = {}
    for key in (*config.SCALAR_KEYS, "body_template"):
        if key not in items:
            continue
        value = items[key]
        if key in ("actions_dir", "body_template") and value is not None:
            value = PathText(value)
        elif key in ("file_name_prefix", "folder_pattern") and value is not None:
            value = DatePattern(value)
        result[key] = value
    fields = {}
    if "extra_fields" in items:
        fields["extra_fields"] = [
            dict(zip(("name", "type", "after"), field.split(":")))
            for field in items["extra_fields"]
        ]
    if "omit_fields" in items:
        fields["omit_fields"] = items["omit_fields"]
    if fields:
        result["frontmatter"] = fields
    return result


def persistent_values(layer: config.Layer, layers: list[config.Layer]) -> dict:
    """The values of one migrated file as a 2.0.0 file will hold them.

    layers are every file read, in order: the top level gets the name merge() gives it, and a
    choice that 0.6.0 used only when no file under this one chose a place is written only then.
    """
    if "default" in layer.values.get("places", {}):
        # In 2.0.0, places.default is the top level of 1.x files: a place of that name written
        # by hand would merge with the top level of other 1.x files still in use.
        raise ValueError(f"{layer.path}: places に default という名前の場所があります。"
                         "名前を変えてから移行してください")
    label = config.top_label(layers)
    own_top = layer.values.get("places", {}).get(config.TOP, {})
    top_is_place = any("actions_dir" in other.values.get("places", {}).get(config.TOP, {})
                       if other.migrated else label in other.values.get("places", {})
                       for other in layers)
    values = {key: value for key, value in layer.values.items()
              if key not in ("default_place_top", "default_place_fallback")}
    if "default_place_top" in layer.values:
        values["default_place"] = label if top_is_place else None
    elif "default_place_fallback" in layer.values:
        lower = layers[:next(i for i, other in enumerate(layers) if other is layer)]
        if not any(o.values.get("default_place") is not None or "default_place_top" in o.values
                   for o in lower):
            values["default_place"] = label
    if "places" in values:
        places = {}
        for name, items in values["places"].items():
            if name == config.TOP and "actions_dir" not in own_top and len(values["places"]) > 1:
                continue  # only inherited by this file's places, where it is written already
            items = dict(items)
            if items.pop("year_folders", False) and not items.get("folder_pattern"):
                items["folder_pattern"] = "yyyy"
            places[label if name == config.TOP else name] = items
        values["places"] = places
    # Only the first layer can omit nulls without losing an explicit reset.
    if layer.source != "user":
        return values
    values = {key: value for key, value in values.items() if value is not None}
    if "places" in values:
        values["places"] = {
            name: {key: v for key, v in items.items() if v is not None}
            for name, items in values["places"].items()
        }
    return values


def render(version: str, values: dict) -> str:
    body = {}
    if "default_place" in values:
        body["default_place"] = values["default_place"]
    if "places" in values:
        body["places"] = {name: place_yaml(items) for name, items in values["places"].items()}
    header = (
        f'schema_version: "{config.VERSION}"\n'
        f"# config migrate で {version} から移行しました。元のコメントは控えにあります。\n"
        "# 各項目の説明は README の「設定」を参照してください。\n"
    )
    if not body:
        return header
    return header + yaml.dump(body, Dumper=Dumper, allow_unicode=True, sort_keys=False)


def backup(folder: Path, layer: config.Layer) -> Path:
    stem = layer.source.lstrip("-") + "-config"
    for number in count():
        path = folder / (f"{stem}-{number}.yaml" if number else f"{stem}.yaml")
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
                                 0o600)  # owner only: a backup keeps every path and comment
        except FileExistsError:
            continue
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(layer.original)
        return path


def effective(layers: list[config.Layer]) -> dict:
    values = config.merge(layers).describe()
    # File versions and the sources of redundant empty settings may change.
    del values["loaded"], values["sources"]
    return values


def migrate(config_path: str | None, dry_run: bool) -> dict:
    # Every file in the order resolve() reads it, a file given twice included, so that the
    # values before and after are compared as they are really layered.
    layers = []
    for source, path in config.config_paths(config_path):
        layers.append((source, path, config.read_layer(source, path)))
    present = [layer for _, _, layer in layers if layer is not None]
    rows, changes, seen = [], {}, set()
    for source, path, layer in layers:
        actual = path.resolve()
        if actual in seen:
            continue
        seen.add(actual)
        row = {"source": source, "path": str(path), "from_schema_version": None, "result": "absent"}
        if dry_run:
            row["diff"] = ""
        rows.append(row)
        if layer is None:
            continue
        row["from_schema_version"] = layer.version
        if not layer.migrated:
            row["result"] = "unchanged"
            continue
        if path.is_symlink():
            raise ValueError(f"リンク先のファイルを直接指定してください: {path}")
        expected = persistent_values(layer, present)
        text = render(layer.version, expected)
        version, values = config.validate(text, path)
        if version != config.VERSION or values != expected:
            raise ValueError(f"移行後の設定の版または値が一致しません: {path}")
        row["result"] = "planned"
        if dry_run:
            row["diff"] = storage.diff(path, layer.original.decode("utf-8-sig"), text)
        changes[actual] = (layer, replace(layer, version=version, values=values), text.encode(), row)

    after = [changes[layer.path.resolve()][1] if layer.path.resolve() in changes else layer
             for layer in present]
    # The files are also read without --config, and the user file alone (in every folder
    # without a file of its own): each way must give the same values before and after.
    for keep in (lambda layer: True, lambda layer: layer.source != "--config",
                 lambda layer: layer.source == "user"):
        indexes = [i for i, layer in enumerate(present) if keep(layer)]
        if effective([present[i] for i in indexes]) != effective([after[i] for i in indexes]):
            raise ValueError("移行前後の設定の値が異なるため、書き込みません")
    if changes and not dry_run:
        folder = config.user_config().parent / "data/backups" / datetime.now().strftime("%Y%m%dT%H%M%S")
        folder.mkdir(parents=True, exist_ok=True)
        for layer, _, _, row in changes.values():
            row["backup"] = str(backup(folder, layer))
        for layer, _, content, row in changes.values():
            # replace_file keeps the file's ACL on Windows and fails if the file is gone.
            storage.replace_existing(layer.path, layer.original, content)
            row["result"] = "migrated"
    return {"files": rows}
