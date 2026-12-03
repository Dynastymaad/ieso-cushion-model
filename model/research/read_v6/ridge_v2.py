"""read_v6 step 2: keep the current read's structure (ridge, alpha 50, standardized inputs, RT-DA clipped -80..150, refit daily on the 92 days
through D-2) and ADD the physics terms from stage A. Both versions are refit identically, so the difference is the value of the new inputs.
Decided before running: dev period Jan 5 - Jun 30 2026 for any choices; Jul 1 - Dec 1 2026 is reported once as the untouched test."""
import pandas as pd, numpy as np, sys
from sklearn.linear_model import Ridge
SA = pd.read_pickle('stageA.pkl')
def prep(z):
    d = pd.read_pickle(f'frame_{z}.pkl'); d = d[d.date <= '2026-12-01'].merge(SA.drop(columns='a_rt_spare'), on=['date', 'he'], how='inner')
    d['gL'] = d.gL_best.fillna(0); d['gW'] = d.gW_best.fillna(0); d['inv_sp'] = 1000 / d.pub_sp.clip(lower=500)
    d['xL'] = d.gL * d.inv_sp; d['xW'] = d.gW * d.inv_sp; d['rich'] = (d.vs - 18).clip(lower=0); d['cheap'] = (-5 - d.vs).clip(lower=0)
    d['bias_L'] = d.L_err_ieso_b7.fillna(0); d['bias_W'] = d.W_err_ieso_b7.fillna(0); d['gap_low_W'] = d.w_low_gap; d['w_spread'] = d.w_range
    d['ny_pull'] = d.ny; d['wk'] = d.wkend.astype(float); d['blk'] = pd.cut(d.he, [0, 6, 8, 15, 19, 22, 24], labels=False).astype(float)
    # physics terms: expected surprises (stage A, out of sample) priced by how tight the hour is
    d['a_rt_spare'] = d.pub_sp - d.a_netload - d.a_add.clip(lower=0) - d.a_nuc - d.a_exp
    d['inv_rt_sp'] = 1000 / d.a_rt_spare.clip(lower=300)
    d['xNL'] = d.a_netload * d.inv_sp / 1000; d['xEX'] = d.a_exp * d.inv_sp / 1000; d['xADD'] = d.a_add.clip(lower=0) * d.inv_sp / 1000
    d['xTRIP'] = d.trips_d1.fillna(0) * d.inv_sp / 1000; d['unc'] = (d.a_netload_q90 - d.a_netload_q10) * d.inv_sp / 1000
    return d
BASE = ['gL', 'gW', 'inv_sp', 'xL', 'xW', 'vs', 'rich', 'cheap', 'bias_L', 'bias_W', 'w3', 'g3', 'res3', 'gap_low_W', 'w_spread', 'ny_pull', 'pub_sp', 'wk', 'blk']
PHYS = BASE + ['a_netload', 'a_exp', 'a_add', 'inv_rt_sp', 'xNL', 'xEX', 'xADD', 'xTRIP', 'unc', 'spr', 'w_next3']
def walk(d, F, start='2026-01-05'):
    out = []
    for D in sorted(d.date.unique()):
        if D < start: continue
        Dt = pd.Timestamp(D); cut = (Dt - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); lo = (Dt - pd.Timedelta(days=92)).strftime('%Y-%m-%d')
        tr = d[(d.date <= cut) & (d.date > lo) & d.y_rd.notna()].dropna(subset=F)
        if len(tr) < 500: continue
        X = tr[F].values; mu, sd = X.mean(0), X.std(0) + 1e-9
        m = Ridge(alpha=50).fit((X - mu) / sd, tr.y_rd.clip(-80, 150).values)
        t = d[d.date == D]; Xt = np.where(np.isnan(t[F].values.astype(float)), mu, t[F].values.astype(float))
        out.append(pd.DataFrame({'date': D, 'he': t.he.values, 'read': m.predict((Xt - mu) / sd)}))
    return pd.concat(out)
if __name__ == '__main__':
    res = []
    for z in ('EAST', 'OTTAWA'):
        d = prep(z)
        a = walk(d, BASE).rename(columns={'read': 'r_base'}); b = walk(d, PHYS).rename(columns={'read': 'r_phys'})
        r = a.merge(b, on=['date', 'he']).merge(d[['date', 'he', 'y_rd', 'pub_sp', 'bm_read', 'bm_tier', 'bm_side', 'a_exp', 'a_netload', 'a_add', 'inv_rt_sp']], on=['date', 'he'])
        r['zone'] = z; res.append(r)
    r = pd.concat(res); r.to_pickle('preds_ridge.pkl')
    print('check: my rebuilt base read vs the logged read, corr', round(r.r_base.corr(r.bm_read), 3))
