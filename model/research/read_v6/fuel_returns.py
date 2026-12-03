"""read_v6: returns IESO assumes by fuel (D-1 same HE outage as of D's bid minus D's bid outage) and what was added back after the bid. Read-only use of outage_timeline."""
import sys; sys.path.insert(0, 'model')
import pandas as pd, outage_timeline as OT
t = OT.load(); keys = t[['date', 'he']].drop_duplicates().sort_values(['date', 'he']).reset_index(drop=True)
D = pd.to_datetime(keys.date); bid = D - pd.Timedelta(days=1) + pd.Timedelta(hours=9); end = D + pd.Timedelta(days=1)
b = OT.asof(t, keys.date, keys.he, bid); f = OT.asof(t, keys.date, keys.he, end)
p = OT.asof(t, (D - pd.Timedelta(days=1)).dt.date.astype(str), keys.he, bid)
for s in ('gas', 'nuc', 'hyd'):
    keys[f'ret_{s}'] = (p[s] - b[s]).values; keys[f'add_{s}'] = (f[s] - b[s]).values; keys[f'out_{s}_bid'] = b[s].values
keys.to_csv('model/research/read_v6/inputs/fuel_returns.csv', index=False); print(keys.shape, keys.date.min(), keys.date.max())
