"""NY real-time (Zone A WEST, hourly) vs NY day-ahead: does NY's own RT-vs-DA behaviour carry into Ontario's RT-DA, and is it knowable at the bid?"""
import pandas as pd, numpy as np
from build_frame import roll_by_he
pd.set_option('display.width', 250)
x = pd.read_csv('in/nyiso_rt_zone.csv'); x = x[x.zone == 'WEST'].copy()
t = pd.to_datetime(x.ts, format='%m/%d/%Y %H:%M') + pd.Timedelta(hours=1)
loc = t.dt.tz_localize('America/New_York', ambiguous='NaT', nonexistent='NaT'); est = loc.dt.tz_convert('Etc/GMT+5').dt.tz_localize(None) - pd.Timedelta(minutes=1)
x['date'] = est.dt.date.astype(str); x['he'] = est.dt.hour + 1; x = x[x.date != 'NaT'].groupby(['date', 'he']).lbmp.mean().rename('nyA_rt').reset_index()
ny = pd.read_csv('in/nyiso_zoneA_da.csv').merge(x, on=['date', 'he']); ny['ny_dart'] = ny.nyA_rt - ny.nyA_da
E = pd.read_pickle('frame_EAST.pkl'); E = E[E.y_rd.notna() & (E.date <= '2026-12-01')]
m = E.merge(ny, on=['date', 'he'], how='inner'); m['per'] = np.where(m.date < '2026-01-01', 'Sep-Dec 25', np.where(m.date <= '2026-06-30', 'Jan-Jun 26', 'Jul-Dec 26'))
print('same-hour link: corr(NY RT-DA, Ontario East RT-DA) =', round(m.ny_dart.clip(-150, 300).corr(m.y_rd.clip(-150, 300)), 3), '| hours', len(m))
m['xdev'] = m.y_tot_flow - m.exp_exp
m['b'] = pd.cut(m.ny_dart, [-999, -20, -5, 5, 20, 999])
print(m.groupby('b', observed=True).agg(h=('y_rd', 'size'), ont_rd=('y_rd', 'mean'), ont_exports_vs_usual=('xdev', 'mean')).round(1).to_string())
# knowable at the bid: NY's recent RT-DA by hour (days <= D-2), and yesterday's day-level
ny['ny_dart_c'] = ny.ny_dart.clip(-100, 200)
f = roll_by_he(ny, 'ny_dart_c', 7, 'mean', name='ny_dart_m7').merge(roll_by_he(ny, 'ny_dart_c', 3, 'mean', name='ny_dart_m3'), on=['date', 'he'])
m = m.merge(f, on=['date', 'he'], how='left')
for c in ('ny_dart_m7', 'ny_dart_m3'):
    k = m.dropna(subset=[c]); q = k[c].quantile([.2, .8]).values
    k = k.assign(b=pd.cut(k[c], [-999, q[0], q[1], 999], labels=['NY RT ran BELOW its DA lately', 'middle', 'NY RT ran ABOVE its DA lately']))
    print(f'\n{c}: corr with Ontario RT-DA on D = {k[c].corr(k.y_rd.clip(-150, 300)):+.3f}; same-day NY RT-DA corr {k[c].corr(k.ny_dart.clip(-150,300)):+.3f}')
    print(k.pivot_table(index='b', columns='per', values='y_rd', aggfunc='mean', observed=True).round(1).to_string())
m.to_pickle('ny_frame.pkl')
