#!/usr/bin/env python
# -*- coding:utf-8 -*-
from modules.whitelist.alexa.base import crawl

# https://www.domcop.com/top-10-million-domains
__url__ = 'https://openpagerank.keywordseverywhere.com/downloads/top10milliondomains.csv.zip'
__info__ = 'domcop'


def fetch(outdir=None):
    # 按原始排名截取，域名过滤和去重后不向后补位。
    return crawl(__url__, outdir=outdir or __info__, names=None, top=500_000)
