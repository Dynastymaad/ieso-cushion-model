"""read_v6 walk-forward backtest. Everything decided BEFORE looking at test results (Dec 2 2026):
  * refit every 7 days; a model used for delivery day D is trained only on rows with date <= D-2 (outcomes known at the D-1 bid)
  * stage A (physics): predict the realized surprises (net load, exports vs the median, outage MW added after the bid, nuclear shortfall)
      -> out-of-sample predictions for every day, then 'expected RT spare' = public spare - net load surprise - post-bid outages - nuclear shortfall
         - extra exports
  * stage B: expected RT-DA (mean on RT-DA clipped -150..300) + 10th/90th percentiles, per zone, all bid-time inputs + stage A outputs
  * fixed hyperparameters, no tuning on the test period
  * a 'skew only' model (hour, weekday, recent RT-DA, DA premium) on the same schedule, as the baseline the new read has to beat."""
import pandas as pd, numpy as np, lightgbm as lgb, sys, warnings
warnings.filterwarnings('ignore')
P = dict(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=50, subsample=0.8, subsample_freq=1, colsample_bytree=0.7, verbose=-1, random_state=7)
EX = {'date', 'zone'}
def feats(d): return [c for c in d.columns if not c.startswith(('y_', 'bm_')) and c not in EX]
def days(d): return sorted(d.date.unique())
def fit_pred(tr, te, X, y, obj='regression', alpha=None, clip=None):
    t = tr.dropna(subset=[y])
    yy = t[y].clip(*clip) if clip else t[y]
    m = lgb.LGBMRegressor(objective=obj, alpha=alpha, **P) if alpha else lgb.LGBMRegressor(objective=obj, **P)
    m.fit(t[X], yy); return m.predict(te[X]), m

def walk(d, targets, X, start, every=7, min_days=56):
    """returns OOS predictions for every date >= start. targets: {name: (ycol, obj, alpha, clip)}"""
    out = []; D = [x for x in days(d) if x >= start]
    for i in range(0, len(D), every):
        block = D[i:i + every]; cut = (pd.Timestamp(block[0]) - pd.Timedelta(days=2)).strftime('%Y-%m-%d')
        tr = d[d.date <= cut]
        if tr.date.nunique() < min_days: continue
        te = d[d.date.isin(block)].copy(); r = te[['date', 'he']].copy()
        for name, (y, obj, a, clip) in targets.items():
            r[name], _ = fit_pred(tr, te, X, y, obj, a, clip)
        out.append(r)
    return pd.concat(out, ignore_index=True)

if __name__ == '__main__':
    E = pd.read_pickle('frame_EAST.pkl'); O = pd.read_pickle('frame_OTTAWA.pkl')
    E = E[E.date <= '2026-12-01']; O = O[O.date <= '2026-12-01']
    X0 = feats(E)
    # ---------- stage A: physics surprises (province-wide; East frame holds the fundamentals)
    A = {'a_netload': ('y_netload_surp', 'regression', None, (-3000, 3000)),
         'a_exp': ('y_exp_surp', 'regression', None, (-4000, 4000)),
         'a_add': ('y_add_after', 'regression', None, (-1000, 4000)),
         'a_nuc': ('y_nuc_surp', 'regression', None, (-1500, 3000)),
         'a_netload_q90': ('y_netload_surp', 'quantile', 0.9, None), 'a_netload_q10': ('y_netload_surp', 'quantile', 0.1, None)}
    SA = walk(E, A, X0, start='2025-11-03')
    SA['a_rt_spare'] = None
    SA.to_pickle('stageA.pkl'); print('stage A', SA.shape, SA.date.min(), SA.date.max())
    res = []
    for z, d in (('EAST', E), ('OTTAWA', O)):
        d = d.merge(SA.drop(columns='a_rt_spare'), on=['date', 'he'], how='inner')
        d['a_rt_spare'] = d.pub_sp - d.a_netload - d.a_add.clip(lower=0) - d.a_nuc - d.a_exp
        d['a_rt_spare_lo'] = d.pub_sp - d.a_netload_q90 - d.a_add.clip(lower=0) - d.a_nuc - d.a_exp
        d['a_inv_rt_spare'] = 1000 / d.a_rt_spare.clip(lower=300); d['a_spread'] = d.a_netload_q90 - d.a_netload_q10
        X = feats(d)
        B = {'e_mean': ('y_rd', 'regression', None, (-150, 300)), 'e_q10': ('y_rd', 'quantile', 0.1, (-400, 800)),
             'e_q50': ('y_rd', 'quantile', 0.5, None), 'e_q90': ('y_rd', 'quantile', 0.9, (-400, 800))}
        SB = walk(d, B, X, start='2026-01-05')
        SK = ['he', 'dow', 'wkend', 'month', 'hol_on', 'hol_us', 'rd_m7', 'rd_m14', 'rd_m28', 'rd_med14', 'vs', 'da_fc', 'dafc_vs_d1']
        SS = walk(d, {'s_mean': ('y_rd', 'regression', None, (-150, 300))}, SK, start='2026-01-05')
        r = SB.merge(SS, on=['date', 'he']).merge(d[['date', 'he', 'y_rd', 'y_da', 'y_rt', 'pub_sp', 'a_rt_spare', 'a_netload', 'a_exp', 'a_add'] + [c for c in d if c.startswith('bm_')]], on=['date', 'he'])
        r['zone'] = z; res.append(r); print(z, r.shape, r.date.min(), r.date.max())
    pd.concat(res).to_pickle('preds.pkl')
