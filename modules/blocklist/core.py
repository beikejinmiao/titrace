#!/usr/bin/env python
# -*- coding:utf-8 -*-
import csv
import re
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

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


def merge_tags(left, right):
    """合并同一列内的非空标签，保持输出顺序稳定。"""
    if left == right or not right:
        return left
    if not left:
        return right
    return '|'.join(sorted(set(left.split('|')) | set(right.split('|'))))


def save_csv(path, rows):
    """整批成功后再替换同日文件，避免下载或解析失败留下半份名单。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = NamedTemporaryFile(mode='w', encoding='utf-8', newline='', dir=path.parent,
                             prefix=path.name + '.', suffix='.tmp', delete=False)
    try:
        with tmp:
            writer = csv.writer(tmp)
            writer.writerow(FIELDS)
            count = 0
            for count, row in enumerate(rows, start=1):
                writer.writerow(row)
            if not count:
                raise ValueError(f'没有可写入的 IoC: {path}')
        Path(tmp.name).replace(path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    logger.info('保存 %d 条黑名单记录到 %s', count, path)
    return path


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
        return save_csv(path, self.run())
