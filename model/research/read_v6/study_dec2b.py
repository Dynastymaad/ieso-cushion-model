"""Dec 2 2026 follow-up: (1) spread-driven interchange (NY minus our DA at the bid) vs RT-DA and actual flows; the 'NY below our DA -> short' rule
on the current calls, thresholds 10/15/20/25, three periods; (2) batteries; (3) returns IESO assumes, by fuel."""
import pandas as pd, numpy as np
pd.set_option('display.width', 250)
fr = pd.read_csv('in/fuel_returns.csv'); fa = pd.read_csv('in/fuel_actual.csv')[['date', 'he', 'g_other']]
R = []
for z in ('EAST', 'OTTAWA'):
    d = pd.read_pickle(f'frame_{z}.pkl'); d = d[d.y_rd.notna() & (d.date <= '2026-12-01')].merge(fr, on=['date', 'he'], how='left'); d['zone'] = z; R.append(d)
r = pd.concat(R); r['per'] = np.where(r.date < '2026-01-01', 'Sep-Dec 25', np.where(r.date <= '2026-06-30', 'Jan-Jun 26', 'Jul-Dec 26'))
e = r[(r.zone == 'EAST') & r.spr.notna()].copy()
e['b'] = pd.cut(e.spr, [-999, -25, -15, -5, 5, 15, 25, 999]); e['xdev'] = e.y_tot_flow - e.exp_exp
print('(1) East RT-DA mean by NY minus our DA forecast'); print(e.pivot_table(index='b', columns='per', values='y_rd', aggfunc='mean', observed=True).round(1).to_string())
print('actual exports minus 14-day median by bucket:', e.groupby('b', observed=True).xdev.mean().round(0).to_dict())
r['s0'] = np.where(r.bm_tier.isin(['A', 'B']), r.bm_side, 0)
for thr in (10, 15, 20, 25):
    r['s1'] = np.where(r.spr <= -thr, -1, r.s0)
    print(f'NY {thr}+ below -> short:', {p: round(((15 * r.s1 * r.y_rd)[r.per == p].sum() - (15 * r.s0 * r.y_rd)[r.per == p].sum())) for p in ('Sep-Dec 25', 'Jan-Jun 26', 'Jul-Dec 26')})
p = pd.read_csv('in/prices.csv'); p = p[p.zone == 'EAST'].merge(fa, on=['date', 'he'], how='left'); p['rd'] = p.rt - p.da; p['m'] = p.date.str[:7]
ev = p[p.he.between(17, 20)]; print('\n(2) storage max discharge vs evening spikes by month'); print(ev.groupby('m').agg(storage_max=('g_other', 'max'), spike_rate=('rd', lambda v: (v > 50).mean())).round(2).to_string())
print('\n(3) returns IESO assumes (300+ MW), East')
for s in ('nuc', 'gas', 'hyd'):
    x = r[(r.zone == 'EAST') & (r[f'ret_{s}'] >= 300)]; dd = x.groupby('date').agg(ret=(f'ret_{s}', 'mean'), add=(f'add_{s}', 'mean'))
    print(f'  {s}: {len(dd)} days, slipped (half+ added back) {((dd["add"] >= 0.5 * dd.ret)).mean():.0%}; RT-DA mean {x.y_rd.mean():+.1f}')
