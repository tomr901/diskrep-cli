import tempfile
import unittest
from pathlib import Path

from diskrep import format_table, human_bytes, parse_args, summarize


class HumanBytesTest(unittest.TestCase):
    def test_bytes(self):
        self.assertEqual(human_bytes(0), '0 B')
        self.assertEqual(human_bytes(1024), '1.0 KiB')
        self.assertEqual(human_bytes(1536), '1.5 KiB')
        self.assertEqual(human_bytes(1024 * 1024), '1.0 MiB')


class ParseArgsTest(unittest.TestCase):
    def test_defaults(self):
        args = parse_args(['/tmp'])
        self.assertEqual(args.root, Path('/tmp'))
        self.assertEqual(args.top, 15)
        self.assertEqual(args.min_mb, 0.0)

    def test_options(self):
        args = parse_args(['/var', '--top', '3', '--min-mb', '100', '--json'])
        self.assertEqual(args.top, 3)
        self.assertEqual(args.min_mb, 100.0)
        self.assertTrue(args.json)


class SummarizeTest(unittest.TestCase):
    def make_tree(self, root: Path) -> None:
        (root / 'alpha').mkdir()
        (root / 'alpha' / 'one.bin').write_bytes(b'a' * 2048)
        (root / 'beta').mkdir()
        (root / 'beta' / 'two.bin').write_bytes(b'b' * 1024)
        (root / 'tiny').mkdir()
        (root / 'tiny' / 'x.bin').write_bytes(b'x')
        (root / 'single.bin').write_bytes(b's' * 512)

    def test_summarize_sorts_and_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_tree(root)
            report = summarize(root)
            names = [entry['name'] for entry in report['entries']]
            self.assertEqual(names, ['alpha', 'beta', 'single.bin', 'tiny'])
            self.assertEqual(report['total_bytes'], 2048 + 1024 + 512 + 1)
            self.assertEqual(report['total_files'], 4)
            self.assertEqual(report['entries'][0]['kind'], 'directory')
            self.assertEqual(report['entries'][2]['kind'], 'file')

    def test_threshold_and_top(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_tree(root)
            filtered = summarize(root, min_bytes=1500)
            self.assertEqual([e['name'] for e in filtered['entries']], ['alpha'])
            limited = summarize(root, top=2)
            self.assertEqual([e['name'] for e in limited['entries']], ['alpha', 'beta'])

    def test_missing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(NotADirectoryError):
                summarize(Path(tmp) / 'missing')

    def test_format_table_contains_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_tree(root)
            table = format_table(summarize(root, top=2))
            self.assertIn('Total:', table)
            self.assertIn('alpha', table)
            self.assertIn('4 files', table)


if __name__ == '__main__':
    unittest.main()
