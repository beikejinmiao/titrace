# titrace 开发指南

## 先选接入位置

[主入口](titrace.py)按位置参数选择服务。`whitelist` 启动四个白名单进程，`blocklist` 启动一个黑名单进程，`all` 或省略参数会启动两者。父进程统一确定采集日期，等待全部结束后检查退出码。两个服务独立判断能否汇总。任一子进程失败时返回非零退出码。重合审查单独运行，采集流程不自动裁决冲突。

| 模块 | 数据及用途 | 接入方式 |
| --- | --- | --- |
| [ad_gfw](modules/whitelist/ad_gfw/main.py) | 广告、代理规则和 hosts 等来源中的域名，属于白/灰名单候选 | 多源。参考 [easylist.py](modules/whitelist/ad_gfw/feeds/easylist.py)，返回 `(hosts, failed_urls)` |
| [alexa](modules/whitelist/alexa/main.py) | 排名类 CSV 或压缩包中的域名 | 多源。参考 [tranco.py](modules/whitelist/alexa/feeds/tranco.py)，返回按来源顺序排列的列表 |
| [icp](modules/whitelist/icp/main.py) | NodeSeek 文本列表，跳过 `#` 注释 | 单源。覆盖 `fetch()`，逐行产出 |
| [tihub](modules/whitelist/tihub/main.py) | PhishDestroy 的 `allowlist.json` | 单源。覆盖 `fetch()`，读取 JSON 数组 |
| [govcn](modules/whitelist/govcn/main.py) | 从种子网站递归提取链接和标题 | 独立流程。继承 `AbstractManager`，使用线程、队列和定时保存，需预备布隆过滤器 |
| [blocklist](modules/blocklist/core.py) | PhishDestroy 的 `list.txt`、本地 Stamparm trails | 两个来源并发生成分表，再汇总成一份 CSV |

同一上游可以同时提供两类名单。PhishDestroy 的允许列表归 `whitelist/tihub`，拦截列表归 `blocklist/phishdestroy`。规则中出现某个主机名本身不足以判定它可信。

## 白名单的执行与文件约定

[FeedsManager](modules/whitelist/core.py) 的默认调用链如下。

```text
start(refresh=True)
  ├─ _init_env()         清空并重建该模块、该日期的下载目录
  ├─ run()               由具体 Manager 组织处理
  │    ├─ fetch()        并发调用各 feed，或由单源模块自行下载
  │    └─ add_host()     收集主机名、可注册域名及来源
  ├─ save_sources()      写入模块来源 CSV
  └─ _save_host()        仅写入非空集合
```

- 下载目录为 `download/whitelist/<模块>/<YYYYMMDD>/<来源>/`。日期默认取本地当天。
- 结果目录为 `resources/whitelist/<模块>/`。以 `www.example.co.uk` 和 `img.example.co.uk` 为例，`<模块>.host.<日期>.txt` 保留两条主机名，`<模块>.<日期>.txt` 只保留一条 `example.co.uk`。
- `add_host(host, source=feed)` 缓存主机名对应的可注册域名，使用 `tldextract` 的 `top_domain_under_public_suffix`。每次命中都记录来源，包括已有的主机名和同一主域下的其他子域。只有新增可注册域名时才返回该域名。多源模块使用 feed 文件名，单源模块用 `__info__`，当前分别是 `nodeseek` 和 `phishdestroy`。
- [公共工具](utils/domain_list.py) 每个进程缓存一次 [动态域名清单](resources/ddns.txt)。`add_host()` 在记录主机名前排除精确匹配项。白名单将清单传给 `tldextract` 的 `extra_suffixes`，例如 `www.company.ddns.net` 归入 `company.ddns.net`。旧分表若已归并为平台域名，需要从原始主机名重建才能恢复用户域名。
- [summary.py](modules/whitelist/summary.py) 对来源分表中的域名统一小写、IDNA 编码和格式校验，保留原有模块 TXT 的语义。每个进程写自己的 `<模块>.sources.<日期>.csv`，只向父进程提供文件路径。模块无有效域名或缺少来源时会失败。部分 URL 失败但模块仍有数据时，沿用原有来源的处理方式，需结合失败日志检查覆盖率。
- 四个白名单进程全部成功，父进程才读取本次指定的四份分表。[公共工具](utils/domain_list.py) 对重复的 `ioc` 分别合并 `category` 和 `source`，用英文逗号分隔。两个标签列独立排序，不能按位置配对。汇总 CSV 与纯域名 TXT 由同一份排序结果生成。文件示例见 [README](README.md)。
- [writer()](utils/filedir.py) 在 Manager 中按传入顺序写 UTF-8 文本，集合来源的顺序不保证稳定。字典写 JSON，例如 `govcn` 的标题映射。`ad_gfw` 另存 `ad_gfw.failed_urls.<日期>.json`，键为 URL，值为失败原因。
- 同日重跑可能覆盖结果。若集合为空，旧的 host 或域名文件可能仍在。排查时对照 `titrace.log` 的保存记录与失败清单。
- `start(refresh=False)` 只把下载目录中的数据文件逐行交给 `add_host()`，跳过各源解析及保存。CSV、JSON、规则文件不能靠这个开关还原正式结果。

## 新增数据源的建议规范

1. **选择模块。** 同类多源放到 `modules/whitelist/<模块>/feeds/<来源>.py`。使用小写下划线命名，保留 `__url__`、`__info__` 和 `fetch(outdir=None)`。加载器按 `^[^_].+\.py$` 发现文件，通过 [importc](libs/construct.py) 导入函数。文件名主体至少两个字符，前缀 `_` 可停用来源，如 `_statvoo.py`。避免导入时执行下载。
2. **遵守返回格式。** `ad_gfw` 复用 [crawl()](modules/whitelist/ad_gfw/base.py)，逐行的 `extract(text)` 返回集合，失败信息用字典。排名数据复用 [alexa/base.py](modules/whitelist/alexa/base.py)，明确表头、域名列和是否解压。多个 feed 在线程池中运行，Manager 统一汇总，单个 feed 不直接写最终名单。
3. **复用下载与配置。** 优先使用 [download()](libs/web/downloader.py)，接受调用方传入的 `outdir`。路径来自 [conf/paths.py](conf/paths.py)，代理和超时由 [YAML](conf/titrace.yaml) 经 [config.py](conf/config.py) 提供，日志使用 [logger](libs/logger.py)。单源优先从 `self.download_home` 派生路径，避免单独计算日期。
4. **先检查响应，再解析。** [RespFileInfo](libs/web/pywget.py) 在下载中断时也可能有 `filepath`。新源默认检查 `success` 和路径，确认解压成功后才按 `(压缩包路径, 数据文件列表)` 取值，并处理空列表。普通文件路径是字符串。记录可预期的失败，未捕获的异常会从 `future.result()` 传到整个模块。
5. **按源解释内容。** 先处理注释、编码、规则分隔符、通配符和前导点，再决定传给 `add_host()` 的值。保留有业务含义的范围差异，避免把整行规则、URL、空值或 CSV 表头写成 host。文本和 JSON 可复用 [reader_g()、load_json()](utils/filedir.py)。
6. **独立模块按需注册。** 新模块在 `main.py` 定义 `XxxManager`，用 `super().__init__('<模块>', date=date)` 初始化并实现 `run()`。单源覆盖 `fetch()` 后，添加 `feeds/*.py` 不会自动生效。只有需要默认调度的新 Manager 才加入 `titrace.py`。

## 黑名单采集与分类

运行命令和路径见 [README](README.md)。黑名单的调度、来源解析和 CSV 处理分工如下。

- [titrace.py](titrace.py) 的 `run_blocklist()` 并发启动各来源，全部成功后调用 `merge_sources()` 更新总表。新增来源时在这里注册。
- `modules/blocklist/<来源>/main.py` 中的子类继承 [BlockManager](modules/blocklist/core.py)，实现 `run()`，逐条产出 `(ioc, category, organization)`。来源只负责采集和解析，允许同一个域名多次出现。
- [core.py](modules/blocklist/core.py) 使用 pandas 汇总标签、读写分表和总表。先写临时文件，成功且非空才替换目标文件。回读使用 `pd.read_csv(path, dtype=str, keep_default_na=False)`，保留空字符串及带前导零的组织名。

两个来源均跳过空行、以 `#` 开头的注释和空白后的行尾注释。域名统一小写并去掉末尾的根标签点。每个分表和合并表内，一个域名仅占一行。

- 来源在产出记录前调用 `is_block_domain()`。先精确排除动态域名清单中的条目，再用离线公共后缀表区分主域和子域。此处不要添加动态域名后缀，否则会将 `a.ddns.net` 误判为短主域。仅对没有子域的记录检查主体长度，IDNA 解码后须超过两个字符。
- Stamparm 只接收整条为域名的 IoC。国际化域名通过 IDNA 转成 ASCII，检查每段长度为 1 至 63、总长不超过 253、字符和连字符位置合法，再使用 `tldextract` 自带的离线公共后缀表确认存在可注册域名。无需联网解析 DNS。保留完整子域，不从 URL、端口地址或通配符中截取域名。
- `category` 和 `organization` 分别取所有命中文件的非空标签并集。分表和总表写出前均用 `normalize_tags()` 按英文逗号拆分、去除首尾空白、转小写并去重。同一域名下，类别优先保留两列共有的标签，例如类别为 `generic,miner` 时，组织 `miner,pripyat` 只保留 `pripyat`。两列独立排序，标签的位置不对应。PhishDestroy 与 Stamparm 重合时，合并表额外保留 `phish` 类别和 `phishdestroy` 组织。使用 pandas 读取 CSV 后再拆分字段内的标签。

[PhishDestroy](modules/blocklist/phishdestroy/main.py) 从 `list.txt` 获取主机名，统一输出 `phish` 和 `phishdestroy`。[Stamparm](modules/blocklist/stamparm/main.py) 只处理 `STAMPARM_TRAILS_SOURCE_DIR` 下的 `.txt`。若其父目录为 Git 仓库，使用本地 `git archive` 读取已提交的 `HEAD:malware`，不拉取远端、不修改工作区。普通目录读取磁盘文件。

Stamparm 的 `organization` 取自文件名中的组织或家族标识，不代表已独立验证的攻击者身份。

| 文件名 | category | organization | 解析方式 |
| --- | --- | --- | --- |
| `android_besyria.txt` | android | besyria | 已知类别优先，按首个下划线拆分 |
| `apt_30.txt` | apt | apt30 | 纯数字 APT 编号补上 apt |
| `apt_barium.txt` | apt | barium | 非纯数字标识原样保留 |
| `generic_nemesiis.txt` | generic | nemesiis | 已知类别优先 |
| `elf_openssh_backdoorkit.txt` | elf | openssh_backdoorkit | 保留复合名称 |
| `anubis_ransomware.txt` | ransomware | anubis | 已知类型后缀作为类别 |
| `interlock-2.txt` | malware | interlock | 数字分片与主文件合并去重 |
| `hacking_team.txt` | malware | hacking_team | 无已知分类时使用目录类别并保留完整家族名 |
| `generic.txt` | generic | 空 | 只有类别时不推断组织 |

## 独立审查与测试

[compare_lists.py](tools/compare_lists.py) 独立读取汇总 CSV 和 [动态域名清单](resources/ddns.txt)，不导入业务模块。白名单输入应为每个可注册域名一行的汇总表。脚本分块读取黑名单，使用与白名单相同的公共后缀和动态域名规则，保留主域和原始主机名的对应关系。默认分别取两个目录中日期最新的汇总表，可能跨日。复核特定批次时显式指定两份文件。

运行 `python -m unittest discover -s tests -p "test_*.py" -v` 可离线验证来源标签、域名校验、聚合、启动参数、失败保护和审查报告。测试以临时目录和本地样例代替全量下载。

## 离线验证与已知问题

本地核对环境为 Python 3.11.9，依赖见 [requirements.txt](requirements.txt)。现有 [tests](tests/) 包含依赖本机路径或导入即联网的实验脚本。新增测试建议使用临时目录、模拟下载响应和 `tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)`，同时隔离调用全局 `tldextract.extract` 的解析函数。

至少覆盖正常样例、重复和空值、同一域名下的不同主机、下载失败与部分文件、输出文件名和内容。多源还应验证新文件能被发现、返回值能被 Manager 汇总。测试时不要将 `_init_env()` 指向已有下载目录。

| 已观察到的行为 | 开发时的检查点 |
| --- | --- |
| [find_domains()](libs/regex.py) 的匹配模式以 `$` 结尾，带尾部 `^` 的域名规则无结果，多行输入也会漏掉前面的域名 | 为规则结尾和多行内容分别准备样例，核对误收和漏收 |
| [githubzip](modules/whitelist/ad_gfw/feeds/githubzip.py) 下载失败后仍访问 `filepath[1]`，可触发 `TypeError`。[webpage](modules/whitelist/ad_gfw/feeds/webpage.py) 写入未创建的目录会失败 | 分别模拟无文件、空压缩包、首次运行 |
| `alexa.load(top=2)` 在三行样例中返回三行，`.loc` 包含右端点 | 对排名截断验证实际条数 |
| [布隆过滤器工具](tools/alexa_bloom.py) 读取 `resources/whitelist/whitelist.txt`，仓库维护的文件位于 `resources/whitelist.txt` | 启用 `govcn` 前核对输入和 `resources/whitelist/top-1m-sites.blm` 的位置 |

### 解析回归样例

在本地 `20261229/adguard/2.txt` 快照中，逐行调用 [adguard.extract()](modules/whitelist/ad_gfw/feeds/adguard.py) 时，形如 `||example.com^` 的 67,636 行简单域名规则均返回空集合。该数字按行统计，同一域名可能经其他规则或来源收录。
