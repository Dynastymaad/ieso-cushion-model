"""Unit-level hourly table (date, he, unit, fuel, cap, out): IESO unit archive (to Sep 27 2026) + NRG (Sep 1 2026 ->, batteries from 2025)."""
import pandas as pd, numpy as np
def to_key(ts_begin):
    t = pd.to_datetime(ts_begin) + pd.Timedelta(hours=1)
    loc = t.dt.tz_localize('America/New_York', ambiguous='NaT', nonexistent='NaT')
    est = loc.dt.tz_convert('Etc/GMT+5').dt.tz_localize(None) - pd.Timedelta(minutes=1)
    return est.dt.date.astype(str), est.dt.hour + 1
g = []
for y in (2025, 2026):
    x = pd.read_csv(f'in/genoutcap_month_{y}.csv.gz').reset_index()
    x.columns = ['date', 'unit', 'fuel', 'meas'] + [f'h{i}' for i in range(1, 25)] + ['junk']
    x = x.drop(columns='junk').melt(id_vars=['date', 'unit', 'fuel', 'meas'], var_name='h', value_name='v'); x['he'] = x.h.str[1:].astype(int); x['v'] = pd.to_numeric(x.v, errors='coerce')
    g.append(x.pivot_table(index=['date', 'he', 'unit', 'fuel'], columns='meas', values='v', aggfunc='last').reset_index())
I = pd.concat(g).rename(columns={'Capability': 'cap', 'Output': 'out'}); I['src'] = 'ieso'
n = pd.read_csv('in/units_long.csv.gz'); n['date'], n['he'] = to_key(n.ts_ept_begin); n = n[n.date != 'NaT']
N = n.pivot_table(index=['date', 'he', 'unit', 'fuel'], columns='kind', values='value', aggfunc='mean').reset_index().rename(columns={'Capability': 'cap', 'Gen': 'out'}); N['src'] = 'nrg'
N['he'] = N.he.astype(int)
# overlap check (Sep 1-27 2026)
k = I.merge(N, on=['date', 'he', 'unit'], suffixes=('_i', '_n'))
print('overlap rows', len(k), '| cap identical', round((k.cap_i - k.cap_n).abs().lt(1).mean(), 3), '| output identical', round((k.out_i - k.out_n).abs().lt(1).mean(), 3))
U = pd.concat([I[I.date < '2026-09-01'], N[(N.date >= '2026-09-01') | (N.fuel == 'STORAGE')]], ignore_index=True)
U = U.drop_duplicates(['date', 'he', 'unit'], keep='last')
U.to_pickle('units.pkl'); print(U.groupby('fuel').agg(units=('unit', 'nunique'), first=('date', 'min'), last=('date', 'max')).to_string())
b = U[U.fuel == 'STORAGE']; print('battery output range', b.out.min(), b.out.max(), '| share of hours with negative output', round((b.out < 0).mean(), 3))
print(b.groupby('unit').agg(cap_max=('cap', 'max'), out_max=('out', 'max'), out_min=('out', 'min'), first=('date', 'min')).to_string())
