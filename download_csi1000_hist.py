#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中证1000成分股历史数据批量下载脚本

数据源：东方财富（akshare stock_zh_a_hist）
适配系统：macOS / Linux / Windows

说明：
  - 每次请求间隔 5 秒，防止被反爬虫限制
  - 支持断点续传（中断后重新运行会从上次进度继续）
  - 自动处理退市/停牌等异常股票
  - 每只股票的完整历史数据保存为独立 CSV 文件
  - 运行完成后自动生成汇总表 _summary.csv

使用方式：
  python download_csi1000_hist.py

参数配置（可在脚本头部修改）：
  - OUTPUT_DIR: 数据保存目录
  - SLEEP_SECONDS: 每次请求间隔秒数（默认 5）
  - ADJUST: 复权方式（"qfq"前复权 / "hfq"后复权 / ""不复权）
  - START_DATE: 起始日期（默认 19700101 即全部历史）
  - END_DATE: 结束日期（默认 20500101 即最新）
"""

import os
import sys
import time
import json
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import akshare as ak

# ========== 网络修复：禁用代理 + 伪装浏览器请求头 ==========
os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)
os.environ.pop("http_proxy", None)
os.environ.pop("https_proxy", None)

# 让 akshare 的 requests 使用浏览器请求头
import requests as _requests
_original_get = _requests.get

def _patched_get(url, **kwargs):
    kwargs.setdefault("headers", {})
    kwargs["headers"].update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://quote.eastmoney.com/",
    })
    kwargs.setdefault("timeout", 30)
    return _original_get(url, **kwargs)

_requests.get = _patched_get
# ===========================================================
import sys
import time
import json
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import akshare as ak

# ============================ 配置参数 ============================
# 数据保存目录（Mac 用户可改为 ~/Documents/csi1000_hist_data）
OUTPUT_DIR = Path("./csi1000_hist_data")

# 每次请求间隔（秒）—— 防止反爬虫限制
SLEEP_SECONDS = 5

# 复权方式: "qfq"=前复权, "hfq"=后复权, ""=不复权
ADJUST = "qfq"

# 数据起始/结束日期（YYYYMMDD 格式）
START_DATE = "19700101"
END_DATE = "20500101"

# 断点续传进度文件
PROGRESS_FILE = OUTPUT_DIR / "_progress.json"

# 日志文件
LOG_FILE = OUTPUT_DIR / "_download.log"
# ==================================================================


def setup_logging():
    """配置日志输出"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def load_progress():
    """加载已下载的进度（断点续传）"""
    if PROGRESS_FILE.exists():
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"downloaded": [], "failed": [], "total": 0}


def save_progress(progress):
    """保存下载进度"""
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)


def get_csi1000_constituents():
    """
    获取中证1000指数成分股列表
    返回: DataFrame [日期, 指数代码, 指数名称, 成分券代码, 成分券名称, 交易所]
    """
    logging.info("正在获取中证1000(000852)成分股列表...")
    df = ak.index_stock_cons_csindex(symbol="000852")
    # 只保留需要的列
    df = df[["日期", "指数代码", "指数名称", "成分券代码", "成分券名称", "交易所"]].copy()
    logging.info(f"共获取 {len(df)} 只成分股")
    return df


def download_stock_hist(symbol, stock_name, output_dir):
    """
    下载单只股票的东方财富日K历史数据

    参数:
        symbol: 6位股票代码（如 "600519"）
        stock_name: 股票名称
        output_dir: 保存目录

    返回:
        (success: bool, rows: int, error_msg: str)
    """
    file_path = output_dir / f"{symbol}.csv"

    # 如果文件已存在且非空，跳过
    if file_path.exists() and file_path.stat().st_size > 100:
        try:
            df_check = pd.read_csv(file_path, nrows=1)
            if len(df_check.columns) >= 6:
                logging.info(f"  [{symbol}] {stock_name} 已存在，跳过")
                return True, -1, "already_exists"
        except Exception:
            pass  # 文件损坏，重新下载

    try:
        # 调用东方财富历史数据接口
        df = ak.stock_zh_a_hist(
            symbol=symbol,
            period="daily",
            start_date=START_DATE,
            end_date=END_DATE,
            adjust=ADJUST,
            timeout=30,
        )

        if df.empty:
            return False, 0, "empty_data"

        # 添加元信息列
        df["股票名称"] = stock_name
        df["数据日期"] = datetime.now().strftime("%Y-%m-%d")

        # 保存 CSV
        df.to_csv(file_path, index=False, encoding="utf-8-sig")

        return True, len(df), "ok"

    except Exception as e:
        error_msg = str(e)
        # 常见错误归类
        if "not available" in error_msg.lower() or "klines" in error_msg.lower():
            error_msg = "data_not_available"
        elif "timeout" in error_msg.lower():
            error_msg = "timeout"
        elif "封" in error_msg:
            error_msg = "rate_limited"
        return False, 0, error_msg


def main():
    """主入口"""
    setup_logging()

    # 创建输出目录
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    logging.info("=" * 60)
    logging.info("中证1000成分股历史数据批量下载")
    logging.info("=" * 60)
    logging.info(f"数据源: 东方财富")
    logging.info(f"输出目录: {OUTPUT_DIR.absolute()}")
    logging.info(f"复权方式: {ADJUST if ADJUST else '不复权'}")
    logging.info(f"请求间隔: {SLEEP_SECONDS} 秒")
    logging.info(f"日期范围: {START_DATE} ~ {END_DATE}")
    logging.info("=" * 60)

    # 1. 获取成分股列表
    constituents = get_csi1000_constituents()
    if constituents.empty:
        logging.error("获取成分股列表失败，请检查网络连接")
        return 1

    # 2. 加载断点续传进度
    progress = load_progress()
    downloaded_set = set(progress.get("downloaded", []))
    failed_set = set(progress.get("failed", []))

    total = len(constituents)
    progress["total"] = total

    # 3. 筛选待下载的股票
    todo_list = []
    for _, row in constituents.iterrows():
        symbol = str(row["成分券代码"]).strip().zfill(6)
        if symbol not in downloaded_set:
            todo_list.append((symbol, row["成分券名称"]))

    logging.info(f"已下载: {len(downloaded_set)} 只")
    logging.info(f"已失败: {len(failed_set)} 只")
    logging.info(f"待下载: {len(todo_list)} 只")
    logging.info("=" * 60)

    if not todo_list:
        logging.info("所有股票已下载完成！")
        return 0

    # 4. 批量下载
    start_time = time.time()
    success_count = 0
    fail_count = 0
    skip_count = 0

    for i, (symbol, stock_name) in enumerate(todo_list, 1):
        logging.info(f"[{i}/{len(todo_list)}] 正在下载: {symbol} {stock_name}")

        success, rows, error_msg = download_stock_hist(symbol, stock_name, OUTPUT_DIR)

        if success:
            if rows == -1:
                skip_count += 1
            else:
                success_count += 1
                downloaded_set.add(symbol)
                logging.info(f"  ✅ 成功: {symbol} {stock_name} ({rows} 条)")
        else:
            fail_count += 1
            failed_set.add(symbol)
            logging.warning(f"  ❌ 失败: {symbol} {stock_name} ({error_msg})")

        # 保存进度
        progress["downloaded"] = sorted(list(downloaded_set))
        progress["failed"] = sorted(list(failed_set))
        save_progress(progress)

        # 请求间隔（最后一只不需要等待）
        if i < len(todo_list):
            time.sleep(SLEEP_SECONDS)

    # 5. 统计报告
    elapsed = time.time() - start_time
    logging.info("=" * 60)
    logging.info("下载完成！")
    logging.info("=" * 60)
    logging.info(f"总数量: {total} 只")
    logging.info(f"成功:   {success_count} 只")
    logging.info(f"跳过:   {skip_count} 只（已存在）")
    logging.info(f"失败:   {fail_count} 只")
    logging.info(f"耗时:   {elapsed/60:.1f} 分钟 ({elapsed:.0f} 秒)")
    logging.info(f"数据目录: {OUTPUT_DIR.absolute()}")
    logging.info("=" * 60)

    # 生成汇总表
    generate_summary(constituents, downloaded_set, failed_set, OUTPUT_DIR)

    return 0


def generate_summary(constituents, downloaded_set, failed_set, output_dir):
    """生成下载汇总表"""
    summary = []
    for _, row in constituents.iterrows():
        symbol = str(row["成分券代码"]).strip().zfill(6)
        name = row["成分券名称"]
        if symbol in downloaded_set:
            status = "已下载"
        elif symbol in failed_set:
            status = "失败"
        else:
            status = "未下载"

        # 读取已下载文件的数据条数
        rows = 0
        file_path = output_dir / f"{symbol}.csv"
        if file_path.exists():
            try:
                df = pd.read_csv(file_path)
                rows = len(df)
            except Exception:
                pass

        summary.append({
            "股票代码": symbol,
            "股票名称": name,
            "下载状态": status,
            "数据条数": rows,
        })

    df_summary = pd.DataFrame(summary)
    summary_path = output_dir / "_summary.csv"
    df_summary.to_csv(summary_path, index=False, encoding="utf-8-sig")
    logging.info(f"汇总表已保存: {summary_path}")

    # 打印失败的股票
    failed = df_summary[df_summary["下载状态"] == "失败"]
    if not failed.empty:
        logging.warning(f"\n下载失败的股票 ({len(failed)} 只):")
        for _, row in failed.iterrows():
            logging.warning(f"  {row['股票代码']} {row['股票名称']}")


if __name__ == "__main__":
    sys.exit(main())
