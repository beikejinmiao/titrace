# titrace
收集并维护开源黑白名单数据：域名、IP、URL等

项目结构、数据源接入方式、输出格式及离线验证见[开发指南](DEVELOPMENT.md)。

## 启动

在项目根目录使用 [titrace.py](titrace.py) 启动服务。

| 命令 | 启动范围 |
| --- | --- |
| `python titrace.py whitelist` | 仅白名单，包含 `ad_gfw`、`alexa`、[icp](modules/whitelist/icp/main.py) 和 [tihub](modules/whitelist/tihub/main.py) |
| `python titrace.py blocklist` | 仅黑名单，包含 PhishDestroy 和 Stamparm |
| `python titrace.py all` 或 `python titrace.py` | 同时启动上述两个服务 |

使用 `python titrace.py -h` 查看参数。白名单刷新会重建对应日期的下载目录。[govcn](modules/whitelist/govcn/main.py) 仍为独立实验模块，未纳入默认服务。

## 黑名单

输出为 UTF-8 CSV，表头为 `ioc,category,organization`。两个来源分别保存，全部成功后更新当日合并文件。

| 数据 | 输出路径 |
| --- | --- |
| 两个来源合并 | `resources/blocklist/blocklist.YYYYMMDD.csv` |
| PhishDestroy | `resources/blocklist/phishdestroy/phishdestroy.YYYYMMDD.csv` |
| Stamparm | `resources/blocklist/stamparm/stamparm.YYYYMMDD.csv` |

PhishDestroy 下载 [list.txt](https://raw.githubusercontent.com/phishdestroy/destroylist/main/list.txt)，类别为 `phish`，组织为 `phishdestroy`。Stamparm 只读取 [本地路径](conf/paths.py) 指定的 `../trails/malware/`。Git 仓库使用本地 `HEAD` 快照，不包含未提交的改动，普通目录直接读取 `.txt`。

Stamparm 只保留经过格式和公共后缀校验的完整域名，保留子域层级，跳过 URL、IP、端口、通配符等其他指标。分表和合并表均按域名去重。类别与组织各自去重排序，多值以英文逗号分隔，pandas 写入时自动为含逗号的字段添加双引号。例如，同一域名出现在 `android_besyria.txt`、`apt_30.txt` 和 PhishDestroy 时，合并表中只写一行。

```csv
ioc,category,organization
example.org,"android,apt,phish","apt30,besyria,phishdestroy"
```

## 域名白(灰)名单
### [ad_gfw](modules/whitelist/ad_gfw/feeds/)
主要收集广告拦截软件(AdGuard、Adblock)和代理软件(Crash、ShadowSocks)规则中的域名    


#### feeds列表
 - [adguard](https://adguard.com/en/welcome.html)
 - [easylist](https://easylist.to/)
 - [firebog](https://firebog.net/)
 - [fancyss](https://github.com/hq450/fancyss)      　# 科学上网
 - [gfwlist](https://github.com/gfwlist/gfwlist)
 - https://www.github.com/blackmatrix7/ios_rule_script
 - https://www.github.com/LM-Firefly/Rules
 - https://www.github.com/Hackl0us/SS-Rule-Snippet
 - https://www.github.com/ACL4SSR/ACL4SSR

### [alexa](modules/whitelist/alexa/feeds/)
主要收集常见活跃度较高的域名，参考来源
 - http://www.queryadmin.com/1566/download-csv-top-1-million-websites-popularity/
 - https://hackertarget.com/top-million-site-list-download/

#### feeds列表
 - [**Alexa**](https://www.alexa.com/)   
    https://s3.amazonaws.com/alexa-static/top-1m.csv.zip　　【2022年5月停止服务】
 - [**Cisco Umbrella**](https://s3-us-west-1.amazonaws.com/umbrella-static/index.html)      
    https://s3-us-west-1.amazonaws.com/umbrella-static/top-1m.csv.zip
 - [**Majestic**](https://majestic.com/reports/majestic-million)    
    https://downloads.majestic.com/majestic_million.csv
 -  ~~[**Statvoo**](https://statvoo.com/top/ranked)~~【已废弃】      
    https://statvoo.com/dl/top-1million-sites.csv.zip
 - [**Tranco**](https://tranco-list.eu/)     
    https://tranco-list.eu/top-1m.csv.zip
 - [**DomCop**](https://www.domcop.com/top-10-million-websites)       
    https://www.domcop.com/files/top/top10milliondomains.csv.zip
 - [**BuiltWith**](https://builtwith.com/top-1m)     
    https://builtwith.com/dl/builtwith-top1m.zip

### [govcn](modules/whitelist/govcn/)
以可信网站([四川省政府](https://www.sc.gov.cn/))为起始页
 - 从页面链接继续抓取，记录 URL 和标题。政府、教育类站点限制抓取页数，其他站点只抓首页，可选过滤常见大站。
 - 按主机名和可注册域名保存标题。


