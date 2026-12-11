from __future__ import annotations

import argparse
import sys
from collections.abc import Iterator, Sequence
from importlib.metadata import version
from pathlib import Path

from .rules import RULES, check, fix

# What a directory is searched for. A file named on the command line is always checked.
SUFFIXES = (".txt", ".md", ".html", ".json", ".yml", ".yaml", ".po", ".ftl", ".srt", ".vtt")
SKIPPED_DIRECTORIES = {"node_modules", "venv", "dist", "build", "__pycache__"}


def main(argv: Sequence[str] | None = None) -> int:
    """Return 0 if the text is clean, 1 if there are problems, 2 if a file can't be read."""
    args = _parser().parse_args(argv)
    if args.paths == ["-"]:
        return _stdin(args.fix, args.ignore)

    found = fixed = 0
    unreadable = False
    for path in _files(args.paths, tuple(args.ext or SUFFIXES)):
        try:
            # Bytes, so the line endings of the file survive
            text = path.read_bytes().decode()
        except (OSError, UnicodeDecodeError) as error:
            print(f"{path}: {error}", file=sys.stderr)
            unreadable = True
            continue
        problems = check(text, ignore=args.ignore)
        if args.fix and problems:
            path.write_bytes(fix(text, ignore=args.ignore).encode())
            fixed += len(problems)
            print(f"{path}: fixed {len(problems)}")
            continue
        found += len(problems)
        for problem in problems:
            where = f"{path}:{problem.line}:{problem.column}"
            if args.format == "github":
                print(
                    f"::error file={path},line={problem.line},col={problem.column},"
                    f"title={problem.rule}::{problem.message}"
                )
            else:
                print(f"{where}: {problem.rule} {problem.message}")

    if found:
        print(f"Found {found}. Run with --fix to fix.", file=sys.stderr)
    if unreadable:
        return 2
    return 1 if found or fixed else 0


def _stdin(fixing: bool, ignore: Sequence[str]) -> int:
    text = sys.stdin.read()
    if fixing:
        sys.stdout.write(fix(text, ignore=ignore))
        return 0
    problems = check(text, ignore=ignore)
    for problem in problems:
        print(f"-:{problem.line}:{problem.column}: {problem.rule} {problem.message}")
    return 1 if problems else 0


def _files(paths: Sequence[str], suffixes: tuple[str, ...]) -> Iterator[Path]:
    for path in map(Path, paths):
        if not path.is_dir():
            yield path
            continue
        for file in sorted(path.rglob("*")):
            folders = file.relative_to(path).parts[:-1]
            hidden = any(name.startswith(".") or name in SKIPPED_DIRECTORIES for name in folders)
            if not hidden and file.suffix in suffixes and file.is_file():
                yield file


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uzlint",
        description="Find and fix wrong apostrophes and mixed alphabets in Uzbek text.",
        epilog="Rules: " + "; ".join(f"{rule}: {text}" for rule, text in RULES.items()),
    )
    parser.add_argument("paths", nargs="+", metavar="path", help="files, directories, or - (stdin)")
    parser.add_argument("--fix", action="store_true", help="correct the files in place")
    parser.add_argument(
        "--ignore", action="append", default=[], choices=RULES, help="turn a rule off; repeatable"
    )
    parser.add_argument(
        "--ext", action="append", metavar=".EXT", help="search directories for these instead"
    )
    parser.add_argument("--format", choices=("text", "github"), default="text")
    parser.add_argument("--version", action="version", version=f"uzlint {version('uzlint')}")
    return parser
