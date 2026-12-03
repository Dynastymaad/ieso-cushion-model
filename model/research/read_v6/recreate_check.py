"""TEST ONLY (writes to model/research/read_v6/out_recreate_*.csv). Can the morning read be recreated exactly?
Same steps as research/physics_history.py, but for the delivery day the DA forecast is the one the desk had that morning
(true_tight_log, src=live) instead of the hourly-ridge p_da the history file uses. Training rows are untouched (as live)."""
import sys; sys.path.insert(0, 'model/research'); sys.path.insert(0, 'model')
import pandas as pd, numpy as np, json, common as C, fear_rescue as FR, physics_read_live as P
from sklearn.linear_model import Ridge
z = sys.argv[1] if len(sys.argv) > 1 else 'EAST'
KEEP = json.load(open(C.ROOT / 'site' / 'data' / 'bundle.json'))['target']
e = FR.frame(z, keep=KEEP, all_rows=True).sort_values(['date', 'he']).reset_index(drop=True)
g = e.groupby('date'); e['w3'] = e.wind_fc - g.wind_fc.shift(3); e['g3'] = e.gas_hat - g.gas_hat.shift(3); e['res3'] = e.resid_fc - g.resid_fc.shift(3)
e['vs'] = e.p_da - e.groupby('he').p_da.transform(lambda s: s.shift(1).rolling(14, min_periods=5).median()); e['rd'] = e.rt - e.da
e = P.prep(e, P.ieso_bias(e))
e['med14'] = e.p_da - e.vs; e['nyA_cad'] = e.ny_pull + e.p_da
lv = pd.read_csv('data/true_tight_log.csv'); lv = lv[(lv.src == 'live') & (lv.zone == z)][['date', 'he', 'p_da']].rename(columns={'p_da': 'p_live'})
F = P.F; out = []
for D in sorted(lv.date.unique()):
    Dt = pd.Timestamp(D); cut = (Dt - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); lo = (Dt - pd.Timedelta(days=92)).strftime('%Y-%m-%d')
    tr = e[(e.date <= cut) & (e.date > lo) & e.rd.notna() & e.gas_hat.notna() & e.vs.notna()].dropna(subset=F)
    X = tr[F].values; mu, sd = X.mean(0), X.std(0) + 1e-9; m = Ridge(alpha=50).fit((X - mu) / sd, tr.rd.clip(-80, 150).values)
    t0 = e[e.date == D].copy()
    if t0.empty: continue
    for ver in ('replay', 'morning_da', 'morning_hyd', 'morning_both'):
        t = t0.copy()
        if ver in ('morning_hyd', 'morning_both'):
            med = e[e.date < D].groupby('he').hyd_exp.median(); t['hyd_exp'] = t.he.map(med).values
            t['gas_hat'] = t.resid_fc - t.hyd_exp + t.exp_exp; t['pub_sp'] = t.gas_av - t.gas_hat; t = t.sort_values('he'); t['g3'] = (t.gas_hat - t.gas_hat.shift(3)).fillna(0)
            t['pub_sp'] = t.pub_sp.fillna(e.pub_sp.median()); t['inv_sp'] = 1000 / t.pub_sp.clip(lower=500); t['xL'] = t.gL * t.inv_sp; t['xW'] = t.gW * t.inv_sp
        if ver in ('morning_da', 'morning_both'):
            t = t.merge(lv[lv.date == D][['he', 'p_live']], on='he', how='left'); k = t.p_live.notna()
            t.loc[k, 'p_da'] = t.loc[k, 'p_live']; t['vs'] = t.p_da - t.med14; t['ny_pull'] = t.nyA_cad - t.p_da
            t['rich'] = (t.vs - 18).clip(lower=0); t['cheap'] = (-5 - t.vs).clip(lower=0)
        Xt = t[F].values.astype(float); Xt = np.where(np.isnan(Xt), mu, Xt); rd = m.intercept_ + ((Xt - mu) / sd * m.coef_).sum(1)
        for (_, r), rr in zip(t.iterrows(), rd):
            x = dict(he=int(r.he), read=round(float(rr), 1), inputs=dict(load_gap=round(r.gL), wind_gap=round(r.gW), w_up=None if pd.isna(r.w_up) else round(r.w_up), wind_fc=None if pd.isna(r.wind_fc) else round(r.wind_fc),
                     pub_sp=round(r.pub_sp), vs=round(r.vs, 1), w3=round(r.w3), ny=None if pd.isna(r.ny_pull) else round(r.ny_pull, 1), xs=None if pd.isna(getattr(r, 'xshort', np.nan)) else round(r.xshort),
                     ts=None if pd.isna(getattr(r, 'tswing', np.nan)) else round(r.tswing)))
            P.annotate(x); out.append(dict(ver=ver, date=D, he=x['he'], read=x['read'], score=x['card'], tier=x['tier'], side=x['side'], p_da=round(r.p_da, 2), vs=x['inputs']['vs'], ny=x['inputs']['ny'],
                                           **{'c_' + k: v for k, v in x['card_pts'].items()}))
o = pd.DataFrame(out); o.to_csv(f'model/research/read_v6/out_recreate_{z}.csv', index=False)
L = pd.read_csv('data/physics_read_log.csv'); L = L[(L.src == 'live') & (L.zone == z)][['date', 'he', 'read', 'score', 'tier', 'side']]
for ver, g in o.groupby('ver'):
    x = g.merge(L, on=['date', 'he'], suffixes=('', '_live'))
    for per, xx in (('all', x), ('Nov6+', x[x.date >= '2026-11-06'])):
        c1 = np.where(xx.tier.isin(['A', 'B']), xx.side, 0); c2 = np.where(xx.tier_live.isin(['A', 'B']), xx.side_live, 0)
        print(f'{z} {ver:11s} {per:6s} {len(xx)} h: read |diff| {(xx.read - xx.read_live).abs().mean():.2f}, score same {(xx.score == xx.score_live).mean():.0%}, tier same {(xx.tier == xx.tier_live).mean():.0%}, call same {(c1 == c2).mean():.0%}')
