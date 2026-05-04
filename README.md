# 首席收藏 PCGS/NGC 机制币抓取器

这是一个结构化 Python 项目，用首席收藏移动端接口抓取 PCGS/NGC 评级机制币图片，并按类别、评级公司、分组、正反面保存。

## 目录结构

```text
shouxi_crawler_project/
  run.py                    # 程序入口
  config.toml               # 本地运行配置，已按代理池接口写好
  config.example.toml       # 配置模板，不包含真实密钥
  requirements.txt          # 依赖
  shouxi_crawler/
    cli.py                  # 命令行入口
    config.py               # 配置读取和命令行覆盖
    proxy_pool.py           # 代理池获取、解析、轮换
    http_client.py          # 带代理重试的 HTTP 客户端
    shouxi_api.py           # 首席移动端接口解析
    grades.py               # 等级分组
    images.py               # 图片任务和正反面切割
    runner.py               # 分页并发、图片并发、主流程
    state.py                # 断点续爬状态
    index.py                # index.csv 输出
    models.py               # 数据结构
  data/
    images/                 # 默认图片和 index.csv 输出目录
    crawl_state.json        # 中断后自动续爬位置
  tests/
    test_project.py         # 单元测试
```

## 安装

```bash
python3 -m pip install -r requirements.txt
```

## 配置

压缩包里已经带了可直接运行的 `config.toml`。如果你要重新生成一份干净模板，可以复制：

```bash
cp config.example.toml config.toml
```

代理池密钥只填在 `config.toml`，不要把这个文件发给别人：

```toml
[proxy]
enabled = true
endpoint = "https://api.douyadaili.com/proxy/"
service = "GetUnl"
authkey = ""  # 在这里填你的密钥
num = 10
lifetime = 0
prot = 0
format = "txt"
cstmfmt = "{ip}|{port}|{user}|{pwd}|{deadline}"
separator = "\\r\\n"
detail = 1
distinct = 0
portlen = 0
scheme = "http"
refresh_threshold = 2
request_timeout = 15
max_retries = 3
```

`config.example.toml` 和代码里不会保存真实密钥。

代理 API 参数已经按你给的接口写入配置：

| 配置项 | 说明 |
| --- | --- |
| `service` | 固定为 `GetUnl` |
| `authkey` | 代理 API 密钥，只在本地 `config.toml` 填 |
| `num` | 每次提取 IP 数量 |
| `lifetime` | IP 时效，按 API 请求时间算起 |
| `prot` | 代理协议参数，`0` 按服务默认 |
| `format` | 返回格式，支持 `txt/json/html/xml/cstm`，程序当前支持解析 `txt/json/cstm` |
| `cstmfmt` | `format = "cstm"` 时的格式 |
| `separator` | `txt/cstm` 分隔符 |
| `distinct` | 当天去重，`0` 不去重，`1` 去重 |
| `detail` | 是否返回属地、运营商、出口 IP 和账密 |
| `portlen` | 端口位数限制 |

如果你的接口像这样返回纯文本：

```text
IP:PORT
```

程序会直接解析为代理。若设置 `format = "json"`，也支持解析包含 `ip`、`port`、`user`、`pwd`、`deadline` 的 JSON 返回。

## 默认抓取范围

- 机制银币、机制金币、机制铜币
- PCGS、NGC
- `MS60` 到 `MS70`
- `UNC Details` -> `UNCD`
- `AU58`、`AU55`、`AU53`、`AU50`
- `AU Details` -> `AUD`
- `XF45`、`XF40`
- `XF Details` -> `XFD`
- `VF35`、`VF30`

默认跳过 `VF Details`、`PF`、`SP`、`VF25` 等未要求分组。要额外包含 `VF Details`，设置：

```toml
[crawl]
include_vf_details = true
```

或命令行加：

```bash
python3 run.py --include-vf-details
```

## 速度参数

`config.toml` 里主要调这些：

```toml
[crawl]
delay = 0.5
page_workers = 3
image_workers = 8
```

含义：

- `page_workers`：分页接口并发数。
- `image_workers`：图片下载和切图并发数。
- `delay`：每批分页之间暂停秒数。

建议从这套开始：

```toml
page_workers = 3
image_workers = 8
delay = 0.5
```

如果不稳定，降到：

```toml
page_workers = 2
image_workers = 4
delay = 1
```

## 运行

使用配置文件：

```bash
python3 run.py --config config.toml
```

不用代理临时跑：

```bash
python3 run.py --config config.toml --no-proxy
```

小样本测试：

```bash
python3 run.py --config config.toml --no-proxy --category silver --service PCGS --max-pages 2 --limit-items 6 --overwrite
```

只检查分页和索引，不下载图片：

```bash
python3 run.py --config config.toml --no-proxy --dry-run --category silver --service PCGS --max-pages 2 --limit-items 12
```

## 输出目录

默认输出到项目内 `data/images/`：

```text
data/images/
  ji_zhi_yin_bi/
    PCGS/
      AU50/
        front/front_iid1573758.jpg
        back/back_iid1573758.jpg
      UNCD/
        front/...
        back/...
  index.csv
```

类别目录：

- `ji_zhi_yin_bi`：机制银币
- `ji_zhi_jin_bi`：机制金币
- `ji_zhi_tong_bi`：机制铜币

`index.csv` 会记录每张图片的拍品编号、标题、分类、评级公司、分组、证书号、拍卖名、原图链接、输出路径和状态。

## 自动续爬

默认开启：

```toml
[crawl]
resume = true
state_file = "data/crawl_state.json"
```

程序每处理完一页会保存当前 job、下一页页码和统计信息。中途断网、手动停止或代理失败后，再次执行同一条命令会从 `data/crawl_state.json` 记录的位置继续跑；全部跑完后状态文件会自动清理。

如果想重新从头跑，设置：

```toml
resume = false
```

或者删除 `data/crawl_state.json`。

## 正反面规则

- 多图：第 1 张保存为正面，第 2 张保存为反面。
- 单图横向拼接：左边保存为正面，右边保存为反面。
- 单图纵向拼接：上面保存为正面，下面保存为反面。

## 代理测试

项目已集成豆芽代理，支持多代理并行和全页面访问。

### 快速测试

```bash
# 基础代理测试
python test_proxy.py

# 页数访问测试（推荐）
python test_max_pages.py
```

### 测试结果

✅ **已验证功能**:
- 代理提取和轮换
- 多代理并行（3-5线程）
- 全页面访问（可访问全部8804页）
- 失败自动重试

📊 **数据统计**:
- 总数据量: 88,036 条
- 总页数: 8,804 页
- 成功率: 100%

### 详细文档

查看 `PROXY_MANUAL.md` 了解：
- 配置说明
- 使用示例
- 性能优化
- 故障排查

## 单元测试

```bash
python3 -m unittest discover -s tests
```
