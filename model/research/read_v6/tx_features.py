"""read_v6: transmission picture for each delivery day D as of the bid (D-1 09:00 EST), using the congestion read's own parsers (read-only).
Interface limits in force on D (TxLimitsOutage0to2Days) as % of all-in-service, and 500 kV equipment out (TxOutagesTodayAll + 1-30 day planned).
Usage: python tx_features.py 2026-06-28 2026-12-01  -> inputs/tx_features.csv (appends)"""
import sys, re; sys.path.insert(0, 'model/congestion'); sys.path.insert(0, 'model')
import pandas as pd, numpy as np, cong_read as CR
from pathlib import Path
OUT = Path('model/research/read_v6/inputs/tx_features.csv')
d0, d1 = sys.argv[1], sys.argv[2]; rows = []
for D in pd.date_range(d0, d1).strftime('%Y-%m-%d'):
    cut = CR.bid_cut(D); r = dict(date=D)
    try:
        L, ca = CR.limits(D, cut); r['lim_src'] = str(ca)
        if len(L):
            for k in ['FETT', 'CLAN', 'FIO', 'FS', 'FN', 'QFW', 'FABCW', 'BLIP', 'NBLIP', 'CHIP', 'SLW', 'EWTE', 'EWTW', 'FID', 'FAI']:
                x = L[L.key == k]; r[f'pct_{k}'] = x.pct.min() if len(x) else 100.0
            r['n_derated_south'] = int((L.south & (L.pct < 90)).sum())
            q = L[L.iface.str.contains('Quebec|Beauharnois|Chats|Bryson', case=False)]; r['n_pq_limits'] = len(q); r['pq_zero'] = int((q.limit == 0).sum())
    except Exception as ex: r['lim_err'] = str(ex)[:80]
    try:
        o, src = CR.outages(D, cut); r['out_src'] = '|'.join(src)
        if len(o):
            w = o['where'].fillna('')
            r['n500'] = len(o); r['n500_new'] = int(o.tag.isin(['STARTS on D', 'new since D-1']).sum())
            r['n500_east'] = int(w.str.contains(r'\(E\)').sum()); r['n500_tor'] = int(w.str.contains('TOR').sum())
            r['n500_west'] = int(w.str.contains(r'\(W\)|\(SW\)|Bruce').sum()); r['n500_ne'] = int(w.str.contains(r'\(NE\)|Essa').sum())
            r['n500_east_new'] = int((w.str.contains(r'\(E\)') & o.tag.isin(['STARTS on D', 'new since D-1'])).sum())
            r['n500_forced'] = int(o.prio.isin(['F', 'FE']).sum())
        else: r['n500'] = 0
    except Exception as ex: r['out_err'] = str(ex)[:80]
    rows.append(r); print(D, {k: v for k, v in r.items() if k.startswith(('n500', 'pct_FETT', 'pct_CLAN', 'n_der'))}, flush=True)
df = pd.DataFrame(rows)
if OUT.exists(): df = pd.concat([pd.read_csv(OUT), df]).drop_duplicates('date', keep='last')
df.sort_values('date').to_csv(OUT, index=False)
