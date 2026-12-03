"""Veto variants on the current A/B calls. Pick on DEV (Jan 12 - Jun 30) by: total P&L must not drop more than 2%, then best worst-10-days.
TEST (Jul 1 - Dec 1) shown for every variant, but the pick is made from DEV alone."""
import pandas as pd, numpy as np
r = pd.read_pickle('preds.pkl'); r = r[r.y_rd.notna() & r.bm_tier.isin(['A', 'B'])].copy(); r['s'] = r.bm_side
r['agree'] = r.s * r.e_mean; r['agree50'] = r.s * r.e_q50; r['tl'] = np.where(r.s < 0, r.e_q90, -r.e_q10)
V = {
 'none (current)':                         lambda x: np.ones(len(x)),
 'V1 skip: mean disagrees $5+':            lambda x: np.where(x.agree <= -5, 0, 1.0),
 'V2 skip: mean disagrees $5+ & tail>$30': lambda x: np.where((x.agree <= -5) & (x.tl > 30), 0, 1.0),
 'V2b skip: disagrees $5+ & tail>$50':     lambda x: np.where((x.agree <= -5) & (x.tl > 50), 0, 1.0),
 'V3 half at $5+, skip at $15+':           lambda x: np.where(x.agree <= -15, 0, np.where(x.agree <= -5, .5, 1.0)),
 'V4 skip: mean AND median disagree':      lambda x: np.where((x.agree <= -5) & (x.agree50 < 0), 0, 1.0),
 'V5 skip: median disagrees $5+':          lambda x: np.where(x.agree50 <= -5, 0, 1.0),
 'V6 skip: disagrees $5+, B tier only':    lambda x: np.where((x.agree <= -5) & (x.bm_tier == 'B'), 0, 1.0),
 'V7 V1 + half size when tail>$80':        lambda x: np.where(x.agree <= -5, 0, np.where(x.tl > 80, .5, 1.0)),
}
def book(x, k):
    mw = 15 * k; pl = x.s * mw * x.y_rd; d = pl.groupby(x.date).sum(); w, l = d[d > 0], d[d < 0]
    sk = x[k == 0]
    return dict(total=round(pl.sum()), MWh=round(mw.sum()), per_MWh=round(pl.sum() / mw.sum(), 2), loss_day=round(l.mean()), ratio=round(w.mean() / -l.mean(), 2),
                worst5=round(d.nsmallest(5).sum()), worst10=round(d.nsmallest(10).sum()), skipped_h=len(sk), skipped_pl=round((15 * sk.s * sk.y_rd).sum()),
                skipped_lost=f'{(sk.s * sk.y_rd < 0).mean():.0%}' if len(sk) else '')
rows = []
for per, x in (('DEV', r[r.date <= '2026-06-30']), ('TEST', r[r.date >= '2026-07-01'])):
    for n, f in V.items(): rows.append(dict(period=per, rule=n, **book(x, pd.Series(f(x), index=x.index))))
t = pd.DataFrame(rows); pd.set_option('display.width', 260); print(t.to_string(index=False))
dev = t[t.period == 'DEV']; base = dev[dev.rule.str.startswith('none')].total.iloc[0]
ok = dev[(dev.total >= 0.98 * base) & ~dev.rule.str.startswith('none')]
pick = ok.sort_values('worst10', ascending=False).iloc[0].rule if len(ok) else None
print('\nPicked on DEV:', pick)
