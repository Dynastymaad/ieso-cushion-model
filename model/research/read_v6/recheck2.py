"""Re-check of the Dec 3 forensic + caps numbers from raw files (physics history + price file + outage timeline export)."""
import pandas as pd, numpy as np
ok = lambda c, m: print(('OK   ' if c else 'FAIL ') + m)
p = pd.read_csv('in/prices.csv'); fr = pd.read_csv('in/fuel_returns.csv'); rows = []
for z in ('EAST', 'OTTAWA'):
    h = pd.read_csv(f'in/physics_history_{z}.csv', low_memory=False)[['date', 'he', 'tier', 'side']]
    x = h[h.tier.isin(['A', 'B'])].merge(p[p.zone == z][['date', 'he', 'da', 'rt']], on=['date', 'he']); x = x[(x.date <= '2026-12-01') & x.rt.notna() & x.da.notna()]
    x['pl'] = 15 * x.side * (x.rt - x.da); rows.append(x)
r = pd.concat(rows); d = r.groupby('date').pl.sum()
L = d[d <= -8000]; ok(len(L) == 25 and abs(L.sum() + 434679) < 5, f'25 days lost $8k+, total ${L.sum():,.0f}')
ok(abs(d[d < 0].sum() + 743837) < 5 and (d < 0).sum() == 157, f'{(d < 0).sum()} losing days, ${d[d < 0].sum():,.0f}')
# unit surprises against the call, UNweighted average over losing hours (different weighting from the report)
x = r.merge(fr, on=['date', 'he'], how='left')
for s in ('gas', 'nuc', 'hyd'):
    x[f'sl_{s}'] = np.minimum(x[f'ret_{s}'].clip(lower=0), x[f'add_{s}'].clip(lower=0)); x[f'nw_{s}'] = x[f'add_{s}'].clip(lower=0) - x[f'sl_{s}']; x[f'er_{s}'] = (-x[f'add_{s}']).clip(lower=0)
x['A_unit'] = np.maximum.reduce([-x.side * x[['sl_gas', 'sl_nuc', 'sl_hyd']].sum(axis=1), -x.side * x[['nw_gas', 'nw_nuc', 'nw_hyd']].sum(axis=1), x.side * x[['er_gas', 'er_nuc', 'er_hyd']].sum(axis=1)])
lh = x[x.pl < 0].groupby('date').A_unit.mean()
for lab, ds in (('big losers', L.index), ('other losing days', d[(d < 0) & (d > -8000)].index), ('winning days', d[d > 0].index)):
    print(f'   unit surprise 300+ MW against the call (unweighted): {lab:<18} {(lh.reindex(ds) >= 300).mean():.0%}')
# caps: cap 10 h per side per hub per day, full window
w = r[r.date >= '2025-10-24'].copy(); w['n'] = w.groupby(['date', w.index // 10**9, 'side']).side.transform('size')
w['zone'] = np.repeat(['EAST', 'OTTAWA'], [len(rows[0][rows[0].date >= '2025-10-24']), len(rows[1][rows[1].date >= '2025-10-24'])])
w['n'] = w.groupby(['date', 'zone', 'side']).side.transform('size'); mw = np.where(w.n > 10, 15 * 10 / w.n, 15.0)
tot = (w.side * mw * (w.rt - w.da)).sum(); ok(abs(tot - 975790) < 5, f'cap 10 h per side per hub, full window: ${tot:,.0f} (reported $975,790)')
