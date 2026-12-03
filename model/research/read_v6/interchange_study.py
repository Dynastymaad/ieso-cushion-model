"""Dec 2 2026: (1) did the hours the v6 check skips actually lose? (2) does interchange deviating from its day-ahead schedule drive RT-DA or our losses?
(3) physics-only skip rules on the current A/B calls, split Jan-Jun / Jul-Dec."""
import pandas as pd, numpy as np
pd.set_option('display.width', 250)
E = pd.read_pickle('frame_EAST.pkl'); ne = pd.read_csv('in/nyiso_dam_energy.csv'); ia = pd.read_csv('in/intertie_actual.csv'); dc = pd.read_csv('in/da_cleared_ties.csv')
m = E[['date', 'he', 'y_rd', 'pub_sp']].merge(ia, on=['date', 'he']).merge(ne[['date', 'he', 'ny_dni_oh']], on=['date', 'he']).merge(dc[['date', 'he', 'net_dac']], on=['date', 'he'], how='left')
m = m[m.y_rd.notna()]; m['dev_ny'] = m.ny_flow - m.ny_dni_oh; m['dev_tot'] = m.tot_flow - m.net_dac; m['tight'] = m.pub_sp < 3000
for dv in ('dev_ny', 'dev_tot'):
    x = m.dropna(subset=[dv]); x = x.assign(b=pd.cut(x[dv], [-9e9, -500, -200, 200, 500, 9e9]))
    print(dv, len(x), 'h; corr with RT-DA', round(x[dv].corr(x.y_rd.clip(-150, 300)), 3)); print(x.pivot_table(index='b', columns='tight', values='y_rd', aggfunc=['mean', 'size'], observed=True).round(1).to_string())
r = pd.read_pickle('preds.pkl').merge(E[['date', 'he', 'spr']], on=['date', 'he'], how='left'); r = r[r.y_rd.notna() & r.bm_tier.isin(['A', 'B'])].copy(); r['s'] = r.bm_side; r['pl'] = 15 * r.s * r.y_rd
rules = {'v6 disagrees $5+': r.s * r.e_mean <= -5, 'import pull (NY $15+ below our DA) on longs': (r.s > 0) & (r.spr <= -15),
         'expected net-load surprise against call 300+': r.s * r.a_netload <= -300, 'expected post-bid outages 300+ on shorts': (r.s < 0) & (r.a_add >= 300),
         'expected RT spare <1,500 on shorts': (r.s < 0) & (r.a_rt_spare < 1500)}
for lab, mk in rules.items():
    for per, pm in (('Jan-Jun', r.date <= '2026-06-30'), ('Jul-Dec', r.date >= '2026-07-01')):
        x = r[pm & mk]; print(f'{lab:<48} {per}: skips {len(x):4d} h, made ${x.pl.sum():>9,.0f}, won {(x.pl > 0).mean():.0%}, avg win {x.pl[x.pl > 0].mean() / 15:.0f} / loss {x.pl[x.pl < 0].mean() / 15:.0f}')
