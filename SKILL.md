---
name: etf-bias-scan
description: A股ETF乖离率扫描——基于刘晨明乖离率指标 (ln(close) − ln(EMA20)) 计算 ~30 只主流 ETF 的偏离度, 分类为主线甜点区/偏强/坚守/止损, 给出"可买入/等回踩/回避"建议。Use when the user asks about A股ETF位置, 乖离率扫描, 主线追踪, 哪些ETF可以买, today's main line tracking, 刘晨明乖离率, or wants a daily/on-demand technical scan of mainstream A-share ETFs (broad index, semi/AI, new energy, pharma, dividend, HK-tech, etc).
---

This skill is fully **self-contained and relocatable**. The runner script `scan.py` lives in this skill's own directory; reports default to a `reports/` subdirectory beside it. It works wherever you place this skill folder — user-level (`~/.claude/skills/`), project-level (`.claude/skills/`), or distributed via git.

## How to invoke

When this skill is triggered, Claude Code provides the skill's base directory in the invocation prompt (look for the line `Base directory for this skill: <PATH>`). Use that path to run the bundled script — **do not hardcode any absolute path** in the command you emit.

Construct the command at runtime:

```bash
python3 "<SKILL_DIR>/scan.py"
```

where `<SKILL_DIR>` is the base directory you were given for this invocation. Show the script's Markdown output to the user verbatim.

## Optional arguments

Pass through when the user asks for a narrower scan:

- `--category <cat>` — limit to one category. Valid: `宽基`, `科技/主线`, `新能源`, `医药`, `消费`, `价值/红利`, `海外`, `周期`
- `--ticker <code>` — scan one specific ETF (e.g. `512480.SS`)
- `--no-save` — don't write report file
- `--out-dir <path>` — override report output directory (default: `<SKILL_DIR>/reports/`)

Example for "只看科技板块":

```bash
python3 "<SKILL_DIR>/scan.py" --category 科技/主线
```

## Dependencies

`scan.py` requires `yfinance`, `numpy`, `pandas`. If `python3 -c "import yfinance"` fails, install once:

```bash
pip install --quiet yfinance numpy pandas
```

## Notes

- The ETF universe and Liu Chenming's threshold logic are baked into `scan.py`. Do not re-implement.
- Banks/dividend ETFs use the "reverse practice" rule (treat ±5% as oscillation band) — handled in script.
- 通信ETF (515880) historical lows can be polluted by ex-dividend events; the script filters extreme values automatically.
- After printing the script output, optionally offer one short follow-up (e.g. "want me to drill into 科技/主线 only?" or "want me to /schedule a daily run?"), but don't overload — let the user lead.
- If the user asks for explanation of a specific ETF's signal, refer back to the rules: 5-15% is the entry sweet spot, two-step pullback (5% → 0% support → re-break) is a strong re-entry signal, <-5% is stop-loss territory.

## Portability / distribution

To share this skill with another machine or teammate, copy the entire `etf-bias-scan/` directory (containing `SKILL.md` + `scan.py`) into their `~/.claude/skills/` or any project's `.claude/skills/`. No path edits required.
