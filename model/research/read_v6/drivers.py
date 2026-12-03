"""Phase 2: one driver at a time. Diagnostics only: nothing here is used to choose model inputs (the backtest uses every candidate)."""
import pandas as pd, numpy as np
d = pd.concat([pd.read_pickle(f'frame_{z}.pkl') for z in ('EAST',)])
d = d[d.y_rd.notna() & (d.date <= '2026-12-01')].copy()
d['q'] = pd.PeriodIndex(d.date, freq='Q').astype(str); d['rdc'] = d.y_rd.clip(-150, 300)
d['tight'] = d.pub_sp < 3000
# 1) do the bid-time gaps predict the realized surprise?
print('=== Do the forecast gaps point the right way? (East hours, Sep 2025 - Dec 1 2026) ===')
for gap, err, lab in (('gL_tesla', 'y_L_err_ieso', 'Tesla - IESO load  vs  actual - IESO load'),
                      ('gL_meteo', 'y_L_err_ieso', 'Meteo - IESO load   vs  actual - IESO load'),
                      ('gW_best', 'y_W_err_ieso', 'IESO - Meteo/models wind  vs  IESO - actual wind'),
                      ('L_err_ieso_b7', 'y_L_err_ieso', "IESO's own 7-day load bias (same HE)  vs  actual - IESO"),
                      ('W_err_ieso_b7', 'y_W_err_ieso', "IESO's own 7-day wind bias  vs  IESO - actual"),
                      ('ret_assumed', 'y_add_after', 'returns IESO assumes  vs  outage MW added after the bid'),
                      ('add_after_m7', 'y_add_after', 'post-bid additions last 7 days  vs  added after this bid'),
                      ('exp_hat_vs_med', 'y_exp_surp', 'export model minus the 14-day median  vs  actual exports minus median'),
                      ('spr', 'y_exp_surp', 'NY minus our DA  vs  actual exports minus median'),
                      ('imp_cap_cut', 'y_exp_surp', 'import limit cut  vs  actual exports minus median'),
                      ('nuc_slip', 'y_nuc_surp', 'nuclear plan minus running 2 days ago  vs  plan minus actual')):
    x = d[[gap, err]].dropna()
    if len(x) < 200: continue
    big = x[x[gap].abs() >= x[gap].abs().quantile(.75)]
    print(f'  {lab:<70} corr {x[gap].corr(x[err]):+.2f} | biggest quarter of the signal: right side {(np.sign(big[gap]) == np.sign(big[err])).mean():.0%}, '
          f'realized {big[err].abs().mean():.0f} MW avg ({len(x):,} h)')
# 1b) when has Tesla been beating IESO lately, is its gap more reliable?
x = d[['gL_tesla', 'y_L_err_ieso', 'tesla_edge21']].dropna(); x = x[x.gL_tesla.abs() >= 200]
for lab, m in (('Tesla better than IESO lately', x.tesla_edge21 > 50), ('IESO better than Tesla lately', x.tesla_edge21 < -50)):
    y = x[m]; print(f'  gap 200+ MW, {lab:<32} right side {(np.sign(y.gL_tesla) == np.sign(y.y_L_err_ieso)).mean():.0%} ({len(y)} h)')
# 2) how does each driver move RT-DA, loose vs tight hours?
print('\n=== RT - DA (East $/MWh, clipped -150..300) by driver: bottom fifth vs top fifth of the driver, loose vs tight (<3,000 MW spare) ===')
F = ['gL_best', 'gW_best', 'w_range', 'L_vendor_spread', 'ret_assumed', 'out_d1_now', 'trips_d1', 'add_after_m7', 'nuc_slip', 'pub_sp', 'w3', 'g3',
     'spr', 'ny', 'imp_cap_cut', 'exp_cap_cut', 'exp_hat_vs_med', 'flow_vs_assumed7', 'pq_flow_m7', 'pjm_cad_vs_da', 'dawn_chg',
     'vs', 'dafc_vs_d1', 'rd_m7', 'rd_m28', 'spike_rate28', 'rd_dayD2', 't_chg2', 'hdd', 'hol_adj']
rows = []
for f in F:
    x = d[[f, 'rdc', 'tight', 'q']].dropna()
    if x[f].nunique() < 5: continue
    lo, hi = x[f].quantile(.2), x[f].quantile(.8)
    r = {'driver': f}
    for lab, m in (('loose', ~x.tight), ('tight', x.tight)):
        y = x[m]; a, b = y[y[f] <= lo].rdc.mean(), y[y[f] >= hi].rdc.mean(); r[f'{lab}: low'] = a; r[f'{lab}: high'] = b; r[f'{lab}: high-low'] = b - a
    s = x.groupby('q').apply(lambda y: y[y[f] >= hi].rdc.mean() - y[y[f] <= lo].rdc.mean(), include_groups=False).dropna()
    allv = x[x[f] >= hi].rdc.mean() - x[x[f] <= lo].rdc.mean()
    r['quarters same sign'] = f'{int((np.sign(s) == np.sign(allv)).sum())}/{len(s)}'
    rows.append(r)
t = pd.DataFrame(rows).set_index('driver').round(1)
print(t.sort_values('tight: high-low', key=abs, ascending=False).to_string())
t.to_csv('out_drivers_rtda.csv')
