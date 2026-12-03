"""Unit returns: when IESO's pre-DA plan has more nuclear (or gas) for D than is running at the bid, what does the unit report show at the bid
(unit already back on the grid and ramping, or still at zero), and how much of the planned return actually shows up on D?"""
import pandas as pd, numpy as np
pd.set_option('display.width', 250)
U = pd.read_pickle('units.pkl'); E = pd.read_pickle('frame_EAST.pkl'); E = E[E.date <= '2026-12-01']
fr = pd.read_csv('in/fuel_returns.csv')
out = []
for fuel, plancol in (('NUCLEAR', 'nuc_av'), ('GAS', 'gas_av')):
    u = U[U.fuel == fuel].copy(); u['cap'] = u.cap.fillna(0); u['out'] = u.out.fillna(0)
    rating = u.groupby('unit').cap.quantile(.98)
    now = u[u.he.between(7, 9)].groupby(['date', 'unit']).agg(cap=('cap', 'mean'), out=('out', 'mean')).reset_index()      # D-1 morning, what the bid sees
    now['date'] = (pd.to_datetime(now.date) + pd.Timedelta(days=1)).dt.strftime('%Y-%m-%d')                               # keyed to delivery day D
    act = u.groupby(['date', 'unit']).agg(capD=('cap', 'mean'), outD=('out', 'mean')).reset_index()
    j = now.merge(act, on=['date', 'unit'], how='left'); j['rating'] = j.unit.map(rating)
    j['state'] = np.select([j.cap >= 0.9 * j.rating, (j.out > 5) | (j.cap > 5)], ['running', 'back on grid, ramping/capped'], 'at zero')
    run_now = j.groupby('date').cap.sum().rename('run_now'); actD = j.groupby('date').capD.sum().rename('capD')
    plan = E.groupby('date')[plancol].mean().rename('plan') if plancol in E else None
    if fuel == 'GAS': plan = E.groupby('date').gas_av.mean().rename('plan')
    dd = pd.concat([plan, run_now, actD], axis=1).dropna(); dd['gap'] = dd.plan - dd.run_now; dd['delivered'] = dd.capD - dd.run_now
    ramp = j[j.state == 'back on grid, ramping/capped'].groupby('date').apply(lambda x: (x.rating - x.cap).sum(), include_groups=False).rename('ramp_mw')
    zero_short = j[(j.state == 'at zero')].groupby('date').rating.sum().rename('zero_mw')
    dd = dd.join(ramp).join(zero_short).fillna({'ramp_mw': 0, 'zero_mw': 0}); dd['fuel'] = fuel
    out.append(dd.reset_index().rename(columns={'index': 'date'}))
dd = pd.concat(out)
rd = E.groupby('date').y_rd.mean().rename('rd_day'); ev = E[E.he.between(8, 23)].groupby('date').y_rd.mean().rename('rd_onpeak')
dd = dd.merge(rd, left_on='date', right_index=True, how='left').merge(ev, left_on='date', right_index=True, how='left')
for fuel in ('NUCLEAR', 'GAS'):
    x = dd[(dd.fuel == fuel) & (dd.gap >= 300)].copy()
    x['how'] = np.where(x.ramp_mw >= 0.5 * x.gap, 'the returning unit is already on the grid (ramping) at the bid', 'nothing on the grid yet (unit still at zero)')
    x['share'] = (x.delivered / x.gap).clip(-1, 2)
    print(f'\n{fuel}: days where IESO plans 300+ MW more than is running at the bid: {len(x)}')
    print(x.groupby('how').agg(days=('date', 'size'), planned_gap=('gap', 'mean'), delivered_avg=('delivered', 'mean'), share_delivered=('share', 'median'),
                               fully_delivered=('share', lambda v: (v >= 0.9).mean()), RT_minus_DA_day=('rd_day', 'mean'), onpeak=('rd_onpeak', 'mean')).round(2).to_string())
    base = dd[(dd.fuel == fuel) & (dd.gap.abs() < 150)]
    print(f'  days with no planned change (|gap|<150): RT-DA day {base.rd_day.mean():+.1f}, on-peak {base.rd_onpeak.mean():+.1f} ({len(base)} days)')
dd.to_csv('out_unit_returns.csv', index=False)
