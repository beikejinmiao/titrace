import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from utils.domain_list import canonical_host, ddns_suffixes, is_dynamic_domain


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

    def test_encoded_symbol_platform_does_not_relax_ioc_validation(self):
        self.path.write_text('XN--238H.TO.\nxn--238h.to\n', encoding='utf-8')
        self.assertEqual(ddns_suffixes(), {'xn--238h.to'})
        self.assertTrue(is_dynamic_domain('xn--238h.to'))
        self.assertFalse(is_dynamic_domain('sub.xn--238h.to'))
        self.assertIsNone(canonical_host('xn--238h.to'))

    def test_invalid_suffix(self):
        for suffix in ('*.example.org', 'xn--a.org'):
            self.path.write_text(suffix, encoding='utf-8')
            with self.assertRaises(ValueError):
                ddns_suffixes()
