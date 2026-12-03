import pandas as pd, numpy as np, sys
r = pd.read_pickle('preds_ridge.pkl'); r = r[r.y_rd.notna()].copy(); r['m'] = r.date.str[:7]
def book(x, s, name, mw=15.0):
    pl = s * mw * x.y_rd.values; x = x.assign(s=s, pl=pl); t = x[x.s != 0]
    d = x[x.s != 0].groupby('date').pl.sum(); w, l = d[d > 0], d[d < 0]; mo = x.groupby('m').pl.sum()
    return dict(model=name, hours=len(t), total=round(pl.sum()), per_MWh=round(t.pl.sum() / (15 * max(len(t), 1)), 2), hit=round((t.s * t.y_rd > 0).mean(), 3),
                longs=round(t[t.s > 0].pl.sum()), shorts=round(t[t.s < 0].pl.sum()), eve_longs=round(t[(t.s > 0) & t.he.between(16, 21)].pl.sum()),
                win_day=round(w.mean()), loss_day=round(l.mean()), ratio=round(w.mean() / -l.mean(), 2), worst=round(d.min()), worst5=round(d.nsmallest(5).sum()),
                worst10=round(d.nsmallest(10).sum()), months_up=f'{int((mo > 0).sum())}/{len(mo)}')
sig = lambda v: np.where(v >= 5, 1, np.where(v <= -5, -1, 0))
for per, m in (('DEV Jan 5 - Jun 30', r.date <= '2026-06-30'), ('TEST Jul 1 - Dec 1 (untouched)', r.date >= '2026-07-01')):
    x = r[m]; rows = []
    rows.append(book(x, np.where(x.bm_tier.isin(['A', 'B']), x.bm_side, 0), 'logged A/B tiers (card+read)'))
    rows.append(book(x, sig(x.bm_read.values), 'logged read |>=5|'))
    rows.append(book(x, sig(x.r_base.values), 'rebuilt base read |>=5|'))
    rows.append(book(x, sig(x.r_phys.values), 'base + PHYSICS terms |>=5|'))
    print(f'\n=== {per}, East+Ottawa, 15 MW ==='); print(pd.DataFrame(rows).to_string(index=False))
