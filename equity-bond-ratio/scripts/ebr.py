#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股债比价（equity / bond ratio）—— 中证指数官方日频数据。

    python ebr.py quick                                   # 文字快照
    python ebr.py html --out report.html                  # 可交互 HTML 图
    python ebr.py quick --a 000300 --b 930610             # 换任意中证指数

默认：A = 沪深300全收益(H00300)，B = 二级债基(中证非纯债债基 930897)。
"""

import argparse
import json
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

API = "https://www.csindex.com.cn/csindex-home/perf/index-perf"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")

DEFAULT_A = "H00300"
DEFAULT_B = "930897"
DEFAULT_BASE = "2013-01-04"

NAME_MAP = {
    "H00300": ("沪深300全收益", "300全收益"),
    "000300": ("沪深300", "沪深300"),
    "000905": ("中证500", "中证500"),
    "000852": ("中证1000", "中证1000"),
    "930950": ("偏股基金指数", "偏股基金"),
    "930897": ("二级债基指数", "二级债基"),
    "930609": ("纯债债基指数", "纯债债基"),
    "930610": ("普通债基指数", "普通债基"),
    "930898": ("转债债基指数", "转债债基"),
    "H11001": ("中证全债", "中证全债"),
}

DEFAULT_QUOTE = (
    '<figure class="quote">\n'
    '      <p>“每次 300 全收益跌破二级债基指数，基本就是底部了。原理很简单：找大资金的方向——'
    '当惨得露出骨头的时候，狗队就进场了。”</p>\n'
    '      <figcaption>—— 这张图流传时的原始说法</figcaption>\n'
    '    </figure>'
)


# ---------------------------------------------------------------- helpers
def dw(s: str) -> int:
    """终端显示宽度（中日韩字符算 2 格）。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def pad(s: str, n: int) -> str:
    return s + " " * max(0, n - dw(s))


def pct(v, d=1):
    if v is None:
        return "—"
    return ("+" if v >= 0 else "−") + f"{abs(v):.{d}f}%"


def num(v, d=2):
    return f"{v:,.{d}f}"


def ymd(s: str) -> str:
    return s.replace("-", "")


# ---------------------------------------------------------------- data
def fetch_index(code: str, start: str, end: str):
    q = urllib.parse.urlencode({"indexCode": code, "startDate": ymd(start), "endDate": ymd(end)})
    req = urllib.request.Request(API + "?" + q, headers={
        "User-Agent": UA,
        "Referer": "https://www.csindex.com.cn/",
        "Accept": "application/json, text/plain, */*",
    })
    payload, last = None, None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            break
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.0 * (attempt + 1))
    if payload is None:
        sys.exit(f"[错误] 拉取 {code} 失败（重试 3 次）：{last}\n"
                 f"       检查网络/代理，或在浏览器打开 https://www.csindex.com.cn 确认可访问。")

    rows = payload.get("data") or []
    if not rows:
        sys.exit(f"[错误] 指数 {code} 在 {start} ~ {end} 无数据。\n"
                 f"       中证指数代码形如 H00300 / 930897 / 000300，可在 csindex.com.cn 查询。")

    name = rows[0].get("indexNameCn") or code
    series = {}
    for row in rows:
        d = str(row.get("tradeDate", ""))
        if len(d) == 8 and "-" not in d:
            d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        try:
            series[d] = float(row["close"])
        except (KeyError, TypeError, ValueError):
            continue
    return name, series


def load(a_code, b_code, start, end):
    a_name, A = fetch_index(a_code, start, end)
    b_name, B = fetch_index(b_code, start, end)
    dates = sorted(set(A) & set(B))
    if len(dates) < 60:
        sys.exit("[错误] 两条序列重叠的交易日不足 60 天，检查代码与日期范围。")
    return {
        "a_code": a_code, "b_code": b_code,
        "a_name": a_name, "b_name": b_name,
        "dates": dates,
        "A": [A[d] for d in dates],
        "B": [B[d] for d in dates],
    }


# ---------------------------------------------------------------- analysis
def analyze(series, base=DEFAULT_BASE, a_short=None, b_short=None):
    dates, A, B = series["dates"], series["A"], series["B"]
    N = len(dates)
    ma = NAME_MAP.get(series["a_code"])
    mb = NAME_MAP.get(series["b_code"])
    if a_short is None:
        a_short = ma[1] if ma else series["a_name"][:6]
    if b_short is None:
        b_short = mb[1] if mb else series["b_name"][:6]
    a_full = ma[0] if ma else series["a_name"]
    b_full = mb[0] if mb else series["b_name"]

    past = [i for i, d in enumerate(dates) if d <= base]
    bi = past[-1] if past else 0
    base_date = dates[bi]

    h0, b0 = A[bi], B[bi]
    RA = [v / h0 * 100 for v in A]
    RB = [v / b0 * 100 for v in B]

    zones, s = [], None
    for i in range(bi, N):
        below = RA[i] < RB[i]
        if below and s is None:
            s = i
        if not below and s is not None:
            zones.append({"s": s, "e": i - 1})
            s = None
    if s is not None:
        zones.append({"s": s, "e": N - 1})

    for z in zones:
        z["len"] = z["e"] - z["s"] + 1
        z["min_ratio"] = min(RA[i] / RB[i] for i in range(z["s"], z["e"] + 1))
        j = z["s"] + 120
        z["fwd120"] = (A[j] / A[z["s"]] - 1) * 100 if j < N else None

    last = N - 1
    yr = max(0, N - 252)
    ratio = [RA[i] / RB[i] for i in range(N)]
    rs = {}
    for lb in (252, 756, 1260):
        if N > lb:
            cur = (A[last] / A[last - lb]) / (B[last] / B[last - lb])
            hist = [(A[i] / A[i - lb]) / (B[i] / B[i - lb]) for i in range(lb, N)]
            rs[lb] = (cur, sum(1 for x in hist if x < cur) / len(hist) * 100)

    sig = [z for z in zones if z["len"] >= 5]
    fwd = [z["fwd120"] for z in sig if z["fwd120"] is not None]

    return {
        "series": series,
        "asof": dates[last],
        "n": N,
        "start": dates[0],
        "base": base_date,
        "a_name": a_full, "b_name": b_full,
        "a_short": a_short, "b_short": b_short,
        "a_code": series["a_code"], "b_code": series["b_code"],
        "a_last": A[last], "b_last": B[last],
        "a_1y": (A[last] / A[yr] - 1) * 100,
        "b_1y": (B[last] / B[yr] - 1) * 100,
        "ratio": ratio[last],
        "ratio_min_1y": min(ratio[yr:]),
        "ratio_max_1y": max(ratio[yr:]),
        "zones": zones,
        "sig_zones": sig,
        "fwd_mean": sum(fwd) / len(fwd) if fwd else None,
        "fwd_win": sum(1 for x in fwd if x > 0) / len(fwd) * 100 if fwd else None,
        "rs": rs,
        "RA": RA, "RB": RB,
    }


# ---------------------------------------------------------------- text report
def quick_text(m):
    zl = m["zones"][-1] if m["zones"] else None
    L = []
    L.append(f"股债比价 · {m['a_name']}({m['a_code']}) / {m['b_name']}({m['b_code']})")
    L.append(f"截至 {m['asof']} · {m['n']} 个交易日 · 基期 {m['base']}")
    L.append("")
    L.append(f"  A  {pad(m['a_name'], 16)}{num(m['a_last']):>12}   近一年 {pct(m['a_1y']):>7}")
    L.append(f"  B  {pad(m['b_name'], 16)}{num(m['b_last']):>12}   近一年 {pct(m['b_1y']):>7}")
    L.append(f"  比价 {pad('', 14)}{m['ratio']:>12.3f}   距 1.00 {pct((m['ratio'] - 1) * 100):>7}"
             f"   近一年 {m['ratio_min_1y']:.2f} ~ {m['ratio_max_1y']:.2f}")
    L.append("")
    if zl:
        after = (m["series"]["A"][-1] / m["series"]["A"][zl["s"]] - 1) * 100
        L.append(f"最近一次跌破  {m['series']['dates'][zl['s']]} → {m['series']['dates'][zl['e']]}"
                 f"（{zl['len']} 个交易日）· 此后 A {pct(after)}")
    else:
        L.append("最近一次跌破  当前基期下无跌破记录")
    if m["fwd_mean"] is not None:
        L.append(f"历史跌破      {len(m['zones'])} 段（其中 {len(m['sig_zones'])} 段 > 5 个交易日）"
                 f"· 120 日后 均值 {pct(m['fwd_mean'])} / 胜率 {m['fwd_win']:.0f}%")
    else:
        L.append(f"历史跌破      {len(m['zones'])} 段 · 样本不足，无法统计后续表现")
    if m["rs"]:
        parts = " · ".join(f"{k//252}年 {v[0]:.2f}（{v[1]:.0f}% 分位）" for k, v in m["rs"].items())
        L.append(f"相对强弱      {parts}")
    L.append("")
    L.append("提示：比价对基期敏感，换基期结论会变；跌破样本高度重叠，统计仅供参考。")
    return "\n".join(L)


# ---------------------------------------------------------------- html
def make_bases(dates, base_date, rng):
    def nearest(d):
        for x in dates:
            if x >= d:
                return x
        return None

    cand = {dates[0], base_date}
    for d in ("2013-01-04", "2019-01-02", "2021-01-04"):
        x = nearest(d)
        if x:
            cand.add(x)
    if rng:
        cand.add(dates[max(0, len(dates) - rng)])
    lst = sorted(cand)

    out = []
    for d in lst:
        tags = []
        if d == base_date:
            tags.append("默认")
        if d == dates[0]:
            tags.append("数据起点")
        if rng and d == dates[max(0, len(dates) - rng)]:
            tags.append("近一年起点")
        label = d + (" · " + " / ".join(tags) if tags else "")
        out.append({"d": d, "t": label})
    return out


def render_html(m, out_path, rng=252, title=None, quote=DEFAULT_QUOTE, template=None):
    tpl_path = Path(template) if template else Path(__file__).resolve().parent.parent / "assets" / "chart_template.html"
    if not tpl_path.exists():
        sys.exit(f"[错误] 找不到模板：{tpl_path}")
    tpl = tpl_path.read_text(encoding="utf-8")

    dates, A, B = m["series"]["dates"], m["series"]["A"], m["series"]["B"]
    data = {"dates": dates,
            "hs": [round(v, 2) for v in A],
            "bj": [round(v, 2) for v in B]}
    meta = {
        "a": {"name": m["a_name"], "code": m["a_code"], "short": m["a_short"]},
        "b": {"name": m["b_name"], "code": m["b_code"], "short": m["b_short"]},
        "asof": m["asof"],
    }
    bases = make_bases(dates, m["base"], rng)

    pair_is_default = m["a_code"] == DEFAULT_A and m["b_code"] == DEFAULT_B
    if pair_is_default:
        dek = (f"把两条线叠在同一张图上：一条是<b>{m['a_name']}指数</b>（{m['a_code']}），"
               f"一条是<b>{m['b_name']}</b>（中证非纯债债基 {m['b_code']}）。"
               f"当沪深300的累计收益被二级债基反超、两线重合甚至跌破，往往对应股票风险补偿被压到极致的"
               f"中长期底部区间——说到底，是在看“最抗跌的那笔钱”什么时候开始比股票更划算。")
        proxy = "③ 二级债基用中证非纯债债基（930897）代理，与万得二级债基指数不完全等价；"
        quote_html = quote
    else:
        dek = (f"把两条线叠在同一张图上：<b>{m['a_name']}</b>（{m['a_code']}）与"
               f"<b>{m['b_name']}</b>（{m['b_code']}），都以所选基期为 100 归一化。"
               f"比价跌到 1.00 代表两者累计收益打平；跌破之后的位置，常被用来看 A 相对 B 的冷热。")
        proxy = ""
        quote_html = ""

    note_koujing = (f"两条线都以所选基期为 100 归一化，所以“两线重合”＝ {m['a_name']} 与 {m['b_name']} "
                    f"的累计收益打平，比价回到 1.00。基期可在上方切换，默认 {m['base']}。"
                    f"下方副图是比价（A 归一值 ÷ B 归一值）：落在 1.00 以下，就是 A 跑输 B。")
    note_luoji = ("债券是低风险资金的实际收益基准。当股票连“债券打底 + 少量权益”的产品都跑不过，"
                  "往往说明风险补偿和情绪都被推到了极端。它更像“底部区间”的确认器，而不是精确抄底点："
                  "跌破后可能继续阴跌，也可能一触即走。")
    caveat = (f"<b>三个提醒：</b>① 两线位置对<b>基期</b>敏感，换基期会改变“重合”的时点，"
              f"默认 {m['base']} 只是常用对照起点，不是唯一答案；"
              f"② 信号领先市场的时间可能很长，跌破后 120 个交易日的收益可能为负；"
              f"{proxy}指数为日频收盘、不含交易成本，历史规律不代表未来。")
    footer = (f"数据：中证指数有限公司 · {m['a_name']} {m['a_code']} / "
              f"{m['b_name']} {m['b_code']} · 截至 {m['asof']}")

    repl = {
        "TITLE": title or f"{m['a_name']} × {m['b_name']} · 股债比价",
        "H1_A": m["a_name"], "H1_B": m["b_name"],
        "A_NAME": m["a_name"], "B_NAME": m["b_name"],
        "ASOF": m["asof"], "BASE": m["base"], "RANGE": str(rng),
        "DEK": dek, "QUOTE": quote_html, "CAVEAT": caveat, "FOOTER": footer,
        "NOTE_KOUJING": note_koujing, "NOTE_LUOJI": note_luoji,
        "DATA": json.dumps(data, separators=(",", ":"), ensure_ascii=False),
        "META": json.dumps(meta, separators=(",", ":"), ensure_ascii=False),
        "BASES": json.dumps(bases, separators=(",", ":"), ensure_ascii=False),
    }
    for k, v in repl.items():
        tpl = tpl.replace("{{%s}}" % k, v)

    left = [p for p in ("{{%s}}" % k for k in repl) if p in tpl]
    if left:
        sys.exit(f"[错误] 模板占位符未替换：{left}")

    if rng != 252:
        tpl = tpl.replace('data-span="252" aria-pressed="true"', 'data-span="252"')
        tpl = tpl.replace(f'data-span="{rng}"', f'data-span="{rng}" aria-pressed="true"', 1)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(tpl, encoding="utf-8")
    return out_path


# ---------------------------------------------------------------- cli
def common_args(p):
    p.add_argument("--a", default=DEFAULT_A, help="A 腿（股票）中证代码，默认 H00300 沪深300全收益")
    p.add_argument("--b", default=DEFAULT_B, help="B 腿（债券）中证代码，默认 930897 二级债基")
    p.add_argument("--base", default=DEFAULT_BASE, help="归一化基期，默认 2013-01-04")
    p.add_argument("--start", default="2009-01-01", help="数据起点，默认 2009-01-01")
    p.add_argument("--end", default=date.today().isoformat(), help="数据终点，默认今天")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(prog="ebr", description="股债比价：中证指数日频数据 → 文字快照 / HTML 图")
    sub = ap.add_subparsers(dest="cmd", required=True)

    q = sub.add_parser("quick", help="输出文字快照")
    common_args(q)
    q.add_argument("--json", action="store_true", help="以 JSON 输出")

    h = sub.add_parser("html", help="生成可交互 HTML 图表")
    common_args(h)
    h.add_argument("--out", required=True, help="输出 html 路径")
    h.add_argument("--range", type=int, default=252, choices=[21, 63, 126, 252, 756, 0],
                   help="初始视图长度（交易日），默认 252≈1年")
    h.add_argument("--title", default=None, help="页面标题")
    h.add_argument("--template", default=None, help="自定义模板路径")
    h.add_argument("--no-quote", action="store_true", help="不显示开头的引语")

    args = ap.parse_args()
    series = load(args.a, args.b, args.start, args.end)
    m = analyze(series, base=args.base)

    if args.cmd == "quick":
        if args.json:
            brief = {k: m[k] for k in ("asof", "n", "base", "a_code", "b_code", "a_name", "b_name",
                                       "a_last", "b_last", "a_1y", "b_1y", "ratio",
                                       "ratio_min_1y", "ratio_max_1y", "fwd_mean", "fwd_win")}
            brief["zones"] = [{k: z[k] for k in ("s", "e", "len", "min_ratio", "fwd120")} for z in m["zones"]]
            brief["rs"] = {str(k): v for k, v in m["rs"].items()}
            print(json.dumps(brief, ensure_ascii=False, indent=2))
        else:
            print(quick_text(m))
        return

    out = render_html(m, args.out, rng=args.range, title=args.title,
                      quote="" if args.no_quote else DEFAULT_QUOTE, template=args.template)
    zl = m["zones"][-1] if m["zones"] else None
    print(f"✔ 已生成 {out}")
    print(f"  {m['a_name']} {num(m['a_last'])} | {m['b_name']} {num(m['b_last'])} | "
          f"比价 {m['ratio']:.3f}（距 1.00 {pct((m['ratio'] - 1) * 100)}）")
    if zl:
        print(f"  最近一次跌破 {m['series']['dates'][zl['s']]} → {m['series']['dates'][zl['e']]}"
              f"（{zl['len']} 个交易日）")


if __name__ == "__main__":
    main()
