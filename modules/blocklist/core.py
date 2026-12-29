#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os
import shutil
from datetime import datetime
import tldextract
from conf.paths import BLOCK_DOWNHOME, BLOCK_RESOURCE_HOME
from libs.logger import logger


class BlockManager(object):
    def __init__(self, module: str, date: str=None):
        self.module = module
        self.date = datetime.now().strftime('%Y%m%d') if not date else date
        self.download_home = os.path.join(BLOCK_DOWNHOME, self.module, self.date)
        self.resource_home = os.path.join(BLOCK_RESOURCE_HOME, self.module)
        self.hosts = None
        self.domains = None
        # ddns = tuple(reader(os.path.join(BLOCK_RESOURCE_HOME, 'ddns.txt')))
        # self.domextract = tldextract.TLDExtract(include_psl_private_domains=True, extra_suffixes=ddns)
        self.domextract = tldextract.TLDExtract()

    def _init_env(self):
        if os.path.exists(self.download_home):
            shutil.rmtree(self.download_home)
            logger.warning('clear: %s' % self.download_home)
        os.makedirs(self.download_home)
        logger.info('mkdir: %s' % self.download_home)
        if not os.path.exists(self.resource_home):
            os.makedirs(self.resource_home)
            logger.info('mkdir: %s' % self.resource_home)

    def _save_host(self, copy=False):
        """
        copy设置为True时，避免多线程异步保存触发异常RuntimeError: dictionary changed size during iteration
        """
        if self.domains:
            if isinstance(self.domains, dict):
                suffix = 'json'
            else:
                suffix = 'txt'
            self.save('%s.%s.%s' % (self.module, self.date, suffix), self.domains if not copy else self.domains.copy())
        if self.hosts:
            if isinstance(self.hosts, dict):
                suffix = 'json'
            else:
                suffix = 'txt'
            self.save('%s.host.%s.%s' % (self.module, self.date, suffix), self.hosts if not copy else self.hosts.copy())

    def fetch(self):
        """爬取"""
        pass

    def run(self):
        """处理IoC"""
        pass

    def start(self):
        pass
