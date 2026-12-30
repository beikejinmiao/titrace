#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os
import pandas as pd
from datetime import datetime
from conf.paths import WHITE_DOWNHOME
from libs.web.downloader import download


MOD_WHITE_DOWNHOME = os.path.join(WHITE_DOWNHOME, 'alexa', datetime.now().strftime('%Y%m%d'))


def crawl(url, outdir='tmp', auto_unzip=True, top=None, names=('Rank', 'Domain'), dom_field='Domain'):
    info = download(url, outdir=os.path.join(MOD_WHITE_DOWNHOME, outdir), auto_unzip=auto_unzip)
    if not info.success:
        return list()  # empty
    #
    if auto_unzip is True:
        csv_path = info.filepath[1][0]
    else:
        csv_path = info.filepath
    df = load(csv_path, top=top, names=names)
    return df[dom_field].values.tolist()


def load(path, top=None, names=('Rank', 'Domain')):
    # 默认数据样例
    # 1,google.com
    # 2,youtube.com
    # 3,microsoft.com
    # 直接限制数据行数，避免把整份排名表读入内存或多取一行。
    limit = top if isinstance(top, int) and top > 0 else None
    return pd.read_csv(path, names=names, nrows=limit)

