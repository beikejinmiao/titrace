#!/usr/bin/env python
# -*- coding:utf-8 -*-
"""按可注册域名生成白名单来源分表、汇总 CSV 及纯域名 TXT。"""
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from conf.paths import WHITE_RESOURCE_HOME
from libs.logger import logger
from utils.domain_list import canonical_host, ddns_suffixes, merge_domains, write_csv


FIELDS = ('ioc', 'category', 'source')


def save_sources(path, category, domain_sources):
    """每个进程只写自己的来源分表，不通过进程间队列传递整份名单。"""
    frame = pd.DataFrame({
        'ioc': [canonical_host(domain) for domain in domain_sources],
        'category': category,
        'source': list(domain_sources.values()),
    }).dropna(subset=['ioc'])
    frame = frame.loc[~frame['ioc'].isin(ddns_suffixes())]
    if frame.empty or frame['source'].eq('').any():
        raise ValueError(f'{category} 没有有效域名或缺少来源，取消更新白名单')
    return write_csv(path, merge_domains(frame))


def save_summary(paths, date):
    """只汇总本批次指定的分表，不从历史目录猜测日期或来源。"""
    frames = []
    for path in paths:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        if tuple(frame.columns) != FIELDS or frame.empty or frame.eq('').any().any():
            raise ValueError(f'白名单分表为空或字段不完整: {path}')
        frames.append(frame)
    result = pd.concat(frames, ignore_index=True)
    # 兼容重新汇总时使用旧分表的情况。
    result = result.loc[~result['ioc'].isin(ddns_suffixes())]
    if result.empty:
        raise ValueError('过滤动态域名后白名单为空，取消更新')
    result = merge_domains(result)
    result.sort_values('ioc', inplace=True, ignore_index=True)

    root = Path(WHITE_RESOURCE_HOME)
    root.mkdir(parents=True, exist_ok=True)
    csv_path = root / f'whitelist.{date}.csv'
    txt_path = root / f'whitelist.{date}.txt'
    # 两份都写完后才发布，保证 TXT 与 CSV 使用同一批、同一顺序的域名。
    with TemporaryDirectory(dir=root) as tmp:
        csv_tmp, txt_tmp = Path(tmp) / csv_path.name, Path(tmp) / txt_path.name
        result.to_csv(csv_tmp, index=False, encoding='utf-8')
        result['ioc'].to_csv(txt_tmp, index=False, header=False, encoding='utf-8')
        csv_tmp.replace(csv_path)
        txt_tmp.replace(txt_path)
    logger.info('汇总 %d 个白名单域名到 %s 和 %s', len(result), csv_path, txt_path)
    return csv_path, txt_path
