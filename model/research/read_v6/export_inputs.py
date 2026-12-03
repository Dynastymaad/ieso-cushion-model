"""read_v6: export the raw inputs the rebuild needs (read-only use of the model's own loaders). Dec 2 2026."""
import sys; sys.path.insert(0, 'model')
import pandas as pd, common as C, supply_fc as SF, signals_v2 as SV
O = 'model/research/read_v6/inputs/'
SF.limits_at_bid().to_csv(O + 'limits_at_bid.csv', index=False)
s = SV.schedules(); s.to_csv(O + 'da_schedules.csv', index=False)
p = C.prices(); p[p.zone.isin(['EAST', 'OTTAWA', 'ONTARIO', 'TORONTO', 'WEST'])].to_csv(O + 'prices.csv', index=False)
f = C.fuel_actual(); f.to_csv(O + 'fuel_actual.csv', index=False)
print('limits', len(SF.limits_at_bid()), 'sched', s.columns.tolist()[:12], s.date.min(), s.date.max(), 'prices', p.date.min(), p.date.max(), 'fuel', f.columns.tolist())
