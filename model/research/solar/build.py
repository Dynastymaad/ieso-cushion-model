import sys, glob; sys.path.insert(0, 'model'); import common as C, pandas as pd, numpy as np
H = pd.concat([pd.read_csv(f) for f in glob.glob('model/research/solar/hrrr_*.csv')])
H['ts'] = pd.to_datetime(H.time)                       # GMT hour-beginning
H = H.groupby('ts')[['shortwave_radiation', 'shortwave_radiation_previous_day1', 'cloud_cover_previous_day1']].mean().reset_index()
est_he = H.ts - pd.Timedelta(hours=5) + pd.Timedelta(hours=1)   # GMT hour-beginning -> EST hour-ending
H['date'], H['he'] = C._ts_to_key(est_he) if hasattr(C, '_ts_to_key') else (None, None)
H = H.rename(columns={'shortwave_radiation': 'sw_now', 'shortwave_radiation_previous_day1': 'sw_d1', 'cloud_cover_previous_day1': 'cc_d1'})
a = C.adq2('preDA'); a['date'] = a.date.astype(str)
keep = ['date', 'he', 'dem_fc', 'solar_fc'] + [c for c in a.columns if 'mbed' in c.lower()]
print('adq cols with embedded:', [c for c in a.columns if 'mbed' in c.lower() or 'Embedded' in c][:5])
A = a[[c for c in keep if c in a.columns]]
fa = C.fuel_actual()[['date', 'he', 'g_solar']]; fa['date'] = fa.date.astype(str)
dm = C.actual_demand()[['date', 'he', 'ont_dem']]; dm['date'] = dm.date.astype(str)
P = pd.read_csv('data/research/physics_history_EAST.csv', usecols=['date', 'he', 'rd', 'tier', 'side', 'gas_hat', 'gas_av'], low_memory=False)
x = H[['date', 'he', 'sw_now', 'sw_d1', 'cc_d1']].merge(A, on=['date', 'he'], how='left').merge(fa, on=['date', 'he'], how='left').merge(dm, on=['date', 'he'], how='left').merge(P, on=['date', 'he'], how='left')
x.to_csv('model/research/solar/solar_frame.csv', index=False); print(x.shape, x.date.min(), x.date.max()); print(x[x.date == '2026-12-07'].iloc[8:16].round(0).to_string())
