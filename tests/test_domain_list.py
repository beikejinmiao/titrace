import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from utils.domain_list import ddns_suffixes, is_dynamic_domain


class DynamicDomainTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'ddns.txt'
        self.enterContext(patch('utils.domain_list.DDNS_PATH', self.path))
        ddns_suffixes.cache_clear()
        self.addCleanup(ddns_suffixes.cache_clear)

    def test_match_only_listed_names(self):
        self.path.write_text(
            '# platforms\n.DDNS.NET. # comment\nddns.net\npages.example.org\n例子.中国\n',
            encoding='utf-8-sig')
        self.assertEqual(ddns_suffixes(), {'ddns.net', 'pages.example.org', 'xn--fsqu00a.xn--fiqs8s'})
        for name in ('DDNS.NET.', 'pages.example.org', '例子.中国', 'xn--fsqu00a.xn--fiqs8s'):
            self.assertTrue(is_dynamic_domain(name), name)
        for name in ('company.ddns.net', 'myddns.net', 'example.org', 'a.pages.example.org'):
            self.assertFalse(is_dynamic_domain(name), name)

    def test_invalid_suffix(self):
        self.path.write_text('*.example.org\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            ddns_suffixes()
