"""Leak check: same pipeline, but the target is replaced by RT-DA from a random OTHER day (same HE). A clean pipeline should earn ~0."""
import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from backtest import walk, feats
SA = pd.read_pickle('stageA.pkl'); E = pd.read_pickle('frame_EAST.pkl'); E = E[E.date <= '2026-12-01']
d = E.merge(SA.drop(columns='a_rt_spare'), on=['date', 'he'], how='inner')
d['a_rt_spare'] = d.pub_sp - d.a_netload - d.a_add.clip(lower=0) - d.a_nuc - d.a_exp
rng = np.random.default_rng(1); ds = sorted(d.date.unique()); perm = dict(zip(ds, rng.permutation(ds)))
key = d.set_index(['date', 'he']).y_rd
d['y_rd_true'] = d.y_rd; d['y_rd'] = [key.get((perm[a], b), np.nan) for a, b in zip(d.date, d.he)]
X = [c for c in feats(d) if c != 'y_rd_true']
p = walk(d, {'e': ('y_rd', 'regression', None, (-150, 300))}, X, start='2026-01-05', every=14)
p = p.merge(d[['date', 'he', 'y_rd', 'y_rd_true']], on=['date', 'he'])
s = np.where(p.e >= 5, 1, np.where(p.e <= -5, -1, 0))
print('shuffled target: P&L vs the shuffled target $', round((15 * s * p.y_rd).sum()), '| vs the real RT-DA $', round((15 * s * p.y_rd_true).sum()), '| hours', int((s != 0).sum()))
