#!/usr/bin/env python
# -*- coding:utf-8 -*-
from multiprocessing import Process
from modules.whitelist.ad_gfw.main import AdGfwManager
from modules.whitelist.alexa.main import AlexaManager
from modules.whitelist.icp.main import ICPManager
from modules.whitelist.phishdestroy.main import PhishdestroyManager
from modules.whitelist.govcn.main import WebsiteManager


def main():
    processes = list()
    # for cls in [AdGfwManager, AlexaManager, ICPManager, WebsiteManager]:
    for cls in [AdGfwManager, AlexaManager, ICPManager, PhishdestroyManager]:
        man = cls()
        processes.append(Process(target=man.start))
    for pro in processes:
        pro.start()
    for pro in processes:
        pro.join()


if __name__ == '__main__':
    main()
