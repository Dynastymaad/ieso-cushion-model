"""ny_topup.py -- Dec 8 2026: NY top-up for the bid. NYISO posts Zone A DA prices ~09:33 ET and the DAM energy report (scheduled
flow at the Ontario border) ~09:40-09:55 ET, often after the morning run. This waits for tomorrow's two NYISO daily files, then:
  - if Zone A was NOT in the model yet  -> full rebuild from cache (morning.py --model): the read, DA forecast and ladders use NY Zone A
  - if only the flow was missing         -> rt_dist.py + build_page.py: NY Flows column, note 4, A-short sizing (the read is unchanged)
    python -X utf8 model/ny_topup.py            # waits up to 15 min, checking every 30 s
    python -X utf8 model/ny_topup.py --push     # same, then commits and pushes the page (same secret check as morning.py --push)
    python -X utf8 model/ny_topup.py --nowait   # one try
"""
import sys, os, time, subprocess, datetime as dt
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'model'))
import ieso_backfill as IB
BASE = 'http://mis.nyiso.com/public/csv/'; PY = sys.executable

def have_zoneA(D):
    try: z = pd.read_csv(ROOT / 'data' / 'nyiso_zoneA_da.csv', usecols=['date']); return (z.date == D.isoformat()).sum() >= 24
    except Exception: return False

def fetch(D):
    ok = {}
    for sub, folder, pat in (('damlbmp', 'NYISO_damlbmp', '{d}damlbmp_zone.csv'), ('damenergy', 'NYISO_damenergy', '{d}DAM_energy_rep.csv')):
        f = pat.format(d=D.strftime('%Y%m%d')); out = IB.ARCH / folder; out.mkdir(parents=True, exist_ok=True)
        try:
            b = IB.get(BASE + sub + '/' + f, tries=1)
            ok[sub] = len(b) > 500 and D.strftime('%m/%d/%Y') in b[:6000].decode('utf-8', 'replace')   # Dec 8: the energy report's header line is ~2,600 chars, so look past it
            if ok[sub]: (out / f).write_bytes(b)
        except Exception as ex: ok[sub] = (out / f).exists(); print(f'  {sub}: download failed ({str(ex)[:50]})' + (' -- using the copy already saved' if ok[sub] else ''))
    return ok

def run(c):
    print('>>>', ' '.join(c), flush=True); return subprocess.run([PY, '-X', 'utf8'] + c, cwd=ROOT).returncode == 0

def refresh_ny_panel():
    """Dec 8 2026: the Next-day NY panel lives in bundle['ny'] (built by run_model); rebuild just that piece with the new flow."""
    import json, ny_panel as NYP
    bp = ROOT / 'site' / 'data' / 'bundle.json'; b = json.loads(bp.read_text())
    pda = {h['he']: h['p_da'] for h in b['hubs']['EAST']['hours']}
    b['ny'] = NYP.build(b['target'], pda); bp.write_text(json.dumps(b, default=float).replace('NaN', 'null'))
    print('NY panel refreshed: posted', b['ny'].get('posted'), 'for', b['ny'].get('ref_day'))

def copy_docs():
    import shutil; d = ROOT / 'docs'; d.mkdir(exist_ok=True); (d / '.nojekyll').touch()
    shutil.copyfile(ROOT / 'site' / 'index.html', d / 'index.html'); print('docs/index.html updated (GitHub Pages copy)')

def push():
    g = lambda *a: subprocess.run(['git', '-c', 'gc.auto=0', '-c', 'maintenance.auto=false'] + list(a), cwd=ROOT, env=dict(os.environ, GIT_ASK_YESNO='false'))
    if not (ROOT / '.git').exists(): print('--push: folder not linked to GitHub'); return
    g('add', '-A')
    if subprocess.run([PY, 'tools/check_secrets.py'], cwd=ROOT).returncode != 0: print('--push: STOPPED by the secret check, nothing uploaded'); return
    g('commit', '-q', '-m', f'NY top-up {time.strftime("%Y-%m-%d %H:%M")}'); r = g('push', '-q')
    print('--push: pushed to GitHub' if r.returncode == 0 else '--push: push failed (run  git push  to see why)')

def main():
    D = dt.date.today() + dt.timedelta(days=1); t0 = time.time(); wait = '--nowait' not in sys.argv
    zA_before = have_zoneA(D); rebuilt = False
    while True:
        ok = fetch(D)
        if ok.get('damlbmp') and not zA_before and not rebuilt:   # Dec 10 2026: Zone A feeds the read -> rebuild as soon as it lands, do not wait for the flow
            import parse_archive as PA; PA.nyiso()
            if have_zoneA(D):
                print('Zone A was not in this morning\'s read -> rebuilding now (morning.py --model), then still waiting for the flow.', flush=True)
                rebuilt = run(['morning.py', '--model'])
                if rebuilt and '--push' in sys.argv: push()
        print(f'{time.strftime("%H:%M:%S")} NYISO for {D}: Zone A {"ok" if ok.get("damlbmp") else "missing"}, scheduled flow {"ok" if ok.get("damenergy") else "missing"}', flush=True)
        if (ok.get('damlbmp') and ok.get('damenergy')) or not wait or time.time() - t0 > 900: break
        time.sleep(30)
    if not (ok.get('damlbmp') or ok.get('damenergy')): print('Nothing new from NYISO: page unchanged.'); return
    import parse_archive as PA; PA.nyiso()
    if not zA_before and have_zoneA(D) and not rebuilt:
        print('Zone A was not in this morning\'s read -> full rebuild from cache so the read includes it.')
        if not run(['morning.py', '--model']): print('FAILED: morning.py --model'); return
        copy_docs()
    else:
        try: refresh_ny_panel()
        except Exception as ex: print('NY panel refresh skipped:', ex)
        for c in (['model/rt_dist.py'], ['model/build_page.py']):
            if not run(c): print('FAILED:', c); return
        copy_docs()
    if '--push' in sys.argv: push()
    print(f'done in {time.time() - t0:.0f}s (Zone A in read: {have_zoneA(D)}, flow: {bool(ok.get("damenergy"))}). Open site\\index.html.')

if __name__ == '__main__':
    main()
