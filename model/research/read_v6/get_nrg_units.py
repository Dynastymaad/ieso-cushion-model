"""read_v6 (Dec 3 2026): pull the chosen Ontario unit streams from NRGStream (hourly Capability and Gen: nuclear and gas units from
Sep 1 2026 -- the IESO unit archive covers earlier -- and every battery from Jun 2025). List: inputs/nrg/chosen_streams.csv.
Login from nrg.json through nrg_pull (never printed or saved elsewhere). Logs in again when the token expires (HTTP 401) and
releases every token. Saves as it goes to inputs/nrg/units_long.csv.gz, and the first raw response to inputs/nrg/sample_response.txt
(MW data only) so the format can be checked. Run again later and it skips streams it already has."""
import sys, time, io, re, json, urllib.parse
from datetime import date, timedelta
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT))
import nrg_pull as NP
OUT = Path(__file__).resolve().parent / 'inputs' / 'nrg'; F = OUT / 'units_long.csv.gz'
pick = pd.read_csv(OUT / 'chosen_streams.csv')
DATE = re.compile(r'^\s*"?(\d{1,4}[-/]\d{1,2}[-/]\d{1,4}|[A-Za-z]{3}[- ]\d{1,2}[- ,]+\d{4})')

def parse(body):
    """NRG CSV or JSON -> DataFrame(ts_ept_begin, value). Dates like 11/01/2026 00:00 or Nov-01-2026 00:00:00."""
    b = body.strip()
    if b[:1] in '[{':
        try:
            j = json.loads(b); L = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list)), [])
            d = pd.DataFrame(L)
            if d.empty: return d
            tc = next(c for c in d.columns if pd.to_datetime(d[c], errors='coerce', format='mixed').notna().mean() > .8)
            vc = next(c for c in d.columns if c != tc and pd.to_numeric(d[c], errors='coerce').notna().mean() > .5)
            return pd.DataFrame({'ts_ept_begin': pd.to_datetime(d[tc], format='mixed'), 'value': pd.to_numeric(d[vc], errors='coerce')})
        except Exception: return pd.DataFrame(columns=['ts_ept_begin', 'value'])
    lines = [l for l in b.splitlines() if l.strip()]
    start = next((i for i, l in enumerate(lines) if DATE.match(l)), None)
    if start is None: return pd.DataFrame(columns=['ts_ept_begin', 'value'])
    d = pd.read_csv(io.StringIO('\n'.join(lines[start:])), header=None)
    ts = pd.to_datetime(d[0].astype(str).str.strip('"'), errors='coerce', format='mixed')
    num = next((c for c in d.columns[1:] if pd.to_numeric(d[c], errors='coerce').notna().mean() > .5), None)
    return pd.DataFrame({'ts_ept_begin': ts, 'value': pd.to_numeric(d[num], errors='coerce') if num is not None else float('nan')}).dropna(subset=['ts_ept_begin'])

have = pd.read_csv(F) if F.exists() else pd.DataFrame(columns=['stream_id'])
done = set(have.stream_id.unique()); rows = [have] if len(have) else []; sample_saved = (OUT / 'sample_response.txt').exists()
todo = [r for r in pick.itertuples(index=False) if r.streamId not in done]
print(f'{len(done)} streams already saved, {len(todo)} to pull')
i = 0; tries = {}
def session():
    """NRG keeps a login open until its token times out, so a fresh login can be refused for a while: wait and retry (up to ~45 min)."""
    for k in range(16):
        try: return NP.Session().__enter__()
        except SystemExit as ex:
            why = ''
            try:   # ask NRG for its reason (prints NRG's error text only, never the login details)
                c = json.loads((ROOT / 'nrg.json').read_text())
                st, txt = NP.req('POST', '/api/security/token', data={'grant_type': 'password', 'username': c['username'], 'password': c['password']}); del c
                if st == 200:   # it went through this time: hand the token back and log in normally
                    tok = json.loads(txt).get('access_token'); NP.req('DELETE', '/api/ReleaseToken', tok); continue
                why = re.sub(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+', '<email>', txt)[:160]
            except Exception as e2: why = str(e2)[:80]
            print(f'  login refused, NRG says: {why} -- waiting 3 minutes, try {k + 1}/16', flush=True); time.sleep(180)
    raise SystemExit('NRG kept refusing the login; try again later.')
while i < len(todo):
    s = session()
    try:
        while i < len(todo):
            r = todo[i]; d0 = date.fromisoformat(r.start); got = []; expired = False
            while d0 <= date.today():
                d1 = min(date(d0.year + (d0.month == 12), d0.month % 12 + 1, 1) - timedelta(days=1), date.today())
                q = f'/api/StreamData/{int(r.streamId)}?fromDate={urllib.parse.quote(d0.strftime("%m/%d/%Y"))}&toDate={urllib.parse.quote(d1.strftime("%m/%d/%Y"))}'
                st, body = NP.req('GET', q, s.token, accept='text/csv')
                if st == 401: expired = True; break
                if not sample_saved and st == 200:
                    (OUT / 'sample_response.txt').write_text(f'stream {r.streamName}, HTTP {st}\n' + body[:2000], encoding='utf-8'); sample_saved = True
                if st == 200:
                    df = parse(body)
                    if len(df): got.append(df)
                d0 = d1 + timedelta(days=1); time.sleep(0.2)
            if expired:
                tries[i] = tries.get(i, 0) + 1
                if tries[i] >= 3: print(f'  {r.streamName}: refused 3 times, skipped'); i += 1; continue
                print('  token expired -> logging in again'); break
            n = sum(len(x) for x in got)
            if got:
                df = pd.concat(got); df['stream_id'] = r.streamId; df['unit'] = r.unit; df['fuel'] = r.fuel; df['kind'] = r.kind; rows.append(df)
            print(f'{len(done) + i + 1}/{len(pick)} {r.streamName}: {n} rows', flush=True)
            i += 1
            if i % 10 == 0 and rows: pd.concat(rows).to_csv(F, index=False)
    finally:
        s.__exit__(None, None, None)
    time.sleep(2)
if rows: pd.concat(rows).to_csv(F, index=False); print('saved', F)
