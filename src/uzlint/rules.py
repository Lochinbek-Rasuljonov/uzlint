"""The rules. Everything here works on one string and touches no files."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterator
from dataclasses import dataclass

OKINA = "ʻ"  # ʻ, part of the letters oʻ and gʻ
TUTUQ = "ʼ"  # ʼ, the tutuq belgisi, as in taʼlim

RULES = {
    "UZ001": "oʻ and gʻ are written with ʻ (U+02BB)",
    "UZ002": "the tutuq belgisi is written with ʼ (U+02BC)",
    "UZ003": "a word mixes Latin and Cyrillic letters that look alike",
}

# Everything people type: ' ` ´ ‘ ’ ‛ ′ ʹ ʽ ʾ ʿ ＇, and the right two in each other's place.
MARKS = "'`´‘’‛′ʹʻʼʽʾʿ＇"
LETTER = r"[^\W\d_]"
# The marks ʹ ʻ ʼ ʽ ʾ ʿ are letters for Unicode, so they are taken out of LETTER by hand.
PLAIN = rf"(?![{MARKS}]){LETTER}"
# The n of an escaped \\n is not part of the word after it.
WORD = re.compile(rf"(?<!\\)(?:{PLAIN})+(?:[{MARKS}](?:{PLAIN})+)*")
MARK = re.compile(f"[{MARKS}]")
# `code`: the closing backtick may be followed by an ending, as in `SELECT`ni.
CODE = re.compile(rf"(?<!{LETTER})`[^`\n]*`")
IGNORE = re.compile(r"uzlint:\s*ignore\b")

# Cyrillic letters and the Latin ones that look the same.
CYRILLIC = "АВЕКМНОРСТХаеорсхуіјѕһ"
LATIN = "ABEKMHOPCTXaeopcxyijsh"
TO_LATIN = dict(zip(CYRILLIC, LATIN, strict=True))
# і ј ѕ һ aren't in the Uzbek Cyrillic alphabet, so nothing is corrected to them.
TO_CYRILLIC = {latin: cyrillic for cyrillic, latin in TO_LATIN.items() if cyrillic not in "іјѕһ"}

ENGLISH_CONTRACTION = re.compile(
    r"(?:\w+n.t|\w+.s|i.m|(?:i|you|he|she|it|we|they|that|there|who|what).(?:d|ll|re|ve)|o.clock)",
    re.IGNORECASE,
)
CASE_ENDINGS = {"ni", "ning", "ga", "da", "dan", "dagi", "cha", "lar"}
# f'...', rb'...': the start of a string in source code, not an apostrophe.
STRING_PREFIX = re.compile(r"(?:[bfrut]|br|rb|fr|rf|tr|rt)", re.IGNORECASE)


@dataclass(frozen=True)
class Problem:
    line: int  # from 1
    column: int  # from 1, in characters
    rule: str
    word: str
    fixed: str

    @property
    def message(self) -> str:
        return f"{self.word} → {self.fixed}: {RULES[self.rule]}"


def check(text: str, *, ignore: Collection[str] = ()) -> list[Problem]:
    """Every problem in ``text``, in order."""
    problems = []
    line, line_start = 1, 0
    for start, word, fixes in _words(text, ignore):
        line += text.count("\n", line_start, start)
        line_start = text.rfind("\n", 0, start) + 1
        problems += [
            Problem(line, start - line_start + 1, rule, word, fixed) for rule, fixed in fixes
        ]
    return problems


def fix(text: str, *, ignore: Collection[str] = ()) -> str:
    """``text`` with every problem fixed. Nothing else in it changes."""
    parts = []
    end = 0
    for start, word, fixes in _words(text, ignore):
        parts += [text[end:start], fixes[-1][1]]
        end = start + len(word)
    return "".join([*parts, text[end:]])


def _words(text: str, ignore: Collection[str]) -> Iterator[tuple[int, str, list[tuple[str, str]]]]:
    """Yield each wrong word with its fixes: ``(rule, word after this and the earlier fixes)``."""
    offset = 0
    for line in text.splitlines(keepends=True):
        if _may_have_problems(line):
            masked = CODE.sub(lambda code: code[0][:-1] + " ", line)
            for match in WORD.finditer(masked):
                word = match[0]
                fixes = []
                fixed = word
                for rule, apply in (("UZ003", _alphabet), ("UZ001", _okina), ("UZ002", _tutuq)):
                    if rule not in ignore and (new := apply(fixed)) != fixed:
                        fixes.append((rule, new))
                        fixed = new
                if fixes:
                    yield offset + match.start(), word, fixes
        offset += len(line)


def _may_have_problems(line: str) -> bool:
    if line.isascii() and "'" not in line and "`" not in line:
        return False  # most lines of most files; this only saves time
    return IGNORE.search(line) is None


def _okina(word: str) -> str:
    return _replace_marks(word, OKINA)


def _tutuq(word: str) -> str:
    return _replace_marks(word, TUTUQ)


def _replace_marks(word: str, wanted: str) -> str:
    """Put ``wanted`` at every place where it belongs, and leave the other marks alone."""
    if _is_foreign(word):
        return word

    def replace(match: re.Match[str]) -> str:
        right = _right_mark(word[: match.start()], match[0], word[match.end() :])
        return wanted if right == wanted else match[0]

    return MARK.sub(replace, word)


def _right_mark(before: str, mark: str, after: str) -> str:
    if before[-1] not in "OoGg":
        return TUTUQ
    # PROʼni, Samsungʼda: a foreign word that happens to end in o or g, then a case ending
    if after in CASE_ENDINGS and (
        (len(before) > 1 and before.isupper())
        or before.lower().endswith("ng")
        or (mark == TUTUQ and len(before) > 3)
    ):
        return TUTUQ
    return OKINA


def _is_foreign(word: str) -> bool:
    """An English contraction, a name like O'Reilly, or the start of a string in code."""
    if ENGLISH_CONTRACTION.fullmatch(word):
        return True
    head, *tail = MARK.split(word)
    if not tail:
        return False
    return (
        (head in {"O", "D"} and tail[0][:1].isupper() and not word.isupper())
        or STRING_PREFIX.fullmatch(head) is not None
        or any("\u0400" <= letter <= "\u04ff" for letter in word)
    )


def _alphabet(word: str) -> str:
    cyrillic = [letter for letter in word if "\u0400" <= letter <= "\u04ff"]
    latin = [letter for letter in word if letter.isascii() and letter.isalpha()]
    if not cyrillic or not latin:
        return word
    if re.match(r"[A-Z]{2,}[^A-Za-z]+$", word):
        return word  # a Latin abbreviation with a Cyrillic ending, as in PDFни
    to_latin = all(letter in TO_LATIN for letter in cyrillic)
    to_cyrillic = all(letter in TO_CYRILLIC for letter in latin)
    if to_latin and (not to_cyrillic or len(latin) >= len(cyrillic)):
        return "".join(TO_LATIN.get(letter, letter) for letter in word)
    if to_cyrillic:
        return "".join(TO_CYRILLIC.get(letter, letter) for letter in word)
    return word  # two words run together, as in Pythonда; there is nothing to correct
