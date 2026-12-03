import pandas as pd, numpy as np, sys
r = pd.read_pickle(sys.argv[1] if len(sys.argv) > 1 else 'preds.pkl')
r = r[r.y_rd.notna()].copy(); r['m'] = r.date.str[:7]
def rule_new(x, thr=5):
    s = np.where(x.e_mean >= thr, 1, np.where(x.e_mean <= -thr, -1, 0)); return s, np.where(s != 0, 15.0, 0)
def rule_new_risk(x, thr=5):
    s, mw = rule_new(x, thr)
    tail = np.where(s > 0, x.e_q50 - x.e_q10, x.e_q90 - x.e_q50).clip(1)
    return s, np.where(s != 0, 15 * np.clip(3 * np.abs(x.e_mean) / tail, 0.25, 1), 0)
def rule_cur(x):
    s = np.where(x.bm_tier.isin(['A', 'B']), x.bm_side, 0); return s, np.where(s != 0, 15.0, 0)
def rule_skew(x, thr=5):
    s = np.where(x.s_mean >= thr, 1, np.where(x.s_mean <= -thr, -1, 0)); return s, np.where(s != 0, 15.0, 0)
def book(x, rule, name):
    s, mw = rule(x); pl = s * mw * x.y_rd.values; x = x.assign(s=s, mw=mw, pl=pl)
    t = x[x.s != 0]; d = x.groupby(['date']).pl.sum(); d = d[x.groupby('date').s.apply(lambda v: (v != 0).any())]
    w, l = d[d > 0], d[d < 0]; mo = x.groupby('m').pl.sum()
    ev = t[(t.s > 0) & t.he.between(16, 21)]
    return dict(model=name, hours=len(t), MWh=round(t.mw.sum()), total=round(pl.sum()), per_MWh=round(pl.sum() / max(t.mw.sum(), 1), 2), hit=round((t.s * t.y_rd > 0).mean(), 3),
                longs=round(t[t.s > 0].pl.sum()), shorts=round(t[t.s < 0].pl.sum()), eve_longs=round(ev.pl.sum()),
                win_day=round(w.mean()), loss_day=round(l.mean()), win_loss=round(w.mean() / -l.mean(), 2), days_up=f'{len(w)}/{len(d)}',
                worst=round(d.min()), worst5=round(d.nsmallest(5).sum()), worst10=round(d.nsmallest(10).sum()), best=round(d.max()),
                months_up=f'{int((mo > 0).sum())}/{len(mo)}')
rows = []
for z in ('EAST', 'OTTAWA', 'BOTH'):
    x = r if z == 'BOTH' else r[r.zone == z]
    for rule, name in ((rule_cur, 'current A/B tiers'), (rule_skew, 'skew only'), (rule_new, 'NEW read, 15 MW'), (rule_new_risk, 'NEW read, sized by tail')):
        rows.append(dict(zone=z, **book(x, rule, name)))
t = pd.DataFrame(rows); pd.set_option('display.width', 300); pd.set_option('display.max_columns', 30)
print(t.to_string(index=False)); t.to_csv('out_scorecard.csv', index=False)
# by month, both zones
mo = {}
for rule, name in ((rule_cur, 'current'), (rule_skew, 'skew'), (rule_new, 'new 15MW'), (rule_new_risk, 'new sized')):
    s, mw = rule(r); mo[name] = (s * mw * r.y_rd).groupby(r.m).sum().round(0)
print('\nby month, East+Ottawa ($):'); print(pd.DataFrame(mo).to_string())
# named days
print('\nnamed days, East+Ottawa ($):')
for D in ['2026-02-10', '2026-11-27', '2026-12-01', '2026-11-24', '2026-11-26', '2026-07-15']:
    x = r[r.date == D]
    if x.empty: continue
    out = {}
    for rule, name in ((rule_cur, 'current'), (rule_new, 'new 15MW'), (rule_new_risk, 'new sized')):
        s, mw = rule(x); out[name] = round((s * mw * x.y_rd).sum())
    print(' ', D, out)
