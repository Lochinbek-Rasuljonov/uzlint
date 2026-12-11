import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from uzlint import check, fix
from uzlint.rules import MARKS


@pytest.mark.parametrize("mark", MARKS)
def test_every_mark_people_type(mark):
    assert fix(f"o{mark}zbek G{mark}ayrat ta{mark}lim") == "oʻzbek Gʻayrat taʼlim"


@pytest.mark.parametrize(
    ("wrong", "right"),
    [
        ("O'ZBEKISTON TA'LIMI", "OʻZBEKISTON TAʼLIMI"),
        ("to'g'ri", "toʻgʻri"),
        ("mutaʻassib sunʻiy", "mutaʼassib sunʼiy"),  # the right character in the wrong place
        ("moʼjiza", "moʻjiza"),
        ("Is'hoq", "Isʼhoq"),
        ("bog'da tog'ni", "bogʻda togʻni"),
        ("TOG'DA", "TOGʻDA"),
        ("go`zal `kod` o`yin", "goʻzal `kod` oʻyin"),
        (r"\nO'zbek", r"\nOʻzbek"),
        # A case ending after a foreign word takes the tutuq
        ("Telegram'da", "Telegramʼda"),
        ("PRO'ni", "PROʼni"),
        ("Samsung'da", "Samsungʼda"),
    ],
)
def test_marks(wrong, right):
    assert fix(wrong) == right
    assert fix(right) == right


@pytest.mark.parametrize(
    "text",
    [
        "oʻzbekcha taʼlim, bir-biri",
        "videoʼni",
        # English
        "I don't know, it's fine, we'll see. I'm here, they've left at 5 o'clock",
        "the teacher's book",
        "O'Reilly D'Artagnan",
        # Quotes, not apostrophes
        "'salom' ‘olma’ `kod` o' 'til",
        "print(f'salom', rb'abc')",
        r'"\n`Ism"',
        "`SELECT`ni va `WHERE id`siz",
        # Cyrillic and abbreviations with an ending
        "мактаб PDFни MBAни Pythonда",
        "Ta’lim  # uzlint: ignore",
    ],
)
def test_leaves_alone(text):
    assert check(text) == []
    assert fix(text) == text


@pytest.mark.parametrize(
    ("wrong", "right"),
    [
        ("sаlom", "salom"),  # а is Cyrillic
        ("СHIZMACHILIK", "CHIZMACHILIK"),
        ("мaктаб", "мактаб"),
        ("cалом", "салом"),  # c is Latin
    ],
)
def test_mixed_alphabets(wrong, right):
    (problem,) = check(wrong)
    assert (problem.rule, problem.fixed) == ("UZ003", right)
    assert fix(wrong) == right


def test_one_word_can_break_every_rule():
    word = "mа'lumo'g'li"
    assert [problem.rule for problem in check(word)] == ["UZ003", "UZ001", "UZ002"]
    assert fix(word) == "maʼlumoʻgʻli"


def test_positions():
    problems = check("yaxshi\n  so'z va\r\nma'no\n")
    assert [(p.line, p.column, p.word, p.fixed) for p in problems] == [
        (2, 3, "so'z", "soʻz"),
        (3, 1, "ma'no", "maʼno"),
    ]
    assert problems[0].message == "so'z → soʻz: oʻ and gʻ are written with ʻ (U+02BB)"


def test_ignored_rules():
    assert fix("so'z ma'no", ignore=["UZ002"]) == "soʻz ma'no"
    assert [p.rule for p in check("so'z ma'no", ignore=["UZ001"])] == ["UZ002"]


uzbek_like = st.text(alphabet=f"abgonlzOGNA {MARKS}\n\r авсон", max_size=40)


@given(uzbek_like)
@example("o''g")
def test_a_fixed_text_has_no_problems_left(text):
    assert check(fix(text)) == []


@given(uzbek_like)
def test_only_marks_and_lookalikes_change(text):
    fixed = fix(text)
    assert len(fixed) == len(text)
    assert all(
        old == new or old in MARKS or (old.isalpha() and new.isalpha())
        for old, new in zip(text, fixed, strict=True)
    )
    assert (fixed == text) == (check(text) == [])
