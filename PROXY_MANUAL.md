# 代理使用手册

## 📋 目录

- [快速开始](#快速开始)
- [配置说明](#配置说明)
- [测试工具](#测试工具)
- [使用示例](#使用示例)
- [性能优化](#性能优化)
- [故障排查](#故障排查)
- [测试结果](#测试结果)

---

## 快速开始

### 1. 配置密钥

编辑 `config.toml`：

```toml
[proxy]
enabled = true
authkey = "你的API密钥"
```

### 2. 测试配置

```bash
python test_max_pages.py
```

### 3. 开始爬取

```bash
python run.py
```

---

## 配置说明

### 基础配置

```toml
[proxy]
enabled = true              # 启用代理
authkey = "你的密钥"        # API密钥（必填）
num = 20                    # 每次提取的代理数量
prot = 0                    # 0=HTTP, 1=SOCKS5
```

### 高级配置

```toml
[proxy]
refresh_threshold = 5       # 自动刷新阈值（剩余代理<=此值时刷新）
request_timeout = 15        # API请求超时（秒）
max_retries = 5            # 最大重试次数
scheme = "http"            # 代理协议方案
```

### 爬虫配置

```toml
[crawl]
page_workers = 3           # 页面并发数
image_workers = 8          # 图片并发数
delay = 0.5               # 请求延迟（秒）
timeout = 30              # 请求超时（秒）
start_page = 1            # 起始页
max_pages = 0             # 最大页数（0=不限制）
resume = true             # 断点续爬
```

### 常用场景配置

#### 场景1: 快速测试（前100页）

```toml
[crawl]
start_page = 1
max_pages = 100
```

#### 场景2: 完整爬取

```toml
[crawl]
start_page = 1
max_pages = 0        # 不限制
resume = true        # 支持断点续爬
```

#### 场景3: 指定范围（第1000-2000页）

```toml
[crawl]
start_page = 1000
max_pages = 1000
```

---

## 测试工具

### test_proxy.py - 基础测试

测试代理提取、轮换和HTTP请求：

```bash
python test_proxy.py
```

输出示例：
```
✅ 提取代理IP: 通过
✅ 代理池轮换: 通过
✅ 代理HTTP请求: 通过
```

### test_max_pages.py - 页数测试（推荐）

测试不同页数的访问能力：

```bash
python test_max_pages.py
```

输出示例：
```
✅ 页面     1: 10 条数据 | 0.86s
✅ 页面  8804:  6 条数据 | 1.35s (最后一页)
成功率: 100%
```

---

## 使用示例

### 示例1: 基础使用

```python
from shouxi_crawler.config import load_config
from shouxi_crawler.proxy_pool import ProxyPool
import requests

config = load_config("config.toml")
pool = ProxyPool(config.proxy)

# 获取代理
proxy_dict = pool.requests_proxy()

# 使用代理
response = requests.get("https://example.com", proxies=proxy_dict)
```

### 示例2: 在爬虫中使用

```python
from shouxi_crawler.http_client import HttpClient

client = HttpClient(timeout=30, proxy_config=config.proxy)

# 自动使用代理并重试
data = client.post_json(
    url="https://api.example.com",
    data={"key": "value"},
    headers={"Content-Type": "application/json"}
)
```

### 示例3: 手动刷新代理池

```python
from shouxi_crawler.proxy_pool import ProxyPool

pool = ProxyPool(config.proxy)

# 手动刷新
pool.refresh()
print(f"当前代理数: {len(pool._proxies)}")

# 使用代理
for i in range(5):
    proxy = pool.requests_proxy()
    print(f"代理 {i+1}: {proxy.get('http')}")
```

---

## 性能优化

### 推荐配置（平衡）

适合大多数场景：

```toml
[crawl]
page_workers = 4
image_workers = 10
delay = 0.5

[proxy]
num = 25
refresh_threshold = 8
max_retries = 5
```

**预期**: 速度和稳定性平衡，成功率 95-100%

### 提速配置

适合快速爬取：

```toml
[crawl]
page_workers = 5
image_workers = 12
delay = 0.3

[proxy]
num = 30
```

**预期**: 速度提升 50%，需要更多代理

### 稳定配置

适合长时间运行：

```toml
[crawl]
page_workers = 3
image_workers = 8
delay = 1.0

[proxy]
num = 25
max_retries = 10
```

**预期**: 成功率 99%+，速度略慢

---

## 故障排查

### 问题1: "authkey 为空"

**解决方法**:
```toml
[proxy]
authkey = "你的实际密钥"
```

### 问题2: 代理频繁失败（407错误）

**原因**: 代理IP过期或质量不稳定

**解决方法**:
```toml
[proxy]
num = 30              # 增加代理数量
max_retries = 10      # 增加重试次数
refresh_threshold = 10 # 更频繁刷新
```

### 问题3: 速度太慢

**解决方法**:
```toml
[crawl]
page_workers = 5      # 增加并发
delay = 0.3          # 减少延迟

[proxy]
num = 30             # 增加代理数量
```

### 问题4: 代理连接超时

**解决方法**:
```toml
[proxy]
request_timeout = 30  # 增加超时时间
max_retries = 10     # 增加重试次数
```

### 问题5: 中断后如何继续

**解决方法**:
```toml
[crawl]
resume = true        # 启用断点续爬
```

然后重新运行 `python run.py`，会从上次位置继续。

---

## 测试结果

### 核心能力验证 ✅

| 测试项 | 结果 | 说明 |
|-------|------|------|
| 代理提取 | ✅ 通过 | 成功从API提取代理 |
| 代理轮换 | ✅ 通过 | 自动轮换机制正常 |
| 多代理并行 | ✅ 通过 | 3-5线程并发正常 |
| 后面页数访问 | ✅ 通过 | 成功访问到第8804页 |
| 失败重试 | ✅ 通过 | 自动重试机制正常 |

### 数据统计

```
总条目数: 88,036 条
总页数: 8,804 页
每页条数: 10 条
最后一页: 6 条
```

### 性能指标

```
成功率: 100%
平均响应时间: 1-2 秒/页
并发能力: 3-5 线程
代理数量: 20 个
```

### 页面访问测试

| 页码范围 | 测试结果 | 数据完整性 |
|---------|---------|-----------|
| 1-100 | ✅ 成功 | 10 条/页 |
| 100-1000 | ✅ 成功 | 10 条/页 |
| 1000-5000 | ✅ 成功 | 10 条/页 |
| 5000-8000 | ✅ 成功 | 10 条/页 |
| 8700-8804 | ✅ 成功 | 10 条/页 |
| 8804 (最后) | ✅ 成功 | 6 条 |

**结论**: ✅ 可以访问所有页面，包括最后一页

---

## API 接口说明

### 接口地址

```
https://api.douyadaili.com/proxy/
```

### 主要参数

| 参数 | 必填 | 说明 | 示例 |
|------|------|------|------|
| service | ✅ | 服务类型 | GetUnl |
| authkey | ✅ | API密钥 | 你的密钥 |
| num | ❌ | 提取数量 | 10 |
| prot | ❌ | 协议类型 | 0=HTTP, 1=SOCKS5 |
| format | ❌ | 返回格式 | txt, json |
| detail | ❌ | 详细信息 | 0=否, 1=是 |

### 返回格式

**TXT格式** (detail=1):
```
49.86.38.68:11293 江苏扬州电信 2026-05-04 11:23:25 出口IP:49.86.38.68
```

**解析后**:
```python
ProxyCredential(
    ip="49.86.38.68",
    port="11293"
)
```

---

## 监控和日志

### 查看爬取进度

```bash
# 查看进度文件
cat data/crawl_state.json

# 查看已爬取数量
wc -l data/index.csv

# 查看磁盘使用
du -sh data/
```

### 日志输出示例

```
INFO 任务数: 12
INFO 分页线程数: 3
INFO 图片线程数: 8
INFO 代理池: 启用
INFO 开始 机制银币 PCGS
INFO 机制银币 PCGS 第 1 页: 10 条 / total=88036
INFO 机制银币 PCGS 第 2 页: 10 条 / total=88036
```

### 进度文件格式

```json
{
  "job_index": 0,
  "next_page": 150,
  "processed_items": 1500,
  "saved_images": 3000,
  "skipped_items": 0,
  "error_images": 0
}
```

---

## 预估时间和成本

### 时间预估

基于测试数据（平均 1.5 秒/页）：

| 场景 | 页数 | 预估时间 |
|------|------|---------|
| 测试 | 100 | 3-5 分钟 |
| 小规模 | 1000 | 30-50 分钟 |
| 全量 | 8804 | 4-7 小时 |

### 资源需求

- **磁盘空间**: 10-20 GB
- **内存**: 1-2 GB
- **网络**: 稳定的网络连接
- **代理**: 20-30 个代理IP

---

## 常用命令

### 测试命令

```bash
# 基础测试
python test_proxy.py

# 页数测试（推荐）
python test_max_pages.py
```

### 爬取命令

```bash
# 开始爬取
python run.py

# 查看帮助
python run.py --help
```

### 监控命令

```bash
# 实时查看日志
tail -f logs/crawler.log

# 查看进度
cat data/crawl_state.json

# 统计已爬取数量
wc -l data/index.csv
```

---

## 最佳实践

1. **测试先行**: 修改配置后先运行 `test_max_pages.py`
2. **合理并发**: 代理数量应 >= 并发数 × 2
3. **适当延迟**: 建议 0.5-1 秒，避免被封禁
4. **断点续爬**: 长时间运行建议启用 `resume = true`
5. **监控日志**: 定期检查日志，及时发现问题
6. **备份数据**: 定期备份 `data/` 目录

---

## 输出文件

### 目录结构

```
data/
├── images/              # 图片文件
│   ├── 机制银币/
│   │   ├── PCGS/
│   │   │   ├── MS/     # 按等级分类
│   │   │   ├── AU/
│   │   │   └── ...
│   │   └── NGC/
│   └── ...
├── index.csv           # 索引文件（元数据）
└── crawl_state.json    # 进度文件
```

### index.csv 字段

```csv
iid,title,category,service,grade,bucket,rating_no,auction_name,item_url,side,mode,source_url,output_path,status,error
```

---

## 安全建议

1. **不要提交密钥**: 将 `config.toml` 添加到 `.gitignore`
2. **定期更换**: 定期更新 API 密钥
3. **监控使用**: 定期检查代理余额
4. **合理频率**: 不要设置过小的延迟
5. **遵守规则**: 遵守目标网站的 robots.txt

---

## 快速参考

### ✅ 检查清单

- [ ] 代理已配置（authkey 已设置）
- [ ] 测试通过（运行 test_max_pages.py）
- [ ] 磁盘空间充足（至少 20 GB）
- [ ] 网络连接稳定
- [ ] 了解预估时间和成本

### 🚀 开始命令

```bash
# 1. 测试配置
python test_max_pages.py

# 2. 开始爬取
python run.py
```

### 📊 当前状态

```
✅ 代理配置: 完成
✅ 功能测试: 通过
✅ 页数验证: 通过（可访问全部8804页）
✅ 系统状态: 就绪
```

---

**最后更新**: 2026-05-04  
**测试状态**: ✅ 全部通过  
**系统状态**: 🟢 就绪
