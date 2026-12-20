"""The Markdown subset used for Action sections, tasks and dated records."""

import re

HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
# Any indentation: a fence nested in a list item hides its lines too.
FENCE = re.compile(r"^\s*(\x60{3,}|~{3,})")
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


class Body:
    def __init__(self, text: str):
        self.lines = text.splitlines(keepends=True)
        self.headings = {}
        self.visible = {}
        self.proposal = False
        fence = None  # (marker character, marker length, indentation of the opening fence)
        comment = False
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
        self.unclosed = fence is not None or comment

    def section(self, name: str) -> tuple[int, int]:
        start, end = -1, len(self.lines)
        for i, (level, title) in self.headings.items():
            if level <= 2 and start >= 0 and end == len(self.lines):
                end = i
            if level == 2 and re.sub(r"^\d+\.\s+", "", title) == name:
                start, end = i, len(self.lines)
        return start, end

    def show(self, limit: int) -> dict:
        pending, checked, work = [], [], []
        start, end = self.section("Gaps & Actions")
        decision = False
        if start >= 0:
            for i in range(start + 1, end):
                if i in self.headings and self.headings[i][0] == 3:
                    decision = self.headings[i][1] == "判断待ち"
                if task := TASK.match(self.visible.get(i, "")):
                    item = task[2].strip()
                    if item and decision:
                        (pending if task[1] == " " else checked).append(item)
                    elif item and task[1] == " ":
                        work.append(item)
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
            "decisions": {"unchecked": pending, "checked": checked},
            "tasks": work,
            "log": records[-limit:],
            "hasProposal": self.proposal,
        }

    def append(self, day: str, record: str, newline: str, final_newline: bool) -> str:
        start, end = self.section("Log")
        if self.unclosed:
            raise ValueError("閉じていないコードブロックかHTMLコメントがあります")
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
