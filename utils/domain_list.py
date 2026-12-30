#!/usr/bin/env python
# -*- coding:utf-8 -*-
import re
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile

import idna

from conf.paths import DDNS_PATH


LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
DOMAIN = re.compile(rf'{LABEL}(?:\.{LABEL})+')


def canonical_host(value):
    """统一 DNS 主机名的大小写和 IDNA 编码，保留输入的子域层级。"""
    host = value.lower()
    if not host.isascii() or 'xn--' in host:
        try:
            host = idna.encode(host, uts46=True, std3_rules=True).decode('ascii')
        except idna.IDNAError:
            return None
    host = host.removesuffix('.')
    if len(host) > 253 or not DOMAIN.fullmatch(host):
        return None
    return host


def _ddns_name(value):
    host = canonical_host(value)
    if host or not value.isascii() or 'xn--' not in value.lower():
        return host
    # 部分平台使用旧版 IDNA 允许的符号域名。仅在排除清单中兼容其 ASCII 编码。
    host = value.lower().removesuffix('.')
    if len(host) > 253 or not DOMAIN.fullmatch(host):
        return None
    try:
        host.encode('ascii').decode('idna')
    except UnicodeError:
        return None
    return host


@lru_cache(maxsize=1)
def ddns_suffixes():
    """每个采集进程只读一次动态域名清单。"""
    suffixes = set()
    with open(DDNS_PATH, encoding='utf-8-sig') as source:
        for line in source:
            value = line.partition('#')[0].strip().lstrip('.')
            if not value:
                continue
            suffix = _ddns_name(value)
            if not suffix:
                raise ValueError(f'无效的动态域名后缀: {value}')
            suffixes.add(suffix)
    return frozenset(suffixes)


def is_dynamic_domain(host):
    """只排除清单中的域名本身，保留其下的用户域名。"""
    host = host.strip().lower().strip('.')
    if not host.isascii():
        host = canonical_host(host) or host
    return host in ddns_suffixes()


def merge_tags(values):
    """合并同一列内的非空标签，分表中可能已经有逗号分隔的多值。"""
    tags = {tag for value in values for tag in value.split(',') if tag}
    return ','.join(sorted(tags))


def merge_domains(frame):
    """以 ioc 为唯一键，各标签列独立聚合，保留域名首次出现的顺序。"""
    repeated = frame.duplicated('ioc', keep=False)
    if not repeated.any():
        return frame
    columns = [name for name in frame.columns if name != 'ioc']
    # 只为重复域名算一次标签并集，避免 transform 为每个小组构造整份结果。
    groups = frame.loc[repeated].groupby('ioc', sort=False)[columns].agg(merge_tags)
    for column in columns:
        frame.loc[repeated, column] = frame.loc[repeated, 'ioc'].map(groups[column])
    return frame.drop_duplicates('ioc', ignore_index=True)


def write_csv(path, frame):
    """先在同一目录写入临时文件，写完后再替换目标文件。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = NamedTemporaryFile(mode='w', encoding='utf-8', newline='', dir=path.parent,
                             prefix=path.name + '.', suffix='.tmp', delete=False)
    try:
        with tmp:
            frame.to_csv(tmp, index=False)
        Path(tmp.name).replace(path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return path
