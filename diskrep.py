#!/usr/bin/env python3
'''Summarize disk usage for immediate children of a directory.'''
from __future__ import annotations

import argparse
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_TOP = 15
DEFAULT_MIN_MB = 0.0
MB = 1024 * 1024


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog='diskrep',
        description='Report disk usage for immediate children of a directory.',
    )
    parser.add_argument('root', type=Path, help='directory to inspect')
    parser.add_argument(
        '--top',
        type=int,
        default=DEFAULT_TOP,
        help='maximum entries to print (default: %(default)s)',
    )
    parser.add_argument(
        '--min-mb',
        type=float,
        default=DEFAULT_MIN_MB,
        help='minimum size in MiB (default: %(default)s)',
    )
    parser.add_argument('--json', action='store_true', help='emit JSON instead of a table')
    parser.add_argument('--db', type=Path, help='store the report in a SQLite database')
    return parser.parse_args(argv)


def human_bytes(size: int) -> str:
    units = ('B', 'KiB', 'MiB', 'GiB', 'TiB')
    value = float(size)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == 'B':
                return f'{int(value)} B'
            return f'{value:.1f} {unit}'
        value /= 1024.0
    return f'{int(size)} B'


def _walk_size(path: Path) -> tuple[int, int, int, int]:
    '''Return total bytes, files, directories and unreadable entries.'''
    total = 0
    files = 0
    dirs = 0
    errors = 0
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            dirs += 1
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            files += 1
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        errors += 1
        except OSError:
            errors += 1
    return total, files, dirs, errors


def summarize(root: Path, min_bytes: int = 0, top: int | None = None) -> dict[str, Any]:
    root = root.expanduser()
    if not root.is_dir():
        raise NotADirectoryError(f'not a directory: {root}')
    entries = []
    for child in sorted(root.iterdir(), key=lambda p: p.name):
        try:
            if child.is_symlink():
                continue
            if child.is_dir():
                size, files, dirs, errors = _walk_size(child)
                kind = 'directory'
            elif child.is_file():
                size = child.stat().st_size
                files = 1
                dirs = 0
                errors = 0
                kind = 'file'
            else:
                continue
        except OSError:
            continue
        if size < min_bytes:
            continue
        entries.append({
            'name': child.name,
            'path': str(child),
            'kind': kind,
            'bytes': size,
            'human': human_bytes(size),
            'files': files,
            'directories': dirs,
            'errors': errors,
        })
    entries.sort(key=lambda item: (-item['bytes'], item['name']))
    total_bytes = sum(item['bytes'] for item in entries)
    total_files = sum(item['files'] for item in entries)
    total_errors = sum(item['errors'] for item in entries)
    if top is not None and top >= 0:
        entries = entries[:top]
    return {
        'root': str(root.resolve()),
        'threshold_bytes': min_bytes,
        'total_bytes': total_bytes,
        'total_human': human_bytes(total_bytes),
        'total_files': total_files,
        'total_errors': total_errors,
        'entries': entries,
    }


def save_report(db_path: Path, report: dict[str, Any]) -> None:
    db_path = db_path.expanduser()
    if db_path.parent and not db_path.parent.exists():
        db_path.parent.mkdir(parents=True, exist_ok=True)
    created = datetime.now(timezone.utc).isoformat(timespec='seconds')
    payload = json.dumps(report, sort_keys=True)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            'CREATE TABLE IF NOT EXISTS reports ('
            'id INTEGER PRIMARY KEY AUTOINCREMENT, '
            'root TEXT NOT NULL, '
            'created_at TEXT NOT NULL, '
            'payload TEXT NOT NULL)'
        )
        connection.execute(
            'INSERT INTO reports(root, created_at, payload) VALUES (?, ?, ?)',
            (report['root'], created, payload),
        )


def format_table(report: dict[str, Any]) -> str:
    entries = report['entries']
    if not entries:
        return 'No entries matched the threshold.'
    name_width = max(len('NAME'), *(len(item['name']) for item in entries))
    size_width = max(len('SIZE'), *(len(item['human']) for item in entries))
    header_name = 'NAME'
    header_size = 'SIZE'
    lines = [f'{header_name.ljust(name_width)}  {header_size.rjust(size_width)}  FILES  DIRS  ERRORS']
    for item in entries:
        name = item['name']
        human = item['human']
        files = item['files']
        dirs = item['directories']
        errors = item['errors']
        lines.append(
            f'{name.ljust(name_width)}  {human.rjust(size_width)}  '
            f'{files:>5}  {dirs:>4}  {errors:>6}'
        )
    total_human = report['total_human']
    total_files = report['total_files']
    lines.append('')
    lines.append(f'Total: {total_human} across {total_files} files')
    return chr(10).join(lines)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.top < 0:
        print('error: --top must be zero or greater')
        return 2
    if args.min_mb < 0:
        print('error: --min-mb must be zero or greater')
        return 2
    min_bytes = int(args.min_mb * MB)
    try:
        report = summarize(args.root, min_bytes=min_bytes, top=args.top)
    except OSError as exc:
        print(f'error: {exc}')
        return 2
    if args.db is not None:
        save_report(args.db, report)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(format_table(report))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
