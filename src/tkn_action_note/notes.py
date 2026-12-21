"""Parse the frontmatter once, retaining byte-preserving source slices for editing."""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .create_note import KEY_ORDER, quote
from .yaml_nodes import mapping

DELIMITER = re.compile(r"^---[ \t]*(?:\r?\n|\Z)", re.MULTILINE)
SUMMARY = ("title", "status", "nextBy", "nextStep", "updated", "noteId")


@dataclass
class Note:
    path: Path
    original: bytes
    start: str
    front: str
    end: str
    body: str
    entries: dict[str, tuple[yaml.ScalarNode, yaml.Node]]

    @classmethod
    def read(cls, path: Path):
        return cls.parse(path, path.read_bytes())

    @classmethod
    def parse(cls, path: Path, raw: bytes):
        text = raw.decode("utf-8")
        opening = DELIMITER.match(text.removeprefix("\ufeff"))
        if not opening:
            raise ValueError("Frontmatter がありません")
        first = opening.end() + int(text.startswith("\ufeff"))
        closing = DELIMITER.search(text, first)
        if not closing:
            raise ValueError("Frontmatter の終端がありません")
        front = text[first : closing.start()]
        note = cls(
            path, raw, text[:first], front, closing.group(), text[closing.end() :], mapping(front)
        )
        if note.get("type") != "action":
            raise ValueError("type が action ではありません")
        return note

    @property
    def newline(self) -> str:
        return "\r\n" if self.start.endswith("\r\n") else "\n"

    def get(self, key: str) -> str | None:
        if key in self.entries:
            node = self.entries[key][1]
            if isinstance(node, yaml.ScalarNode) and node.tag != "tag:yaml.org,2002:null":
                return node.value
        return None

    def field(self, key: str) -> str | None:
        """Require an unambiguous scalar before making decisions about an edit."""
        if key in self.entries and not isinstance(self.entries[key][1], yaml.ScalarNode):
            raise ValueError(f"{key} が単一の値ではないため変更できません")
        return self.get(key)

    def summary(self) -> dict:
        repositories = []
        if "repositories" in self.entries:
            node = self.entries["repositories"][1]
            if isinstance(node, yaml.SequenceNode):
                repositories = [n.value for n in node.value if isinstance(n, yaml.ScalarNode)]
            elif self.get("repositories"):
                repositories = [self.get("repositories")]
        return {
            "path": str(self.path),
            **{key: self.get(key) for key in SUMMARY},
            "repositories": repositories,
        }

    def _insert_at(self, key: str, size: int) -> int:
        if key == "reviewStatus":
            if "generator" in self.entries:
                name, node = self.entries["generator"]
                end = node.end_mark
                return max(name.start_mark.line + 1, end.line + int(end.column > 0))
            if "created" in self.entries:
                return self.entries["created"][0].start_mark.line
        for later in KEY_ORDER[KEY_ORDER.index(key) + 1 :]:
            if later in self.entries:
                return self.entries[later][0].start_mark.line
        return size

    def render(self, changes: dict[str, str | None], body: str) -> str:
        # YAML marks refer to the original lines. Insert missing keys only after
        # all replacements, in reverse position order so indices remain stable.
        lines = self.front.splitlines(keepends=True)
        additions = {}
        for key in KEY_ORDER:
            if key not in changes:
                continue
            value = changes[key]
            formatted = " " + quote(value) if value is not None else ""
            if key not in self.entries:
                index = self._insert_at(key, len(lines))
                additions.setdefault(index, []).append(f"{key}:{formatted}{self.newline}")
                continue
            name, node = self.entries[key]
            index = name.start_mark.line
            if (
                not isinstance(node, yaml.ScalarNode)
                or name.start_mark.column
                or node.start_mark.line != index
                or node.end_mark.line != index
                or node.style in ("|", ">")
            ):
                raise ValueError(f"{key} を1行で安全に変更できません")
            line = lines[index]
            prefix = line[: name.end_mark.column]
            suffix = line[node.end_mark.column :]
            if not re.fullmatch(r"[ \t]*:[ \t]*", line[len(prefix) : node.start_mark.column]) or (
                not re.fullmatch(r"[ \t]*(?:#.*)?\r?\n", suffix)
            ):
                raise ValueError(f"{key} の行を安全に変更できません")
            lines[index] = f"{prefix}:{formatted}{suffix}"
        for index in sorted(additions, reverse=True):
            lines[index:index] = additions[index]
        front = "".join(lines)
        entries = mapping(front)
        for key, value in changes.items():
            node = entries.get(key, (None, None))[1]
            if not isinstance(node, yaml.ScalarNode) or node.value != (value or ""):
                raise ValueError(f"{key} の変更結果を確認できません")
        separator = "" if self.end.endswith("\n") or not body else self.newline
        return self.start + front + self.end + separator + body
