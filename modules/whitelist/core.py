#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os
import shutil
from datetime import datetime
from pathlib import Path
import tldextract
import concurrent.futures
from libs.construct import importc
from libs.web.downloader import is_data_file
from conf.paths import WHITE_DOWNHOME, WHITE_RESOURCE_HOME
from utils.filedir import traverse, writer, reader_g
from utils.domain_list import merge_tags
from libs.logger import logger


class AbstractManager(object):
    def __init__(self, module: str, date: str=None):
        self.module = module
        self.date = datetime.now().strftime('%Y%m%d') if not date else date
        self.download_home = os.path.join(WHITE_DOWNHOME, self.module, self.date)
        self.resource_home = os.path.join(WHITE_RESOURCE_HOME, self.module)
        self.hosts = None
        self.domains = None
        # ddns = tuple(reader(os.path.join(WHITE_RESOURCE_HOME, 'ddns.txt')))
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

    def fetch(self):
        pass

    def add_host(self, *args, **kwargs):
        pass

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

    def save(self, filename, dataset):
        path = os.path.join(self.resource_home, filename)
        writer(path, dataset, sort=None)
        logger.info('save to %s' % path)

    def start(self):
        pass


class FeedsManager(AbstractManager):
    def __init__(self, module: str, date: str=None):
        super().__init__(module, date=date)
        #
        self.hosts, self.domains = list(), list()       # 使用list保存添加顺序
        self._host_domains = {}
        self.domain_sources = {}

    @property
    def source_path(self):
        return Path(self.resource_home) / f'{self.module}.sources.{self.date}.csv'

    @property
    def _feed_fetch_funcs(self):
        functions = dict()
        fetch_path = 'modules.whitelist.{module}.feeds.%s.fetch'.format(module=self.module)
        for pyfile in traverse(
                os.path.join(os.path.dirname(os.path.abspath(__file__)), self.module, 'feeds'),
                regex=r'^[^_].+\.py$'):
            feed = os.path.basename(pyfile)[:-3]
            func = importc(fetch_path % feed)  # 动态加载fetch方法
            functions[feed] = func
        return functions

    def fetch(self):
        """
        并发下载feed
        :return:
        """
        # https://stackoverflow.com/questions/6893968/how-to-get-the-return-value-from-a-thread-in-python
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = list()
            feeds = self._feed_fetch_funcs
            for feed, fetch in feeds.items():
                logger.info('%s %s %s' % ('-' * 30, feed, '-' * 30))
                futures.append(executor.submit(fetch, os.path.join(self.download_home, feed)))
            results = dict(zip(feeds, [future.result() for future in futures]))
        return results

    def run(self):
        pass
        # 自定义处理爬取结果

    def add_host(self, host: str, source: str = ''):
        """保留首次出现顺序。重复 host 也要记录新来源，仅首次发现域名时返回它。"""
        host = str(host).strip()
        if not host:
            return
        if host not in self._host_domains:
            self.hosts.append(host)
            self._host_domains[host] = self.domextract(host).top_domain_under_public_suffix
        domain = self._host_domains[host]
        if not domain:
            return
        if domain not in self.domain_sources:
            self.domains.append(domain)
            self.domain_sources[domain] = source
            return domain
        previous = self.domain_sources[domain]
        if source and source != previous:
            self.domain_sources[domain] = merge_tags((previous, source))

    def traverse(self):
        """
        遍历本地文件,返回host和所在路径
        :return:
        """
        for filepath in traverse(self.download_home):
            if not is_data_file(filepath):
                continue
            for i, line in enumerate(reader_g(filepath, debug=False)):
                yield i+1, line, filepath

    def start(self, refresh=True):
        if refresh:
            from modules.whitelist.summary import save_sources

            self._init_env()
            self.run()
            save_sources(self.source_path, self.module, self.domain_sources)
            self._save_host()
        else:
            for info in self.traverse():
                self.add_host(info[1])

