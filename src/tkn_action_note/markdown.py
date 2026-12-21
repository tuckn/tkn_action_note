"""The Markdown subset used for Action sections, tasks and dated records."""

import re
from dataclasses import dataclass

from .wording import DECISION_HEADINGS, Wording, wording_of_record

HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
# Any indentation: a fence nested in a list item hides its lines too.
FENCE = re.compile(r"^\s*(\x60{3,}|~{3,})")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|[0-9]+[.)])[ \t]")
RULE = re.compile(r"^ {0,3}([-*_])[ \t]*(?:\1[ \t]*){2,}$")
OPEN_BOX = re.compile(r"^(\s*[-*+] +\[) (\].*?)([ \t]*)$")
BLOCK_ID = re.compile(r"[ \t]+\^[A-Za-z0-9-]+$")
DONE_DAY = re.compile(r"[ \t]+✅ [0-9]{4}-[0-9]{2}-[0-9]{2}(?=[ \t]+\^[A-Za-z0-9-]+$|$)")
TASK = re.compile(r"^\s*[-*+] +\[([ xX])\]\s+(.+)$")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

CODE_SPAN = re.compile(r"(\x60+)(?!\x60).*?(?<!\x60)\1(?!\x60)")


def indent(line: str) -> int:
    """Columns of indentation, a tab reaching the next multiple of 4."""
    return len(line[: len(line) - len(line.lstrip(" \t"))].expandtabs(4))


def without_comments(line: str, inside: bool) -> tuple[str | None, bool]:
    """The line without its HTML comments, and whether a comment is still open after it.

    None when nothing of the line is outside a comment, and for a line that starts inside one:
    what follows the end of a comment on its last line is not read as a heading or an item
    (a record added "before" it would land inside the comment). Outside a comment, comment
    marks in inline code are text; inside one, backticks mean nothing.
    """
    started_inside = inside
    masked = CODE_SPAN.sub(lambda m: "\0" * len(m[0]), line)
    kept, at, touched = [], 0, inside
    while True:
        if inside:
            end = line.find("-->", at)
            if end < 0:
                break
            at, inside = end + 3, False
        else:
            start = masked.find("<!--", at)
            if start < 0:
                kept.append(line[at:])
                break
            kept.append(line[at:start])
            at, inside, touched = start + 4, True, True
    text = "".join(kept)
    return (None if started_inside or (touched and not text.strip()) else text), inside


@dataclass(frozen=True)
class Item:
    line: int
    text: str
    checked: bool
    decision: bool

    @property
    def undated(self) -> str:
        """The text as it was before the day it was done was added."""
        return DONE_DAY.sub("", self.text)

    @property
    def name(self) -> str:
        return BLOCK_ID.sub("", self.undated)


class Body:
    def __init__(self, text: str):
        self.lines = text.splitlines(keepends=True)
        self.headings = {}
        self.visible = {}
        self.proposal = False
        fence = None  # (marker character, marker length, indentation of the opening fence)
        comment = hidden = False
        for i, raw in enumerate(self.lines):
            raw = raw.rstrip("\r\n")
            if fence:
                # A closing fence is indented at most 3 more than the opening one: deeper
                # backticks are part of the code.
                close = FENCE.match(raw)
                if (
                    close
                    and close[1][0] == fence[0]
                    and len(close[1]) >= fence[1]
                    and not raw[close.end():].strip()
                    and indent(raw) < fence[2] + 4
                ):
                    fence = None
                continue
            # An Obsidian comment: a line that starts with %% and does not close it hides the
            # lines up to the next %%. Elsewhere in a line %% may be plain text.
            if hidden or (not comment and raw.lstrip().startswith("%%") and raw.count("%%") % 2):
                hidden = not (hidden and "%%" in raw)
                continue
            if not comment and (match := FENCE.match(raw)):
                fence = (match[1][0], len(match[1]), indent(raw))
                continue
            # Take <!-- ... --> out of the line. Inline code keeps its text: `<!--` there
            # opens nothing.
            line, comment = without_comments(raw, comment)
            if line is None:
                continue
            if re.match(r"^ {0,3}>[ \t]*\[!ai-proposal\]", line, re.IGNORECASE):
                self.proposal = True
            if match := HEADING.fullmatch(line):
                self.headings[i] = (len(match[1]), match[2])
            elif line.strip() and not line.lstrip().startswith(">"):
                self.visible[i] = line.rstrip()
        self.unclosed = fence is not None or comment or hidden

    def section(self, name: str) -> tuple[int, int]:
        start, end = -1, len(self.lines)
        for i, (level, title) in self.headings.items():
            if level <= 2 and start >= 0 and end == len(self.lines):
                end = i
            if level == 2 and re.sub(r"^\d+\.\s+", "", title) == name:
                start, end = i, len(self.lines)
        return start, end

    def items(self) -> list[Item]:
        """The checkboxes of Gaps & Actions that have a text, in their order."""
        found = []
        start, end = self.section("Gaps & Actions")
        decision = listed = False
        for i in range(start + 1, end) if start >= 0 else ():
            line = self.visible.get(i, "")
            if i in self.headings:
                listed = False
                if self.headings[i][0] == 3:
                    decision = self.headings[i][1] in DECISION_HEADINGS
            elif RULE.match(line):
                listed = False
            elif line and indent(line) < 4:
                # Text after a blank line, not indented, ends a list. Deeper lines outside a
                # list are an indented code block, not items.
                listed = bool(LIST_ITEM.match(line)) or (
                    listed and (indent(line) > 0 or bool(self.lines[i - 1].strip()))
                )
            elif not line and re.match(r"\x60{3}|~{3}|>|<!--", self.lines[i]):
                listed = False  # a block of its own at the margin ends a list too
            if indent(line) >= 4 and not listed:
                continue
            if (task := TASK.match(line)) and task[2].strip():
                found.append(Item(i, task[2].strip(), task[1] != " ", decision))
        return found

    def wording(self, part: str = "Log") -> Wording | None:
        """The language of the newest record, when the note has one this tool can tell. Older
        notes keep their records in Notes."""
        start, end = self.section(part)
        newest, day, found = "", "", None
        for i in range(start + 1, end) if start >= 0 else ():
            if i in self.headings and self.headings[i][0] == 3:
                label = self.headings[i][1]
                day = label if DATE.fullmatch(label) else ""
            # The days may be listed newest first; within a day the last record is the newest.
            if day >= newest and (words := wording_of_record(self.visible.get(i, ""))):
                newest, found = day, words
        return found or (self.wording("Notes") if part == "Log" else None)

    def require_closed(self) -> None:
        if self.unclosed:
            raise ValueError("閉じていないコードブロックかHTMLコメントがあります")

    def require_one_part(self) -> None:
        names = [re.sub(r"^\d+\.\s+", "", t) for level, t in self.headings.values() if level == 2]
        if names.count("Gaps & Actions") > 1:
            raise ValueError("Gaps & Actions の区分が複数あります")

    def find_item(self, text: str, *, decision: bool) -> Item:
        """The one item that has the text; an item with exactly that text wins over the others."""
        self.require_closed()
        self.require_one_part()
        name = "判断待ちの項目" if decision else "未チェックの作業"
        rows = [i for i in self.items() if i.decision == decision]
        # An exact match also counts when it is ticked: it must not turn into another item.
        found = [i for i in rows if text in (i.text, i.undated)] or [i for i in rows if i.name == text]
        found = found or [i for i in rows if text in i.text]
        if not decision:
            found = [i for i in found if not i.checked]
        if len(found) != 1:
            hint = ""
            if not decision and any(i.decision and text in i.text for i in self.items()):
                hint = "。判断待ちの項目は decision resolve で記録します"
            raise ValueError(f"--item に合う{name}が {len(found)} 件です。show で確認してください{hint}")
        return found[0]

    def check(self, item: Item, done: str | None) -> str:
        """The body with the box of the item ticked, and the day it was done at the end of its line."""
        line = self.lines[item.line]
        text = line.rstrip("\r\n")
        match = OPEN_BOX.match(text)
        if not match or (done and without_comments(text, False)[1]):
            raise ValueError(f"チェックボックスの行を安全に変更できません: {text.strip()}")
        ticked, block = match[1] + "x" + match[2], ""
        if done:
            if found := BLOCK_ID.search(ticked):  # Obsidian reads a block ID only at the end
                ticked, block = ticked[: found.start()], found[0]
            ticked += f" ✅ {done}"
        self.lines[item.line] = ticked + block + match[3] + line[len(text):]
        return "".join(self.lines)

    def decision_part(self) -> tuple[int, int, int]:
        """Start of the pending decisions (-1 without them), their end, and the end of the section."""
        self.require_one_part()
        start, end = self.section("Gaps & Actions")
        if start < 0:
            raise ValueError("本文に Gaps & Actions の区分がありません。先に見出しを足してください")
        heads = [i for i, (level, _) in self.headings.items() if start < i < end and level == 3]
        ours = [i for i in heads if self.headings[i][1] in DECISION_HEADINGS]
        if len(ours) > 1:
            raise ValueError("判断待ちの小見出しが複数あります")
        if not ours:
            return -1, end, end
        return ours[0], next((i for i in heads if i > ours[0]), end), end

    def add_decision(self, rows: list[str], words: Wording, newline: str) -> str:
        self.require_closed()
        start, stop, end = self.decision_part()
        at = end if start < 0 else stop
        while not self.lines[at - 1].strip():
            at -= 1
        added = list(rows)
        if start < 0:
            added = ["", f"### {words.decisions}", "", *added]
        elif at == start + 1:
            added = ["", *added]
        before, after = "".join(self.lines[:at]), "".join(self.lines[at:])
        if not before.endswith("\n"):
            before += newline
            return before + newline.join(added)
        if after and self.lines[at].strip():
            added.append("")
        return before + newline.join(added) + newline + after

    def remove_decision(self, item: Item) -> str:
        """The body without the item and what is nested in it, and without a heading left empty."""
        self.require_closed()
        start, stop, _ = self.decision_part()
        inside = indent(self.lines[item.line]) + 2  # where the content of "- " starts
        at = item.line + 1
        while at < stop and at not in self.headings:
            line = self.lines[at]
            # A line that goes on with the paragraph above it belongs to the item at any depth.
            goes_on = at - 1 in self.visible and not RULE.match(self.visible[at - 1]) and not (
                LIST_ITEM.match(line) or RULE.match(line.rstrip("\r\n")) or FENCE.match(line)
                or line.lstrip().startswith((">", "<!--"))
            )
            if line.strip() and indent(line) < inside and not goes_on:
                break
            at += 1
        while not self.lines[at - 1].strip():
            at -= 1
        first = item.line
        rest = self.lines[start + 1 : first] + self.lines[at:stop]
        if not any(line.strip() for line in rest):
            first, at = start, stop
            while at == len(self.lines) and first and not self.lines[first - 1].strip():
                first -= 1
        elif not self.lines[first - 1].strip() and at < len(self.lines) and not self.lines[at].strip():
            at += 1
        return "".join(self.lines[:first] + self.lines[at:])

    def show(self, limit: int) -> dict:
        items = self.items()
        records = []
        start, end = self.section("Log")
        day = None
        if start >= 0 and limit:
            for i in range(start + 1, end):
                if i in self.headings and self.headings[i][0] == 3:
                    label = self.headings[i][1]
                    day = label if DATE.fullmatch(label) else None
                line = self.visible.get(i, "")
                if re.match(r"^ {0,3}[-*+] +", line):
                    records.append({"date": day, "line": line})
            records.sort(key=lambda row: row["date"] or "")
        return {
            "decisions": {
                "unchecked": [i.text for i in items if i.decision and not i.checked],
                "checked": [i.text for i in items if i.decision and i.checked],
            },
            "tasks": [i.text for i in items if not i.decision and not i.checked],
            "log": records[-limit:],
            "hasProposal": self.proposal,
        }

    def append(self, day: str, record: str, newline: str, final_newline: bool) -> str:
        start, end = self.section("Log")
        self.require_closed()
        if end != len(self.lines):
            raise ValueError("Log の後に別の区分があります。末尾の Log を確認してください")

        subheads = [
            (i, title)
            for i, (level, title) in self.headings.items()
            if start >= 0 and i > start and level == 3
        ]
        dates = [(i, title) for i, title in subheads if DATE.fullmatch(title)]
        at = end
        additions = []
        same = [i for i, title in dates if title == day]
        if same:
            at = next((i for i, _ in subheads if i > same[-1]), end)
            additions = [record]
        else:
            if start < 0:
                notes, _ = self.section("Notes")
                plain = notes >= 0 and self.headings[notes][1] == "Notes"
                additions.extend(["## Log" if plain else "## 5. Log", ""])
            descending = len(dates) > 1 and dates[0][1] > dates[-1][1]
            for i, label in dates:
                if (descending and label < day) or (not descending and label > day):
                    at = i
                    break
            additions.extend([f"### {day}", "", record])

        # Insert before trailing whitespace, keeping every pre-existing line.
        while at and not self.lines[at - 1].strip():
            at -= 1
        before = "".join(self.lines[:at])
        after = "".join(self.lines[at:])
        if before and not before.endswith("\n"):
            before += newline
        if before and (not same or at == same[-1] + 1):
            before += newline
        if after and self.lines[at].strip():
            additions.append("")
        tail = newline if after or final_newline else ""
        return before + newline.join(additions) + tail + after
