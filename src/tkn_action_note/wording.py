"""The text this tool writes into a note, in Japanese or English.

The kinds of records, the section headings and the frontmatter are the same in both. A note keeps
one language: a record is written like the records the note already has.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Wording:
    code: str
    basis: str  # between the conclusion and the basis of a record
    stop: str  # the full stop that `basis` already holds
    decisions: str  # the heading of the pending decisions
    advice: str
    details: str
    unset: str
    change: str
    changes: str
    joiner: str
    checked: str

    def pending(self, count: int, first: str) -> str:
        if self.code == "ja":
            return f"判断待ち{count}件：{first}"
        return f"{count} decision{'' if count == 1 else 's'} pending: {first}"


JA = Wording(
    code="ja", basis="。根拠: ", stop="。", decisions="判断待ち",
    advice="推奨：{recommend}。理由：{reason}", details="詳細：{details}",
    unset="未設定", change="{key} を「{old}」から「{new}」へ",
    changes="Frontmatterの {changes}変更した", joiner="、",
    checked="`Gaps & Actions` の「{item}」にチェックを付けた",
)
EN = Wording(
    code="en", basis=". Basis: ", stop=".", decisions="Pending decisions",
    advice="Recommendation: {recommend}. Reason: {reason}", details="Details: {details}",
    unset="not set", change='{key} from "{old}" to "{new}"',
    changes="Changed in the frontmatter: {changes}", joiner=", ",
    checked='Checked "{item}" in `Gaps & Actions`',
)
WORDINGS = {"ja": JA, "en": EN}
DECISION_HEADINGS = {words.decisions for words in WORDINGS.values()}
RECORD = re.compile(
    r"^- (?P<kind>DECIDED|DONE|CHECKED) \((?P<actor>.+?)\): (?P<text>.+?)"
    r"(?P<basis>。根拠: |\. Basis: )(?P<source>.+)$"
)


def wording(language: str | None) -> Wording:
    """Japanese when no language is set; English for every language that has no wording here."""
    if language is None:
        return JA
    return WORDINGS.get(language.partition("-")[0].lower(), EN)


def wording_of_record(line: str) -> Wording | None:
    match = RECORD.match(line)
    return next((w for w in WORDINGS.values() if match and w.basis == match["basis"]), None)
