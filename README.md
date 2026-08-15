# diskrep-cli

Disk usage reporter for the immediate children of a directory. It walks each top-level entry without following symlinks, totals file sizes, applies a MiB threshold, and prints the largest entries.

```
python diskrep.py /var --top 15 --min-mb 100
```

Use `--json` for machine-readable output and `--db reports.sqlite` to store a snapshot in SQLite. Tests:

```
python -m unittest discover -s tests
```
