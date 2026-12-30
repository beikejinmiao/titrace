#!/usr/bin/env python
# -*- coding:utf-8 -*-
"""独立审查黑白名单在可注册域名上的交集，不修改名单或调用采集流程。"""
import argparse
from pathlib import Path

import idna
import pandas as pd
import tldextract


RESOURCES = Path(__file__).resolve().parents[1] / 'resources'
WHITE_FIELDS = ['ioc', 'category', 'source']
BLOCK_FIELDS = ['ioc', 'category', 'organization']


def latest(name):
    files = (RESOURCES / name).glob(f'{name}.' + '[0-9]' * 8 + '.csv')
    path = max(files, default=None)
    if path is None:
        raise FileNotFoundError(f'未找到 {name} 汇总 CSV，请用 --{name} 指定文件')
    return path


def canonical_host(host):
    host = host.strip().lower().removesuffix('.')
    if not host.isascii():
        try:
            host = idna.encode(host, uts46=True, std3_rules=True).decode('ascii')
        except idna.IDNAError:
            return ''
    return host


def union_tags(values):
    tags = {tag.strip().lower() for value in values for tag in value.split(',') if tag.strip()}
    return ','.join(sorted(tags))


def domain_extractor():
    """独立读取白名单使用的动态域名清单，按平台下的用户域名比对。"""
    suffixes = set()
    with (RESOURCES / 'ddns.txt').open(encoding='utf-8-sig') as source:
        for line in source:
            value = line.partition('#')[0].strip().lstrip('.')
            if value:
                suffixes.add(canonical_host(value))
    return tldextract.TLDExtract(extra_suffixes=tuple(suffixes))


def compare(whitelist, blocklist, output_dir):
    # 白名单汇总表的 ioc 已是唯一的可注册域名。黑名单保留原主机名以便定位。
    white = pd.read_csv(whitelist, usecols=WHITE_FIELDS, dtype=str, keep_default_na=False)
    white = white.rename(columns={'category': 'white_category', 'source': 'white_source'})
    white = white.set_index('ioc')
    if not white.index.is_unique:
        raise ValueError('白名单中有重复域名，请提供按域名去重的白名单汇总 CSV')
    extract = domain_extractor()
    hits = []
    with pd.read_csv(blocklist, usecols=BLOCK_FIELDS, dtype=str, keep_default_na=False,
                     chunksize=100_000) as chunks:
        for chunk in chunks:
            chunk = chunk.rename(columns={'ioc': 'block_ioc', 'category': 'block_category',
                                          'organization': 'block_organization'})
            chunk['ioc'] = chunk['block_ioc'].map(
                lambda host: extract(canonical_host(host)).top_domain_under_public_suffix)
            matched = (chunk['ioc'] != '') & (white.index.get_indexer(chunk['ioc']) >= 0)
            hits.append(chunk.loc[matched])

    detail = pd.concat(hits, ignore_index=True).join(white, on='ioc')
    detail = detail[['ioc', 'white_category', 'white_source', 'block_ioc',
                     'block_category', 'block_organization']]
    detail.sort_values(['ioc', 'block_ioc'], inplace=True)
    summary = detail.groupby('ioc', as_index=False).agg(
        white_category=('white_category', 'first'),
        white_source=('white_source', 'first'),
        block_ioc_count=('block_ioc', 'nunique'),
        block_category=('block_category', union_tags),
        block_organization=('block_organization', union_tags),
    )
    # 多个主机归并后，某一主机的组织可能是另一主机的类别。明细保持原始值。
    summary['block_organization'] = [
        ','.join(tag for tag in org.split(',') if tag not in categories)
        for org, categories in zip(summary['block_organization'], summary['block_category'].str.split(','))
    ]
    # 共享托管平台的子域名命中，不等于黑名单直接列出了整个可注册域名。
    direct = detail['block_ioc'].map(canonical_host) == detail['ioc']
    summary['block_root_match'] = summary['ioc'].isin(detail.loc[direct, 'ioc'])
    root_count = summary['block_root_match'].sum()
    summary.sort_values(['block_ioc_count', 'ioc'], ascending=[False, True], inplace=True)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report = output_dir / 'overlap.csv'
    details = output_dir / 'overlap.details.csv'
    inputs = {Path(whitelist).resolve(), Path(blocklist).resolve()}
    if report.resolve() in inputs or details.resolve() in inputs:
        raise ValueError('审查输出路径与输入文件相同，请指定其他输出目录')
    summary.to_csv(report, index=False, encoding='utf-8')
    detail.to_csv(details, index=False, encoding='utf-8')
    print(f'白名单 {whitelist}\n黑名单 {blocklist}')
    print(f'重合可注册域名 {len(summary)} 个，命中黑名单记录 {len(detail)} 条')
    print(f'黑名单直接列出主域 {root_count} 个，仅子域名命中 {len(summary) - root_count} 个')
    print(f'汇总 {report}\n明细 {details}')
    return report, details


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--whitelist', type=Path, help='白名单汇总 CSV，默认选日期最新的一份')
    parser.add_argument('--blocklist', type=Path, help='黑名单汇总 CSV，默认选日期最新的一份')
    parser.add_argument('--output-dir', type=Path, default=RESOURCES / 'review',
                        help='审查结果目录，默认为 resources/review')
    args = parser.parse_args(argv)
    try:
        compare(args.whitelist or latest('whitelist'), args.blocklist or latest('blocklist'),
                args.output_dir)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
