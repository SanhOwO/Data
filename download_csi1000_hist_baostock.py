#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中证1000成分股历史数据批量下载脚本（Baostock 版本）

数据源：Baostock（兼容当前网络环境，支持全部核心字段）
适配系统：macOS / Linux / Windows

字段说明：
  - date, open, high, low, close, volume, amount, turn, pctChg
  - outstanding_share = volume / (turn / 100)   [从换手率反推流通股数]
  - market_cap = close * outstanding_share       [市值]

使用方式：
  python download_csi1000_hist_baostock.py

参数配置（可在脚本头部修改）：
  - OUTPUT_DIR: 数据保存目录
  - SLEEP_SECONDS: 每次请求间隔秒数（默认 5）
  - ADJUSTFLAG: 复权方式（"2"=前复权, "1"=后复权, "3"=不复权）
  - START_DATE: 起始日期（默认 19900101）
  - END_DATE: 结束日期（默认 20500101）
"""

import os
import sys
import time
import json
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
import baostock as bs
import akshare as ak

# ============================ 配置参数 ============================
OUTPUT_DIR = Path("./csi1000_hist_data")
SLEEP_SECONDS = 4
ADJUSTFLAG = "2"  # 2=前复权, 1=后复权, 3=不复权
START_DATE = "2012-01-01"
END_DATE = "2026-07-14"

PROGRESS_FILE = OUTPUT_DIR / "_progress_baostock.json"
LOG_FILE = OUTPUT_DIR / "_download_baostock.log"
CONSTITUENTS_CACHE = OUTPUT_DIR / "_constituents.csv"
# ==================================================================


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def load_progress():
    if PROGRESS_FILE.exists():
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"downloaded": [], "failed": [], "total": 0}


def save_progress(progress):
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)


def get_csi1000_constituents():
    """
    获取中证1000成分股列表。
    先尝试 akshare（最新数据），失败则使用本地缓存或提示用户手动下载。
    """
    logging.info("正在获取中证1000(000852)成分股列表...")

    # 尝试 akshare 获取最新列表
    try:
        df = ak.index_stock_cons_csindex(symbol="000852")
        df = df[["日期", "指数代码", "指数名称", "成分券代码", "成分券名称", "交易所"]].copy()
        df.to_csv(CONSTITUENTS_CACHE, index=False, encoding="utf-8-sig")
        logging.info(f"akshare 获取成功: {len(df)} 只")
        return df
    except Exception as e:
        logging.warning(f"akshare 获取失败: {e}")

    # 使用本地缓存
    if CONSTITUENTS_CACHE.exists():
        logging.info(f"使用本地缓存: {CONSTITUENTS_CACHE}")
        df = pd.read_csv(CONSTITUENTS_CACHE, encoding="utf-8-sig")
        return df

    # 最后兜底：提示用户手动下载
    logging.error("无法获取成分股列表。请手动下载：")
    logging.error("  https://www.csindex.com.cn/zh-CN/indices/index-detail/000852")
    logging.error("  点击 '成分股列表' 下载 Excel，另存为 _constituents.csv 放在数据目录下")
    raise RuntimeError("成分股列表获取失败")


def to_baostock_code(symbol):
    """6位数字代码转 Baostock 格式: sh.600519 / sz.000001"""
    symbol = str(symbol).strip().zfill(6)
    if symbol.startswith("6") or symbol.startswith("9"):
        return f"sh.{symbol}"
    else:
        return f"sz.{symbol}"


def download_stock_hist(symbol, stock_name, output_dir, bs_conn):
    """
    使用 Baostock 下载单只股票历史数据

    返回字段:
      date, code, open, high, low, close, volume, amount, turn, pctChg
      outstanding_share, market_cap
    """
    file_path = output_dir / f"{symbol}.csv"

    if file_path.exists() and file_path.stat().st_size > 100:
        try:
            df_check = pd.read_csv(file_path, nrows=1)
            if len(df_check.columns) >= 8:
                logging.info(f"  [{symbol}] {stock_name} 已存在，跳过")
                return True, -1, "already_exists"
        except Exception:
            pass

    bs_code = to_baostock_code(symbol)

    try:
        rs = bs_conn.query_history_k_data_plus(
            bs_code,
            "date,code,open,high,low,close,volume,amount,turn,pctChg",
            start_date=START_DATE,
            end_date=END_DATE,
            frequency="d",
            adjustflag=ADJUSTFLAG,
        )

        data_list = []
        while (rs.error_code == "0") & rs.next():
            data_list.append(rs.get_row_data())

        if not data_list:
            return False, 0, "empty_data"

        df = pd.DataFrame(data_list, columns=rs.fields)

        # 类型转换
        numeric_cols = ["open", "high", "low", "close", "volume", "amount", "turn", "pctChg"]
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # 计算流通股数 和 市值
        # outstanding_share = volume / (turn / 100)   [换手率 = 成交量 / 流通股数]
        df["turn"] = df["turn"].fillna(0)
        df["outstanding_share"] = df.apply(
            lambda row: round(row["volume"] / (row["turn"] / 100), 0)
            if row["turn"] > 0 else None,
            axis=1,
        )

        # 前向填充流通股数（送转股/增发导致的变化）
        df["outstanding_share"] = df["outstanding_share"].ffill().bfill()

        df["market_cap"] = df["close"] * df["outstanding_share"]

        # 添加元信息
        df["stock_name"] = stock_name
        df["download_date"] = datetime.now().strftime("%Y-%m-%d")

        # 列名映射为中文（与东财版本保持一致）
        df.rename(columns={
            "date": "日期",
            "code": "股票代码",
            "open": "开盘",
            "high": "最高",
            "low": "最低",
            "close": "收盘",
            "volume": "成交量",
            "amount": "成交额",
            "turn": "换手率",
            "pctChg": "涨跌幅",
            "outstanding_share": "流通股数",
            "market_cap": "流通市值",
            "stock_name": "股票名称",
            "download_date": "数据日期",
        }, inplace=True)

        # 调整列顺序
        df = df[["日期", "股票代码", "股票名称", "开盘", "收盘", "最高", "最低",
                 "成交量", "成交额", "换手率", "涨跌幅", "流通股数", "流通市值", "数据日期"]]

        df.to_csv(file_path, index=False, encoding="utf-8-sig")
        return True, len(df), "ok"

    except Exception as e:
        return False, 0, str(e)[:80]


def main():
    setup_logging()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    logging.info("=" * 60)
    logging.info("中证1000成分股历史数据批量下载 (Baostock 版本)")
    logging.info("=" * 60)
    logging.info(f"数据源: Baostock")
    logging.info(f"输出目录: {OUTPUT_DIR.absolute()}")
    logging.info(f"复权方式: {'前复权' if ADJUSTFLAG == '2' else '后复权' if ADJUSTFLAG == '1' else '不复权'}")
    logging.info(f"请求间隔: {SLEEP_SECONDS} 秒")
    logging.info(f"日期范围: {START_DATE} ~ {END_DATE}")
    logging.info("=" * 60)

    # 1. 获取成分股
    constituents = get_csi1000_constituents()
    total = len(constituents)

    # 2. 加载进度
    progress = load_progress()
    downloaded_set = set(progress.get("downloaded", []))
    failed_set = set(progress.get("failed", []))
    progress["total"] = total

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

    # 3. 登录 Baostock
    logging.info("正在登录 Baostock...")
    lg = bs.login()
    if lg.error_code != "0":
        logging.error(f"Baostock 登录失败: {lg.error_msg}")
        return 1
    logging.info(f"Baostock 登录成功")

    # 4. 批量下载
    start_time = time.time()
    success_count = 0
    fail_count = 0
    skip_count = 0

    for i, (symbol, stock_name) in enumerate(todo_list, 1):
        logging.info(f"[{i}/{len(todo_list)}] 正在下载: {symbol} {stock_name}")

        success, rows, error_msg = download_stock_hist(symbol, stock_name, OUTPUT_DIR, bs)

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

        progress["downloaded"] = sorted(list(downloaded_set))
        progress["failed"] = sorted(list(failed_set))
        save_progress(progress)

        if i < len(todo_list):
            time.sleep(SLEEP_SECONDS)

    # 5. 退出 Baostock
    bs.logout()

    # 6. 统计
    elapsed = time.time() - start_time
    logging.info("=" * 60)
    logging.info("下载完成！")
    logging.info("=" * 60)
    logging.info(f"总数量: {total} 只")
    logging.info(f"成功:   {success_count} 只")
    logging.info(f"跳过:   {skip_count} 只")
    logging.info(f"失败:   {fail_count} 只")
    logging.info(f"耗时:   {elapsed/60:.1f} 分钟")
    logging.info(f"数据目录: {OUTPUT_DIR.absolute()}")
    logging.info("=" * 60)

    generate_summary(constituents, downloaded_set, failed_set, OUTPUT_DIR)
    return 0


def generate_summary(constituents, downloaded_set, failed_set, output_dir):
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
    summary_path = output_dir / "_summary_baostock.csv"
    df_summary.to_csv(summary_path, index=False, encoding="utf-8-sig")
    logging.info(f"汇总表已保存: {summary_path}")

    failed = df_summary[df_summary["下载状态"] == "失败"]
    if not failed.empty:
        logging.warning(f"\n下载失败的股票 ({len(failed)} 只):")
        for _, row in failed.iterrows():
            logging.warning(f"  {row['股票代码']} {row['股票名称']}")


if __name__ == "__main__":
    sys.exit(main())
