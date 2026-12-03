"""Import-pull rule, true walk-forward: each delivery day D, the threshold (or 'off') is chosen only from days <= D-2, by which threshold
would have added the most P&L over everything known so far (min 45 days of history). Then applied to D. Nothing is fixed by hindsight."""
import pandas as pd, numpy as np
R = []
for z in ('EAST', 'OTTAWA'):
    d = pd.read_pickle(f'frame_{z}.pkl'); d = d[d.y_rd.notna() & (d.date <= '2026-12-01')].copy(); d['zone'] = z; R.append(d)
r = pd.concat(R, ignore_index=True); r['s0'] = np.where(r.bm_tier.isin(['A', 'B']), r.bm_side, 0)
TH = [None, 5, 10, 15, 20, 25, 30]
def gain(x, t):
    if t is None: return 0.0
    s1 = np.where(x.spr <= -t, -1, x.s0); return float((15 * (s1 - x.s0) * x.y_rd).sum())
days = sorted(r.date.unique()); chosen = {}; pl0 = {}; pl1 = {}
for D in days:
    cut = (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); h = r[(r.date <= cut) & r.spr.notna()]
    if h.date.nunique() < 45: continue
    t = max(TH, key=lambda t: gain(h, t)); chosen[D] = t
    x = r[r.date == D]; s1 = np.where((t is not None) & (x.spr <= -(t or 0)), -1, x.s0)
    pl0[D] = float((15 * x.s0 * x.y_rd).sum()); pl1[D] = float((15 * s1 * x.y_rd).sum())
o = pd.DataFrame({'thr': pd.Series(chosen), 'cur': pd.Series(pl0), 'rule': pd.Series(pl1)}); o['gain'] = o.rule - o.cur; o['m'] = o.index.str[:7]
print('threshold the walk-forward picked, by month:', o.groupby('m').thr.agg(lambda v: v.mode().iloc[0] if len(v.dropna()) else None).to_dict())
g = o.groupby('m')[['cur', 'rule', 'gain']].sum().round(0); print(g.to_string())
print(f'\nTOTAL {o.index.min()}..{o.index.max()}: current ${o.cur.sum():,.0f} -> with rule ${o.rule.sum():,.0f} (gain ${o.gain.sum():+,.0f}); months better {int((g.gain > 0).sum())}/{len(g)}, worse {int((g.gain < 0).sum())}')
for lab, a, b in (('live period Nov 2 - Dec 1', '2026-11-02', '2026-12-01'), ('last 60 days', '2026-10-03', '2026-12-01')):
    k = o[(o.index >= a) & (o.index <= b)]; dd = k[k.gain != 0]
    print(f'{lab}: gain ${k.gain.sum():+,.0f} on {len(dd)} days it changed anything (better {int((dd.gain > 0).sum())}, worse {int((dd.gain < 0).sum())})')
    print('   ', dd.gain.round(0).to_dict())
d0 = o.cur; d1 = o.rule
print(f'loss days: current avg {d0[d0 < 0].mean():,.0f}, rule avg {d1[d1 < 0].mean():,.0f}; worst10 {d0.nsmallest(10).sum():,.0f} vs {d1.nsmallest(10).sum():,.0f}')
o.to_csv('out_importpull_wf.csv')
