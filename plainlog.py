#!/usr/bin/env python3
"""
plainlog — friction-free daily log CLI.

Appends a timestamped entry to today's log file. No config required.

Usage:
    plainlog "did the thing"                      # append entry to today's log
    plainlog                                      # show today's entries
    plainlog --yesterday                          # show yesterday's entries
    plainlog --week                               # show this week's entries
    plainlog --tail N                             # show last N entries across all days
    plainlog --file                               # print path to today's log file
    plainlog --date 2026-04-05                    # show entries for a specific date
    plainlog --on 2026-04-05 "note"               # append to a specific date
    plainlog --search deploy                      # search all entries for a term
    plainlog --dir ~/work-logs "custom location"  # use a custom log directory

Log files are stored at: ~/logs/YYYY-MM-DD.txt by default.
Set PLAINLOG_DIR or use --dir to override.
"""

import argparse
import os
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path


DEFAULT_LOG_DIR = Path.home() / "logs"


def get_log_dir(cli_dir: str | None = None) -> Path:
    raw_dir = cli_dir or os.environ.get("PLAINLOG_DIR")
    if raw_dir:
        return Path(raw_dir).expanduser()
    return DEFAULT_LOG_DIR


def log_path(d: date, cli_dir: str | None = None) -> Path:
    return get_log_dir(cli_dir) / f"{d.isoformat()}.txt"


def ensure_log_dir(cli_dir: str | None = None) -> None:
    get_log_dir(cli_dir).mkdir(parents=True, exist_ok=True)


@contextmanager
def locked_append_handle(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        if os.name == "posix":
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield handle
        finally:
            if os.name == "posix":
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def append_entry(text: str, d: date | None = None, cli_dir: str | None = None) -> Path:
    target_date = d or date.today()
    ensure_log_dir(cli_dir)
    path = log_path(target_date, cli_dir)
    timestamp = datetime.now().strftime("%H:%M")
    line = f"[{timestamp}] {text.strip()}\n"
    with locked_append_handle(path) as handle:
        handle.write(line)
    return path


def read_entries(d: date, cli_dir: str | None = None) -> str:
    path = log_path(d, cli_dir)
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def show_entries(d: date, cli_dir: str | None = None) -> int:
    content = read_entries(d, cli_dir)
    if not content:
        print(f"no entries for {d.isoformat()}")
        return 0
    print(f"── {d.isoformat()} ──")
    print(content)
    return 0


def show_week(cli_dir: str | None = None) -> int:
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    found_any = False
    for i in range(7):
        d = monday + timedelta(days=i)
        if d > today:
            break
        content = read_entries(d, cli_dir)
        if content:
            if found_any:
                print()
            print(f"── {d.isoformat()} ──")
            print(content)
            found_any = True
    if not found_any:
        print("no entries this week")
    return 0


def search_entries(term: str, cli_dir: str | None = None) -> int:
    log_dir = get_log_dir(cli_dir)
    if not log_dir.exists():
        print("no log files found")
        return 0
    term_lower = term.lower()
    found_any = False
    for path in sorted(log_dir.glob("*.txt")):
        day_label = path.stem
        for line in path.read_text(encoding="utf-8").splitlines():
            if term_lower in line.lower():
                found_any = True
                print(f"{day_label} {line}")
    if not found_any:
        print(f"no entries matching '{term}'")
    return 0


def show_tail(n: int, cli_dir: str | None = None) -> int:
    today = date.today()
    lines: list[str] = []
    for offset in range(90):
        d = today - timedelta(days=offset)
        content = read_entries(d, cli_dir)
        if content:
            day_lines = [f"{d.isoformat()} {line}" for line in content.splitlines()]
            lines = day_lines + lines
    if not lines:
        print("no entries found")
        return 0
    for line in lines[-n:]:
        print(line)
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="friction-free daily log CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.strip(),
    )
    parser.add_argument("text", nargs="?", help="entry text to log, or '-' to read from stdin")
    parser.add_argument("--yesterday", action="store_true", help="show yesterday's log")
    parser.add_argument("--week", action="store_true", help="show this week's entries (Mon-today)")
    parser.add_argument("--tail", metavar="N", type=int, help="show last N entries across all days")
    parser.add_argument("--date", metavar="YYYY-MM-DD", help="show log for a specific date")
    parser.add_argument("--on", metavar="YYYY-MM-DD", help="append entry to a specific date instead of today")
    parser.add_argument("--search", metavar="TERM", help="search all entries for a term (case-insensitive)")
    parser.add_argument("--file", action="store_true", help="print path to today's log file")
    parser.add_argument("--dir", dest="log_dir", metavar="PATH", help="use a custom log directory for this command")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.file:
        print(log_path(date.today(), args.log_dir))
        return 0

    if args.search:
        return search_entries(args.search, args.log_dir)

    if args.week:
        return show_week(args.log_dir)

    if args.tail is not None:
        return show_tail(args.tail, args.log_dir)

    append_date = None
    if args.on:
        try:
            append_date = date.fromisoformat(args.on)
        except ValueError:
            print(f"invalid date: {args.on} (expected YYYY-MM-DD)", file=sys.stderr)
            return 1

    if args.date:
        try:
            selected_date = date.fromisoformat(args.date)
        except ValueError:
            print(f"invalid date: {args.date} (expected YYYY-MM-DD)", file=sys.stderr)
            return 1
        return show_entries(selected_date, args.log_dir)

    if args.yesterday:
        return show_entries(date.today() - timedelta(days=1), args.log_dir)

    text = args.text
    stdin_required = text == "-"
    if stdin_required:
        text = sys.stdin.read()
    elif text is None and not sys.stdin.isatty():
        piped_text = sys.stdin.read()
        if piped_text.strip():
            text = piped_text

    if text is not None:
        text = text.strip()
        if not text:
            print("no entry text provided", file=sys.stderr)
            return 1
        path = append_entry(text, d=append_date, cli_dir=args.log_dir)
        print(f"logged → {path.name}")
        return 0

    return show_entries(date.today(), args.log_dir)


if __name__ == "__main__":
    raise SystemExit(main())
