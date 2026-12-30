#!/usr/bin/env python
# -*- coding:utf-8 -*-
import os

#
WORK_NAME = 'titrace'
USER_HOME = os.path.expanduser('~')
MAIN_HOME = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
CONF_HOME = os.path.join(MAIN_HOME, 'conf')
TOOLS_HOME = os.path.join(MAIN_HOME, 'tools')
PRIVATE_RESOURCE_HOME = os.path.join(MAIN_HOME, 'resources')
DDNS_PATH = os.path.join(PRIVATE_RESOURCE_HOME, 'ddns.txt')

WHITE_DOWNHOME = os.path.join(MAIN_HOME, 'download', 'whitelist')
WHITE_RESOURCE_HOME = os.path.join(PRIVATE_RESOURCE_HOME, 'whitelist')
os.makedirs(WHITE_DOWNHOME, exist_ok=True)
os.makedirs(WHITE_RESOURCE_HOME, exist_ok=True)

BLOCK_DOWNHOME = os.path.join(MAIN_HOME, 'download', 'blocklist')
BLOCK_RESOURCE_HOME = os.path.join(PRIVATE_RESOURCE_HOME, 'blocklist')
os.makedirs(BLOCK_DOWNHOME, exist_ok=True)
os.makedirs(BLOCK_RESOURCE_HOME, exist_ok=True)

#
CONF_PATH = os.path.join(CONF_HOME, WORK_NAME+'.yaml')
LOG_FILEPATH = os.path.join(MAIN_HOME, "%s.log" % WORK_NAME)
ALEXA_BLOOM_FILTER_PATH = os.path.join(PRIVATE_RESOURCE_HOME, 'top-alexa-sites.blm')

# stamparm trails - https://github.com/stamparm/trails/
# 请提前clone到当前项目的父目录中
STAMPARM_TRAILS_SOURCE_DIR = os.path.abspath(os.path.join(MAIN_HOME, os.pardir, "trails", "malware"))
