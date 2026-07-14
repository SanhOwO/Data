# 中证1000成分股历史数据批量下载

使用 [akshare](https://github.com/akfamily/akshare) 从**东方财富**批量下载中证1000全部成分股的日K历史数据。

---

## 功能特点

- **数据源**：东方财富（字段最全：开盘、收盘、最高、最低、成交量、成交额、振幅、涨跌幅、涨跌额、换手率）
- **复权支持**：前复权（qfq）/ 后复权（hfq）/ 不复权（可选）
- **断点续传**：中断后重新运行自动跳过已下载的股票
- **反爬虫友好**：每次请求间隔 5 秒，避免被目标网站限制
- **错误处理**：自动跳过退市/停牌/数据缺失的股票
- **汇总报告**：下载完成后自动生成 `_summary.csv`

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

## 使用方式

```bash
python download_csi1000_hist.py
```

数据将保存在 `./csi1000_hist_data/` 目录下，每只成分股一个 CSV 文件。

---

## 参数配置

在脚本头部修改以下参数：

```python
OUTPUT_DIR = Path("./csi1000_hist_data")   # 数据保存目录
SLEEP_SECONDS = 5                              # 每次请求间隔（秒）
ADJUST = "qfq"                                 # 复权方式：qfq / hfq / ""
START_DATE = "19700101"                      # 起始日期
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
├── _summary.csv        # 下载汇总表
├── _progress.json      # 断点续传进度
└── _download.log       # 运行日志
```

### 单只股票的 CSV 字段

| 字段 | 说明 | 示例 |
|------|------|------|
| 日期 | 交易日 | 2024-01-02 |
| 股票代码 | 6位代码 | 600519 |
| 开盘 | 开盘价 | 1444.42 |
| 收盘 | 收盘价 | 1408.42 |
| 最高 | 最高价 | 1444.91 |
| 最低 | 最低价 | 1400.42 |
| 成交量 | 成交手数 | 50029 |
| 成交额 | 成交金额（元） | 7490883773.00 |
| 振幅 | 日内振幅（%） | 3.08 |
| 涨跌幅 | 日涨跌幅（%） | -2.49 |
| 涨跌额 | 涨跌金额（元） | -36.00 |
| 换手率 | 换手率（%） | 0.40 |
| 股票名称 | 股票中文名 | 贵州茅台 |
| 数据日期 | 下载日期 | 2024-07-13 |

---

## 断点续传

如果下载中途被中断（网络断开、电脑关机等），重新运行脚本即可：

```bash
python download_csi1000_hist.py
```

脚本会自动读取 `_progress.json`，跳过已下载的股票，从断点继续。

---

## 常见问题

### Q: 下载失败的股票怎么办？
失败的股票会被记录在 `_progress.json` 的 `failed` 列表中。你可以：
1. 删除 `_progress.json` 中的 `failed` 条目，重新运行脚本
2. 或手动用 `ak.stock_zh_a_hist(symbol="...")` 单独下载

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
**不建议**。东方财富对频繁请求有限制，间隔低于 3 秒容易被临时封IP。如果被封，需等待 10~30 分钟后再试。

---

## 技术栈

- [akshare](https://github.com/akfamily/akshare) — 金融数据接口
- [pandas](https://pandas.pydata.org/) — 数据处理
- [requests](https://requests.readthedocs.io/) — HTTP 请求

---

## 免责声明

本脚本仅用于学习和研究，数据来源于公开网站，不构成任何投资建议。请遵守相关网站的 robots.txt 和使用条款，合理控制请求频率。

---

## License

MIT
