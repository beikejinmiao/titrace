import base64
import json
import unittest
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd
import tldextract

from libs.web.pywget import RespFileInfo
from modules.whitelist.ad_gfw.feeds import gfwlist
from modules.whitelist.ad_gfw.main import AdGfwManager
from modules.whitelist.alexa.main import AlexaManager
from modules.whitelist.icp.main import ICPManager
from modules.whitelist.summary import save_sources, save_summary
from modules.whitelist.tihub.main import TihubManager


class WhitelistTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.day = '20261220'
        offline = partial(tldextract.TLDExtract, suffix_list_urls=(), cache_dir=None)
        self.enterContext(patch('modules.whitelist.core.tldextract.TLDExtract', offline))
        self.enterContext(patch('modules.whitelist.core.WHITE_DOWNHOME', self.root / 'downloads'))
        self.enterContext(patch('modules.whitelist.core.WHITE_RESOURCE_HOME', self.root))
        self.enterContext(patch('modules.whitelist.summary.WHITE_RESOURCE_HOME', self.root))

    def manager(self, cls):
        return cls(date=self.day)

    def test_keep_ddns_users_and_short_roots(self):
        manager = self.manager(AlexaManager)
        hosts = ['company.ddns.net', 'a.ddns.net', 'ed.cc', 'xyz.ed.cc', 'myddns.net',
                 'x.go.dyndns.org', 'a.pages.xflowedge.com']
        with patch.object(manager, 'fetch', return_value={
            'umbrella': ['DDNS.NET.', 'go.dyndns.org', 'pages.xflowedge.com', *hosts],
            'tranco': ['www.company.ddns.net'],
        }):
            manager.start()
        self.assertEqual(manager.hosts, [*hosts, 'www.company.ddns.net'])
        expected = sorted(set(hosts) - {'xyz.ed.cc'})
        self.assertCountEqual(manager.domains, expected)
        self.assertCountEqual(pd.read_csv(manager.source_path).ioc, expected)
        csv, txt = save_summary([manager.source_path], self.day)
        result = pd.read_csv(csv).set_index('ioc')
        self.assertEqual(result.index.tolist(), expected)
        self.assertEqual(result.loc['company.ddns.net', 'source'], 'tranco,umbrella')
        self.assertEqual(txt.read_text(encoding='utf-8').splitlines(), expected)

    def test_filter_platforms_on_export_and_reaggregation(self):
        path = self.root / 'sources.csv'
        save_sources(path, 'alexa', {'DDNS.NET.': 'umbrella', 'company.ddns.net': 'tranco'})
        self.assertEqual(pd.read_csv(path).ioc.tolist(), ['company.ddns.net'])
        legacy = self.root / 'old.csv'
        legacy.write_text('ioc,category,source\nddns.net,icp,nodeseek\n', encoding='utf-8')
        csv, _ = save_summary([path, legacy], self.day)
        self.assertEqual(pd.read_csv(csv).ioc.tolist(), ['company.ddns.net'])
        with self.assertRaises(ValueError):
            save_summary([legacy], self.day)
        self.assertEqual(pd.read_csv(csv).ioc.tolist(), ['company.ddns.net'])

    def test_gfwlist_extracts_each_rule_after_decoding(self):
        raw = self.root / 'gfwlist.txt'
        data = b'[AutoProxy 0.2.9]\r\n! See ignored.org\r\n||One.org\r\n.two.org\r\n||one.org\r\n! end'
        encoded = base64.b64encode(data)
        raw.write_bytes(encoded[:19] + b'\n' + encoded[19:])
        response = RespFileInfo(filepath=str(raw), success=True)
        with patch.object(gfwlist, 'download', return_value=response), \
                patch('libs.regex.tldextract.extract', tldextract.TLDExtract()):
            self.assertEqual(gfwlist.fetch(), ({'one.org', 'two.org'}, {}))
            raw.write_bytes(b'broken')
            hosts, failed = gfwlist.fetch()
            self.assertFalse(hosts)
            self.assertIn(gfwlist.__url__, failed)

    def test_feed_sources_and_summary(self):
        ad = self.manager(AdGfwManager)
        alexa = self.manager(AlexaManager)
        icp = self.manager(ICPManager)
        tihub = self.manager(TihubManager)
        with patch.object(ad, 'fetch', return_value={
            'easylist': (['a.example.co.uk', '192.0.2.1'], {'bad': 'timeout'}),
            'adguard': (['a.example.co.uk', 'b.example.co.uk'], {}),
        }):
            ad.start()
        self.assertEqual(ad.domains, ['example.co.uk'])
        self.assertEqual(ad.hosts, ['a.example.co.uk', '192.0.2.1', 'b.example.co.uk'])
        self.assertEqual(ad.failed_urls, {'bad': 'timeout'})
        with patch.object(alexa, 'fetch', return_value={
            'umbrella': ['www.example.co.uk', 'EXAMPLE.org'],
            'tranco': ['www.example.co.uk', 'example.org'],
        }):
            alexa.start()
        for manager, source, data in (
            (icp, 'nodeseek', '# comment\ncn.example.co.uk\n'),
            (tihub, 'phishdestroy', json.dumps(['login.example.co.uk', 'example.net'])),
        ):
            raw = self.root / source
            raw.write_text(data, encoding='utf-8')
            response = RespFileInfo(filepath=str(raw), success=True)
            with patch(f'modules.whitelist.{manager.module}.main.download', return_value=response) as get:
                manager.start()
                self.assertEqual(Path(get.call_args.kwargs['outdir']), Path(manager.download_home) / source)

        paths = [m.source_path for m in (ad, alexa, icp, tihub)]
        csv_path, txt_path = save_summary(paths, self.day)
        self.assertEqual(csv_path, self.root / 'whitelist.20261220.csv')
        self.assertEqual(txt_path, self.root / 'whitelist.20261220.txt')
        result = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
        self.assertEqual(result.columns.tolist(), ['ioc', 'category', 'source'])
        self.assertEqual(result.values.tolist(), [
            ['example.co.uk', 'ad_gfw,alexa,icp,tihub',
             'adguard,easylist,nodeseek,phishdestroy,tranco,umbrella'],
            ['example.net', 'tihub', 'phishdestroy'],
            ['example.org', 'alexa', 'tranco,umbrella'],
        ])
        self.assertEqual(txt_path.read_text(encoding='utf-8').splitlines(), result.ioc.tolist())
        self.assertEqual((self.root / 'ad_gfw/ad_gfw.20261220.txt').read_text(), 'example.co.uk')

    def test_idn_and_invalid_domain(self):
        path = self.root / 'sources.csv'
        save_sources(path, 'alexa', {'例子.中国': 'umbrella', 'xn--fsqu00a.xn--fiqs8s': 'tranco',
                                     'bad_name.org': 'majestic'})
        self.assertEqual(pd.read_csv(path).values.tolist(), [
            ['xn--fsqu00a.xn--fiqs8s', 'alexa', 'tranco,umbrella'],
        ])

    def test_empty_feed_or_bad_table_preserves_previous_exports(self):
        manager = self.manager(ICPManager)
        manager.source_path.parent.mkdir()
        manager.source_path.write_bytes(b'previous')
        with patch.object(manager, 'fetch', return_value=[]), self.assertRaises(ValueError):
            manager.start()
        self.assertEqual(manager.source_path.read_bytes(), b'previous')
        previous = [self.root / f'whitelist.{self.day}.{ext}' for ext in ('txt', 'csv')]
        for path in previous:
            path.write_bytes(b'previous')
        with self.assertRaises(ValueError):
            save_summary([manager.source_path], self.day)
        for path in previous:
            self.assertEqual(path.read_bytes(), b'previous')
