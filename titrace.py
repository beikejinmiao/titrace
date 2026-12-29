#!/usr/bin/env python
# -*- coding:utf-8 -*-
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from multiprocessing import Process


def run_blocklist(date=None):
    """各来源独立保存分表，全部成功后才更新合并文件。"""
    from modules.blocklist.core import merge_sources
    from modules.blocklist.phishdestroy.main import PhishDestroyManager
    from modules.blocklist.stamparm.main import StamparmManager

    date = date or datetime.now().strftime('%Y%m%d')
    sources = (PhishDestroyManager(date), StamparmManager(date))
    with ThreadPoolExecutor(max_workers=len(sources)) as executor:
        tasks = [executor.submit(source.start) for source in sources]
    return merge_sources([task.result() for task in tasks], date)


def main(argv=None):
    parser = argparse.ArgumentParser(description='采集黑白名单')
    parser.add_argument('service', nargs='?', choices=('whitelist', 'blocklist', 'all'),
                        default='all', help='选择白名单、黑名单或全部服务，默认全部启动')
    service = parser.parse_args(argv).service

    processes = []
    if service in ('blocklist', 'all'):
        processes.append(Process(target=run_blocklist, name='blocklist'))
    if service in ('whitelist', 'all'):
        from modules.whitelist.ad_gfw.main import AdGfwManager
        from modules.whitelist.alexa.main import AlexaManager
        from modules.whitelist.icp.main import ICPManager
        from modules.whitelist.tihub.main import TihubManager
        for cls in (AdGfwManager, AlexaManager, ICPManager, TihubManager):
            manager = cls()
            processes.append(Process(target=manager.start, name=manager.module))

    for pro in processes:
        pro.start()
    for pro in processes:
        pro.join()
    if any(pro.exitcode != 0 for pro in processes):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
