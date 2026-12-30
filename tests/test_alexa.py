import unittest
from io import StringIO
from unittest.mock import patch

from modules.whitelist.alexa.base import load
from modules.whitelist.alexa.feeds import domcop


class RankingTests(unittest.TestCase):
    def test_domcop_limits_ranked_rows_before_filtering(self):
        with patch.object(domcop, 'crawl', return_value=['one.org']) as crawl:
            self.assertEqual(domcop.fetch(), ['one.org'])
        crawl.assert_called_once_with(domcop.__url__, outdir='domcop', names=None, top=500_000)

    def test_top_counts_data_rows_with_or_without_header(self):
        rows = '1,one.org\n2,two.org\n3,three.org\n'
        for data, names in [(rows, ('Rank', 'Domain')), ('Rank,Domain\n' + rows, None)]:
            with self.subTest(names=names):
                result = load(StringIO(data), top=2, names=names)
                self.assertEqual(result.Domain.tolist(), ['one.org', 'two.org'])
                self.assertEqual(len(load(StringIO(data), names=names)), 3)
