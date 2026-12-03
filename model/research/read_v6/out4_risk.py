"""Outages study, part 4: can we see an unplanned-outage day coming, and should shorts be cut on those days?
Step 1 (walk-forward): each day D, a logistic model fitted on days <= D-2 gives P(1,000+ MW of outages added after the bid on D),
        from bid-time inputs only: returns IESO assumes (total, gas, nuclear), outages added after the bid lately (7/21 days), trips in the
        last 24 h, coldest/hottest forecast temperature, peak demand forecast, tightest public spare, planned gas outage, weekend.
Step 2 (walk-forward): rule on top of the current calls -- on days with P >= p: shorts skipped or halved (all shorts, or only shorts in hours
        with public spare < 3,000). p / action / scope (or 'off') picked each day from the days <= D-2 only.
Also reported: the import-pull rule alone, and both rules chosen jointly the same way."""
import pandas as pd, numpy as np, itertools
from sklearn.linear_model import LogisticRegression
pd.set_option('display.width', 250)
END = '2026-12-01'
f = pd.read_pickle('out3_dayfeat.pkl').sort_values('date').reset_index(drop=True)
f['t_cold'] = (32 - f.t_min).clip(lower=0); f['t_hot'] = (f.t_max - 75).clip(lower=0); f['wk'] = f.wkend.astype(float)
X = ['ret', 'ret_gas', 'ret_nuc', 'add7', 'add21', 'trips', 't_cold', 't_hot', 'dem_max', 'sp_min', 'gas_bid', 'wk']
days = list(f.date); prob = {}
for i, D in enumerate(days):
    cut = (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); tr = f[(f.date <= cut)].dropna(subset=X + ['big'])
    if len(tr) < 60 or tr.big.nunique() < 2: continue
    mu, sd = tr[X].mean(), tr[X].std().replace(0, 1)
    m = LogisticRegression(C=0.5, max_iter=500).fit((tr[X] - mu) / sd, tr.big.astype(int))
    x = f.loc[[i], X].fillna(mu); prob[D] = float(m.predict_proba((x - mu) / sd)[0, 1])
f['p_big'] = f.date.map(prob)
k = f.dropna(subset=['p_big'])
print(f'Step 1: walk-forward probability for {len(k)} days ({k.date.min()} .. {k.date.max()})')
k = k.assign(b=pd.qcut(k.p_big, 5, labels=['lowest fifth', '2', '3', '4', 'highest fifth']))
print(k.groupby('b', observed=True).agg(days=('big', 'size'), p_avg=('p_big', 'mean'), actual_share_1000=('big', 'mean'), actual_share_500=('sday', 'mean'), avg_unplanned_mw=('surp', 'mean')).round(2).to_string())
from sklearn.metrics import roc_auc_score
print('AUC (0.5 = no skill):', round(roc_auc_score(k.big.astype(int), k.p_big), 3))
# ---------- step 2: rules on the current calls
R = []
for z in ('EAST', 'OTTAWA'):
    d = pd.read_pickle(f'frame_{z}.pkl'); d = d[d.y_rd.notna() & (d.date <= END)][['date', 'he', 'y_rd', 'bm_tier', 'bm_side', 'spr', 'pub_sp']].copy(); R.append(d)
r = pd.concat(R, ignore_index=True); r['s0'] = np.where(r.bm_tier.isin(['A', 'B']), r.bm_side, 0).astype(float)
r = r.merge(f[['date', 'p_big']], on='date', how='left')
G1 = [None, 5, 10, 15, 20, 25, 30]                                         # import pull threshold
G2 = [None] + [(p, a, sc) for p in (0.4, 0.5, 0.6, 0.7) for a in ('skip', 'half') for sc in ('all', 'tight')]
def size(x, t1, g2):
    s = x.s0.values.copy(); mw = np.full(len(x), 15.0)
    if g2 is not None:
        p, a, sc = g2; m = (s < 0) & (x.p_big >= p).fillna(False).values
        if sc == 'tight': m &= (x.pub_sp < 3000).values
        if a == 'skip': s[m] = 0
        else: mw[m] = 7.5
    if t1 is not None:
        m = (x.spr <= -t1).fillna(False).values; s[m] = -1; mw[m] = 15.0
    return s * mw
alld = sorted(r.date.unique())
def daily(t1, g2): return pd.Series(size(r, t1, g2) * r.y_rd.values).groupby(r.date.values).sum().reindex(alld).values
def walk(cands):
    P = np.array([daily(*c) for c in cands]); out = np.full(len(alld), np.nan); pick = {}
    for i, D in enumerate(alld):
        cut = (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); j = np.searchsorted(alld, cut, side='right')
        if j < 45: continue
        kk = int(np.argmax(P[:, :j].sum(axis=1))); out[i] = P[kk, i]; pick[D] = cands[kk]
    return out, pick
base = daily(None, None)
variants = {'current calls': (base, None),
            'outage-risk rule only': walk([(None, g) for g in G2]),
            'import-pull rule only': walk([(t, None) for t in G1]),
            'both, chosen jointly': walk([(t, g) for t in G1 for g in G2])}
def card(pl, mask):
    d = pd.Series(pl, index=alld)[mask].dropna(); w, l = d[d > 0], d[d < 0]; m = d.groupby(d.index.str[:7]).sum()
    return dict(days=len(d), total=round(d.sum()), win_day=round(w.mean()), loss_day=round(l.mean()), ratio=round(w.mean() / -l.mean(), 2),
                worst=round(d.min()), worst5=round(d.nsmallest(5).sum()), worst10=round(d.nsmallest(10).sum()), months_up=f'{int((m > 0).sum())}/{len(m)}')
first = min(variants['both, chosen jointly'][1])
for per, a, b in (('FULL walk-forward period', first, END), ('LAST 60 DAYS', '2026-10-03', END), ('LIVE period', '2026-11-02', END)):
    mask = np.array([a <= d <= b for d in alld])
    print(f'\n=== {per}: {a} .. {b} ===')
    print(pd.DataFrame([dict(rule=n, **card(v[0] if isinstance(v, tuple) else v, mask)) for n, v in variants.items()]).to_string(index=False))
pk = pd.Series(variants['both, chosen jointly'][1]); print('\nwhat the joint walk-forward used, by month:'); print(pk.groupby(pk.index.str[:7]).agg(lambda v: v.value_counts().index[0]).to_string())
pd.DataFrame({'date': alld, **{n: (v[0] if isinstance(v, tuple) else v) for n, v in variants.items()}}).to_csv('out4_daily.csv', index=False)
f[['date', 'p_big', 'surp', 'big']].to_csv('out4_prob.csv', index=False)
