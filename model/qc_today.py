"""Dec 20 2026: Quebec overnight exports for the physics read (input 'qc_ovn').
Tested walk-forward (model/research/read_v6/variants_test3.py), East at desk sizes, vs the current read:
  last winter Nov 15 2025-Mar 31 2026 +$457/MW (4 of 5 months better), Oct 1-Nov 22 2026 +$135 (2/2), Nov 23-Dec 18 2026 +$43 (2/2).
The input is the mean Ontario->Quebec export schedule over HE1-6 of the day BEFORE delivery (bidding day). Using D-2 instead lost money
(variants_test4.py: -$1,351 last winter), so today's HE1-6 must be read from IESO's current-day Intertie Schedule and Flow report
(updated hourly at ~:32 EST; HE1-6 are complete from ~07:32 EST).
Writes data/qc_ovn.csv: date, qc_ovn_mw, src (history = data/qc_flows.csv; today = IESO current-day report)."""
import sys, re, urllib.request, datetime as dt
sys.path.insert(0, 'model')
import pandas as pd, common as C
URL = 'https://reports-public.ieso.ca/public/IntertieScheduleFlow/PUB_IntertieScheduleFlow_{d}.xml'

def today_he16(d):
    req = urllib.request.Request(URL.format(d=d.strftime('%Y%m%d')), headers={'User-Agent': 'Mozilla/5.0'})
    raw = urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
    # Dec 21 2026: also total exports by hour so far today (all interties except PQ.Q4C, matching qc_flows total_exp) -> data/exports_today.csv
    tx = {}
    for z in re.findall(r'<IntertieZone>(.*?)</IntertieZone>', raw, re.S):
        if re.search(r'<IntertieZoneName>PQ\.Q4C<', z): continue
        for h, imp, exp in re.findall(r'<Schedule>\s*<Hour>(\d+)</Hour>\s*<Import>([-\d.]+)</Import>\s*<Export>([-\d.]+)</Export>', z):
            tx[int(h)] = tx.get(int(h), 0.0) + float(exp)
    if tx: pd.DataFrame([dict(date=d.isoformat(), he=h, total_exp=v) for h, v in sorted(tx.items())]).to_csv(C.DATA / 'exports_today.csv', index=False)
    tot = {}
    for z in re.findall(r'<IntertieZone>(.*?)</IntertieZone>', raw, re.S):
        if not re.search(r'<IntertieZoneName>PQ\.', z): continue
        for h, imp, exp in re.findall(r'<Schedule>\s*<Hour>(\d+)</Hour>\s*<Import>([-\d.]+)</Import>\s*<Export>([-\d.]+)</Export>', z):
            tot[int(h)] = tot.get(int(h), 0.0) + float(exp)
    hrs = [h for h in range(1, 7) if h in tot]
    return (sum(tot[h] for h in hrs) / 6, hrs) if len(hrs) == 6 else (None, hrs)

if __name__ == '__main__':
    q = pd.read_csv(C.DATA / 'qc_flows.csv', usecols=['date', 'he', 'pq_exp'])
    h = q[q.he.between(1, 6)].groupby('date').filter(lambda g: len(g) == 6).groupby('date').pq_exp.mean().rename('qc_ovn_mw').reset_index(); h['src'] = 'history'
    today = dt.date.today()
    try:
        v, hrs = today_he16(today)
        if v is None: print(f'qc_today: IESO current-day report has HE{hrs} only -- today HE1-6 not complete, read will count Quebec as typical')
        else:
            h = pd.concat([h[h.date != today.isoformat()], pd.DataFrame([dict(date=today.isoformat(), qc_ovn_mw=round(v, 1), src='today')])])
            print(f'qc_today: {today} HE1-6 Ontario->Quebec exports {v:.0f} MW')
    except Exception as ex: print('qc_today: current-day fetch failed:', ex)
    h.sort_values('date').to_csv(C.DATA / 'qc_ovn.csv', index=False); print('qc_ovn.csv', len(h), 'days, last', h.date.max())
