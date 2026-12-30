import unittest
from io import StringIO

from modules.whitelist.alexa.base import load


class RankingTests(unittest.TestCase):
    def test_top_counts_data_rows_with_or_without_header(self):
        rows = '1,one.org\n2,two.org\n3,three.org\n'
        for data, names in [(rows, ('Rank', 'Domain')), ('Rank,Domain\n' + rows, None)]:
            with self.subTest(names=names):
                result = load(StringIO(data), top=2, names=names)
                self.assertEqual(result.Domain.tolist(), ['one.org', 'two.org'])
                self.assertEqual(len(load(StringIO(data), names=names)), 3)
