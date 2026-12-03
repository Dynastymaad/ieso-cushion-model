"""One-off probe: what does NRG return for a unit stream? Saves status codes and the first 1,500 characters of each response
(price/MW data only -- no login details) to inputs/nrg/probe.txt. Login from nrg.json via nrg_pull.Session; token released at the end."""
import sys, json, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT))
import nrg_pull as NP
OUT = Path(__file__).resolve().parent / 'inputs' / 'nrg' / 'probe.txt'
lines = []
with NP.Session() as s:
    for sid, nm in ((3173, 'DARLINGTON-G1 Gen'), (412979, 'ONEIDA ENERGY STORAGE Gen')):
        for fmt in ('%m/%d/%Y', '%Y-%m-%d'):
            from datetime import date
            q = f'/api/StreamData/{sid}?fromDate={urllib.parse.quote(date(2026, 11, 1).strftime(fmt))}&toDate={urllib.parse.quote(date(2026, 11, 3).strftime(fmt))}'
            for acc in ('text/csv', 'application/json'):
                st, body = NP.req('GET', q, s.token, accept=acc)
                lines.append(f'=== {nm} sid={sid} datefmt={fmt} accept={acc}: HTTP {st}, {len(body)} chars\n{body[:1500]}\n')
OUT.write_text('\n'.join(lines), encoding='utf-8'); print('saved', OUT)
