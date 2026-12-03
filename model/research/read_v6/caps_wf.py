"""Option 2: exposure caps on the current A/B calls (Dec 3 2026). Simple, no new model.
  Cap A (any day)      : per hub per day, if the model has n hours on one side and n > K, each of those hours is sized 15 x K / n
                         (same total risk as K full-size hours, spread over the day).
  Cap B (unit-risk day): the same cap, only for SHORTS on days where IESO's plan at the bid assumes R+ MW coming back (gas+nuclear+hydro, peak hour)
                         -- the days where 'a unit not coming back' hurt us.
Fixed settings are shown so the trade-off is visible; then each cap with K (and R) picked every morning from days <= D-2 only
(highest past P&L; 'off' allowed). 15 MW base, P&L = side x MW x (RT - DA)."""
import pandas as pd, numpy as np, itertools
pd.set_option('display.width', 260)
END = '2026-12-01'
R = []
for z in ('EAST', 'OTTAWA'):
    d = pd.read_pickle(f'frame_{z}.pkl'); d = d[d.y_rd.notna() & (d.date <= END)][['date', 'he', 'y_rd', 'bm_tier', 'bm_side']].copy(); d['zone'] = z; R.append(d)
r = pd.concat(R, ignore_index=True); r['s'] = np.where(r.bm_tier.isin(['A', 'B']), r.bm_side, 0)
fr = pd.read_csv('in/fuel_returns.csv'); fr['ret'] = fr[['ret_gas', 'ret_nuc', 'ret_hyd']].clip(lower=0).sum(axis=1)
r = r.merge(fr.groupby('date').ret.max().rename('ret_max'), on='date', how='left')
r['n_side'] = r.groupby(['date', 'zone', 's']).s.transform('size')
days = sorted(r.date.unique())
def mw(K=None, R_=None, shorts_only=False):
    m = np.full(len(r), 15.0)
    if K is None: return m
    sel = (r.s != 0) & (r.n_side > K)
    if shorts_only: sel &= (r.s < 0)
    if R_ is not None: sel &= (r.ret_max >= R_).fillna(False)
    m[sel.values] = 15.0 * K / r.n_side[sel].values; return m
def daily(m): return pd.Series(r.s.values * m * r.y_rd.values).groupby(r.date.values).sum().reindex(days).values
def card(pl, mwh, mask, lab):
    d = pd.Series(pl, index=days)[mask].dropna(); w, l = d[d > 0], d[d < 0]; m = d.groupby(d.index.str[:7]).sum()
    return dict(rule=lab, MWh=round(mwh), total=round(d.sum()), per_MWh=round(d.sum() / mwh, 2), win_day=round(w.mean()), loss_day=round(l.mean()), ratio=round(w.mean() / -l.mean(), 2),
                worst=round(d.min()), worst5=round(d.nsmallest(5).sum()), worst10=round(d.nsmallest(10).sum()), months_up=f'{int((m > 0).sum())}/{len(m)}')
def mwh(m, mask): return float((np.abs(r.s.values) * m)[np.isin(r.date.values, np.array(days)[mask])].sum())
first = '2025-10-24'
masks = {'FULL (Oct 24 2025 - Dec 1)': np.array([d >= first for d in days]), 'LAST 60 DAYS': np.array([d >= '2026-10-03' for d in days]), 'LIVE (Nov 2 - Dec 1)': np.array([d >= '2026-11-02' for d in days])}
fixed = [('current calls', mw())] + [(f'A: cap {K} h per side per hub per day', mw(K)) for K in (6, 8, 10, 12, 16)] + \
        [(f'B: unit-risk days (IESO assumes {R_}+ MW back): shorts capped at {K} h', mw(K, R_, True)) for R_ in (500, 1000) for K in (6, 10)]
print('FIXED settings (shown for the trade-off; not a walk-forward):')
for per, mk in masks.items():
    print(f'\n=== {per} ==='); print(pd.DataFrame([card(daily(m), mwh(m, mk), mk, lab) for lab, m in fixed]).to_string(index=False))
# walk-forward choice
def walk(cands):
    P = np.array([daily(m) for _, m in cands]); out = np.full(len(days), np.nan); used = {}; M = np.zeros(len(days))
    for i, D in enumerate(days):
        cut = (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d'); j = np.searchsorted(days, cut, side='right')
        if j < 45: continue
        k = int(np.argmax(P[:, :j].sum(axis=1))); out[i] = P[k, i]; used[D] = cands[k][0]
        M[i] = float((np.abs(r.s.values) * cands[k][1])[r.date.values == D].sum())
    return out, used, M
cA = [('off', mw())] + [(f'K={K}', mw(K)) for K in (6, 8, 10, 12, 16)]
cB = [('off', mw())] + [(f'R={R_},K={K}', mw(K, R_, True)) for R_ in (500, 1000) for K in (6, 10)]
wf = {'current calls': (daily(mw()), {}, None), 'A, chosen walk-forward': walk(cA), 'B, chosen walk-forward': walk(cB)}
print('\n\nWALK-FORWARD (setting picked each morning from days <= D-2):')
for per, mk in masks.items():
    rows = []
    for lab, (pl, used, M) in wf.items():
        mh = mwh(mw(), mk) if M is None else float(M[mk].sum()); rows.append(card(pl, mh, mk, lab))
    print(f'\n=== {per} ==='); print(pd.DataFrame(rows).to_string(index=False))
for lab in ('A, chosen walk-forward', 'B, chosen walk-forward'):
    u = pd.Series(wf[lab][1]); print(f'\n{lab}: setting used, by month:', u.groupby(u.index.str[:7]).agg(lambda v: v.value_counts().index[0]).to_dict())
