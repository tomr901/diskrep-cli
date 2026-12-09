import tempfile
import unittest
from pathlib import Path

from diskrep import summarize


class ThresholdEdgeTest(unittest.TestCase):
    def test_equal_threshold_is_included(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'exact').mkdir()
            (root / 'exact' / 'file.bin').write_bytes(b'a' * 100)
            report = summarize(root, min_bytes=100)
            self.assertEqual([e['name'] for e in report['entries']], ['exact'])

    def test_top_zero_returns_empty_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            (root / 'data' / 'file.bin').write_bytes(b'b' * 100)
            report = summarize(root, top=0)
            self.assertEqual(report['entries'], [])
            self.assertEqual(report['total_bytes'], 100)


if __name__ == '__main__':
    unittest.main()
