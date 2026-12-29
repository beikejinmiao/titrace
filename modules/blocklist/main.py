#!/usr/bin/env python
# -*- coding:utf-8 -*-
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from conf.paths import BLOCK_RESOURCE_HOME
from modules.blocklist.core import FIELDS, merge_tags, save_csv
from modules.blocklist.phishdestroy.main import PhishDestroyManager
from modules.blocklist.stamparm.main import StamparmManager


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as source:
        reader = csv.reader(source)
        if tuple(next(reader)) != FIELDS:
            raise ValueError(f'黑名单 CSV 字段不匹配: {path}')
        yield from reader


def merge_sources(phishdestroy, stamparm):
    """分表各自已按域名去重，仅将较小的 PhishDestroy 表载入内存。"""
    remaining = {ioc: (category, org) for ioc, category, org in read_csv(phishdestroy)}
    for ioc, category, org in read_csv(stamparm):
        other = remaining.pop(ioc, None)
        if other:
            category = merge_tags(category, other[0])
            org = merge_tags(org, other[1])
        yield ioc, category, org
    for ioc, (category, org) in remaining.items():
        yield ioc, category, org


def run_blocklist(date=None):
    date = date or datetime.now().strftime('%Y%m%d')
    # 两个源独立生成分表，只有全部成功才更新合并文件。
    with ThreadPoolExecutor(max_workers=2) as executor:
        phishdestroy = executor.submit(PhishDestroyManager(date=date).start)
        stamparm = executor.submit(StamparmManager(date=date).start)
    rows = merge_sources(phishdestroy.result(), stamparm.result())
    return save_csv(Path(BLOCK_RESOURCE_HOME) / f'blocklist.{date}.csv', rows)
