"""Overlay test: keep the current A/B calls (direction), let the walk-forward v6 models decide SIZE (tail risk) and VETO strong disagreements.
Parameters chosen on DEV (Jan 5 - Jun 30) only; TEST (Jul 1 - Dec 1) reported with those values."""
import pandas as pd, numpy as np
r = pd.read_pickle('preds.pkl'); r = r[r.y_rd.notna() & r.bm_tier.isin(['A', 'B'])].copy(); r['s'] = r.bm_side
r['tl'] = np.where(r.s < 0, r.e_q90, -r.e_q10)          # predicted adverse 1-in-10 move against the call, $/MWh
r['agree'] = r.s * r.e_mean                               # + = v6 expects the call to win
def book(x, mw):
    pl = x.s * mw * x.y_rd; d = pl.groupby(x.date).sum(); w, l = d[d > 0], d[d < 0]
    return dict(total=round(pl.sum()), MWh=round(mw.sum()), per_MWh=round(pl.sum() / mw.sum(), 2), win_day=round(w.mean()), loss_day=round(l.mean()),
                ratio=round(w.mean() / -l.mean(), 2), worst=round(d.min()), worst5=round(d.nsmallest(5).sum()), worst10=round(d.nsmallest(10).sum()))
dev, test = r[r.date <= '2026-06-30'], r[r.date >= '2026-07-01']
print('does the predicted tail mean anything? realized adverse moves by predicted-tail fifth (DEV):')
dev2 = dev.assign(adv=-dev.s * dev.y_rd, b=pd.qcut(dev.tl, 5, labels=False))
print(dev2.groupby('b').agg(tail=('tl', 'median'), avg_pl=('y_rd', lambda v: 0), worst1pct=('adv', lambda v: v.quantile(.99)), pnl=('adv', lambda v: -v.mean())).round(1).drop(columns='avg_pl').to_string())
rows = []
for per, x in (('DEV', dev), ('TEST', test)):
    rows.append(dict(period=per, rule='current tiers, 15 MW', **book(x, pd.Series(15.0, index=x.index))))
    for T in (30, 50, 80):
        mw = 15 * np.clip(T / x.tl.clip(lower=1), 0.25, 1); rows.append(dict(period=per, rule=f'size down when tail > ${T}', **book(x, mw)))
    for V in (5, 10, 20):
        mw = pd.Series(np.where(x.agree <= -V, 0, 15.0), index=x.index); rows.append(dict(period=per, rule=f'skip when v6 disagrees by ${V}+', **book(x, mw)))
    for T, V in ((50, 10), (80, 10)):
        mw = pd.Series(np.where(x.agree <= -V, 0, 15 * np.clip(T / x.tl.clip(lower=1), 0.25, 1)), index=x.index)
        rows.append(dict(period=per, rule=f'tail>${T} size down + skip disagree ${V}+', **book(x, mw)))
pd.set_option('display.width', 250); print(pd.DataFrame(rows).to_string(index=False))
