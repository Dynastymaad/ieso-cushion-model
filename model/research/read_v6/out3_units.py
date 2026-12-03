"""Outages study, part 3: outages that were or weren't in IESO's plan at the bid.
  surprise_out = MW added to the gas+nuclear+hydro outage plan AFTER the bid (outage timeline, final vs bid vintage)   [+ = unplanned outages]
  unit trips   = gas/nuclear units running at the D-1 morning bid that lost all capability during D (unit report)
Effect on RT-DA and on the current calls, then: what (if anything) at the bid predicted them."""
import pandas as pd, numpy as np
pd.set_option('display.width', 250)
fr = pd.read_csv('in/fuel_returns.csv'); U = pd.read_pickle('units.pkl')
r = pd.read_pickle('decomp.pkl')
E = pd.read_pickle('frame_EAST.pkl'); E = E[E.y_rd.notna() & (E.date <= '2026-12-01')]
h = E[['date', 'he', 'y_rd', 'pub_sp', 'trips_d1', 'add_after_m7', 'ret_assumed', 't_fc', 'dem_fc']].merge(fr[['date', 'he', 'add_gas', 'add_nuc', 'add_hyd']], on=['date', 'he'], how='left')
h['surprise'] = h[['add_gas', 'add_nuc', 'add_hyd']].sum(axis=1, min_count=1)
h['b'] = pd.cut(h.surprise, [-1e9, -500, -100, 100, 500, 1000, 1e9], labels=['came back 500+ early', '100-500 early', 'as planned', '100-500 unplanned out', '500-1,000 unplanned', '1,000+ unplanned'])
print('East RT-DA by outage MW that changed after the bid (all hours, Sep 2025 - Dec 1 2026):')
print(h.groupby('b', observed=True).agg(hours=('y_rd', 'size'), rt_minus_da=('y_rd', 'mean'), median=('y_rd', 'median'), spike_rate=('y_rd', lambda v: (v > 50).mean())).round(2).to_string())
# current calls in those hours
c = r.merge(h[['date', 'he', 'b', 'surprise']], on=['date', 'he'], how='left')
print('\nCurrent A/B calls, $ at 15 MW, by outage surprise:')
print(c.groupby(['b', 'bm_side'], observed=True).pl.agg(['size', 'sum', lambda v: (v > 0).mean()]).round(2).unstack('bm_side').to_string())
# unit trips (gas + nuclear): running at the bid (D-1 HE7-9 capability >= 50% rating), capability 0 for 2+ hours on D
u = U[U.fuel.isin(['GAS', 'NUCLEAR'])].copy(); u['cap'] = u.cap.fillna(0)
rating = u.groupby('unit').cap.quantile(.98); u['rating'] = u.unit.map(rating)
bid = u[u.he.between(7, 9)].groupby(['date', 'unit']).cap.mean().reset_index(); bid['date'] = (pd.to_datetime(bid.date) + pd.Timedelta(days=1)).dt.strftime('%Y-%m-%d')
z = u.groupby(['date', 'unit']).agg(zero_h=('cap', lambda v: (v <= 0).sum()), fuel=('fuel', 'first'), rating=('rating', 'first')).reset_index()
t = bid.merge(z, on=['date', 'unit']); t = t[(t.cap >= 0.5 * t.rating) & (t.zero_h >= 2)]
trips = t.groupby('date').agg(trip_units=('unit', 'size'), trip_mw=('rating', 'sum')).reset_index()
print(f'\nUnit trips found (running at the bid, 0 capability 2+ hours on D): {len(t)} unit-days on {trips.date.nunique()} days, Sep 2025 - Dec 1 2026 window: {(trips.date >= "2025-09-08").sum()} days')
dd = c.groupby('date').agg(pl=('pl', 'sum'), shorts=('bm_side', lambda s: (s < 0).sum())).reset_index().merge(trips, on='date', how='left').fillna({'trip_units': 0, 'trip_mw': 0})
dd['tripday'] = dd.trip_mw >= 300
print(dd.groupby('tripday').agg(days=('pl', 'size'), pl_day=('pl', 'mean'), worst=('pl', 'min'), loss_days=('pl', lambda v: (v < 0).mean())).round(0).to_string())
# which of the worst 20 days had unplanned outages / trips
w = dd.nsmallest(20, 'pl').merge(h.groupby('date').surprise.max().rename('max_unplanned_mw').reset_index(), on='date', how='left')
print('\nWorst 20 days: unit trips and peak unplanned-outage MW on the day'); print(w[['date', 'pl', 'trip_units', 'trip_mw', 'max_unplanned_mw']].round(0).to_string(index=False))
t.to_csv('out_unit_trips.csv', index=False); h.to_pickle('out3_h.pkl'); dd.to_csv('out3_days.csv', index=False)
