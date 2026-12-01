# AgentSkills

个人可复用的 Agent 技能合集。每个技能一个独立目录，遵循 [Agent Skill](https://agentskills.io/specification) 约定：`SKILL.md` 说明何时用、输入输出、步骤与局限，并附可运行脚本。

把技能目录交给 Cursor / Claude 等 Agent，按 `SKILL.md` 调用即可，不必把实现贴进聊天记录。

## 技能列表

| 目录 | 说明 |
|------|------|
| [AINote](./AINote/) | 占位目录，内容待补充（来自小红书 / 抖音等渠道的 AI 生成技能）。 |
| [equity-bond-ratio](./equity-bond-ratio/) | **股债比价 / 股债收益差**：中证官方日频收盘（默认 沪深300全收益 `H00300` vs 二级债基 `930897`），输出比价读数、跌破区间与信号统计，可生成可缩放交互图表。 |
| [national-team-holdings](./national-team-holdings/) | **国家队持仓多口径对照**（非官方）：四只沪深300 ETF 规模代理占比 + 净申赎 + 十大持有人披露，默认只出数据，可选网页。 |

---

## equity-bond-ratio

把两条指数按同一基期归一化为 100 后相除；比价 1.00 = 累计收益打平。默认组合即民间说的「300 全收益跌破二级债基指数就是底」。

```bash
cd equity-bond-ratio
python scripts/ebr.py quick                       # 只要读数（约 2 秒）
python scripts/ebr.py html --out 股债比价.html     # 可缩放、可切基期的交互图
python scripts/ebr.py quick --a 000300 --b 930610 --base 2019-01-02
```

- 仅用 Python 标准库，需能访问 `csindex.com.cn`（官方接口，无需 key）；Windows 中文乱码先设 `PYTHONUTF8=1`
- **比价随 `--base` 变，不是估值刻度**：2013 基期下 2024-09 精确跌破，2019 基期下从未跌破
- 历史跌破样本高度重叠（本质 3–5 段行情），120 日后胜率不构成统计显著
- 默认 B 腿 `930897` 是「中证非纯债债基」，作二级债基代理，与万得二级债基指数不完全等价

口径、实证与边界见 [`references/method.md`](./equity-bond-ratio/references/method.md)，指数代码速查见 [`references/indices.md`](./equity-bond-ratio/references/indices.md)。

## national-team-holdings

按日频窗口拉公开数据，默认并列多组口径（不把任一序列当成官方持仓）：

- **方法1 代理占比**：四只 ETF 合计市值 / 沪深300流通市值
- **方法2/3 净申赎**：最新一日与窗口累计净申赎（亿元）、份额增减（剔除价格噪音）
- **方法6 十大持有人**：最新中报/年报中汇金 / 证金 / 社保的份额、占比、市值估算（滞后，非日频）

```bash
cd national-team-holdings
python3 -m pip install -r requirements.txt
python3 scripts/holdings.py --period 1m            # 默认：终端摘要
python3 scripts/holdings.py --period 3m --format json
python3 scripts/holdings.py --start 2026-04-01 --end 2026-10-28
python3 scripts/holdings.py --period 1m --html     # 仅在需要网页时加
```

方法1/2/3 默认不覆盖其它沪深300 ETF、股指期货、股票直投；北向 / 沪深股通 / 香港中央结算**不算**国家队。接口失败会说明原因，不编造数字。

> 多口径对照，非官方持仓。免责声明、单位换算与完整参数见 [`SKILL.md`](./national-team-holdings/SKILL.md) / [`README.md`](./national-team-holdings/README.md)。
