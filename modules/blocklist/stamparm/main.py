#!/usr/bin/env python
# -*- coding:utf-8 -*-
import io
import os
import re
import subprocess
import tarfile
from pathlib import Path

import idna
import tldextract

from conf.paths import STAMPARM_TRAILS_SOURCE_DIR
from libs.logger import logger
from modules.blocklist.core import BlockManager, iter_iocs, merge_tags


# 仅使用依赖自带的公共后缀表，处理本地名单时不发起网络请求。
EXTRACT = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)
LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
DOMAIN = re.compile(rf'{LABEL}(?:\.{LABEL})+')


def normalize_domain(ioc):
    """只接受完整域名，保留所有子域层级，不从其他类型的 IoC 中截取。"""
    host = ioc.lower()
    if not host.isascii() or 'xn--' in host:
        try:
            host = idna.encode(host, uts46=True, std3_rules=True).decode('ascii')
        except idna.IDNAError:
            return None
    host = host.removesuffix('.')
    if len(host) > 253 or not DOMAIN.fullmatch(host):
        return None
    if not EXTRACT(host).top_domain_under_public_suffix:
        return None
    return host


# 平台、活动类型等前缀优先，例如 generic_ransomware 仍属于 generic。
CATEGORY_PREFIXES = {
    'android', 'apt', 'atm', 'bot', 'elf', 'generic', 'hacked', 'ios', 'junos',
    'osx', 'perl', 'php', 'powershell', 'python', 'ruby', 'rust', 'sinkhole',
}
CATEGORY_SUFFIXES = {
    'backdoor', 'injector', 'loader', 'malrepos', 'miner', 'ransomware', 'stealer',
}


def parse_filename(filename):
    """从 trails/malware 文件名提取类别及组织或家族标识。"""
    # interlock-1、apt_gamaredon-1 等是同一名单的分片。
    stem = re.sub(r'-\d+$', '', Path(filename).stem.lower())
    prefix, _, name = stem.partition('_')
    if prefix in CATEGORY_PREFIXES:
        if prefix == 'apt' and name.isdecimal():
            name = f'apt{name}'
        return prefix, name

    family, _, suffix = stem.rpartition('_')
    if suffix == 'rasnomware':  # 上游 orca_rasnomware.txt 的拼写
        suffix = 'ransomware'
    if family and suffix in CATEGORY_SUFFIXES:
        return suffix, family
    # 无类别前缀的家族名（含 hacking_team 等复合名称）沿用目录类别。
    return 'malware', stem


def iter_records(filenames, read_text):
    # 同一文件内的大量域名可共享标签元组，仅遇到多个归属时合并。
    domains = {}
    for filename in sorted(filenames):
        tags = parse_filename(filename)
        for ioc in iter_iocs(read_text(filename).splitlines()):
            domain = normalize_domain(ioc)
            if not domain:
                continue
            previous = domains.setdefault(domain, tags)
            if previous != tags:
                domains[domain] = (merge_tags(previous[0], tags[0]),
                                   merge_tags(previous[1], tags[1]))
    logger.info('Stamparm 共 %d 个文件，%d 个唯一域名', len(filenames), len(domains))
    for domain, (categories, organizations) in domains.items():
        yield domain, categories, organizations


class StamparmManager(BlockManager):
    def __init__(self, date=None, source_dir=None):
        super().__init__('stamparm', date=date)
        self.source_dir = Path(source_dir or STAMPARM_TRAILS_SOURCE_DIR)

    def _git_records(self):
        """读取本地已提交的完整快照，不联网、不检出或修改工作区。"""
        repo = self.source_dir.parent
        command = ['git', '-C', str(repo), 'archive', '--format=tar', f'HEAD:{self.source_dir.name}']
        logger.info('读取本地 Git 快照 %s HEAD:%s', repo, self.source_dir.name)
        data = subprocess.check_output(command, env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'})
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:') as archive:
            files = {m.name: m for m in archive
                     if m.isfile() and m.name.endswith('.txt') and '/' not in m.name}

            def read_text(name):
                with archive.extractfile(files[name]) as source:
                    return source.read().decode('utf-8-sig')

            yield from iter_records(files, read_text)

    def run(self):
        if not self.source_dir.is_dir():
            raise FileNotFoundError(f'找不到本地 trails 目录: {self.source_dir}')
        if (self.source_dir.parent / '.git').exists():
            yield from self._git_records()
        else:
            files = [p for p in self.source_dir.glob('*.txt') if p.is_file()]
            yield from iter_records(files, lambda p: p.read_text(encoding='utf-8-sig'))
