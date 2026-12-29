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

WHITE_DOWNHOME = os.path.join(MAIN_HOME, 'download', 'whitelist')
if not os.path.exists(WHITE_DOWNHOME):
    os.makedirs(WHITE_DOWNHOME)
WHITE_RESOURCE_HOME = os.path.join(PRIVATE_RESOURCE_HOME, 'whitelist')

#
CONF_PATH = os.path.join(CONF_HOME, WORK_NAME+'.yaml')
LOG_FILEPATH = os.path.join(MAIN_HOME, "%s.log" % WORK_NAME)
ALEXA_BLOOM_FILTER_PATH = os.path.join(PRIVATE_RESOURCE_HOME, 'top-alexa-sites.blm')

