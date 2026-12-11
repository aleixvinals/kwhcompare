"""
Texas Electricity Price Index: downloads every residential plan listed on
Power to Choose (the PUCT's official comparison site), computes what plans
really cost at 500, 1,000 and 2,000 kWh, and saves a monthly snapshot to
content/data/texas-index/YYYY-MM.json. build.py turns the snapshots into
/texas-electricity-price-index/.

Usage:
  python3 scripts/texas_index.py                 # download and save this month's snapshot
  python3 scripts/texas_index.py --csv file.csv  # use a local Power to Choose CSV export
Exit code 0 = snapshot written, 1 = download or validation failed.
"""
import csv, datetime, io, json, os, re, statistics, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "content", "data", "texas-index")
CSV_URLS = ["https://www.powertochoose.org/en-us/Plan/ExportToCsv",
            "http://www.powertochoose.org/en-us/Plan/ExportToCsv"]
API_URL = "http://www.powertochoose.org/en-us/service/v1/"
# one ZIP code per delivery utility, used only if the CSV export fails
ZIPS = {"oncor": "75201", "cnp": "77002", "aepc": "78401", "aepn": "79601", "tnmp": "77573", "lpl": "79401"}
TDU_NAMES = {"oncor": "Oncor", "cnp": "CenterPoint", "aepc": "AEP Texas Central", "aepn": "AEP Texas North",
             "tnmp": "TNMP", "lpl": "Lubbock Power & Light"}
MAJOR = ["oncor", "cnp", "aepc", "aepn", "tnmp"]
UA = {"User-Agent": "Mozilla/5.0 (compatible; kWhCompare-index/1.0; +https://kwhcompare.com/methodology/)"}

def tdu_key(name):
    n = (name or "").lower()
    if "oncor" in n: return "oncor"
    if "centerpoint" in n: return "cnp"
    if "central" in n and "aep" in n: return "aepc"
    if "north" in n and "aep" in n: return "aepn"
    if "new mexico" in n or "tnmp" in n: return "tnmp"
    if "lubbock" in n: return "lpl"
    return None

def truthy(v):
    return str(v).strip().lower() in ("true", "1", "yes", "y", "t")

def num(v):
    try: return float(str(v).replace("$", "").replace(",", "").strip())
    except ValueError: return None

def pick(row, *names):
    """First non-empty value among column names, matched case- and bracket-insensitively."""
    for n in names:
        if n in row and str(row[n]).strip() != "": return row[n]
    return None

def normalize(raw):
    """Map a CSV or API row to one plan dict; None if unusable."""
    r = {re.sub(r"[\[\]\s_/-]", "", k or "").lower(): v for k, v in raw.items()}
    tdu = tdu_key(pick(r, "tducompanyname", "tdu", "tduname", "companytduname"))
    p = [num(pick(r, f"kwh{k}", f"pricekwh{k}", f"price{k}")) for k in (500, 1000, 2000)]
    if not tdu or None in p or min(p) <= 0: return None
    lang = (pick(r, "language") or "English").strip().lower()
    if lang.startswith("span") or lang == "es": return None
    rate_type = (pick(r, "ratetype", "plantype") or "").strip().lower()
    fixed = truthy(pick(r, "fixed")) if pick(r, "fixed") is not None else rate_type.startswith("fix") or rate_type == "1"
    return {
        "tdu": tdu,
        "rep": (pick(r, "repcompany", "companyname", "rep") or "").strip(),
        "plan": (pick(r, "product", "planname", "plan") or "").strip(),
        "p": p,
        "term": int(num(pick(r, "termvalue", "term")) or 0),
        "fixed": bool(fixed),
        "rate_type": "fixed" if fixed else ("indexed" if "index" in rate_type else "variable"),
        "prepaid": truthy(pick(r, "prepaid")),
        "tou": truthy(pick(r, "timeofuse")),
        "min_usage": truthy(pick(r, "minusagefeescredits", "minusage", "minimumusage")),
        "renewable": num(pick(r, "renewable", "renewableenergydescription", "renewablepercentage")) or 0,
        "cancel_fee": (pick(r, "cancelfee", "cancellationfee") or "").strip(),
    }

def fetch_csv():
    for url in CSV_URLS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers=UA)
                data = urllib.request.urlopen(req, timeout=120).read().decode("utf-8-sig", errors="replace")
                if data.count("\n") > 50: return data
                print("CSV too short from", url, repr(data[:200]))
            except Exception as ex:
                print("CSV download failed:", url, ex)
            time.sleep(5 * (attempt + 1))
    return None

def fetch_api():
    rows = []
    for key, z in ZIPS.items():
        body = json.dumps({"method": "plans", "zip_code": z, "estimated_use": 1000, "include_details": True,
                           "min_usage_plan": "", "plan_type": "0,1,2"}).encode()
        try:
            req = urllib.request.Request(API_URL, data=body, headers={**UA, "Content-Type": "application/json"})
            res = json.loads(urllib.request.urlopen(req, timeout=120).read())
            plans = res.get("data") if isinstance(res, dict) else res
            for pl in plans or []:
                pl.setdefault("tdu", TDU_NAMES[key] if key != "cnp" else "CenterPoint")
                rows.append(pl)
            print("API", key, len(plans or []), "plans")
        except Exception as ex:
            print("API failed for", key, ex)
    return rows

def parse_csv(text):
    text = text.split("END OF FILE")[0]
    return list(csv.DictReader(io.StringIO(text)))

def pct(xs, q):
    xs = sorted(xs)
    if not xs: return None
    i = (len(xs) - 1) * q; lo = int(i); hi = min(lo + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (i - lo), 2)

def analyze(plans):
    # Power to Choose lists cents per kWh; some exports use dollars per kWh
    if statistics.median(p["p"][1] for p in plans) < 1:
        for p in plans: p["p"] = [x * 100 for x in p["p"]]
    # drop duplicates (same provider, plan and utility)
    seen, uniq = set(), []
    for p in plans:
        k = (p["tdu"], p["rep"].lower(), p["plan"].lower(), tuple(round(x, 2) for x in p["p"]))
        if k not in seen: seen.add(k); uniq.append(p)
    plans = uniq
    std = [p for p in plans if not p["prepaid"] and not p["tou"]]

    def plan_out(p):
        return {"tdu": p["tdu"], "rep": p["rep"], "plan": p["plan"], "term": p["term"], "p500": round(p["p"][0], 2),
                "p1000": round(p["p"][1], 2), "p2000": round(p["p"][2], 2), "min_usage": p["min_usage"],
                "rate_type": p["rate_type"]}

    def block(ps):
        if not ps: return None
        mu = [p for p in ps if p["min_usage"]]
        gap = [p["p"][0] / p["p"][1] for p in mu]
        cheap1000 = sorted(ps, key=lambda p: p["p"][1])
        # "cheapest at every usage": lowest worst-case price across 500/1,000/2,000 kWh
        steady = sorted(ps, key=lambda p: max(p["p"]))
        bait = [p for p in cheap1000[:10] if p["p"][0] >= 1.3 * p["p"][1]]
        return {
            "plans": len(ps),
            "providers": len({p["rep"].lower() for p in ps}),
            "median": [pct([p["p"][i] for p in ps], .5) for i in range(3)],
            "p10": [pct([p["p"][i] for p in ps], .1) for i in range(3)],
            "min": [round(min(p["p"][i] for p in ps), 2) for i in range(3)],
            "fixed_share": round(100 * sum(p["fixed"] for p in ps) / len(ps), 1),
            "min_usage_share": round(100 * len(mu) / len(ps), 1),
            "min_usage_median_500_vs_1000": round(statistics.median(gap), 2) if gap else None,
            "bait_in_top10": len(bait),
            "terms": {t: sum(1 for p in ps if lo <= p["term"] <= hi) for t, (lo, hi) in
                      {"1-6": (1, 6), "7-12": (7, 12), "13-24": (13, 24), "25+": (25, 99)}.items()},
            "cheapest_1000": [plan_out(p) for p in cheap1000[:5]],
            "cheapest_steady": [plan_out(p) for p in steady[:5]],
        }

    by = {k: block([p for p in std if p["tdu"] == k]) for k in TDU_NAMES}
    by = {k: v for k, v in by.items() if v}
    return {
        "month": datetime.date.today().strftime("%Y-%m"),
        "fetched": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "source": "Power to Choose (powertochoose.org), Public Utility Commission of Texas",
        "all_listings": len(plans),
        "prepaid": sum(p["prepaid"] for p in plans),
        "time_of_use": sum(p["tou"] for p in plans),
        "statewide": block([p for p in std if p["tdu"] in MAJOR]),
        "tdus": by,
        "tdu_names": {k: TDU_NAMES[k] for k in by},
    }

def validate(s):
    errs = []
    if s["statewide"] is None or s["statewide"]["plans"] < 100: errs.append("fewer than 100 standard plans")
    for k in MAJOR:
        if k not in s["tdus"] or s["tdus"][k]["plans"] < 15: errs.append(f"too few plans for {TDU_NAMES[k]}")
    m = (s["statewide"] or {}).get("median", [0, 0, 0])
    if not (5 <= (m[1] or 0) <= 40): errs.append(f"median price at 1,000 kWh looks wrong: {m[1]}")
    return errs

def main():
    if "--csv" in sys.argv:
        raw = parse_csv(open(sys.argv[sys.argv.index("--csv") + 1], encoding="utf-8-sig").read())
    else:
        text = fetch_csv()
        raw = parse_csv(text) if text else []
        if not raw:
            print("CSV unavailable, trying the Power to Choose API")
            raw = fetch_api()
    if raw: print("Columns:", list(raw[0].keys())[:30])
    plans = [p for p in (normalize(r) for r in raw) if p]
    print(len(raw), "rows,", len(plans), "usable plans")
    if not plans: print("No usable plans"); return 1
    s = analyze(plans)
    errs = validate(s)
    if errs:
        print("Validation failed:", "; ".join(errs)); return 1
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, s["month"] + ".json")
    json.dump(s, open(path, "w"), indent=1)
    print("Saved", path, "| statewide median at 1,000 kWh:", s["statewide"]["median"][1], "¢")
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh: open(gh, "a").write(f"month={s['month']}\n")
    return 0

if __name__ == "__main__":
    sys.exit(main())
