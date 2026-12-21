"""preflight.py -- Dec 21 2026. Run it yourself before bidding (it uses your connection; no database, no passwords):
    python -X utf8 model/preflight.py            # full check: downloads, files, the page, the override logic
    python -X utf8 model/preflight.py --offline  # skip the downloads
Prints PASS / WARN / FAIL per item and what to do. Times are Eastern (IESO market time). Bid closes 10:00 ET."""
import sys, json, urllib.request, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'model')); sys.path.insert(0, str(ROOT / 'model' / 'research'))
import pandas as pd
OFF = '--offline' in sys.argv
res = []
def out(status, item, detail, fix=''):
    res.append(status); print(f'[{status}] {item}: {detail}' + (f'\n        -> {fix}' if fix and status != 'PASS' else ''))

now_et = dt.datetime.utcnow() - dt.timedelta(hours=5)          # IESO market time = EST all year
today = now_et.date(); D = today + dt.timedelta(days=1); Ds, Ts = D.isoformat(), today.isoformat()
print(f'Preflight for delivery {Ds} | now {now_et:%H:%M} EST | bid closes 10:00 EST\n')
hm = now_et.hour * 60 + now_et.minute

# ---------- 1. downloads (your machine) ----------
if not OFF:
    try:
        import qc_today as Q
        v, hrs = Q.today_he16(today)
        t = pd.read_csv(ROOT / 'data' / 'exports_today.csv'); t = t[t.date == Ts]
        out('PASS' if v is not None else ('WARN' if hm < 7 * 60 + 35 else 'FAIL'), 'IESO current-day intertie report',
            f'Quebec HE1-6 {"%.0f MW" % v if v is not None else "not complete"}; exports so far HE{t.he.min() if len(t) else "-"}-{t.he.max() if len(t) else "-"}',
            'HE1-6 is complete from ~07:32 EST, HE1-8 from ~08:32 EST. If it fails after that, IESO is late or your connection is blocked.')
    except Exception as ex: out('FAIL', 'IESO current-day intertie report', f'download failed: {ex}', 'Check your internet/VPN; the read will count Quebec as typical and no card overrides will fire.')
    try:
        u = f'http://mis.nyiso.com/public/csv/damlbmp/{D:%Y%m%d}damlbmp_zone.csv'
        txt = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read().decode()[:300]
        out('PASS' if Ds.replace('-', '/')[5:] in txt or D.strftime('%m/%d/%Y') in txt else 'WARN', 'NYISO Zone A day-ahead for tomorrow', 'posted' if txt else 'empty')
    except Exception as ex:
        out('WARN' if hm < 9 * 60 + 40 else 'FAIL', 'NYISO Zone A day-ahead for tomorrow', f'not reachable/posted yet ({str(ex)[:60]})',
            'Posts ~09:33 EST. Run model/ny_topup.py --push from ~09:30 EST; card overrides stay OFF until it lands.')

# ---------- 2. files the morning run must have produced ----------
def newest(path, col):
    p = ROOT / path
    return None if not p.exists() else str(pd.read_csv(p, usecols=[col])[col].astype(str).str[:10].max())
a = pd.read_csv(ROOT / 'cache' / 'ieso_adq2_preDA.csv', usecols=['date', 'hour']); n = a[a.date == Ds].hour.nunique()
out('PASS' if n >= 24 else 'FAIL', 'IESO pre-DA Adequacy for tomorrow', f'{n}/24 hours', 'Run python -X utf8 morning.py --push (pre-DA posts ~07:50 EST).')
w = pd.read_csv(ROOT / 'cache' / 'ieso_wind_fc.csv', usecols=['DataSourceName', 'EffectiveDateTime'])
mw = ((w.DataSourceName == 'Meteologica') & w.EffectiveDateTime.astype(str).str.startswith(Ds)).sum()
out('PASS' if mw >= 23 else ('WARN' if hm < 9 * 60 + 20 else 'FAIL'), 'Meteologica wind for tomorrow', f'{mw} rows', 'Lands ~09:18 EST (07:18 MT): run python -X utf8 morning.py --wind --push')
q = newest('data/qc_flows.csv', 'date'); need = (today - dt.timedelta(days=1)).isoformat()
out('PASS' if q and q >= need else 'FAIL', 'Intertie flows history (qc_flows.csv)', f'newest {q}, need {need}', 'quebec.py did not refresh: check the IESO yearly intertie file pull (ieso_backfill.py).')
try:
    qo = pd.read_csv(ROOT / 'data' / 'qc_ovn.csv'); ok = qo[(qo.date == Ts) & (qo.src == 'today')]
    out('PASS' if len(ok) else 'FAIL', 'Quebec HE1-6 today (read input)', f'{float(ok.qc_ovn_mw.iloc[0]):.0f} MW' if len(ok) else 'missing', 'Re-run morning.py after 07:32 EST (it runs model/qc_today.py).')
except Exception as ex: out('FAIL', 'Quebec HE1-6 today (read input)', f'no data/qc_ovn.csv ({ex})', 'Run python -X utf8 model/qc_today.py')
try:
    t = pd.read_csv(ROOT / 'data' / 'exports_today.csv'); k = int(((t.date == Ts) & t.he.between(1, 8)).sum())
    out('PASS' if k >= 8 else ('WARN' if hm < 8 * 60 + 35 else 'FAIL'), 'Exports today HE1-8 (step-change brake)', f'{k}/8 hours', 'Complete from ~08:32 EST: re-run morning.py --wind (or --model) after that. Until then no card overrides.')
except Exception as ex: out('FAIL', 'Exports today HE1-8 (step-change brake)', f'no data/exports_today.csv ({ex})', 'Run python -X utf8 model/qc_today.py')

# ---------- 3. the page bundle ----------
try:
    b = json.loads((ROOT / 'site' / 'data' / 'bundle.json').read_text())
    out('PASS' if b.get('target') == Ds else 'FAIL', 'Page is built for tomorrow', f"target {b.get('target')}", 'Run morning.py --push')
    ph = b['physics']['hubs']['EAST']; miss = ph.get('missing') or []
    out('PASS' if not miss else 'WARN', 'Physics read inputs', 'all loaded' if not miss else 'missing: ' + ', '.join(miss), 'Missing inputs count as typical. NY Zone A: run model/ny_topup.py; Quebec: re-run after 07:32 EST.')
    i0 = ph['rows'][0]['inputs']
    for k, lab in (('cushion', '14-day export cushion'), ('cushion5', '5-day export cushion'), ('x_dev', "exports vs plan this morning (HE1-8)"), ('x_dny', 'NY premium change (needs NY Zone A)')):
        out('PASS' if i0.get(k) is not None else 'WARN', lab, f"{i0.get(k)}", 'Card overrides stay OFF until this is in (fail-safe). Re-run after the source lands.')
    st = 'ON' if (i0.get('cushion') or 0) >= 25 and (i0.get('cushion5') or 0) >= 15 and not i0.get('xbrake') and i0.get('x_dev') is not None and i0.get('x_dny') is not None else 'OFF'
    conv = [(r['he'], 'short' if r.get('c2b') else 'long') for r in ph['rows'] if r.get('c2b') or r.get('c2l')]
    print(f"        conflict-to-short state: {st} | brake {i0.get('xbrake')} | cold snap {i0.get('xcold')} | overridden hours tomorrow: {conv or 'none'}")
    out('PASS' if b.get('regime') else 'FAIL', 'Regime panel', f"{len((b.get('regime') or {}).get('alerts', []))} alert(s)", 'run python -X utf8 model/regime_panel.py then model/build_page.py')
    out('PASS' if (b.get('rtdist') or {}).get('date') == Ds else 'FAIL', 'RT range / actions', f"built {(b.get('rtdist') or {}).get('built')}", 'run python -X utf8 model/rt_dist.py')
    hl = b.get('health') or {}; crit = hl.get('stale_critical') or []
    out('PASS' if not crit else 'WARN', 'Pipeline health', 'nothing critical stale' if not crit else '; '.join(crit), 'These show in the red banner. Fix the feed or re-run after it lands.')
except Exception as ex: out('FAIL', 'Page bundle', str(ex), 'Run morning.py --push')
s, d = ROOT / 'site' / 'index.html', ROOT / 'docs' / 'index.html'
out('PASS' if d.exists() and s.stat().st_mtime - d.stat().st_mtime < 120 else 'WARN', 'GitHub copy (docs/index.html)', 'matches the latest page' if d.exists() and s.stat().st_mtime - d.stat().st_mtime < 120 else 'older than site/index.html', 'Re-run with --push (morning.py or ny_topup.py).')

# ---------- 4. override logic (no data needed) ----------
try:
    import physics_read_live as P
    def case(read, **kw):
        i = dict(load_gap=300, wind_gap=0, w3=0, pub_sp=4000, vs=0, ny=12, w_up=0, xs=0, ts=0, eg=60); i.update(kw); x = dict(he=10, read=read, inputs=i); P.annotate(x); return x['tier'], x['side']
    okc = dict(cushion=30, cushion5=20, xbrake=False, x_dev=0, x_dny=0)
    tests = [(case(-3, **okc), ('B', -1), 'all checks pass -> half-size short'), (case(-3, **{**okc, 'xbrake': True}), ('C', 0), 'brake -> stays conflict'),
             (case(-3, **{**okc, 'cushion5': 10}), ('C', 0), '5-day low -> stays conflict'), (case(-3, **{**okc, 'x_dny': None}), ('C', 0), 'NY missing -> stays conflict'),
             (case(-3, **{**okc, 'x_dev': None}), ('C', 0), 'exports missing -> stays conflict')]
    neg = dict(load_gap=-300, ny=-12)
    tests += [(case(3, **neg, xbrake=True), ('B', 1), 'positive read + brake -> half-size long'), (case(3, **neg, xcold=True), ('B', 1), 'positive read + cold snap -> half-size long'),
              (case(3, **neg), ('C', 0), 'positive read, no trigger -> stays conflict')]
    bad = [t for got, exp, t in tests if got != exp]
    out('PASS' if not bad else 'FAIL', 'Card override logic (8 cases)', 'all correct' if not bad else 'wrong: ' + '; '.join(bad), 'Do not trade the overridden hours; tell Claude.')
except Exception as ex: out('FAIL', 'Card override logic', str(ex), 'tell Claude')

print(f"\n{res.count('PASS')} PASS, {res.count('WARN')} WARN, {res.count('FAIL')} FAIL")
print('Schedule (EST): 07:50 morning.py --push | 09:20 morning.py --wind --push | 09:30 model/ny_topup.py --push | then this preflight | bid by 10:00')
sys.exit(1 if 'FAIL' in res else 0)
