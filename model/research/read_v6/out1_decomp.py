"""Outages study, part 1: where did the losses come from? East/Ottawa RT-DA = Ontario-wide RT-DA (system) + change in the hub's spread
to the Ontario zonal price between DA and RT (congestion/losses = 'basis'). Current A/B calls, 15 MW."""
import pandas as pd, numpy as np
pd.set_option('display.width', 250)
p = pd.read_csv('in/prices.csv'); w = p.pivot_table(index=['date', 'he'], columns='zone', values=['da', 'rt']).reset_index()
w.columns = ['date', 'he'] + [f'{a}_{b}' for a, b in w.columns[2:]]
R = []
for z in ('EAST', 'OTTAWA'):
    d = pd.read_pickle(f'frame_{z}.pkl'); d = d[d.y_rd.notna() & (d.date <= '2026-12-01') & d.bm_tier.isin(['A', 'B'])][['date', 'he', 'bm_side', 'y_rd']].copy()
    d = d.merge(w, on=['date', 'he'], how='left'); d['zone'] = z
    d['sys'] = d.rt_ONTARIO - d.da_ONTARIO; d['basis'] = (d[f'rt_{z}'] - d.rt_ONTARIO) - (d[f'da_{z}'] - d.da_ONTARIO)
    chk = (d.sys + d.basis - d.y_rd).abs(); assert chk.max() < 0.05, chk.max()            # decomposition adds up exactly
    R.append(d)
r = pd.concat(R); r['pl'] = 15 * r.bm_side * r.y_rd; r['pl_sys'] = 15 * r.bm_side * r.sys; r['pl_basis'] = 15 * r.bm_side * r.basis
print('All A/B calls, Sep 8 2025 - Dec 1 2026 (East+Ottawa): total $%.0f = system $%.0f + hub basis $%.0f' % (r.pl.sum(), r.pl_sys.sum(), r.pl_basis.sum()))
print('typical size per hour: |system RT-DA| $%.1f, |basis change| $%.1f' % (r.sys.abs().mean(), r.basis.abs().mean()))
d = r.groupby('date')[['pl', 'pl_sys', 'pl_basis']].sum(); d['side'] = r.groupby('date').bm_side.agg(lambda s: 'long' if (s > 0).all() else 'short' if (s < 0).all() else 'mixed')
worst = d.nsmallest(20, 'pl')
print('\nWorst 20 days: how much was system vs hub basis (congestion/losses)')
print(worst.round(0).to_string())
print('\nWorst 20 days total: $%.0f, of which system $%.0f, basis $%.0f' % (worst.pl.sum(), worst.pl_sys.sum(), worst.pl_basis.sum()))
print('days where basis lost $5k+: %d (total $%.0f); days where basis made $5k+: %d (total $%.0f)' % ((d.pl_basis < -5000).sum(), d.pl_basis[d.pl_basis < -5000].sum(), (d.pl_basis > 5000).sum(), d.pl_basis[d.pl_basis > 5000].sum()))
r.to_pickle('decomp.pkl'); d.to_csv('out_decomp_daily.csv')
