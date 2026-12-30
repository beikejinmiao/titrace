#!/usr/bin/env python
# -*- coding:utf-8 -*-
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from libs.web.pywget import RespFileInfo
from modules.blocklist.core import merge_sources
from modules.blocklist.phishdestroy.main import PhishDestroyManager
from modules.blocklist.stamparm.main import StamparmManager, normalize_domain, parse_filename
from titrace import run_blocklist
from utils.domain_list import merge_tags


class BlocklistTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.trails = self.root / 'malware'
        self.trails.mkdir()
        self.enterContext(patch('modules.blocklist.stamparm.main.STAMPARM_TRAILS_SOURCE_DIR', self.trails))
        self.phish = self.root / 'list.txt'
        self.phish.write_text('# comment\nexample.org\nexample.org\n', encoding='utf-8-sig')
        self.date = '20260101'
        self.enterContext(patch('modules.blocklist.core.BLOCK_RESOURCE_HOME', self.root))

    def test_merge_tags(self):
        self.assertEqual(merge_tags(['apt,android', 'apt,phish', '']), 'android,apt,phish')
        self.assertEqual(merge_tags(['', '']), '')

    def test_normalize_tags_in_single_and_merged_records(self):
        first = self.root / 'first.csv'
        second = self.root / 'second.csv'
        fields = ['ioc', 'category', 'organization']
        pd.DataFrame([
            ('single.org', ' Android,android, Generic, ', 'GENERIC, Generic'),
            ('merged.org', 'generic, generic', 'MINER,Pripyat,pripyat'),
            ('other.org', 'APT', '001,apt30,001'),
        ], columns=fields).to_csv(first, index=False)
        pd.DataFrame([
            ('merged.org', 'Miner,GENERIC', 'pripyat, miner, other'),
        ], columns=fields).to_csv(second, index=False)
        output = merge_sources([first, second], self.date)
        self.assertEqual(pd.read_csv(output, dtype=str, keep_default_na=False).values.tolist(), [
            ['single.org', 'android,generic', ''],
            ['merged.org', 'generic,miner', 'other,pripyat'],
            ['other.org', 'apt', '001,apt30'],
        ])

    def test_same_tag_in_both_columns_of_stamparm(self):
        for filename in ('android_generic.txt', 'generic.txt', 'generic-1.txt'):
            (self.trails / filename).write_text('example.org\n', encoding='utf-8')
        path = StamparmManager(self.date).start()
        self.assertEqual(pd.read_csv(path, keep_default_na=False).values.tolist(), [
            ['example.org', 'android,generic', ''],
        ])

    def test_invalid_source_does_not_replace_merged_csv(self):
        output = self.root / 'blocklist.20260101.csv'
        output.write_bytes(b'previous')
        source = self.root / 'source.csv'
        for frame in (pd.DataFrame({'ioc': ['example.org']}),
                      pd.DataFrame(columns=['ioc', 'category', 'organization'])):
            frame.to_csv(source, index=False)
            with self.assertRaises(ValueError):
                merge_sources([source], self.date)
            self.assertEqual(output.read_bytes(), b'previous')

    def test_filename(self):
        cases = {
            'android_besyria.txt': ('android', 'besyria'),
            'apt_30.txt': ('apt', 'apt30'),
            'apt_barium.txt': ('apt', 'barium'),
            'apt_1877team.txt': ('apt', '1877team'),
            'generic_nemesiis.txt': ('generic', 'nemesiis'),
            'generic.txt': ('generic', ''),
            'generic_ransomware.txt': ('generic', 'ransomware'),
            'elf_openssh_backdoorkit.txt': ('elf', 'openssh_backdoorkit'),
            'hacking_team.txt': ('malware', 'hacking_team'),
            'anubis_ransomware.txt': ('ransomware', 'anubis'),
            'orca_rasnomware.txt': ('ransomware', 'orca'),
            'mykings_miner.txt': ('miner', 'mykings'),
            'interlock-2.txt': ('malware', 'interlock'),
            'apt_gamaredon-1.txt': ('apt', 'gamaredon'),
        }
        for filename, expected in cases.items():
            with self.subTest(filename=filename):
                self.assertEqual(parse_filename(filename), expected)

    def test_normalize_domain(self):
        valid = {
            'A-b.Example.Co.UK.': 'a-b.example.co.uk',
            '例子站.中国': 'xn--fsqu00a8qz.xn--fiqs8s',
            'xn--fsqu00a8qz.xn--fiqs8s': 'xn--fsqu00a8qz.xn--fiqs8s',
            'www.例子.中国': 'www.xn--fsqu00a.xn--fiqs8s',
            '123.example.technology': '123.example.technology',
            'a' * 63 + '.org': 'a' * 63 + '.org',
        }
        for value, expected in valid.items():
            with self.subTest(value=value):
                self.assertEqual(normalize_domain(value), expected)
        invalid = [
            '例子.中国', 'xn--fsqu00a.xn--fiqs8s',
            '', 'localhost', 'com', 'co.uk', 'example.invalid', '.example.org',
            '192.0.2.1', '192.0.2.1:80', '2001:db8::1', '192.0.2.0/24',
            'user@example.org', 'example.org:443', 'example.org/path', 'https://example.org',
            'example.org?x', '*.example.org', r'abc\d+\.example.org', 'x y.example.org',
            '-a.example.org', 'a-.org', 'a..org', 'example.org..', 'under_score.org',
            'xn--a.org', 'x' * 64 + '.com', ('x' * 63 + '.') * 4 + 'com',
        ]
        for value in invalid:
            with self.subTest(value=value):
                self.assertIsNone(normalize_domain(value))

    def test_filter_only_short_roots_and_exact_ddns_names(self):
        removed = ['ED.CC.', 'a.org', '12.co.uk', 'DDNS.NET.', 'go.dyndns.org']
        kept = ['xyz.ed.cc', 'a.b.ed.cc', 'x.a.org', 'sub.12.co.uk', 'abc.cc',
                'company.ddns.net', 'a.ddns.net', 'x.go.dyndns.org', 'myddns.net']
        for path in (self.phish, self.trails / 'apt_30.txt'):
            path.write_text('\n'.join(removed + kept), encoding='utf-8')
        with patch.object(PhishDestroyManager, 'fetch', return_value=self.phish):
            output = run_blocklist(self.date)
        for source in ('phishdestroy', 'stamparm'):
            table = self.root / source / f'{source}.{self.date}.csv'
            self.assertCountEqual(pd.read_csv(table).ioc, kept)
        merged = pd.read_csv(output)
        self.assertCountEqual(merged.ioc, kept)
        self.assertTrue(merged.category.eq('apt,phish').all())
        self.assertTrue(merged.organization.eq('apt30,phishdestroy').all())

    def test_merged_csv(self):
        (self.trails / 'apt_30.txt').write_text(
            ' # Reference: ignored\n\nexample.org   # comment\n192.0.2.1:443\n',
            encoding='utf-8-sig')
        (self.trails / 'apt_30-1.txt').write_text(
            'Example.ORG.\nhttps://other.example.org/A,b#frag\n', encoding='utf-8')
        (self.trails / 'android_besyria.txt').write_text('example.org\n', encoding='utf-8')
        (self.trails / 'apt_barium.txt').write_text('example.org\nsub.example.org\n', encoding='utf-8')
        (self.trails / 'generic.txt').write_text('example.org\nunknown.example.org\n', encoding='utf-8')
        (self.trails / '001.txt').write_text('number.example.org\n', encoding='utf-8')
        self.phish.write_text('Example.org\nexample.org.\nphish.example.org\n', encoding='utf-8')
        (self.trails / 'ignore.md').write_text('unused', encoding='utf-8')
        response = RespFileInfo(filepath=self.phish, success=True)
        with patch('modules.blocklist.phishdestroy.main.download', return_value=response) as download:
            output = run_blocklist(self.date)
        download.assert_called_once()
        self.assertEqual(output, self.root / 'blocklist.20260101.csv')

        def rows(path):
            frame = pd.read_csv(path, dtype=str, keep_default_na=False)
            self.assertEqual(frame.columns.tolist(), ['ioc', 'category', 'organization'])
            self.assertTrue(frame['ioc'].is_unique)
            return frame.values.tolist()

        self.assertCountEqual(rows(self.root / 'phishdestroy/phishdestroy.20260101.csv'), [
            ['example.org', 'phish', 'phishdestroy'],
            ['phish.example.org', 'phish', 'phishdestroy'],
        ])
        stamparm_only = [
            ['sub.example.org', 'apt', 'barium'],
            ['unknown.example.org', 'generic', ''],
            ['number.example.org', 'malware', '001'],
        ]
        self.assertCountEqual(rows(self.root / 'stamparm/stamparm.20260101.csv'), [
            ['example.org', 'android,apt,generic', 'apt30,barium,besyria'],
            *stamparm_only,
        ])
        self.assertCountEqual(rows(output), [
            ['example.org', 'android,apt,generic,phish', 'apt30,barium,besyria,phishdestroy'],
            ['phish.example.org', 'phish', 'phishdestroy'],
            *stamparm_only,
        ])
        self.assertIn('example.org,"android,apt,generic,phish","apt30,barium,besyria,phishdestroy"',
                      output.read_text(encoding='utf-8'))

    def test_failed_or_partial_download_keeps_previous_result(self):
        manager = PhishDestroyManager(date=self.date)
        with patch.object(manager, 'fetch', return_value=self.phish):
            path = manager.start()
        previous = path.read_bytes()
        partial = RespFileInfo(filepath=self.phish, success=False, desc='timeout')
        with patch('modules.blocklist.phishdestroy.main.download', return_value=partial):
            with self.assertRaises(RuntimeError):
                manager.start()
        for data in ('', '# only comments', 'example.org\n<html>error</html>'):
            self.phish.write_text(data, encoding='utf-8')
            with patch.object(manager, 'fetch', return_value=self.phish):
                with self.assertRaises(ValueError):
                    manager.start()
        self.assertEqual(path.read_bytes(), previous)
        self.assertFalse(list(path.parent.glob('*.tmp')))

    @unittest.skipUnless(shutil.which('git'), '本地未安装 Git')
    def test_local_git_snapshot(self):
        git = ['git', '-C', str(self.root)]
        subprocess.run(git + ['init', '-q'], check=True)
        sample = self.trails / 'apt_30.txt'
        sample.write_text('committed.example.org', encoding='utf-8')
        subprocess.run(git + ['add', 'malware/apt_30.txt'], check=True)
        subprocess.run(git + ['-c', 'user.name=Test', '-c', 'user.email=test@example.org',
                              'commit', '-qm', 'fixture', '--no-gpg-sign'], check=True)
        sample.write_text('local.example.org', encoding='utf-8')
        self.assertEqual(list(StamparmManager().run()), [('committed.example.org', 'apt', 'apt30')])
        self.assertEqual(sample.read_text(encoding='utf-8'), 'local.example.org')

    def test_partial_run_keeps_previous_merged_file(self):
        output = self.root / 'blocklist.20260101.csv'
        output.write_bytes(b'previous')
        with patch.object(PhishDestroyManager, 'fetch', return_value=self.phish):
            with self.assertRaises(ValueError):
                run_blocklist(self.date)
        self.assertTrue((self.root / 'phishdestroy' / 'phishdestroy.20260101.csv').is_file())
        self.assertEqual(output.read_bytes(), b'previous')

    def test_missing_or_empty_local_directory(self):
        manager = StamparmManager(date=self.date, source_dir=self.trails)
        with self.assertRaises(ValueError):
            manager.start()
        self.trails.rmdir()
        with self.assertRaises(FileNotFoundError):
            manager.start()
