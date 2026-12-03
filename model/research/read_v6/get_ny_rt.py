"""Download NYISO real-time zonal LBMP (hourly, public, no login) for Sep 2025 -> now into inputs/ny_rt/. Run on the Windows PC (the sandbox can't reach mis.nyiso.com)."""
import urllib.request, datetime as dt, pathlib, zipfile, io, csv
out = pathlib.Path(__file__).parent / 'inputs' / 'ny_rt'; out.mkdir(parents=True, exist_ok=True)
y, m = 2025, 9; now = dt.date.today(); rows = []
while (y, m) <= (now.year, now.month):
    url = f'http://mis.nyiso.com/public/csv/rtlbmp/{y}{m:02d}01rtlbmp_zone_csv.zip'
    try:
        b = urllib.request.urlopen(url, timeout=120).read(); z = zipfile.ZipFile(io.BytesIO(b)); n = 0
        for name in z.namelist():
            for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding='utf-8')):
                if r['Name'] in ('WEST', 'GENESE', 'CENTRL', 'N.Y.C.', 'O H'):
                    rows.append((r['Time Stamp'], r['Name'], r['LBMP ($/MWHr)'])); n += 1
        print(f'{y}-{m:02d}: {n} rows')
    except Exception as ex: print(f'{y}-{m:02d} failed: {ex}')
    m += 1
    if m == 13: y, m = y + 1, 1
with open(out / 'nyiso_rt_zone.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['ts', 'zone', 'lbmp']); w.writerows(rows)
print('saved', len(rows), 'rows to', out / 'nyiso_rt_zone.csv')
