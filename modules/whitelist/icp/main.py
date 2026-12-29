#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os
from modules.whitelist.core import FeedsManager
from datetime import datetime
from conf.paths import WHITE_DOWNHOME
from libs.web.downloader import download
from utils.filedir import reader_g

MOD_WHITE_DOWNHOME = os.path.join(WHITE_DOWNHOME, 'icp', datetime.now().strftime('%Y%m%d'))


def fetch_nodeseek():
    # https://www.nodeseek.com/post-464238-1
    _url_ = 'https://static-file-global.353355.xyz/rules/cn-additional-list.txt'
    _info_ = 'nodeseek'
    resp = download(_url_, outdir=os.path.join(MOD_WHITE_DOWNHOME, _info_))
    domains = list()
    if resp.success and resp.filepath:
        for line in reader_g(resp.filepath, debug=False):
            if line.startswith('#'):
                continue
            domains.append(line)
    return domains


class ICPManager(FeedsManager):
    def __init__(self, date=None):
        super().__init__('icp', date=date)

    def run(self):
        for dom in fetch_nodeseek():
            self.add_host(dom)

    
if __name__ == '__main__':
    man = ICPManager()
    man.start()
