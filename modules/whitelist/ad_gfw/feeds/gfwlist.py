#!/usr/bin/env python
# -*- coding:utf-8 -*-
import base64
import binascii
import os
from pathlib import Path

from libs.regex import find_domains
from libs.web.downloader import download
from modules.whitelist.ad_gfw.base import MOD_WHITE_DOWNHOME


__url__ = 'https://raw.githubusercontent.com/gfwlist/gfwlist/master/gfwlist.txt'     # base64编码
__info__ = "gfwlist"


def fetch(outdir=None):
    domains = set()
    failed_urls = dict()
    info = download(__url__, outdir=os.path.join(MOD_WHITE_DOWNHOME, __info__) if not outdir else outdir)
    if not info.success or not info.filepath:
        failed_urls[__url__] = info.desc
        return domains, failed_urls
    try:
        text = base64.decodebytes(Path(info.filepath).read_bytes()).decode('utf-8-sig')
    except (binascii.Error, UnicodeDecodeError) as exc:
        return domains, {__url__: str(exc)}
    # find_domains 匹配行末。完整解码后逐条处理规则，跳过说明和文件头。
    for line in text.splitlines():
        rule = line.strip()
        if rule and not rule.startswith(('!', '[')):
            domains.update(find_domains(rule))
    return domains, failed_urls

