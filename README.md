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

## 域名过滤

黑白名单都按 [动态域名清单](resources/ddns.txt) 精确排除平台域名。清单每行一个完整域名，修改后下次启动生效。白名单和重合审查把清单中的域名当作额外后缀，按平台下的用户域名汇总。

黑名单还会排除主体长度不超过两个字符的可注册域名本身。长度只计算公共后缀前的那一段，国际化域名按解码后的字符数计算。子域名不受长度限制。

| 输入 | 黑名单 | 白名单汇总 |
| --- | --- | --- |
| `ed.cc` | 移除 | `ed.cc` |
| `xyz.ed.cc` | `xyz.ed.cc` | `ed.cc` |
| `ab.co.uk` | 移除 | `ab.co.uk` |
| `ddns.net` | 移除 | 移除 |
| `company.ddns.net` | `company.ddns.net` | `company.ddns.net` |
| `www.company.ddns.net` | `www.company.ddns.net` | `company.ddns.net` |

## 白名单汇总

执行 `python titrace.py whitelist`。四个模块均成功后，在 `resources/whitelist/` 下生成两份按可注册域名去重、排序的文件。

| 文件 | 用途 |
| --- | --- |
| `whitelist.YYYYMMDD.csv` | `ioc` 为可注册域名，`category` 为命中的模块，`source` 为具体 feed 名 |
| `whitelist.YYYYMMDD.txt` | 每行一个域名，无表头，与 CSV 的 `ioc` 列顺序一致 |

同一域名的多个模块和来源各自去重，以英文逗号分隔。例如，`news.example.co.uk` 和 `www.example.co.uk` 均归入 `example.co.uk`。

```csv
ioc,category,source
example.co.uk,"alexa,icp,tihub","nodeseek,phishdestroy,umbrella"
```

各模块原有的主机名和域名 TXT 继续保留。需要核对某个模块的来源时，查看 `resources/whitelist/<模块>/<模块>.sources.YYYYMMDD.csv`。

## 独立审查黑白名单重合

执行 `python tools/compare_lists.py`。脚本分别选择最近日期的黑名单和白名单汇总 CSV，在终端显示输入文件和重合数量。它只生成审查报告，不启动采集或修改名单。也可以显式指定文件和结果目录。

```bash
python tools/compare_lists.py --whitelist resources/whitelist/whitelist.20261229.csv --blocklist resources/blocklist/blocklist.20261230.csv --output-dir resources/review
```

| 默认输出 | 内容 |
| --- | --- |
| `resources/review/overlap.csv` | 每个重合的可注册域名一行，含双方标签、黑名单主机名数量和主域是否直接命中 |
| `resources/review/overlap.details.csv` | 每条匹配的黑名单记录一行，保留原始 `block_ioc` 及其标签 |

脚本把黑名单主机名归并到可注册域名后再比对。例如，只有 `bad.example.org` 在黑名单，而 `example.org` 在白名单时，报告中 `block_root_match` 为 `False`。对共享托管和动态域名服务，应结合明细审查，避免将单个子域的风险扩大到整个主域。

## 黑名单

输出为 UTF-8 CSV，表头为 `ioc,category,organization`。两个来源分别保存，全部成功后更新当日合并文件。

| 数据 | 输出路径 |
| --- | --- |
| 两个来源合并 | `resources/blocklist/blocklist.YYYYMMDD.csv` |
| PhishDestroy | `resources/blocklist/phishdestroy/phishdestroy.YYYYMMDD.csv` |
| Stamparm | `resources/blocklist/stamparm/stamparm.YYYYMMDD.csv` |

PhishDestroy 下载 [list.txt](https://raw.githubusercontent.com/phishdestroy/destroylist/main/list.txt)，类别为 `phish`，组织为 `phishdestroy`。Stamparm 只读取 [本地路径](conf/paths.py) 指定的 `../trails/malware/`。Git 仓库使用本地 `HEAD` 快照，不包含未提交的改动，普通目录直接读取 `.txt`。

Stamparm 只保留经过格式和公共后缀校验的完整域名，保留子域层级，跳过 URL、IP、端口、通配符等其他指标。分表和合并表均按域名去重。类别和组织标签去掉首尾空白、统一小写、去重排序。同一标签在两列中都出现时只保留在 `category` 中。多值以英文逗号分隔，pandas 写入时自动为含逗号的字段添加双引号。例如，同一域名出现在 `android_besyria.txt`、`apt_30.txt` 和 PhishDestroy 时，合并表中只写一行。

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
 - [**DomCop**](https://www.domcop.com/top-10-million-websites) 仅取[原始排名表](https://openpagerank.keywordseverywhere.com/downloads/top10milliondomains.csv.zip)前 50 万条，再按可注册域名过滤、去重。
 - [**BuiltWith**](https://builtwith.com/top-1m)     
    https://builtwith.com/dl/builtwith-top1m.zip
 - [**NetAPI**](https://netapi.com/top-1-mln-websites/)     
    https://netapi.com/netapi_top1mln.csv

### [govcn](modules/whitelist/govcn/)
以可信网站([四川省政府](https://www.sc.gov.cn/))为起始页
 - 从页面链接继续抓取，记录 URL 和标题。政府、教育类站点限制抓取页数，其他站点只抓首页，可选过滤常见大站。
 - 按主机名和可注册域名保存标题。


