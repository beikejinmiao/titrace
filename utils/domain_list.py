#!/usr/bin/env python
# -*- coding:utf-8 -*-
from pathlib import Path
from tempfile import NamedTemporaryFile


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
    groups = frame.loc[repeated].groupby('ioc', sort=False)
    frame.loc[repeated, columns] = groups[columns].transform(merge_tags)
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
