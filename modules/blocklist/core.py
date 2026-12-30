#!/usr/bin/env python
# -*- coding:utf-8 -*-
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import idna
import pandas as pd
import tldextract

from conf.paths import BLOCK_DOWNHOME, BLOCK_RESOURCE_HOME
from libs.logger import logger
from utils.domain_list import is_dynamic_domain, merge_domains, write_csv


FIELDS = ('ioc', 'category', 'organization')
INLINE_COMMENT = re.compile(r'\s+#')
# 只用公共后缀判断主域，不能把 a.ddns.net 误当作短主域。
EXTRACT = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)


def is_block_domain(host):
    """排除 DDNS 平台本身及主体不超过两个字符的主域，保留子域。"""
    if is_dynamic_domain(host):
        return False
    parts = EXTRACT(host)
    if not parts.domain or not parts.suffix:
        return False
    if parts.subdomain:
        return True
    label = parts.domain
    if label.startswith('xn--'):
        try:
            label = idna.decode(label)
        except idna.IDNAError:
            return False
    return len(label) > 2


def iter_iocs(lines):
    """跳过空行和注释，指标类型由各来源判断。"""
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        yield INLINE_COMMENT.split(line, maxsplit=1)[0]


@lru_cache(maxsize=8192)
def normalize_tags(category, organization):
    """同一标签只保留一次。类别与组织同名时，保留在类别中。"""
    def split_tags(value):
        return {tag.strip().lower() for tag in value.split(',') if tag.strip()}

    categories = split_tags(category)
    organizations = split_tags(organization) - categories
    return ','.join(sorted(categories)), ','.join(sorted(organizations))


def save_csv(path, frame):
    """整批成功后再替换同日文件，避免下载或解析失败留下半份名单。"""
    if frame.empty:
        raise ValueError(f'没有可写入的 IoC: {path}')
    frame = merge_domains(frame)
    # 分表中只出现一次的域名也可能已携带多值。相同的标签组合复用一次计算。
    labels = ['category', 'organization']
    pairs = map(normalize_tags, frame['category'], frame['organization'])
    frame[labels] = pd.DataFrame.from_records(pairs, columns=labels, index=frame.index)
    path = write_csv(path, frame)
    logger.info('保存 %d 条黑名单记录到 %s', len(frame), path)
    return path


def merge_sources(paths, date):
    """按字符串读取，避免空组织和数字家族名被 pandas 自动转换。"""
    frames = []
    for source in paths:
        frame = pd.read_csv(source, dtype=str, keep_default_na=False)
        if tuple(frame.columns) != FIELDS or frame.empty:
            raise ValueError(f'黑名单分表为空或字段不匹配: {source}')
        frames.append(frame)
    path = Path(BLOCK_RESOURCE_HOME) / f'blocklist.{date}.csv'
    return save_csv(path, pd.concat(frames, ignore_index=True))


class BlockManager:
    def __init__(self, module: str, date: str = None):
        self.module = module
        self.date = date or datetime.now().strftime('%Y%m%d')
        self.download_home = Path(BLOCK_DOWNHOME) / module / self.date
        self.resource_home = Path(BLOCK_RESOURCE_HOME) / module

    def run(self):
        """按来源产出 (ioc, category, organization)。"""
        raise NotImplementedError

    def start(self):
        path = self.resource_home / f'{self.module}.{self.date}.csv'
        frame = pd.DataFrame.from_records(self.run(), columns=FIELDS)
        return save_csv(path, frame)
