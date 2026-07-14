# 中证1000成分股历史数据批量下载

使用 [akshare](https://github.com/akfamily/akshare) + [Baostock](http://baostock.com) 批量下载中证1000全部成分股的日K历史数据。

---

## 版本说明

本项目提供两个版本脚本，根据你的网络环境选择：

| 版本 | 脚本文件 | 数据源 | 适用场景 |
|------|---------|--------|---------|
| **Baostock 版** | `download_csi1000_hist_baostock.py` | Baostock | **推荐** — 兼容性强，当前网络可用 |
| **东方财富版** | `download_csi1000_hist.py` | 东方财富 | 字段最全，但部分网络环境被拦截 |

> 💡 **建议**：如果你运行东财版本报错 `RemoteDisconnected`，直接切 Baostock 版本。

---

## Baostock 版本特点

- **兼容性强**：在当前被代理限制的网络环境下仍可正常使用
- **字段完整**：date, open, high, low, close, volume, amount, turn, pctChg
- **自动计算**：
  - `流通股数` = 成交量 / (换手率 / 100)
  - `流通市值` = 收盘价 × 流通股数
- **复权支持**：前复权 / 后复权 / 不复权
- **断点续传**：中断后重新运行自动跳过已下载
- **反爬虫友好**：每次请求间隔 5 秒
- **汇总报告**：自动生成 `_summary_baostock.csv`

---

## 环境要求

- Python 3.9+
- macOS / Linux / Windows

---

## 安装依赖

```bash
pip install -r requirements.txt
```

---

## 快速开始

### Baostock 版本（推荐）

```bash
python download_csi1000_hist_baostock.py
```

数据保存在 `./csi1000_hist_data/` 目录。

### 东方财富版本（网络正常时使用）

```bash
python download_csi1000_hist.py
```

---

## 参数配置

在脚本头部修改以下参数：

```python
OUTPUT_DIR = Path("./csi1000_hist_data")   # 数据保存目录
SLEEP_SECONDS = 5                              # 每次请求间隔（秒）
ADJUSTFLAG = "2"                               # Baostock: 2=前复权, 1=后复权, 3=不复权
START_DATE = "19900101"                      # 起始日期
END_DATE = "20500101"                        # 结束日期
```

---

## 运行时间估算

- 中证1000共 **1000 只**股票
- 每只间隔 **5 秒**
- 纯下载时间 ≈ **83 分钟**（约 1.4 小时）
- 实际耗时约 **2~3 小时**（含网络波动和异常处理）

**建议**：晚上挂机运行，或周末批量下载。

---

## 输出文件结构

```
csi1000_hist_data/
├── 000001.csv          # 平安银行
├── 000002.csv          # 万科A
├── 600519.csv          # 贵州茅台
├── ...
├── _summary_baostock.csv    # 下载汇总表
├── _progress_baostock.json  # 断点续传进度
├── _download_baostock.log   # 运行日志
└── _constituents.csv        # 成分股缓存（akshare 获取失败时使用）
```

### Baostock 版本 CSV 字段

| 字段 | 说明 | 示例 |
|------|------|------|
| 日期 | 交易日 | 2025-01-02 |
| 股票代码 | Baostock 格式 | sh.600519 |
| 股票名称 | 中文名 | 贵州茅台 |
| 开盘 | 开盘价 | 1435.70 |
| 收盘 | 收盘价 | 1408.42 |
| 最高 | 最高价 | 1444.91 |
| 最低 | 最低价 | 1400.42 |
| 成交量 | 成交股数 | 40631800 |
| 成交额 | 成交金额（元） | 7490883773.19 |
| 换手率 | 换手率（%） | 0.3983 |
| 涨跌幅 | 日涨跌幅（%） | -2.3622 |
| 流通股数 | 推算流通股数 | 1,256,067,787 |
| 流通市值 | 流通市值（元） | 1,769,999,999,999 |
| 数据日期 | 下载日期 | 2025-07-14 |

### 流通股数 / 流通市值计算原理

Baostock 不提供直接的 `outstanding_share`（流通股数），但提供了：
- `volume`：成交量（股）
- `turn`：换手率（%）

根据公式：
```
换手率 = 成交量 / 流通股数
=> 流通股数 = 成交量 / (换手率 / 100)
=> 流通市值 = 收盘价 × 流通股数
```

> ⚠️ 注意：对于换手率异常（如 IPO 首日、停牌日）的数据，计算结果可能偏大。脚本已使用前向填充（ffill）处理缺失值。

---

## 断点续传

如果下载中途被中断，重新运行脚本即可：

```bash
python download_csi1000_hist_baostock.py
```

脚本会自动读取 `_progress_baostock.json`，跳过已下载的股票，从断点继续。

---

## 常见问题

### Q: 下载失败的股票怎么办？
失败的股票会被记录在 `_progress_baostock.json` 的 `failed` 列表中。你可以：
1. 删除 `failed` 条目，重新运行脚本
2. 或手动用 Baostock 单独查询

### Q: 想下载其他指数（如沪深300、中证500）？
修改脚本中的指数代码：
```python
# 中证1000
constituents = ak.index_stock_cons_csindex(symbol="000852")

# 沪深300
constituents = ak.index_stock_cons_csindex(symbol="000300")

# 中证500
constituents = ak.index_stock_cons_csindex(symbol="000905")
```

### Q: 下载太慢可以调小间隔吗？
Baostock 官方限制每秒最多 3 次请求。建议保持 **5 秒**间隔，避免触发频率限制。如需加速，可改为 **3 秒**（修改 `SLEEP_SECONDS = 3`）。

### Q: Baostock 登录失败？
Baostock 无需账号密码，但需要联网。如果登录失败，请检查网络连接。Baostock 服务器地址：`http://baostock.com`

---

## 技术栈

- [akshare](https://github.com/akfamily/akshare) — 指数成分股列表
- [Baostock](http://baostock.com) — 股票历史行情数据
- [pandas](https://pandas.pydata.org/) — 数据处理

---

## 免责声明

本脚本仅用于学习和研究，数据来源于公开网站，不构成任何投资建议。请遵守相关网站的使用条款，合理控制请求频率。

---

## License

MIT
