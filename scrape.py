#!/usr/bin/env python3
"""Scrape RRCSA LiveRC practice sessions into data/sessions.json (compact) .
Usage: scrape.py [--full | --months N]
  --full      rebuild every month
  --months N  rebuild only the latest N months (nightly: 2)
Writes site/data/YYYY-MM.json per month plus site/manifest.json."""
import json, os, re, sys, html, time, subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

BASE = "https://rrcsa.liverc.com/practice/"
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".cache", "days"); os.makedirs(CACHE, exist_ok=True)
LAPC = os.path.join(HERE, ".cache", "laps"); os.makedirs(LAPC, exist_ok=True)
LAP = re.compile(r"Lap\s+\d+:\s*([\d.]+)")

def fetch_laps(sid):
    p = os.path.join(LAPC, f"{sid}.json")
    if os.path.exists(p):
        return json.load(open(p))
    try:
        h = get(f"{BASE}?p=view_session&id={sid}")
    except RuntimeError:
        return None
    i = h.find("laps_list")
    laps = [round(float(x) * 1000) for x in LAP.findall(h[i:] if i >= 0 else "")]
    json.dump(laps, open(p, "w"))
    return laps
SITE = os.environ.get("SITE_DIR", HERE); DATA = os.path.join(SITE, "data")

def get(url):
    for i in range(4):
        r = subprocess.run(["curl", "-s", "-m", "40", "-w", "\n%{http_code}", url], capture_output=True, text=True)
        body, _, code = r.stdout.rpartition("\n")
        if code == "200": return body
        time.sleep(2 + i * 3)
    raise RuntimeError(f"failed {url}")

ROW = re.compile(r'<tr>\s*<td><a href="/practice/\?p=view_session&id=(\d+)">(.*?)</a><br\s*/><small>(.*?)</small></td>\s*'
                 r'<td><div class="hidden">([\d\- :]+)</div>.*?</td>\s*<td data-sort="(\d+)">\d+<br\s*/>([\d:]*)</td>\s*'
                 r'<td data-sort="[^"]*">Fast:\s*([\d.]*)<br\s*/>Avg:\s*([\d.]*)</td>', re.S)

def parse_day(h):
    out = []
    for sid, drv, small, ts, laps, ln, fast, avg in ROW.findall(h):
        small = html.unescape(small).strip()
        m = re.search(r"\((\d+)\)\s*$", small)
        tx = m.group(1) if m else ""
        cls = small[:m.start()].strip() if m else small
        out.append([int(sid), ts.strip(), html.unescape(drv).strip(), cls, tx, int(laps), ln,
                    float(fast) if fast else None, float(avg) if avg else None])
    return out

def months():
    h = get(BASE)
    return sorted(set(re.findall(r'<option value="(\d{4}-\d{2})"', h)))

def days_in(month):
    h = get(f"{BASE}?d={month}")
    return sorted(set(d for d in re.findall(r"session_list&(?:amp;)?d=(\d{4}-\d{2}-\d{2})", h) if d.startswith(month)))

def fetch_day(d, force):
    p = os.path.join(CACHE, d + ".json")
    if not force and os.path.exists(p):
        return json.load(open(p))
    h = get(f"{BASE}?p=session_list&d={d}")
    rows = parse_day(h)
    if "view_session" in h and not rows:
        raise RuntimeError("parser found no rows on " + d)
    json.dump(rows, open(p, "w"))
    return rows

def lsec(s):
    p = [int(x) for x in s.split(":")] if s else []
    return sum(v * 60 ** i for i, v in enumerate(reversed(p)))

def write_month(m, rows, laps):
    drivers = sorted({r[2] for r in rows}); classes = sorted({r[3] for r in rows})
    di = {d: i for i, d in enumerate(drivers)}; ci = {c: i for i, c in enumerate(classes)}
    comp = [[r[0], r[1], di[r[2]], ci[r[3]], r[4], r[5], lsec(r[6]),
             round(r[7] * 1000) if r[7] else 0, round(r[8] * 1000) if r[8] else 0, lp or []] for r, lp in zip(rows, laps)]
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, m + ".json"), "w") as fh:
        json.dump({"drivers": drivers, "classes": classes, "rows": comp}, fh, separators=(",", ":"))

def main():
    all_ms = months()
    if "--full" in sys.argv:
        ms = all_ms
    else:
        n = int(sys.argv[sys.argv.index("--months") + 1]) if "--months" in sys.argv else 2
        ms = all_ms[-n:]
    with ThreadPoolExecutor(4) as ex:
        per = dict(zip(ms, ex.map(days_in, ms)))
    days = sorted(d for ds in per.values() for d in ds)
    recent = (date.today() - timedelta(days=3)).isoformat()
    with ThreadPoolExecutor(4) as ex:
        dayrows = dict(zip(days, ex.map(lambda d: fetch_day(d, d >= recent), days)))
    total = 0
    for m in ms:
        rows = sorted((r for d in per[m] for r in dayrows[d]), key=lambda r: r[1], reverse=True)
        with ThreadPoolExecutor(6) as ex:
            laps = list(ex.map(lambda r: fetch_laps(r[0]), rows))
        write_month(m, rows, laps); total += len(rows)
    counts = {}
    for f in sorted(os.listdir(DATA)):
        if f.endswith(".json"):
            counts[f[:-5]] = len(json.load(open(os.path.join(DATA, f)))["rows"])
    with open(os.path.join(SITE, "manifest.json"), "w") as fh:
        json.dump({"updated": time.strftime("%Y-%m-%d %H:%M"), "months": all_ms}, fh)
    print(f"rebuilt {len(ms)} months ({', '.join(ms)}), {total} sessions; LiveRC lists {len(all_ms)} months")

if __name__ == "__main__":
    main()
