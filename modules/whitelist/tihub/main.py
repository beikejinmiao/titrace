#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os
from modules.whitelist.core import FeedsManager
from libs.web.downloader import download
from utils.filedir import load_json

# https://phishdestroy.github.io/destroylist/scripts/
__url__ = 'https://raw.githubusercontent.com/phishdestroy/destroylist/main/allow/allowlist.json'
__info__ = 'phishdestroy'


class TihubManager(FeedsManager):
    def __init__(self, date=None):
        super().__init__('tihub', date=date)

    def fetch(self):
        resp = download(__url__, outdir=os.path.join(self.download_home, __info__))
        domains = list()
        if resp.success and resp.filepath:
            domains = load_json(resp.filepath)
        return domains

    def run(self):
        for dom in self.fetch():
            self.add_host(dom, source=__info__)

    
if __name__ == '__main__':
    man = TihubManager()
    man.start()
