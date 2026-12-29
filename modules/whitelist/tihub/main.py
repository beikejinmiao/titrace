#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os
from modules.whitelist.core import FeedsManager
from datetime import datetime
from conf.paths import WHITE_DOWNHOME
from libs.web.downloader import download
from utils.filedir import load_json

MOD_WHITE_DOWNHOME = os.path.join(WHITE_DOWNHOME, 'tihub', datetime.now().strftime('%Y%m%d'))

# https://phishdestroy.github.io/destroylist/scripts/
__url__ = 'https://raw.githubusercontent.com/phishdestroy/destroylist/main/allow/allowlist.json'
__info__ = 'phishdestroy'


class TihubManager(FeedsManager):
    def __init__(self, date=None):
        super().__init__('tihub', date=date)

    @staticmethod
    def fetch():
        resp = download(__url__, outdir=os.path.join(MOD_WHITE_DOWNHOME, __info__))
        domains = list()
        if resp.success and resp.filepath:
            domains = load_json(resp.filepath)
        return domains

    def run(self):
        for dom in self.fetch():
            self.add_host(dom)

    
if __name__ == '__main__':
    man = TihubManager()
    man.start()
