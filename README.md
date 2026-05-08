# etf-bias-scan

A Claude Code skill that scans mainstream A-share ETFs using **Liu Chenming's deviation rate indicator** (刘晨明乖离率) and gives buy / wait-for-pullback / avoid recommendations.

## What is the indicator

```
偏离度 = (ln(close) − ln(EMA20)) × 100   单位: %
```

Threshold rules (per Liu Chenming, 广发策略):

| 区间 | 信号 |
|---|---|
| `> 15%` | 过热，不追 |
| `5% ~ 15%` | 主线甜点区，可入场 |
| `0% ~ 5%` | 偏强，未达主线（曾达 5% 的回抽中可等二次突破入场） |
| `-5% ~ 0%` | 跌穿但坚守 |
| `< -5%` | 止损区，回避 |

For value/dividend ETFs (banks, dividend, etc), the rule reverses: ±5% is treated as an oscillation band — buy near `-5%`, take profit near `+5%`.

## Installation

Copy the entire `etf-bias-scan/` directory into one of:

- **User-level (recommended)**: `~/.claude/skills/etf-bias-scan/`
- **Project-level**: `<project>/.claude/skills/etf-bias-scan/`

No path edits required — the skill is fully self-contained and relocatable. The `<SKILL_DIR>` placeholder in `SKILL.md` is resolved at invocation time using the base directory Claude Code injects.

## Dependencies

```bash
pip install yfinance numpy pandas
```

## Usage

### From Claude Code

After the skill is installed, just ask Claude in any session:

- `/etf-bias-scan` — full scan
- "帮我扫描下 ETF 乖离率" — natural language trigger
- "今天哪些 A 股 ETF 可以买？" — also matches

### From CLI

```bash
# Full scan (~30 ETFs)
python3 scan.py

# One category only
python3 scan.py --category 科技/主线

# Single ticker
python3 scan.py --ticker 512480.SS

# Don't write report file
python3 scan.py --no-save

# Custom report dir
python3 scan.py --out-dir /path/to/reports
```

Reports default to `reports/etf-bias-YYYY-MM-DD.md` next to the script.

## Output structure

The Markdown report contains:

1. **总览** — all ETFs sorted by deviation %, with signal labels
2. **按规则分组**:
   - ✅ 可考虑买入 (5-15% sweet spot, positive 5-day momentum)
   - 👀 等回踩入场 (touched 5%+ in last 60 days, currently in 0-5% pullback)
   - ⛔ 回避/接近止损 (deviation < -3% or 5-day Δ < -4%)
   - 🔺 价值流低位（逆用买入）
   - 🔻 价值流高位（逆用兑现）
3. **提示** — caveats and risk notes

## ETF universe (~30)

Pre-configured categories: `宽基`, `科技/主线`, `新能源`, `医药`, `消费`, `价值/红利`, `海外`, `周期`. To customize, edit the `ETFS` list in `scan.py`.

## Caveats

- The thresholds are historically derived; market regime change may invalidate them.
- The indicator works best on **trending growth sectors**; for sideways names (e.g. 白酒), it can be whipsawed by false breakouts.
- Communication ETF (`515880.SS`) historical lows can be polluted by ex-dividend events; the script auto-filters extreme values.
- **For reference only — not investment advice.**

## Source

Methodology adapted from EarlETF's article *《刘晨明乖离率怎么用，我的一点心得》* (2025-09-29), based on 广发策略首席刘晨明's original research:
- *《【广发策略】如何区分主线是调整还是终结？》* (除法版)
- *《【广发策略】6大指标看居民入市：温度几何？》* (减法版，本 skill 采用)

## License

MIT
