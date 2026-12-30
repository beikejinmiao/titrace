import unittest
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd
import tldextract

from tools import compare_lists


class CompareListsTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.white = self.root / 'whitelist/whitelist.20260101.csv'
        self.black = self.root / 'blocklist/blocklist.20260102.csv'
        self.white.parent.mkdir()
        self.black.parent.mkdir()
        self.out = self.root / 'review'
        offline = partial(tldextract.TLDExtract, suffix_list_urls=(), cache_dir=None)
        self.enterContext(patch('tools.compare_lists.tldextract.TLDExtract', offline))
        self.enterContext(patch.object(compare_lists, 'RESOURCES', self.root))
        (self.root / 'ddns.txt').write_text('DDNS.NET. # platform\n', encoding='utf-8-sig')
        pd.DataFrame([
            ('example.co.uk', 'alexa,icp', 'nodeseek,umbrella'),
            ('other.org', 'ad_gfw', 'firebog'),
        ], columns=compare_lists.WHITE_FIELDS).to_csv(self.white, index=False)

    def test_latest_and_grouped_matching(self):
        self.white.with_name('whitelist.20251231.csv').write_text('old', encoding='utf-8')
        pd.DataFrame([
            ('Sub.EXAMPLE.co.uk.', 'phish', 'phishdestroy'),
            ('dev.example.co.uk', 'apt,phish', '001,phishdestroy'),
            ('unrelated.co.uk', 'generic', ''),
            ('co.uk', 'generic', ''),
            ('192.0.2.15', 'generic', ''),
        ], columns=compare_lists.BLOCK_FIELDS).to_csv(self.black, index=False)
        inputs = (self.white.read_bytes(), self.black.read_bytes())
        compare_lists.main(['--output-dir', str(self.out)])
        summary = pd.read_csv(self.out / 'overlap.csv', keep_default_na=False)
        self.assertEqual(summary.values.tolist(), [
            ['example.co.uk', 'alexa,icp', 'nodeseek,umbrella', 2, 'apt,phish', '001,phishdestroy', False],
        ])
        details = pd.read_csv(self.out / 'overlap.details.csv', keep_default_na=False)
        self.assertCountEqual(details['block_ioc'], ['Sub.EXAMPLE.co.uk.', 'dev.example.co.uk'])
        self.assertEqual(inputs, (self.white.read_bytes(), self.black.read_bytes()))

    def test_match_ddns_users_independently(self):
        pd.DataFrame([
            ('company.ddns.net', 'alexa', 'umbrella'),
            ('ddns.net', 'icp', 'nodeseek'),
            ('ed.cc', 'alexa', 'tranco'),
        ], columns=compare_lists.WHITE_FIELDS).to_csv(self.white, index=False)
        pd.DataFrame([
            ('www.company.ddns.net', 'phish', 'phishdestroy'),
            ('other.ddns.net', 'generic', ''),
            ('ddns.net', 'generic', ''),
            ('xyz.ed.cc', 'generic', ''),
        ], columns=compare_lists.BLOCK_FIELDS).to_csv(self.black, index=False)
        report, details = compare_lists.compare(self.white, self.black, self.out)
        self.assertEqual(pd.read_csv(report).ioc.tolist(), ['company.ddns.net', 'ed.cc'])
        self.assertEqual(pd.read_csv(details).block_ioc.tolist(), ['www.company.ddns.net', 'xyz.ed.cc'])

    def test_deduplicate_across_hosts_only_in_summary(self):
        pd.DataFrame([
            ('www.other.org', 'generic', 'Miner, miner,Pripyat'),
            ('cdn.other.org', 'miner', 'pripyat'),
        ], columns=compare_lists.BLOCK_FIELDS).to_csv(self.black, index=False)
        report, details = compare_lists.compare(self.white, self.black, self.out)
        row = pd.read_csv(report).iloc[0]
        self.assertEqual(row.block_category, 'generic,miner')
        self.assertEqual(row.block_organization, 'pripyat')
        self.assertCountEqual(pd.read_csv(details).block_organization, ['Miner, miner,Pripyat', 'pripyat'])

    def test_root_match(self):
        pd.DataFrame([('OTHER.ORG.', 'generic', '')], columns=compare_lists.BLOCK_FIELDS).to_csv(
            self.black, index=False)
        report, _ = compare_lists.compare(self.white, self.black, self.out)
        self.assertEqual(pd.read_csv(report)['block_root_match'].tolist(), [True])

    def test_no_matches_still_has_headers(self):
        pd.DataFrame([('different.net', 'phish', 'phishdestroy')],
                     columns=compare_lists.BLOCK_FIELDS).to_csv(self.black, index=False)
        summary, detail = compare_lists.compare(self.white, self.black, self.out)
        for path in (summary, detail):
            frame = pd.read_csv(path)
            self.assertIn('ioc', frame.columns)
            self.assertTrue(frame.empty)
