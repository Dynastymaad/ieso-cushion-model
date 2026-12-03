"""Forensics of the current model's big losing days (A/B calls, East + Ottawa, 15 MW, Sep 8 2025 - Dec 1 2026).
For each losing day, over the hours that lost money:
  * hub spread (congestion/losses) vs Ontario-wide part of the loss
  * what changed after the bid, in MW 'against the call' (+ = moved the way that hurt us):
      unit slip      : gas/nuclear/hydro that IESO's plan assumed back but was added back out after the bid (fuel level, min(returns assumed, MW added))
      new outage     : other MW added to the outage plan after the bid (trips / forced)
      early return   : MW that came back earlier than the plan (outages removed after the bid)
      load miss      : actual Ontario demand - IESO forecast at the bid
      wind miss      : IESO wind forecast - actual wind;  solar miss likewise
  * what the bid could see: NY vs our DA (import pull), public spare, why the model made the call (largest piece of the read)
Cause = the hub spread if it carried 40%+ of the loss; else the largest against-the-call MW item if it is 300+ MW; else 'none of these (DA priced / other)'."""
import pandas as pd, numpy as np
pd.set_option('display.width', 300); pd.set_option('display.max_columns', 40); pd.set_option('display.max_colwidth', 60)
END = '2026-12-01'
dec = pd.read_pickle('decomp.pkl')                              # A/B calls with sys / basis split, both zones
fr = pd.read_csv('in/fuel_returns.csv')
E = pd.read_pickle('frame_EAST.pkl'); E = E[E.date <= END]
ph = pd.read_csv('in/physics_history_EAST.csv', low_memory=False)
pcs = ['p_Load gap', 'p_Wind gap', 'p_Spare', 'p_DA priced', 'p_Ramps', 'p_NY pull', 'p_Hour/weekend']
ph['why'] = ph[pcs].abs().idxmax(axis=1).str[2:]
x = E[['date', 'he', 'dem_fc', 'y_ont_dem', 'wind_fc', 'y_g_wind', 'solar_fc', 'y_g_solar', 'pub_sp', 'spr', 'da_fc', 'y_da', 'gL_best', 'gW_best']].merge(fr, on=['date', 'he'], how='left')
for s in ('gas', 'nuc', 'hyd'):
    ret = x[f'ret_{s}'].clip(lower=0); add = x[f'add_{s}']
    x[f'slip_{s}'] = np.minimum(ret, add.clip(lower=0)); x[f'new_{s}'] = add.clip(lower=0) - x[f'slip_{s}']; x[f'early_{s}'] = (-add).clip(lower=0)
x['slip'] = x[['slip_gas', 'slip_nuc', 'slip_hyd']].sum(axis=1); x['new_out'] = x[['new_gas', 'new_nuc', 'new_hyd']].sum(axis=1)
x['early'] = x[['early_gas', 'early_nuc', 'early_hyd']].sum(axis=1)
x['load'] = x.y_ont_dem - x.dem_fc; x['wind'] = x.wind_fc - x.y_g_wind; x['solar'] = x.solar_fc - x.y_g_solar
d = dec.merge(x, on=['date', 'he'], how='left').merge(ph[['date', 'he', 'why']], on=['date', 'he'], how='left')
d['s'] = d.bm_side
# against-the-call MW (+ = hurt the call). A short is hurt by things that tighten; a long by things that loosen.
d['A_slip'] = -d.s * d.slip;   d['A_new'] = -d.s * d.new_out;   d['A_early'] = d.s * d.early
d['A_load'] = -d.s * d.load;   d['A_wind'] = -d.s * d.wind;     d['A_solar'] = -d.s * d.solar
days = d.groupby('date').pl.sum()
losers = days[days <= -8000].sort_values().index
rows = []
for D in losers:
    g = d[d.date == D]; L = g[g.pl < 0]; wts = -L.pl / -L.pl.sum()
    r = dict(date=D, day_pl=round(g.pl.sum()), side='short' if (g.s < 0).all() else 'long' if (g.s > 0).all() else 'mixed',
             loss_hours=len(L), lost_in_losers=round(L.pl.sum()), spread_part=round(L.pl_basis.sum()), spread_share=round(L.pl_basis.sum() / L.pl.sum(), 2))
    for k in ('A_slip', 'A_new', 'A_early', 'A_load', 'A_wind', 'A_solar'): r[k[2:]] = round(float((L[k] * wts).sum()))
    r['ny_vs_da'] = round(float(L.spr.mean()), 0); r['spare_bid'] = round(float(L.pub_sp.mean())); r['da_vs_fc'] = round(float((L.y_da - L.da_fc).mean()), 1)
    r['why_called'] = L.why.mode().iloc[0] if L.why.notna().any() else ''
    r['worst_hours'] = ','.join(str(int(h)) for h in L.nsmallest(3, 'pl').he)
    mw = {k: r[k] for k in ('slip', 'new', 'early', 'load', 'wind', 'solar')}; top = max(mw, key=mw.get)
    if r['spread_share'] >= 0.4: cause = 'congestion (hub spread)'
    elif mw[top] >= 300: cause = {'slip': 'unit did not come back (slip)', 'new': 'unit went out after the bid', 'early': 'unit came back early',
                                  'load': 'load miss', 'wind': 'wind miss', 'solar': 'solar miss'}[top]
    else: cause = 'none of these (DA priced / other)'
    r['cause'] = cause; rows.append(r)
t = pd.DataFrame(rows)
print(f'Days that lost $8k+ (current A/B calls, both hubs, 15 MW): {len(t)} days, ${t.day_pl.sum():,.0f} of the total')
print(t.to_string(index=False))
s = t.groupby('cause').agg(days=('date', 'size'), lost=('day_pl', 'sum')).sort_values('lost'); s['share_of_loss'] = (s.lost / s.lost.sum()).round(2)
print('\nBy cause:'); print(s.to_string())
# second-largest cause too (days are often a mix)
t.to_csv('out_forensic_days.csv', index=False); d.to_pickle('forensic_hours.pkl')
allp = days[days.index >= '2025-09-08']
print(f'\nContext: {int((allp < 0).sum())} losing days total, ${allp[allp < 0].sum():,.0f}; the {len(t)} days above are ${t.day_pl.sum():,.0f} of that ({t.day_pl.sum() / allp[allp < 0].sum():.0%}).')
