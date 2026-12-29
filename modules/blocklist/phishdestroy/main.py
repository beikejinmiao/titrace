#!/usr/bin/env python
# -*- coding:utf-8 -*-
from libs.web.downloader import download
from modules.blocklist.core import BlockManager, iter_iocs


# https://phishdestroy.github.io/destroylist/scripts/
__url__ = "https://raw.githubusercontent.com/phishdestroy/destroylist/main/list.txt"


class PhishDestroyManager(BlockManager):
    def __init__(self, date=None):
        super().__init__('phishdestroy', date=date)

    def fetch(self):
        info = download(__url__, outdir=str(self.download_home))
        if not info.success or not info.filepath:
            raise RuntimeError(f'PhishDestroy 下载失败: {info.desc}')
        return info.filepath

    def run(self):
        seen = set()
        with open(self.fetch(), encoding='utf-8-sig') as source:
            for ioc in iter_iocs(source):
                ioc = ioc.lower().removesuffix('.')
                if '.' not in ioc or any(c.isspace() or c in '<>' for c in ioc):
                    raise ValueError(f'PhishDestroy 返回了非预期内容: {ioc[:80]!r}')
                if ioc not in seen:
                    seen.add(ioc)
                    yield ioc, 'phish', 'phishdestroy'
