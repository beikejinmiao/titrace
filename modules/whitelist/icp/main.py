#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os
from modules.whitelist.core import FeedsManager
from datetime import datetime
from conf.paths import WHITE_DOWNHOME
from libs.web.downloader import download
from utils.filedir import reader_g

MOD_WHITE_DOWNHOME = os.path.join(WHITE_DOWNHOME, 'icp', datetime.now().strftime('%Y%m%d'))


# https://www.nodeseek.com/post-464238-1
__url__ = 'https://static-file-global.353355.xyz/rules/cn-additional-list.txt'
__info__ = 'nodeseek'


class ICPManager(FeedsManager):
    def __init__(self, date=None):
        super().__init__('icp', date=date)

    @staticmethod
    def fetch():
        resp = download(__url__, outdir=os.path.join(MOD_WHITE_DOWNHOME, __info__))
        if resp.success and resp.filepath:
            for line in reader_g(resp.filepath, debug=False):
                if line.startswith('#'):
                    continue
                yield line

    def run(self):
        for dom in self.fetch():
            self.add_host(dom)

    
if __name__ == '__main__':
    man = ICPManager()
    man.start()
