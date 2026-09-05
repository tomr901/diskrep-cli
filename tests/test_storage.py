import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from diskrep import save_report, summarize


class StorageTest(unittest.TestCase):
    def test_save_report_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / 'data'
            data.mkdir()
            (data / 'file.bin').write_bytes(b'z' * 256)
            report = summarize(root)
            db = root / 'reports.sqlite'
            save_report(db, report)
            with sqlite3.connect(db) as connection:
                row = connection.execute('SELECT root, payload FROM reports').fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row[0], report['root'])
            stored = json.loads(row[1])
            self.assertEqual(stored['total_bytes'], 256)
            self.assertEqual(stored['entries'][0]['name'], 'data')


if __name__ == '__main__':
    unittest.main()
