"""Batteries unit by unit (IESO/NRG unit output; discharge only is reported). Which tight evenings do they cover?"""
import pandas as pd, numpy as np
pd.set_option('display.width', 250)
U = pd.read_pickle('units.pkl'); B = U[U.fuel == 'STORAGE'].copy()
# usable energy per unit = 95th percentile of its daily discharge MWh (after it is in service 30 days)
dm = B.groupby(['unit', 'date']).out.sum().reset_index()
first = B.groupby('unit').date.min(); dm = dm[dm.date >= dm.unit.map(lambda u: (pd.Timestamp(first[u]) + pd.Timedelta(days=30)).strftime('%Y-%m-%d'))]
E_u = dm.groupby('unit').out.quantile(.95); P_u = B.groupby('unit').cap.max()
print('battery energy (MWh, 95th pct daily discharge) and power (MW):'); print(pd.DataFrame({'MW': P_u, 'MWh': E_u.round(0), 'hours': (E_u / P_u).round(1)}).to_string())
fl = B.groupby(['date', 'he']).agg(b_out=('out', 'sum'), b_cap=('cap', 'sum')).reset_index()
units_in = B[B.cap > 0].groupby('date').unit.unique()
fl['b_mwh'] = fl.date.map(lambda d: sum(E_u.get(u, 0) for u in units_in.get(d, [])))
E = pd.read_pickle('frame_EAST.pkl'); E = E[E.y_rd.notna() & (E.date <= '2026-12-01')].merge(fl, on=['date', 'he'], how='left')
E[['b_out', 'b_cap', 'b_mwh']] = E[['b_out', 'b_cap', 'b_mwh']].fillna(0)
rows = []
for D, x in E.groupby('date'):
    x = x.set_index('he'); ev = x.loc[16:22]
    if len(ev) < 7: continue
    sh = ev.y_rd.idxmax()
    need = (3000 - ev.pub_sp).clip(lower=0).sum()                # MWh below a 3,000 MW spare line, bid-time view
    spent = x.loc[12:sh - 1, 'b_out'].sum() if sh > 12 else 0     # battery MWh already discharged before the worst hour (from noon)
    rows.append(dict(date=D, mwh=x.b_mwh.max(), cap=ev.b_cap.max(), need=need, tight_h=int((ev.pub_sp < 3000).sum()), morn_tight=int((x.loc[6:10].pub_sp < 3000).sum()),
                     spike=int(ev.y_rd.max() > 50), spike_he=sh, rd_max=ev.y_rd.max(), out_at_spike=ev.loc[sh, 'b_out'], cap_at_spike=ev.loc[sh, 'b_cap'],
                     spent_before=spent, morning_discharge=x.loc[6:11, 'b_out'].sum(), eve_rd=ev.y_rd.mean()))
d = pd.DataFrame(rows); d['left_at_spike'] = (d.mwh - d.spent_before - d.morning_discharge).clip(lower=0)
d['cover'] = np.where(d.need > 0, d.mwh / d.need.clip(lower=1), np.nan)
bat = d[(d.date >= '2025-12-15') & (d.tight_h > 0)].copy()      # Oneida + Hagersville + Napanee + Tilbury + York in service
print(f'\nBattery era (Dec 15 2025 -> Dec 1 2026), evenings with any tight hour at the bid: {len(bat)} days, spike on {bat.spike.mean():.0%}')
bat['state'] = np.select([bat.out_at_spike >= 0.8 * bat.cap_at_spike, bat.left_at_spike < 0.15 * bat.mwh],
                         ['batteries at full power at the worst hour', 'batteries already drained by then'], 'batteries had power/energy left')
print(bat[bat.spike == 1].groupby('state').agg(spike_days=('date', 'size'), median_rd_max=('rd_max', 'median'), spike_he=('spike_he', 'median')).to_string())
print('\nSpike chance by how much battery energy covers the evening need (bid-time): cover = battery MWh / MWh of spare below 3,000')
bat['cov_b'] = pd.cut(bat.cover, [0, 0.5, 1, 2, 4, 1e9], labels=['<0.5x', '0.5-1x', '1-2x', '2-4x', '4x+'])
print(bat.groupby('cov_b', observed=True).agg(days=('date', 'size'), spike=('spike', 'mean'), eve_rd=('eve_rd', 'mean'), need=('need', 'median'), mwh=('mwh', 'median')).round(2).to_string())
pre = d[(d.date < '2025-12-15') & (d.tight_h > 0)].copy(); pre['need_b'] = pd.cut(pre.need, [0, 1000, 3000, 6000, 1e9])
bat['need_b'] = pd.cut(bat.need, [0, 1000, 3000, 6000, 1e9])
print('\nSame evening need, before vs with ~1,000 MW of batteries: spike chance (days)')
print(pd.DataFrame({'before (to Dec 14 2025)': pre.groupby('need_b', observed=True).spike.agg(lambda v: f'{v.mean():.0%} ({len(v)})'),
                    'with batteries': bat.groupby('need_b', observed=True).spike.agg(lambda v: f'{v.mean():.0%} ({len(v)})')}).to_string())
print('\nMorning-also-tight evenings in the battery era: battery MWh used in the morning (HE6-11) and evening spike chance')
print(bat.groupby(bat.morn_tight > 0).agg(days=('date', 'size'), morning_batt_mwh=('morning_discharge', 'mean'), spike=('spike', 'mean'), eve_rd=('eve_rd', 'mean')).round(1).to_string())
d.to_csv('out_battery_days_units.csv', index=False)
