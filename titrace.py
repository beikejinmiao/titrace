#!/usr/bin/env python
# -*- coding:utf-8 -*-
import argparse
from multiprocessing import Process


def main(argv=None):
    parser = argparse.ArgumentParser(description='采集黑白名单')
    parser.add_argument('service', nargs='?', choices=('whitelist', 'blocklist', 'all'),
                        default='all', help='选择白名单、黑名单或全部服务，默认全部启动')
    service = parser.parse_args(argv).service

    processes = []
    if service in ('blocklist', 'all'):
        from modules.blocklist.main import run_blocklist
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
