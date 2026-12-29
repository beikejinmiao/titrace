#!/usr/bin/env python
# -*- coding:utf-8 -*-
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from modules.blocklist.core import merge_sources
from modules.blocklist.phishdestroy.main import PhishDestroyManager
from modules.blocklist.stamparm.main import StamparmManager


def run_blocklist(date=None):
    date = date or datetime.now().strftime('%Y%m%d')
    # 两个源独立生成分表，只有全部成功才更新合并文件。
    with ThreadPoolExecutor(max_workers=2) as executor:
        phishdestroy = executor.submit(PhishDestroyManager(date=date).start)
        stamparm = executor.submit(StamparmManager(date=date).start)
    return merge_sources([phishdestroy.result(), stamparm.result()], date)
