#!/usr/bin/env python
# -*- coding:utf-8 -*-
import re
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from conf.paths import BLOCK_DOWNHOME, BLOCK_RESOURCE_HOME
from libs.logger import logger


FIELDS = ('ioc', 'category', 'organization')
INLINE_COMMENT = re.compile(r'\s+#')


def iter_iocs(lines):
    """跳过空行和注释，指标类型由各来源判断。"""
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        yield INLINE_COMMENT.split(line, maxsplit=1)[0]


def merge_tags(values):
    """分表可能已包含多个标签，合并前先拆分再取并集。"""
    tags = {tag for value in values for tag in value.split(',') if tag}
    return ','.join(sorted(tags))


def merge_domains(frame):
    """分表和总表共用同一套规则，只对重复域名聚合标签。"""
    repeated = frame.duplicated('ioc', keep=False)
    if not repeated.any():
        return frame
    columns = ['category', 'organization']
    groups = frame.loc[repeated].groupby('ioc', sort=False)
    frame.loc[repeated, columns] = groups[columns].transform(merge_tags)
    return frame.drop_duplicates('ioc', ignore_index=True)


def save_csv(path, frame):
    """整批成功后再替换同日文件，避免下载或解析失败留下半份名单。"""
    if frame.empty:
        raise ValueError(f'没有可写入的 IoC: {path}')
    frame = merge_domains(frame)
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
