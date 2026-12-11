# uzlint

[![ci](https://github.com/Lochinbek-Rasuljonov/uzlint/actions/workflows/ci.yml/badge.svg)](https://github.com/Lochinbek-Rasuljonov/uzlint/actions/workflows/ci.yml)

Finds and fixes wrong apostrophes and mixed alphabets in Uzbek text.

```console
$ uzlint locales/
locales/uz.json:2:13: UZ001 O'quv → Oʻquv: oʻ and gʻ are written with ʻ (U+02BB)
locales/uz.json:3:14: UZ002 Ta’lim → Taʼlim: the tutuq belgisi is written with ʼ (U+02BC)
locales/uz.json:4:13: UZ003 sаlom → salom: a word mixes Latin and Cyrillic letters that look alike
Found 3. Run with --fix to fix.
```

Uzbek has two different marks: ʻ is part of the letters oʻ and gʻ, and ʼ is the tutuq belgisi in words like taʼlim. Keyboards have neither, so people type `'`, `` ` ``, `‘` or `’`. The words look almost the same on screen, but search, sorting and comparison treat `o'quv`, `o‘quv` and `oʻquv` as three different words. A Cyrillic а inside a Latin word can't be seen at all.

## Install

```bash
pip install git+https://github.com/Lochinbek-Rasuljonov/uzlint@v0.1.0
```

It needs Python 3.10+ and has no dependencies.

## Use

```bash
uzlint README.md locales/     # report problems
uzlint --fix locales/         # correct the files
echo "ta'lim" | uzlint --fix -
```

In directories it checks `.txt`, `.md`, `.html`, `.json`, `.yml`, `.yaml`, `.po`, `.ftl`, `.srt` and `.vtt` files. Use `--ext .js --ext .jsx` to check others instead.

It exits with 0 if the text is clean, 1 if there were problems and 2 if a file couldn't be read.

### pre-commit

```yaml
repos:
  - repo: https://github.com/Lochinbek-Rasuljonov/uzlint
    rev: v0.1.0
    hooks:
      - id: uzlint
        files: ^locales/uz
```

### GitHub Actions

```yaml
- run: pipx run --spec git+https://github.com/Lochinbek-Rasuljonov/uzlint@v0.1.0 uzlint --format github locales/
```

Problems appear as annotations on the changed lines.

### Python

```python
from uzlint import check, fix

fix("O'zbekiston ta’limi")  # "Oʻzbekiston taʼlimi"
check("ma'no")[0].rule      # "UZ002"
```

## Rules

| Rule | Wrong | Right |
|---|---|---|
| `UZ001` | o'zbek, g’oya, moʼjiza | oʻzbek, gʻoya, moʻjiza |
| `UZ002` | ta'lim, sanʻat, Telegram'da | taʼlim, sanʼat, Telegramʼda |
| `UZ003` | sаlom with a Cyrillic а | salom |

Turn one off with `--ignore UZ003`. Skip a line by writing `uzlint: ignore` anywhere in it.

## What it leaves alone

- English: `don't`, `we'll`, `o'clock`, `O'Reilly`
- Quotation marks: `'salom'`, `‘olma’`
- Strings in source code: `f'salom'`
- Cyrillic endings after an abbreviation: `PDFни`

A mark is only looked at between two letters. Fixing never adds or removes a character, so line lengths, JSON and markup stay as they were.

## Limits

- It knows no dictionary. It sees that `ta'lim` has the wrong mark, but not that `talim` is missing one.
- After a foreign word that ends in o or g, the mark before a case ending is a guess. `Samsung'da` becomes `Samsungʼda`, but `video'ni` becomes `videoʻni`. Text that already has `videoʼni` is left alone.
- English possessives are recognised by their `'s`, so the rare Uzbek word that ends in ʼs is not checked.

## License

MIT
