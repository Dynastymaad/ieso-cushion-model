import pandas as pd, numpy as np
r = pd.read_pickle('preds.pkl').merge(pd.read_pickle('preds_varB.pkl'), on=['date', 'he', 'zone'])
rr = pd.read_pickle('preds_ridge.pkl')[['date', 'he', 'zone', 'r_phys']]; r = r.merge(rr, on=['date', 'he', 'zone'], how='left')
r = r[r.y_rd.notna() & r.bm_tier.isin(['A', 'B'])].copy(); r['s'] = r.bm_side
r['G0_base'] = r.e_mean; r['G3_avg_gbm_ridge'] = (r.e_mean + r.r_phys) / 2; r['G5_avg_all'] = r[['e_mean', 'G1_clip80', 'G2_physics_set', 'G4_simpler_trees']].mean(axis=1)
def book(x, k):
    pl = x.s * 15 * k * x.y_rd; d = pl.groupby(x.date).sum(); l = d[d < 0]; w = d[d > 0]; sk = x[k == 0]
    return dict(total=round(pl.sum()), loss_day=round(l.mean()), ratio=round(w.mean() / -l.mean(), 2), worst10=round(d.nsmallest(10).sum()),
                skipped_h=len(sk), skipped_pl=round((15 * sk.s * sk.y_rd).sum()), skipped_lost=f'{(sk.s * sk.y_rd < 0).mean():.0%}')
rows = []
for per, x in (('DEV', r[r.date <= '2026-06-30']), ('TEST', r[r.date >= '2026-07-01'])):
    rows.append(dict(period=per, model='none (current)', **book(x, pd.Series(1.0, index=x.index))))
    for g in ['G0_base', 'G1_clip80', 'G2_physics_set', 'G4_simpler_trees', 'G3_avg_gbm_ridge', 'G5_avg_all']:
        k = pd.Series(np.where(x.s * x[g] <= -5, 0, 1.0), index=x.index); rows.append(dict(period=per, model=g, **book(x, k)))
t = pd.DataFrame(rows); pd.set_option('display.width', 250); print(t.to_string(index=False))
dev = t[(t.period == 'DEV') & (t.model != 'none (current)')]; base = t[(t.period == 'DEV') & (t.model == 'none (current)')].total.iloc[0]
ok = dev[dev.total >= 0.98 * base]; print('\nPicked on DEV (P&L within 2% of current, then best worst-10):', ok.sort_values('worst10', ascending=False).iloc[0].model if len(ok) else None)
