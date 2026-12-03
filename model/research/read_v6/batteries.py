"""Batteries (storage discharge = 'OTHER' in IESO's output by fuel). Which tight evenings do batteries cover, which do they not, and can we see it at the bid?"""
import pandas as pd, numpy as np
pd.set_option('display.width', 250)
fa = pd.read_csv('in/fuel_actual.csv')[['date', 'he', 'g_other']]
E = pd.read_pickle('frame_EAST.pkl'); E = E[E.y_rd.notna() & (E.date <= '2026-12-01')].merge(fa, on=['date', 'he'], how='left')
E['era'] = np.where(E.date >= '2026-06-01', 'B: ~1,000 MW storage', 'A: <700 MW storage')
B = E[E.date >= '2026-06-01'].copy()
print('Battery era (Jun 1 - Dec 1 2026), East: by hour')
print(B.groupby('he').agg(batt_mw=('g_other', 'mean'), spike_rate=('y_rd', lambda v: (v > 50).mean()), rd=('y_rd', 'mean'), spare=('pub_sp', 'median')).round(2).loc[14:23].T.to_string())
# day-level evening picture
def day(x):
    ev = x[x.he.between(16, 22)]; mo = x[x.he.between(6, 10)]
    tight = ev.pub_sp < 3000
    run, best = 0, 0
    for t in tight.values: run = run + 1 if t else 0; best = max(best, run)
    return pd.Series({'eve_tight_h': int(tight.sum()), 'eve_tight_run': best, 'eve_min_sp': ev.pub_sp.min(), 'morn_min_sp': mo.pub_sp.min(), 'morn_tight': int((mo.pub_sp < 3000).sum()),
                      'eve_spike': int((ev.y_rd > 50).any()), 'eve_rd': ev.y_rd.mean(), 'eve_rd_max': ev.y_rd.max(),
                      'batt_morn': mo.g_other.sum(), 'batt_eve': ev.g_other.sum(), 'batt_peak': ev.g_other.max(),
                      'spike_hour_batt': ev.loc[ev.y_rd.idxmax(), 'g_other'], 'spike_he': ev.loc[ev.y_rd.idxmax(), 'he']})
dd = E.groupby(['date', 'era']).apply(day, include_groups=False).reset_index()
t = dd[dd.eve_tight_h > 0].copy()
print('\nTight evenings (any HE16-22 with spare <3,000 at the bid): evening spike rate')
t['run'] = pd.cut(t.eve_tight_run, [0, 2, 4, 24], labels=['tight 1-2 h in a row', '3-4 h', '5+ h'])
print(t.pivot_table(index='run', columns='era', values='eve_spike', aggfunc=['mean', 'size'], observed=True).round(2).to_string())
t['morn'] = np.where(t.morn_tight > 0, 'morning also tight', 'morning not tight')
print(t.pivot_table(index='morn', columns='era', values='eve_spike', aggfunc=['mean', 'size'], observed=True).round(2).to_string())
b = t[t.era.str.startswith('B')]
print('\nBattery era, tight evenings: where in the evening the biggest RT-DA landed, and what batteries were doing then')
print(b.groupby('eve_spike').agg(days=('date', 'size'), spike_he=('spike_he', 'median'), batt_at_that_hour=('spike_hour_batt', 'mean'), batt_peak=('batt_peak', 'mean'),
                                 batt_morning_mwh=('batt_morn', 'mean'), batt_evening_mwh=('batt_eve', 'mean'), tight_run=('eve_tight_run', 'mean')).round(0).to_string())
print('\nspike days in the battery era: hour of the biggest RT-DA vs battery output at that hour')
print(b[b.eve_spike == 1][['date', 'spike_he', 'eve_rd_max', 'spike_hour_batt', 'batt_peak', 'eve_tight_run', 'morn_tight']].round(0).to_string(index=False))
dd.to_csv('out_battery_days.csv', index=False)
