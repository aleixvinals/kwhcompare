# Texas Electricity Price Index page, built from content/data/texas-index/*.json
# (monthly snapshots written by scripts/texas_index.py). Executed at the end of build.py,
# so it uses build.py's helpers: head, header, footer, write, paths, crumbs, ad, e, SITE, D.
import glob as _g, json as _j, os as _o

IDX_PATH = "/texas-electricity-price-index/"
_snaps = [_j.load(open(f)) for f in sorted(_g.glob("content/data/texas-index/*.json"))]

def _month_name(m):
    y, mm = m.split("-"); return f"{MONTHS[int(mm)-1]} {y}"

def _rep(n):
    if n != n.upper(): return n
    keep = {"LLC", "LP", "TX", "AP", "II", "USA", "LLP"}
    return " ".join(w if w.strip("(),.") in keep else w.capitalize() for w in n.split())

def _c(x): return "–" if x is None else f"{x:.1f}¢"

if _snaps:
    S0 = _snaps[-1]; W = S0["statewide"]; T = S0["tdus"]; N = S0["tdu_names"]
    MON = _month_name(S0["month"])
    order = [k for k in ["oncor", "cnp", "aepc", "aepn", "tnmp", "lpl"] if k in T]
    gap = W["min_usage_median_500_vs_1000"]
    cheapest_tdu = min(order[:5] if len(order) >= 5 else order, key=lambda k: T[k]["median"][1])
    priciest_tdu = max(order[:5] if len(order) >= 5 else order, key=lambda k: T[k]["median"][1])
    bait_total = sum(T[k]["bait_in_top10"] for k in order)
    top10_total = sum(min(10, T[k]["plans"]) for k in order)

    ex_k = max(order, key=lambda k: T[k]["cheapest_1000"][0]["p500"] / T[k]["cheapest_1000"][0]["p1000"])
    ex = T[ex_k]["cheapest_1000"][0]
    lede = (f"In {MON} we analyzed all {W['plans']:,} standard residential plans listed on Power to Choose by "
            f"{W['providers']} providers. The median plan costs <strong>{_c(W['median'][1])} per kWh at 1,000 kWh</strong>. "
            f"But the cheapest-looking plans are a different story: <strong>{bait_total} of the {top10_total}</strong> cheapest plans at "
            f"1,000 kWh in each utility area cost at least 30% more per kWh if you use 500 kWh.")

    tiles = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in [
        ("Median price at 1,000 kWh", _c(W["median"][1])),
        ("Median price at 500 kWh", _c(W["median"][0])),
        ("Top-10 plans that jump at 500 kWh", f"{bait_total} of {top10_total}"),
        ("Standard plans analyzed", f"{W['plans']:,}")])

    rows = "".join(
        f"<tr><td>{N[k]}</td><td class=\"num\">{T[k]['plans']}</td><td class=\"num\">{_c(T[k]['median'][0])}</td>"
        f"<td class=\"num\">{_c(T[k]['median'][1])}</td><td class=\"num\">{_c(T[k]['median'][2])}</td>"
        f"<td class=\"num\">{_c(T[k]['min'][1])}</td><td class=\"num\">{T[k]['min_usage_share']:.0f}%</td></tr>" for k in order)
    table = ('<div class="scroll"><table><thead><tr><th>Utility area</th><th class="num">Plans</th>'
             '<th class="num">500 kWh</th><th class="num">1,000 kWh</th><th class="num">2,000 kWh</th>'
             '<th class="num">Lowest at 1,000</th><th class="num">Credits/fees</th></tr></thead><tbody>'
             + rows + "</tbody></table></div>")

    # grouped bar chart: median price at 500 / 1,000 / 2,000 kWh per utility area
    mx = max(max(T[k]["median"]) for k in order); rowh = 78; cls = ["bar-a", "bar-b", "bar-c"]; lab = ["500", "1,000", "2,000"]
    bars = ""
    for i, k in enumerate(order):
        y0 = i * rowh
        bars += f'<text x="0" y="{y0+16}" class="bl">{N[k]}</text>'
        for j in range(3):
            v = T[k]["median"][j]; wdt = v / mx * 330
            bars += (f'<rect x="150" y="{y0+4+j*20}" width="{wdt:.0f}" height="16" rx="3" class="{cls[j]}"/>'
                     f'<text x="{150+wdt+6:.0f}" y="{y0+17+j*20}" class="bv">{v:.1f}¢</text>')
    legend = "".join(f'<span><i class="sw {cls[j]}"></i>{lab[j]} kWh</span>' for j in range(3))
    chart = (f'<figure class="chart-fig"><div class="legend">{legend}</div>'
             f'<svg viewBox="0 0 540 {len(order)*rowh}" class="chart" role="img" aria-label="Median Texas plan price by utility area at 500, 1,000 and 2,000 kWh, {MON}: '
             + "; ".join(f"{N[k]} {T[k]['median'][0]:.1f}, {T[k]['median'][1]:.1f} and {T[k]['median'][2]:.1f} cents" for k in order)
             + f'">{bars}</svg><figcaption>Median all-in price per kWh, including delivery charges, by monthly usage. Source: kWhCompare analysis of Power to Choose listings, {MON}.</figcaption></figure>')

    def plan_rows(ps, n=3):
        return "".join(f"<tr><td>{e(_rep(p['rep']))}</td><td>{e(p['plan'])}</td><td class=\"num\">{p['term'] or '–'}</td>"
                       f"<td class=\"num\">{p['p500']:.1f}¢</td><td class=\"num\">{p['p1000']:.1f}¢</td><td class=\"num\">{p['p2000']:.1f}¢</td></tr>"
                       for p in ps[:n])
    phead = ('<div class="scroll"><table><thead><tr><th>Provider</th><th>Plan</th><th class="num">Months</th>'
             '<th class="num">500 kWh</th><th class="num">1,000 kWh</th><th class="num">2,000 kWh</th></tr></thead><tbody>')
    per_tdu = ""
    for k in order:
        t = T[k]
        per_tdu += (f"<h3>{N[k]}</h3><p>Cheapest at exactly 1,000 kWh:</p>{phead}{plan_rows(t['cheapest_1000'])}</tbody></table></div>"
                    f"<p>Cheapest at <em>every</em> usage level (lowest worst-case price across 500, 1,000 and 2,000 kWh):</p>"
                    f"{phead}{plan_rows(t['cheapest_steady'])}</tbody></table></div>")

    terms = W["terms"]; tsum = sum(terms.values()) or 1
    term_txt = ", ".join(f"{v*100/tsum:.0f}% run {k} months" for k, v in terms.items() if v)

    hist = ""
    if len(_snaps) > 1:
        hrows = "".join(f"<tr><td>{_month_name(s['month'])}</td><td class=\"num\">{_c(s['statewide']['median'][1])}</td>"
                        + "".join(f"<td class=\"num\">{_c(s['tdus'].get(k, {}).get('median', [None]*3)[1])}</td>" for k in order[:5])
                        + "</tr>" for s in reversed(_snaps))
        hist = ('<h2>Month by month</h2><p>Median price at 1,000 kWh in each month we have tracked.</p><div class="scroll"><table><thead><tr><th>Month</th><th class="num">All areas</th>'
                + "".join(f"<th class=\"num\">{N[k]}</th>" for k in order[:5]) + f"</tr></thead><tbody>{hrows}</tbody></table></div>")

    faq = [
        (f"What is the average electricity rate in Texas in {MON}?",
         f"Across the competitive Texas market, the median residential plan on Power to Choose costs {W['median'][1]:.1f} cents per kWh at 1,000 kWh a month in {MON}, including delivery charges. At 500 kWh the median is {W['median'][0]:.1f} cents."),
        ("Why do Texas plans cost more per kWh at 500 kWh?",
         f"Some plans include a bill credit that applies only above a usage threshold, often 1,000 kWh, or a minimum-usage fee below it. Only {W['min_usage_share']:.0f}% of standard plans have one this month, but {bait_total} of the {top10_total} cheapest plans at 1,000 kWh across utility areas cost at least 30% more per kWh at 500 kWh. For plans with credits or fees, the median price at 500 kWh is {gap:.1f} times the price at 1,000 kWh." if gap else
         "Many plans include bill credits that apply only above a usage threshold, or fixed monthly fees that weigh more on small bills."),
        ("Which Texas utility area has the cheapest electricity plans?",
         f"In {MON}, {N[cheapest_tdu]} has the lowest median price at 1,000 kWh ({T[cheapest_tdu]['median'][1]:.1f} cents) and {N[priciest_tdu]} the highest ({T[priciest_tdu]['median'][1]:.1f} cents). Delivery charges explain most of the gap."),
        ("How often is the Texas Electricity Price Index updated?",
         "Every month, from a fresh download of every plan listed on Power to Choose. Past months stay in the table so you can follow the trend."),
    ]
    ld = {"@context": "https://schema.org", "@graph": [
        crumbs([("Home", "/"), ("Texas", "/electricity-rates/texas/"), ("Texas Electricity Price Index", IDX_PATH)]),
        {"@type": "Dataset", "name": "Texas Electricity Price Index",
         "description": f"Monthly median, 10th-percentile and lowest residential electricity plan prices at 500, 1,000 and 2,000 kWh for each Texas delivery utility area, from Power to Choose listings. Latest: {MON}.",
         "url": SITE + IDX_PATH, "creator": {"@type": "Person", "name": AUTHOR_NAME, "url": SITE + AUTHOR_PATH},
         "temporalCoverage": f"{_snaps[0]['month']}/{S0['month']}", "spatialCoverage": "Texas, United States",
         "isAccessibleForFree": True, "license": SITE + "/terms/",
         "distribution": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/texas-electricity-price-index.csv"}},
        {"@type": "Article", "headline": f"Texas Electricity Price Index ({MON})", "dateModified": S0["fetched"][:10],
         "author": {"@type": "Person", "name": AUTHOR_NAME, "url": SITE + AUTHOR_PATH},
         "publisher": {"@type": "Organization", "name": "kWhCompare", "url": SITE + "/"}, "mainEntityOfPage": SITE + IDX_PATH},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]}

    cite = f"Source: kWhCompare Texas Electricity Price Index, {MON}. {SITE}{IDX_PATH}"
    body = f'''
<body>
{header}
<main>
<div class="wrap crumbs"><a href="/">Home</a> / <a href="/electricity-rates/texas/">Texas</a> / Price index</div>
<div class="wrap article-layout">
<article class="content prose" style="border:0">
  <span class="kicker">Original data · Updated monthly</span>
  <h1 style="font-size:clamp(2rem,4.8vw,3.1rem)">Texas Electricity Price Index: what plans really cost ({MON})</h1>
  <p class="hint" style="margin:0 0 1.2rem">By <a href="{AUTHOR_PATH}">{AUTHOR_NAME}</a> · Data downloaded {nice(S0["fetched"][:10])} · Next update early {_month_name((lambda y, m: f"{y + (m == 12)}-{m % 12 + 1:02d}")(*map(int, S0["month"].split("-"))))}</p>
  <p class="lede" style="max-width:62ch">{lede}</p>
  <dl class="statbox">{tiles}</dl>
  {ad(1, "in_article", False)}
  <h2>Prices by utility area</h2>
  <p>In competitive Texas your address decides which utility delivers your power, and its delivery charge is built into every plan's price. These are the medians for each area this month. {N[cheapest_tdu]} is the cheapest area at 1,000 kWh and {N[priciest_tdu]} the most expensive, a gap of {T[priciest_tdu]['median'][1] - T[cheapest_tdu]['median'][1]:.1f}¢ per kWh, about ${(T[priciest_tdu]['median'][1] - T[cheapest_tdu]['median'][1]) * 10:.0f} a month for the same usage.</p>
  {chart}
  <p>Median price per kWh by usage, and the lowest price available at 1,000 kWh:</p>
  {table}
  <h2>The bill-credit effect</h2>
  <p>Power to Choose sorts plans by their price at 1,000 kWh, and that's the number most ads show. Only {W['min_usage_share']:.0f}% of this month's standard plans have a bill credit or a minimum-usage fee, but they crowd the top of the list: among the 10 cheapest plans at 1,000 kWh in each utility area, <strong>{bait_total} of {top10_total}</strong> cost at least 30% more per kWh at 500 kWh.</p>
  <p>Example: in the {N[ex_k]} area, the cheapest plan at 1,000 kWh this month is {e(_rep(ex['rep']))}'s {e(ex['plan'])} at {ex['p1000']:.1f}¢. At 500 kWh the same plan costs {ex['p500']:.1f}¢ per kWh: a ${ex['p500']*5:.0f} bill instead of the ${ex['p1000']*5:.0f} its 1,000 kWh price suggests{f", and the median plan in that area would cost ${T[ex_k]['median'][0]*5:.0f}" if T[ex_k]['median'][0] < ex['p500'] else ""}.{f" For plans like this, the median price at 500 kWh is {gap:.1f} times the price at 1,000 kWh." if gap else ""}</p>
  <p>If your usage drops below the credit threshold in spring or fall, the cheapest-looking plan can become one of the most expensive. Check your last 12 bills, then compare plans at your lowest month, not just at 1,000 kWh. Our <a href="/electricity-rates/texas/#texas-cities">Texas plan cost calculator</a> does this for any plan's EFL.</p>
  <h2>The cheapest plans, two ways</h2>
  <p>For each area: the plans that are cheapest at exactly 1,000 kWh, and the plans with the lowest <em>worst-case</em> price across 500, 1,000 and 2,000 kWh. The second list is usually the safer choice for homes whose usage changes with the seasons. Prices include delivery charges. We don't earn anything from these providers and this isn't a recommendation; always read the plan's Electricity Facts Label.</p>
  {per_tdu}
  <h2>Contract length and rate type</h2>
  <p>{W['fixed_share']:.0f}% of standard plans this month have a fixed rate. By contract length, {term_txt}. Prepaid ({S0['prepaid']}) and time-of-use ({S0['time_of_use']}) listings are counted separately and left out of the figures above because their prices aren't comparable.</p>
  {hist}
  <h2>How we build the index</h2>
  <p>On the first days of each month we download every residential plan listed on <a href="https://www.powertochoose.org/" rel="nofollow">Power to Choose</a>, the Public Utility Commission of Texas's official comparison site. For each plan we use the average prices at 500, 1,000 and 2,000 kWh from its Electricity Facts Label, which include energy charges, base fees, bill credits and delivery charges. We remove Spanish-language duplicates, prepaid plans and time-of-use plans, then compute medians, 10th percentiles and minimums for each delivery utility. Statewide figures cover the five main utilities. Full details are on our <a href="/methodology/">methodology page</a>.</p>
  <h2>Use this data</h2>
  <p>You're welcome to quote or chart these figures with a link to this page. Download the monthly figures as <a href="/data/texas-electricity-price-index.csv">CSV</a>.</p>
  <p class="hint" style="border-left:3px solid var(--meter);padding-left:.8rem">{e(cite)}</p>
  <h2>Frequently asked questions</h2>
  {''.join(f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q, a in faq)}
  <p class="hint">Plan listings change daily; prices here are a monthly snapshot for research, not offers. This page is for general information and isn't financial advice.</p>
  {ad(3, "display", False)}
</article>
<aside class="sidebar" aria-label="Related tools">
  <div class="sidebar-sticky">
    <div class="side-card"><span class="kicker">Free tool</span><strong>What will a plan really cost you?</strong><p>Enter any plan's EFL numbers and your usage.</p><a class="btn meter" href="/electricity-rates/texas/#texas-cities">Texas plan calculator</a></div>
    <div class="side-card side-links"><strong>Texas tools</strong><ul><li><a href="/esi-id-lookup/">ESI ID lookup</a></li><li><a href="/texas/tdu-delivery-charges/">TDU delivery charges</a></li><li><a href="/electricity-rates/texas/">Texas electricity rates</a></li></ul></div>
  </div>
</aside>
</div>
</main>
{footer}
</body>
</html>'''
    write(IDX_PATH, head(f"Texas Electricity Price Index ({MON}): What Plans Really Cost | kWhCompare",
                         f"Median Texas electricity plan prices at 500, 1,000 and 2,000 kWh by utility area, from all {W['plans']:,} Power to Choose plans. Updated monthly. {MON}: {W['median'][1]:.1f}¢ at 1,000 kWh.",
                         IDX_PATH, ld) + body)
    paths.append(IDX_PATH)

    # downloadable aggregates
    _o.makedirs("site/data", exist_ok=True)
    lines = ["month,utility_area,plans,median_500,median_1000,median_2000,p10_1000,lowest_1000,share_with_usage_credits_or_fees_pct,fixed_rate_share_pct"]
    for s in _snaps:
        for k, t in list(s["tdus"].items()) + [("all", s["statewide"])]:
            name = s["tdu_names"].get(k, "All five main utilities")
            lines.append(f"{s['month']},\"{name}\",{t['plans']},{t['median'][0]},{t['median'][1]},{t['median'][2]},{t['p10'][1]},{t['min'][1]},{t['min_usage_share']},{t['fixed_share']}")
    open("site/data/texas-electricity-price-index.csv", "w").write("\n".join(lines) + "\n")

    # links from the home page, the Texas page and the footer
    promo = (f'<a class="tcard" href="{IDX_PATH}"><span class="tcard-ico">{D.icon("scale")}</span><span><strong>Texas Electricity Price Index</strong>'
             f'<span>{MON}: median {W["median"][1]:.1f}¢ at 1,000 kWh across {W["plans"]:,} plans. Updated monthly.</span></span></a>')
    for pth in ("site/index.html", "site/electricity-rates/texas/index.html"):
        if _o.path.exists(pth):
            h = open(pth).read()
            if '<div class="tcard-grid">' in h:
                h = h.replace('<div class="tcard-grid">', '<div class="tcard-grid">' + promo, 1)
            else:
                h = h.replace('<section class="content" id="texas-cities">',
                              f'<section class="content"><div class="wrap"><div class="tcard-grid">{promo}</div></div></section>\n<section class="content" id="texas-cities">', 1)
            open(pth, "w").write(h)
    for f in _g.glob("site/**/*.html", recursive=True):
        h = open(f).read()
        if '<li><a href="/texas/tdu-delivery-charges/">TDU delivery charges</a></li></ul></div>' in h:
            h = h.replace('<li><a href="/texas/tdu-delivery-charges/">TDU delivery charges</a></li></ul></div>',
                          f'<li><a href="/texas/tdu-delivery-charges/">TDU delivery charges</a></li><li><a href="{IDX_PATH}">Texas price index</a></li></ul></div>', 1)
            open(f, "w").write(h)
    print("price index:", MON, W["plans"], "plans")
else:
    print("price index: no data yet (run scripts/texas_index.py)")
