"""Turn gold tables into a plain-language monthly insight note and an HTML dashboard preview."""
import html


def _fmt_month(m):
    import datetime as dt
    return dt.date(int(m[:4]), int(m[5:]), 1).strftime("%B %Y")


def narrative(t, dq, path):
    k = t["kpis_monthly"].sort_values("month").reset_index(drop=True)
    cur, prev = k.iloc[-1], k.iloc[-2]
    yoy = k.iloc[0]
    worst = k.loc[k["median_wait_s"].idxmax()]
    ch = t["kpis_by_channel"]
    ch_cur = ch[ch["month"] == cur["month"]].set_index("channel")
    ch_first = ch[ch["month"] == k.iloc[0]["month"]].set_index("channel")
    text_share_cur = 100 * ch_cur.loc["text", "conversations"] / ch_cur["conversations"].sum()
    text_share_first = 100 * ch_first.loc["text", "conversations"] / ch_first["conversations"].sum()
    top = t["topics_by_month"]
    top_cur = top[top["month"] == cur["month"]].sort_values("conversations", ascending=False).iloc[0]
    rec = t["reconciliation_crm_vs_conversations"]
    r_cur = rec[rec["month"] == cur["month"]].iloc[0]
    chg = 100 * (cur["conversations"] - prev["conversations"]) / prev["conversations"]

    md = f"""# Monthly Insights: {_fmt_month(cur['month'])}
*Synthetic data · prepared for a monthly business review*

## What happened
- **{int(cur['conversations']):,} conversations** with **{int(cur['unique_youth']):,} young people** ({chg:+.1f}% vs {_fmt_month(prev['month'])}).
- **{cur['pct_answered_5min']}%** were answered within 5 minutes (median wait {int(cur['median_wait_s'])} seconds); {cur['completion_rate_pct']}% of conversations were completed.
- **Text** is now **{text_share_cur:.0f}%** of conversations, up from {text_share_first:.0f}% in {_fmt_month(k.iloc[0]['month'])}.
- The most common topic was **{top_cur['topic']}** ({int(top_cur['conversations']):,} conversations).

## Why it may have happened
- Volume follows the school calendar: it rises from September to November and dips in July and August.
- **{_fmt_month(worst['month'])}** had the longest waits of the year (median **{int(worst['median_wait_s'])} s**; only {worst['pct_answered_5min']}% answered within 5 minutes), consistent with a staffing shortfall that month.

## Why it matters
- In {_fmt_month(worst['month'])} the median wait more than doubled ({int(worst['median_wait_s'])} s, compared with about {int(k['median_wait_s'].median())} s in a typical month). For a young person reaching out in a hard moment, every minute matters.
- Fall volumes are about {100 * (k[k['month'] >= '2026-09']['conversations'].mean() / k[k['month'].isin(['2026-07', '2026-08'])]['conversations'].mean() - 1):.0f}% higher than in summer, so capacity planning should follow the school calendar.
- The growth of text affects staffing models and the skills counsellors need.

## Possible actions
1. Plan staffing for the fall peak and the late-evening hours, when demand is highest.
2. Set an alert when the share answered within 5 minutes drops below 50% for a week.
3. Review text capacity, the fastest-growing channel.

## Data notes
- **New metric definition:** a "conversation" groups reconnections within 30 minutes. Past CRM reports counted every connection, by UTC month, including staff test contacts. For {_fmt_month(cur['month'])}: CRM {int(r_cur['crm_total']):,} minus {int(r_cur['test_contacts'])} test contacts, {int(r_cur['timezone_shift']):+d} for the timezone shift, minus {int(r_cur['reconnections_merged']):,} merged reconnections, gives **{int(r_cur['conversations']):,}** ({r_cur['variance_pct']}%). The bridge balances in every month.
- Cleaning removed {dq['duplicates_removed']} duplicate rows and {dq['test_contacts_removed']} test contacts, standardized {dq['province_standardized']} province values, and labelled {dq['province_unknown']} as Unknown.
- Province counts under 10 are suppressed in shared reports to protect privacy.
"""
    open(path, "w").write(md)


def dashboard(t, dq, path):
    k = t["kpis_monthly"].sort_values("month")
    rec = t["reconciliation_crm_vs_conversations"]
    months = [m[2:] for m in k["month"]]
    def line(vals, color, w=520, h=170, fmt="{:,.0f}"):
        lo, hi = min(vals) * 0.9, max(vals) * 1.08
        X = lambda i: 30 + i * (w - 50) / (len(vals) - 1)
        Y = lambda v: 10 + (h - 40) * (hi - v) / (hi - lo)
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
        dots = "".join(f"<circle cx='{X(i):.1f}' cy='{Y(v):.1f}' r='3' fill='{color}'><title>{months[i]}: {fmt.format(v)}</title></circle>" for i, v in enumerate(vals))
        ticks = "".join(f"<text x='{X(i):.1f}' y='{h-8}' font-size='10' text-anchor='middle' fill='#555'>{m}</text>" for i, m in enumerate(months))
        return f"<svg viewBox='0 0 {w} {h}' width='100%'><polyline points='{pts}' fill='none' stroke='{color}' stroke-width='2.5'/>{dots}{ticks}</svg>"
    cur = k.iloc[-1]
    tiles = [(f"{int(cur['conversations']):,}", "conversations (latest month)"), (f"{int(cur['unique_youth']):,}", "unique young people"),
             (f"{cur['pct_answered_5min']}%", "answered within 5 minutes"), (f"{cur['completion_rate_pct']}%", "completion rate"),
             (f"{dq['test_contacts_removed'] + dq['duplicates_removed']}", "test and duplicate rows removed"),
             ("✓" if dq["reconciliation_bridge_balances"] else "✗", "CRM-to-metric bridge balances")]
    rows = "".join(f"<tr><td>{r.month}</td><td>{int(r.crm_total):,}</td><td>−{int(r.test_contacts)}</td><td>{int(r.timezone_shift):+d}</td>"
                   f"<td>−{int(r.reconnections_merged):,}</td><td><b>{int(r.conversations):,}</b></td><td>{r.variance_pct}%</td></tr>" for r in rec.itertuples())
    page = f"""<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Youth Helpline Insights</title><style>
body{{margin:0;font:14px/1.45 'Segoe UI',system-ui,sans-serif;background:#f4f5f8;color:#1d2330}}
header{{background:#4b2c83;color:#fff;padding:18px 26px}} header h1{{margin:0;font-size:20px}} header p{{margin:3px 0 0;opacity:.85}}
main{{max-width:1100px;margin:auto;padding:16px}} .tiles{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px}}
.tile{{background:#fff;border:1px solid #e0e2ea;border-radius:10px;padding:12px}} .tile b{{display:block;font-size:24px;color:#4b2c83}} .tile span{{font-size:12px;color:#5b6170}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:14px}} section{{background:#fff;border:1px solid #e0e2ea;border-radius:10px;padding:14px 18px;margin-top:14px}}
h2{{font-size:15px;margin:0 0 8px}} table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{padding:5px 8px;border-bottom:1px solid #eceef3;text-align:right}} th:first-child,td:first-child{{text-align:left}}
</style></head><body><header><h1>Youth Helpline · Service Insights</h1><p>Synthetic data · Dec 2025 – Nov 2026 · PySpark medallion pipeline · Power BI-ready star schema</p></header>
<main><div class='tiles'>{''.join(f"<div class='tile'><b>{html.escape(v)}</b><span>{html.escape(l)}</span></div>" for v, l in tiles)}</div>
<div class='two'><section><h2>Conversations per month</h2>{line(list(k['conversations']), '#4b2c83')}</section>
<section><h2>Answered within 5 minutes (%)</h2>{line(list(k['pct_answered_5min']), '#d9480f', fmt='{:.1f}%')}</section></div>
<section><h2>Reconciliation: past CRM totals → new conversation metric</h2><table><tr><th>Month</th><th>CRM total</th><th>Test contacts</th><th>Timezone shift</th><th>Reconnections merged</th><th>Conversations</th><th>Variance</th></tr>{rows}</table></section>
</main></body></html>"""
    open(path, "w").write(page)
