import io
import json
import os
import subprocess
import sys

import pytest

from uzlint.cli import main


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_reports_problems(folder, capsys):
    (folder / "uz.json").write_text('{\n  "a": "ta\'lim"\n}', encoding="utf-8")
    assert main(["uz.json"]) == 1
    out, err = capsys.readouterr()
    assert out == (
        "uz.json:2:9: UZ002 ta'lim → taʼlim: the tutuq belgisi is written with ʼ (U+02BC)\n"
    )
    assert err == "Found 1. Run with --fix to fix.\n"


def test_clean_file(folder, capsys):
    (folder / "a.md").write_text("taʼlim", encoding="utf-8")
    assert main(["a.md"]) == 0
    assert capsys.readouterr() == ("", "")


def test_fix_changes_only_the_marks(folder, capsys):
    file = folder / "a.txt"
    file.write_bytes(b"so'z\r\nma'no\n\tyaxshi")
    assert main(["--fix", "a.txt"]) == 1  # so pre-commit stops and shows the change
    assert file.read_bytes().decode() == "soʻz\r\nmaʼno\n\tyaxshi"
    assert capsys.readouterr().out == "a.txt: fixed 2\n"
    assert main(["--fix", "a.txt"]) == 0


def test_fixed_json_is_still_valid(folder):
    file = folder / "uz.json"
    file.write_text(json.dumps({"o'z": "ta'lim \"o'yin\""}), encoding="utf-8")
    main(["--fix", "uz.json"])
    assert json.loads(file.read_text(encoding="utf-8")) == {"oʻz": 'taʼlim "oʻyin"'}


def test_searches_directories(folder, capsys):
    for name in ["b.md", "in/a.txt", "x.py", ".git/c.md", "node_modules/d.md"]:
        file = folder / name
        file.parent.mkdir(exist_ok=True)
        file.write_text("so'z", encoding="utf-8")

    main(["."])
    assert [line.split(":")[0] for line in capsys.readouterr().out.splitlines()] == [
        "b.md",
        "in/a.txt",
    ]
    main([".", "--ext", ".py"])
    assert capsys.readouterr().out.startswith("x.py:1:1:")


def test_unreadable_files(folder, capsys):
    (folder / "bad.txt").write_bytes(b"\xff\xfe")
    (folder / "good.txt").write_text("so'z", encoding="utf-8")
    assert main(["missing.txt", "bad.txt", "good.txt"]) == 2
    out, err = capsys.readouterr()
    assert "missing.txt" in err
    assert "bad.txt" in err
    assert out.startswith("good.txt:1:1")


def test_ignore(folder):
    (folder / "a.txt").write_text("so'z", encoding="utf-8")
    assert main(["a.txt", "--ignore", "UZ001"]) == 0


def test_github_format(folder, capsys):
    (folder / "a.txt").write_text("so'z", encoding="utf-8")
    main(["a.txt", "--format", "github"])
    assert capsys.readouterr().out.startswith(
        "::error file=a.txt,line=1,col=1,title=UZ001::so'z → soʻz"
    )


@pytest.mark.parametrize(
    ("args", "code", "out"),
    [
        (["-"], 1, "-:1:1: UZ001 so'z → soʻz: oʻ and gʻ are written with ʻ (U+02BB)\n"),
        (["-", "--fix"], 0, "soʻz"),
        (["-", "--ignore", "UZ001"], 0, ""),
    ],
)
def test_stdin(args, code, out, monkeypatch, capsysbinary):
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(b"so'z")))
    assert main(args) == code
    assert capsysbinary.readouterr().out.decode().replace("\r\n", "\n") == out


@pytest.mark.parametrize("args", [["a.txt"], ["-"], ["-", "--fix"]])
def test_a_pipe_with_a_legacy_encoding(folder, args):
    """What a Windows console does to a pipe."""
    text = b"so'z\r\n"
    (folder / "a.txt").write_bytes(text)
    result = subprocess.run(
        [sys.executable, "-m", "uzlint", *args],
        input=text,
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
    )
    assert b"Traceback" not in result.stderr
    assert "soʻz" in result.stdout.decode()
    if "--fix" in args:
        assert result.stdout.decode() == "soʻz\r\n"


def test_output_captured_by_a_caller(folder, monkeypatch):
    """Called from Python, stdout may be any file-like object."""
    (folder / "a.txt").write_bytes(b"so'z")
    out = io.StringIO()
    monkeypatch.setattr("sys.stdout", out)
    assert main(["a.txt"]) == 1
    assert out.getvalue().startswith("a.txt:1:1: UZ001")


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out.startswith("uzlint ")
