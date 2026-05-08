"""
A股ETF乖离率扫描——基于刘晨明乖离率指标 (ln(close) - ln(EMA20)) * 100。

用法:
  python3 scan.py                  # 全量扫描
  python3 scan.py --category 科技  # 只看一个类别
  python3 scan.py --ticker 512480.SS
  python3 scan.py --no-save        # 不写文件

报告默认写入脚本同目录的 reports/ 子目录, 与 cwd 无关。

依赖:
  pip install yfinance numpy pandas
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import warnings
from typing import Optional

warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import yfinance as yf


ETFS: list[tuple[str, str, str]] = [
    # 宽基
    ("510300.SS", "沪深300",       "宽基"),
    ("510500.SS", "中证500",       "宽基"),
    ("159915.SZ", "创业板",        "宽基"),
    ("588000.SS", "科创50",        "宽基"),
    ("563360.SS", "中证A500",      "宽基"),
    # 科技/主线
    ("515880.SS", "通信ETF",       "科技/主线"),
    ("512480.SS", "半导体",        "科技/主线"),
    ("159995.SZ", "芯片ETF",       "科技/主线"),
    ("588200.SS", "科创芯片",      "科技/主线"),
    ("515980.SS", "人工智能",      "科技/主线"),
    ("159819.SZ", "人工智能AI",    "科技/主线"),
    ("562500.SS", "机器人",        "科技/主线"),
    ("516630.SS", "云计算",        "科技/主线"),
    ("515230.SS", "软件ETF",       "科技/主线"),
    # 新能源
    ("515030.SS", "新能源车",      "新能源"),
    ("515790.SS", "光伏ETF",       "新能源"),
    ("159755.SZ", "电池ETF",       "新能源"),
    # 医药
    ("159992.SZ", "创新药",        "医药"),
    ("512010.SS", "医药ETF",       "医药"),
    ("513120.SS", "港股创新药",    "医药"),
    # 消费
    ("512690.SS", "白酒ETF",       "消费"),
    ("159928.SZ", "消费ETF",       "消费"),
    # 价值/红利 (适用"逆练真经")
    ("512800.SS", "银行ETF",       "价值/红利"),
    ("510880.SS", "红利ETF",       "价值/红利"),
    ("515080.SS", "中证红利",      "价值/红利"),
    # 海外
    ("513050.SS", "中概互联",      "海外"),
    ("513130.SS", "恒生科技",      "海外"),
    ("513100.SS", "纳指ETF",       "海外"),
    # 周期
    ("512660.SS", "军工ETF",       "周期"),
    ("512880.SS", "证券ETF",       "周期"),
    ("518880.SS", "黄金ETF",       "周期"),
    ("512400.SS", "有色ETF",       "周期"),
]

VALUE_CATS = {"价值/红利"}  # 适用 ±5% 震荡区间逆向规则


def calc_bias(ticker: str) -> Optional[dict]:
    try:
        df = yf.download(ticker, period="6mo", progress=False, auto_adjust=False)
        if df is None or len(df) < 25:
            return None
        close = df["Close"].squeeze().astype(float)
        ln_close = np.log(close)
        ema20 = ln_close.ewm(span=20, adjust=False).mean()
        bias = (ln_close - ema20) * 100

        # 过滤极端脏数据 (除权除息未复权): 把绝对值>50的视为异常
        bias_clean = bias.where(bias.abs() < 50)

        latest_close = float(close.iloc[-1])
        latest_bias = float(bias.iloc[-1])
        bias_5d_ago = float(bias.iloc[-6]) if len(bias) >= 6 else float("nan")
        bias_chg = latest_bias - bias_5d_ago
        recent = bias_clean.iloc[-60:] if len(bias_clean) >= 60 else bias_clean
        max60 = float(recent.max(skipna=True))
        min60 = float(recent.min(skipna=True))
        last_date = df.index[-1].strftime("%Y-%m-%d")
        return {
            "close": latest_close,
            "bias": latest_bias,
            "chg5d": bias_chg,
            "max60": max60,
            "min60": min60,
            "date": last_date,
        }
    except Exception as e:
        return {"err": str(e)}


def signal(bias: float, category: str) -> tuple[str, str]:
    """返回 (emoji, 文字标签)"""
    if category in VALUE_CATS:
        if bias >= 4:
            return ("🔻", "价值流偏高(逆用兑现)")
        if bias <= -4:
            return ("🔺", "价值流偏低(逆用买入)")
        return ("➖", "价值流震荡区")
    if bias > 15:
        return ("🔴", "过热(>15%)")
    if bias >= 5:
        return ("🟢", "主线甜点区(5-15%)")
    if bias > 0:
        return ("🟡", "偏强(0-5%)")
    if bias >= -5:
        return ("🟠", "跌穿坚守(-5~0%)")
    return ("⛔", "止损区(<-5%)")


def classify_action(r: dict, category: str) -> str:
    """给出动作建议: BUY / WAIT_PULLBACK / AVOID / VALUE_LOW / VALUE_HIGH / NEUTRAL"""
    b = r["bias"]
    chg = r["chg5d"]
    max60 = r["max60"]

    if category in VALUE_CATS:
        if b <= -4:
            return "VALUE_LOW"
        if b >= 4:
            return "VALUE_HIGH"
        return "NEUTRAL"

    # 成长/趋势品种
    if b < -5:
        return "AVOID"
    if b < -3 or chg < -4:
        return "AVOID"
    if 5 <= b <= 15 and chg >= 0:
        return "BUY"
    if 5 <= b <= 15 and chg < 0:
        return "WAIT_PULLBACK"  # 主线但动能转弱
    if 0 < b < 5 and max60 >= 5:
        return "WAIT_PULLBACK"  # 曾达主线，正回抽
    return "NEUTRAL"


def fmt_table(rows: list[tuple]) -> str:
    out = []
    out.append("| 类别 | 代码 | 名称 | 收盘 | 乖离% | 5日Δ | 60日峰 | 60日谷 | 信号 |")
    out.append("|---|---|---|---:|---:|---:|---:|---:|---|")
    for cat, t, name, r in rows:
        if r is None or "err" in r:
            err = r.get("err", "NA") if r else "NA"
            out.append(f"| {cat} | {t} | {name} | — | — | — | — | — | 取数失败: {err[:30]} |")
            continue
        emoji, label = signal(r["bias"], cat)
        out.append(
            f"| {cat} | {t} | {name} | {r['close']:.3f} | "
            f"{r['bias']:+.2f} | {r['chg5d']:+.2f} | "
            f"{r['max60']:+.2f} | {r['min60']:+.2f} | {emoji} {label} |"
        )
    return "\n".join(out)


def build_report(results: list[tuple], scan_date: str) -> str:
    # results: list[(category, ticker, name, result_dict_or_none)]
    valid = [(c, t, n, r) for c, t, n, r in results if r and "err" not in r]
    valid_sorted = sorted(valid, key=lambda x: x[3]["bias"], reverse=True)

    # 检测数据日期一致性
    data_dates = {r[3]["date"] for r in valid}
    data_date_str = "/".join(sorted(data_dates))

    buys, waits, avoids, value_low, value_high, neutrals = [], [], [], [], [], []
    for cat, t, n, r in valid:
        action = classify_action(r, cat)
        bucket = {
            "BUY": buys, "WAIT_PULLBACK": waits, "AVOID": avoids,
            "VALUE_LOW": value_low, "VALUE_HIGH": value_high, "NEUTRAL": neutrals,
        }[action]
        bucket.append((cat, t, n, r))

    md = []
    md.append(f"# A股ETF乖离率扫描 — {scan_date}")
    md.append("")
    md.append(f"_数据日期: {data_date_str}_  ·  _共 {len(valid)} / {len(results)} 个 ETF 取数成功_")
    md.append("")
    md.append("> 指标: 刘晨明乖离率 = (ln(close) − ln(EMA20)) × 100  ·  阈值: 5% 主线 / -5% 止损")
    md.append("")

    # ==== Part 1: 总览 (按乖离从高到低) ====
    md.append("## 一、总览（按乖离%降序）")
    md.append("")
    md.append(fmt_table(valid_sorted))
    md.append("")

    # ==== Part 2: 按动作分组 ====
    md.append("## 二、按规则分组")
    md.append("")

    def render_group(title: str, items: list, note: str = ""):
        md.append(f"### {title}")
        if note:
            md.append(f"_{note}_")
        md.append("")
        if not items:
            md.append("（无）")
            md.append("")
            return
        items_sorted = sorted(items, key=lambda x: x[3]["bias"], reverse=True)
        md.append(fmt_table(items_sorted))
        md.append("")

    render_group(
        f"✅ 可考虑买入 ({len(buys)})",
        buys,
        "条件: 乖离率在 5-15% 甜点区 且 5日动能为正"
    )
    render_group(
        f"👀 等回踩入场 ({len(waits)})",
        waits,
        "条件: 60日内曾触主线区, 当前在 0-5% 回抽中。等其在 0 轴企稳并二次突破"
    )
    render_group(
        f"⛔ 回避/接近止损 ({len(avoids)})",
        avoids,
        "条件: 乖离<-3% 或 5日Δ<-4% (按❹: 止损后不轻易再入)"
    )
    render_group(
        f"🔺 价值流低位（逆用买入）({len(value_low)})",
        value_low,
        "银行/红利震荡区下沿"
    )
    render_group(
        f"🔻 价值流高位（逆用兑现）({len(value_high)})",
        value_high,
        "银行/红利震荡区上沿"
    )

    # ==== Part 3: 风险提示 ====
    md.append("## 三、提示")
    md.append("")
    md.append("- 阈值为历史归纳，市场风格切换可能令规则失效；")
    md.append("- 该指标对**趋势型成长股**有效，对震荡型品种（如白酒）容易被骗线；")
    md.append("- 价值流（银行/红利）使用「逆练」规则——±5% 视作震荡区间；")
    md.append("- 仅供参考，不构成投资建议。")
    md.append("")

    return "\n".join(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", help="只扫描指定类别 (e.g. 科技/主线, 新能源)")
    ap.add_argument("--ticker", help="只扫描指定 ticker (e.g. 512480.SS)")
    ap.add_argument("--no-save", action="store_true", help="不写报告文件")
    default_out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
    ap.add_argument("--out-dir", default=default_out, help="报告输出目录 (默认: 脚本同目录的 reports/)")
    args = ap.parse_args()

    targets = ETFS
    if args.ticker:
        targets = [x for x in ETFS if x[0].upper() == args.ticker.upper()]
        if not targets:
            print(f"[!] ticker {args.ticker} 不在内置列表中, 仍尝试拉取", file=sys.stderr)
            targets = [(args.ticker, args.ticker, "自定义")]
    if args.category:
        targets = [x for x in targets if x[2] == args.category]
        if not targets:
            cats = sorted({c for _, _, c in ETFS})
            print(f"[!] 类别 '{args.category}' 不存在。可选: {', '.join(cats)}", file=sys.stderr)
            sys.exit(2)

    print(f"[*] 扫描 {len(targets)} 个 ETF...", file=sys.stderr)
    results = []
    for tkr, name, cat in targets:
        r = calc_bias(tkr)
        results.append((cat, tkr, name, r))
        if r and "err" not in r:
            emoji, _ = signal(r["bias"], cat)
            print(f"  {emoji} {tkr:<11} {name:<10} bias={r['bias']:+.2f}%  Δ5d={r['chg5d']:+.2f}", file=sys.stderr)
        else:
            err = r.get("err", "NA") if r else "NA"
            print(f"  ✗ {tkr:<11} {name:<10} 失败: {err[:50]}", file=sys.stderr)

    today = dt.datetime.now().strftime("%Y-%m-%d")
    report = build_report(results, today)

    if not args.no_save:
        os.makedirs(args.out_dir, exist_ok=True)
        out_path = os.path.join(args.out_dir, f"etf-bias-{today}.md")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"\n[*] 报告已写入: {out_path}", file=sys.stderr)

    print(report)


if __name__ == "__main__":
    main()
