"""Stage-B variants for the veto, mean model only. Same walk-forward (weekly refit, train <= D-2). Chosen on DEV only."""
import pandas as pd, numpy as np, lightgbm as lgb, warnings, sys; warnings.filterwarnings('ignore')
import backtest as BT
SA = pd.read_pickle('stageA.pkl')
PH = ['he', 'wkend', 'dow', 'month', 'hol_on', 'hol_us', 'hol_adj', 'pub_sp', 'inv_sp', 'head', 'gas_hat', 'gL_best', 'gL_tesla', 'tesla_edge21', 'gW_best', 'w_range', 'w3', 'w_next3',
      'g3', 'res3', 'L_err_ieso_b7', 'W_err_ieso_b7', 'ret_assumed', 'trips_d1', 'add_after_m7', 'out_d1_now', 'nuc_slip', 'spr', 'ny', 'exp_hat_vs_med', 'imp_cap_cut', 'exp_cap_cut',
      'pq_flow_m7', 'flow_vs_assumed7', 'dawn_chg', 'pjm_cad_vs_da', 'vs', 'da_fc', 'rd_m14', 'rd_m28', 'spike_rate28', 't_chg2', 'hdd',
      'a_netload', 'a_exp', 'a_add', 'a_rt_spare', 'a_inv_rt_spare', 'a_spread']
VAR = {'G1_clip80': dict(clip=(-80, 150), feats='all', P={}),
       'G2_physics_set': dict(clip=(-150, 300), feats='phys', P={}),
       'G4_simpler_trees': dict(clip=(-150, 300), feats='all', P=dict(num_leaves=7, min_child_samples=200, n_estimators=200))}
res = []
for z in ('EAST', 'OTTAWA'):
    d = pd.read_pickle(f'frame_{z}.pkl'); d = d[d.date <= '2026-12-01'].merge(SA.drop(columns='a_rt_spare'), on=['date', 'he'], how='inner')
    d['a_rt_spare'] = d.pub_sp - d.a_netload - d.a_add.clip(lower=0) - d.a_nuc - d.a_exp
    d['a_rt_spare_lo'] = d.pub_sp - d.a_netload_q90 - d.a_add.clip(lower=0) - d.a_nuc - d.a_exp
    d['a_inv_rt_spare'] = 1000 / d.a_rt_spare.clip(lower=300); d['a_spread'] = d.a_netload_q90 - d.a_netload_q10
    out = d[['date', 'he']].copy()
    for name, v in VAR.items():
        BT.P.update(dict(num_leaves=15, min_child_samples=50, n_estimators=300)); BT.P.update(v['P'])
        X = BT.feats(d) if v['feats'] == 'all' else PH
        p = BT.walk(d, {name: ('y_rd', 'regression', None, v['clip'])}, X, start='2026-01-05')
        out = out.merge(p, on=['date', 'he'], how='inner'); print(z, name, flush=True)
    out['zone'] = z; res.append(out)
pd.concat(res).to_pickle('preds_varB.pkl')
