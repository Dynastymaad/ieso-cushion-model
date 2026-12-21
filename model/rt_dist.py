"""rt_dist.py -- RT range by hour for the Fundamentals tab (Dec 6 2026). DISPLAY ONLY: nothing here changes the read, card, tiers or ladders.
P10/P25/P50/P75/P90 of RT-DA per hour from bid-time inputs (gradient-boosted quantiles, refit weekly on days <= D-2).
Tested walk-forward Jan-Dec 2026 (East, monthly refits): the ranges were roughly honest (RT-DA under P10/P25/P50/P75/P90 in 12/26/46/71/85% of hours).
Hours the model does not trade where P90 >= +$20 and P25 >= -$20 ('range screen') averaged RT above DA in all three model versions tried
(+$2 to +$5/MWh; +C$260-535k at 85 MW x 80% fill, 8-9 of 12 months up) -> paper-tracked here, not traded.
NOT supported by the tests (so not shown as actions): trimming or flipping model shorts on the range, filtering A longs on the range, range-based shorts.
Context notes: NY tie limited on-peak (B shorts at full size tested +C$180k, 12 of 16 months better, worst day unchanged); D5A/Bryson with demand >= 18,500
(as card points they lost money; in no-call hours a 17 MW short tested +C$77k, 10 of 16 months); East over West in DA by $5+ over 3 days (shorts favoured on average, spikes 13% vs 8%).
Writes bundle['rtdist'] and appends data/rt_dist_log.csv (paper track)."""
import sys, json, time, pickle, datetime as dt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np, pandas as pd, common as C, sklearn
import rt_curve as RC   # Dec 6 2026: shape x level range, logged only (paper track)
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
ZONES = ['EAST', 'OTTAWA']; Q = [10, 25, 50, 75, 90]
F = ['he', 'dow', 'mon', 'wkend', 'da_fc', 'vs', 'dem_fc', 'spare', 'exc_cap', 'pub_sp', 'eg', 'lf_up', 'w_down', 'w_up', 'wind_fc', 'read', 'score', 'ny', 'ts',
     'nuc_out', 'gas_out', 'hyd_fc', 'w3', 'g3', 'ret_gas', 'ret_nuc', 'ret_hyd']
BP = C.ROOT / 'site' / 'data' / 'bundle.json'; LOG = C.DATA / 'rt_dist_log.csv'
KEEP = {'Excess|Capacity': 'exc_cap', 'Ontario Demand|Forecast': 'dem_adq', 'Internal Resource|Hydro Forecast Energy': 'hyd_fc', 'Internal Resource|Gas Outage': 'gas_out', 'Internal Resource|Nuclear Outage': 'nuc_out'}
r1 = lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), 1)

def adq():
    a = pd.read_csv(C.CACHE / 'ieso_adq2_preDA.csv'); a['k'] = a.resourcetype + '|' + a.subtype
    a = a[a.k.isin(KEEP)].sort_values('ieso_createtime').drop_duplicates(['date', 'hour', 'k'], keep='last')
    w = a.pivot_table(index=['date', 'hour'], columns='k', values='value').rename(columns=KEEP).reset_index().rename(columns={'hour': 'he'}); w['he'] = w.he.astype(int); return w

def rets(dates=None, asof=None):
    import outage_timeline as OT
    t = OT.load(); keys = t[['date', 'he']].drop_duplicates()
    if dates is not None: keys = keys[keys.date.isin(dates)]
    keys = keys.sort_values(['date', 'he']).reset_index(drop=True); D = pd.to_datetime(keys.date); bid = D - pd.Timedelta(days=1) + pd.Timedelta(hours=9)
    if asof is not None: bid = bid.clip(upper=pd.Timestamp(asof))
    b = OT.asof(t, keys.date, keys.he, bid); p = OT.asof(t, (D - pd.Timedelta(days=1)).dt.date.astype(str), keys.he, bid)
    for s, n in (('gas', 'ret_gas'), ('nuc', 'ret_nuc'), ('hyd', 'ret_hyd')): keys[n] = (p[s] - b[s]).values
    return keys

def derive(x):
    d = pd.to_datetime(x.date); x['dow'] = d.dt.dayofweek; x['mon'] = d.dt.month
    x['spare'] = x.exc_cap / x.dem_fc * 100; x['eg'] = x.gas_hat / x.gas_av * 100
    x['lf_up'] = x[['lf_tesla', 'lf_meteologica', 'lf_dynasty']].max(axis=1) - x.dem_fc; x['w_down'] = x.wind_fc - x.w_lo; return x

def train(z, cut, A, R):
    P = pd.read_csv(C.DATA / 'research' / f'physics_history_{z}.csv', low_memory=False)
    x = derive(P.merge(A, on=['date', 'he'], how='left').merge(R, on=['date', 'he'], how='left'))
    tr = x[(x.date <= cut) & x.rd.notna()]; y = tr.rd.clip(-150, 400); m = {}
    for q in Q: m[q] = HGB(loss='quantile', quantile=q / 100, max_iter=250, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=40, random_state=0).fit(tr[F], y)
    return {'models': m, 'cut': cut, 'rows': len(tr), 'sk': sklearn.__version__, 'built': dt.date.today().isoformat()}

def get_models(z, D, A, R):
    pth = C.DATA / f'rt_dist_model_{z}.pkl'; cut = (pd.Timestamp(D) - pd.Timedelta(days=2)).strftime('%Y-%m-%d')
    try:
        M = pickle.loads(pth.read_bytes())
        if M.get('sk') != sklearn.__version__ or (dt.date.today() - dt.date.fromisoformat(M['built'])).days >= 7 or '--refit' in sys.argv: raise ValueError('refit')
        return M
    except Exception:
        M = train(z, cut, A, R); pth.write_bytes(pickle.dumps(M)); print(f'rt_dist: refit {z} on {M["rows"]} hours through {cut}'); return M

def lim_hours(l):
    try: hs = str(l.get('hours', 'HE1-24')).replace('HE', '').split('-'); return int(hs[0]), int(hs[-1])
    except Exception: return 1, 24

def main():
    b = json.loads(BP.read_text()); D = b['target']; A = adq(); R = rets()
    Rd = rets([D], asof=pd.Timestamp.now()).set_index('he'); a = A[A.date == D].set_index('he')
    fu = {r['he']: r for r in b.get('fund', {}).get('rows', [])}
    cong = {}
    try: cong = json.loads((C.DATA / 'congestion' / f'read_{D}.json').read_text())
    except Exception: pass
    L = cong.get('limits', []) or []
    ny = [l for l in L if 'New York' in str(l.get('iface', '')) and lim_hours(l)[0] <= 23 and lim_hours(l)[1] >= 8]
    d5 = [l for l in L if l.get('key') in ('FIO', 'SLW')]; br = [l for l in L if 'Bryson' in str(l.get('iface', ''))]
    pk_dem = float(a.dem_adq.max()) if len(a) else None; hi = pk_dem is not None and pk_dem >= 18500
    hi_hrs = sorted(int(h) for h in a.index if 8 <= h <= 23 and a.loc[h, 'dem_adq'] >= 18500)   # Dec 7 2026: the tested rule is per hour, not the day's peak
    dac = cong.get('da_constraints'); fett = None if not dac else sorted({h for k, v in (dac.get('south') or {}).items() if 'FETT' in k for h in v})   # FETT in the latest DA run before the bid
    ew = None
    try:
        p = pd.read_csv(C.DATA / 'prices_hourly.csv'); p = p[p.zone.isin(['EAST', 'WEST']) & (p.date < D)].dropna(subset=['da'])
        s = p.pivot_table(index=['date', 'he'], columns='zone', values='da').dropna(); s = (s.EAST - s.WEST).groupby(level=0).mean().sort_index(); ew = r1(s.iloc[-3:].mean()) if len(s) >= 2 else None
    except Exception as ex: print('east-west skipped:', ex)
    nuc_units = [dict(unit=u['unit'], out=u.get('out'), state=('back on the grid, ramping' if (u.get('cap') or 0) > 0 else 'at zero')) for u in b.get('outages', {}).get('units_out', []) if u.get('fuel') == 'Nuclear']
    ret_nuc_pk = float(Rd.loc[Rd.index.isin(range(8, 24)), 'ret_nuc'].max()) if len(Rd) else 0.0
    notes = {'ny': [dict(iface=l['iface'], limit=l.get('limit'), hours=l.get('hours'), why=l.get('why')) for l in ny], 'd5a': [dict(key=l['key'], limit=l.get('limit'), ais=l.get('ais'), hours=l.get('hours'), why=l.get('why')) for l in d5],
             'bryson': [dict(limit=l.get('limit'), hours=l.get('hours'), why=l.get('why')) for l in br], 'peak_dem': pk_dem, 'high_demand': hi, 'hi_hrs': hi_hrs, 'fett_dm1': fett, 'ew3': ew,
             'ret_nuc': r1(ret_nuc_pk), 'nuc_units': nuc_units, 'limits_asof': cong.get('limits_asof')}
    # Dec 8 2026: NYISO DAM scheduled flow at the Ontario proxy (+ = Ontario exporting to NY), posts ~09:40-09:55 ET.
    # Tested Sep 2025-Dec 2026 (East, on-peak): when <= 120 MW, A shorts earned $21.3/MWh vs $8.9 in other hours; A shorts at 85 MW (x1.25)
    # in those hours +C$193k, 11 of 16 months better, +C$135k without the best 5 days, both halves positive. As card points it LOST money (not used).
    nyf = {}
    try:
        nf = pd.read_csv(C.DATA / 'nyiso_dam_energy.csv', usecols=['date', 'he', 'ny_dni_oh']); nf = nf[nf.date == D].dropna()
        nyf = {int(r.he): float(r.ny_dni_oh) for r in nf.itertuples()}
    except Exception as ex: print('NY flow skipped:', ex)
    ny_low = sorted(h for h, v in nyf.items() if 8 <= h <= 23 and v <= 120)
    notes.update(ny_posted=bool(nyf), ny_flow={h: round(v) for h, v in nyf.items()}, ny_low_hrs=ny_low)
    out = {'date': D, 'built': time.strftime('%Y-%m-%d %H:%M'), 'notes': notes, 'hubs': {}}
    logrows = []
    try: CM = RC.fit(RC.hist(C.DATA / 'research' / 'physics_history_EAST.csv'), D)
    except Exception as ex: CM = None; print('rt_curve skipped:', ex)
    for z in ZONES:
        M = get_models(z, D, A, R); rows = {r['he']: r for r in b.get('physics', {}).get('hubs', {}).get(z, {}).get('rows', [])}; hrs = []
        for he in range(1, 25):
            p_ = rows.get(he, {}); i = p_.get('inputs', {}); f = fu.get(he, {}); ad = a.loc[he] if he in a.index else None
            if not p_ or ad is None: continue
            vend = [v for v in (f.get('tesla'), f.get('meteo_load'), f.get('dyn')) if v is not None]; dem = f.get('dem') or ad.dem_adq
            row = {'he': he, 'dow': pd.Timestamp(D).dayofweek, 'mon': pd.Timestamp(D).month, 'wkend': float(pd.Timestamp(D).dayofweek >= 5), 'da_fc': p_.get('da_fc'), 'vs': i.get('vs'), 'dem_fc': dem,
                   'spare': ad.exc_cap / dem * 100 if dem else None, 'exc_cap': ad.exc_cap, 'pub_sp': i.get('pub_sp'), 'eg': (f['gas_need'] / f['gas_av'] * 100) if f.get('gas_need') and f.get('gas_av') else None,
                   'lf_up': (max(vend) - dem) if vend else None, 'w_down': (i.get('wind_fc') - f['wind_nwp_min']) if f.get('wind_nwp_min') is not None and i.get('wind_fc') is not None else None,
                   'w_up': i.get('w_up'), 'wind_fc': i.get('wind_fc'), 'read': p_.get('read'), 'score': p_.get('card'), 'ny': i.get('ny'), 'ts': i.get('ts'),
                   'nuc_out': ad.nuc_out, 'gas_out': ad.gas_out, 'hyd_fc': ad.hyd_fc, 'w3': i.get('w3'), 'g3': i.get('g3'),
                   'ret_gas': Rd.ret_gas.get(he, 0), 'ret_nuc': Rd.ret_nuc.get(he, 0), 'ret_hyd': Rd.ret_hyd.get(he, 0)}
            X = pd.DataFrame([row])[F].astype(float); qv = {q: float(M['models'][q].predict(X)[0]) for q in Q}
            for k in range(1, len(Q)): qv[Q[k]] = max(qv[Q[k]], qv[Q[k - 1]])        # keep the levels in order
            tier, side = p_.get('tier'), p_.get('side') or 0; on = 8 <= he <= 23
            screen = on and qv[90] >= 20 and qv[25] >= -20
            if tier == 'A' and side > 0: act = 'Take: A long (low spike odds: exports absorbing, spike screen off)' if p_.get('lowodds') else 'Take: A long'
            elif tier == 'A' and side < 0: act = 'Take: A short, size up to 85 MW (NY flow low)' if he in ny_low else 'Take: A short'
            elif tier == 'B' and side < 0 and p_.get('c2b'): act = 'Half size: B short (card overruled: export cushion)'   # Dec 21 2026: never upsized
            elif tier == 'B' and side < 0: act = 'Full size: B short, NY tie limited' if (ny and on) else 'Half size: B short'
            elif tier == 'B' and side > 0 and p_.get('c2l'): act = 'Half size: B long (card overruled: exports firming / cold snap)'   # Dec 21 2026
            elif screen: act = 'Paper long: range screen'
            elif on and ad.dem_adq >= 18500 and tier in ('N', 'C'): act = 'Optional small short: demand forecast 18,500+ this hour' + (' (stronger: NY flow low)' if he in ny_low else '')   # Dec 8 2026: N/C hours only (shorting B-long hours at 18.5k+ lost -$19/MWh, 4/13 months)
            elif tier == 'B' and side > 0: act = 'Skip: B long'
            else: act = '–'
            hrs.append(dict(he=he, tier=tier, side=side, read=p_.get('read'), q10=r1(qv[10]), q25=r1(qv[25]), q50=r1(qv[50]), q75=r1(qv[75]), q90=r1(qv[90]), act=act, screen=bool(screen)))
            lr = dict(date=D, hub=z, he=he, tier=tier, side=side, q10=r1(qv[10]), q25=r1(qv[25]), q50=r1(qv[50]), q75=r1(qv[75]), q90=r1(qv[90]), screen=int(screen), act=act, ny_dni=nyf.get(he))
            if z == 'EAST':   # paper track only: curve (gas use x DA forecast, 120-day shape) and blend = average of curve and the range above
                try:
                    eg_c = (f['gas_av'] - i['pub_sp']) / f['gas_av'] * 100 if f.get('gas_av') and i.get('pub_sp') is not None else None
                    cq = RC.predict(CM, eg_c, p_.get('da_fc'))
                except Exception: cq = None
                if cq:
                    bq = {q: (qv[q] + cq[q]) / 2 for q in Q}
                    lr.update({f'c{q}': r1(cq[q]) for q in Q}); lr.update({f'b{q}': r1(bq[q]) for q in Q}); lr['bscreen'] = int(on and bq[90] >= 20 and bq[25] >= -20)
            logrows.append(lr)
        out['hubs'][z] = {'hours': hrs, 'model_cut': M['cut'], 'model_rows': M['rows']}
    # paper track: log today's picks, score settled days against physics history RT-DA
    lg = pd.DataFrame(logrows)
    if LOG.exists():
        old = pd.read_csv(LOG); old = old[~((old.date == D))]; lg = pd.concat([old, lg], ignore_index=True)
    lg.to_csv(LOG, index=False)
    track = {}
    for z in ZONES:
        P = pd.read_csv(C.DATA / 'research' / f'physics_history_{z}.csv', usecols=['date', 'he', 'rd'])
        s = lg[(lg.hub == z) & (lg.screen == 1)].merge(P, on=['date', 'he'], how='left'); s = s[s.rd.notna()]
        d = s.groupby('date').rd.agg(['size', 'sum']).reset_index()
        track[z] = {'since': lg.date.min(), 'hours': int(len(s)), 'days': int(s.date.nunique()), 'avg': r1(s.rd.mean()) if len(s) else None, 'win': r1((s.rd > 0).mean() * 100) if len(s) else None,
                    'total_68': r1((s.rd * 68).sum()) if len(s) else 0, 'recent': [dict(date=r.date, hours=int(r.size), mwh_sum=r1(r.sum)) for r in d.tail(10).itertuples()]}
    out['track'] = track; b['rtdist'] = out; BP.write_text(json.dumps(b, default=float).replace('NaN', 'null')); print('rt_dist ->', D)

if __name__ == '__main__':
    main()
