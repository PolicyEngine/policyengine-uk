"""Income tax by hand, from the Acts, for the comparison."""
import itertools, math

# Taxable income limits and rates: ITA 2007 ss. 6-10 and the Scottish Rate Resolutions.
SCOT = {2022: [(0, .19), (2162, .20), (13118, .21), (31092, .41), (150000, .46)],
        2023: [(0, .19), (2162, .20), (13118, .21), (31092, .42), (125140, .47)],
        2024: [(0, .19), (2306, .20), (13991, .21), (31092, .42), (62430, .45), (125140, .48)],
        2025: [(0, .19), (2827, .20), (14921, .21), (31092, .42), (62430, .45), (125140, .48)],
        2026: [(0, .19), (3967, .20), (16956, .21), (31092, .42), (62430, .45), (125140, .48)]}
SCOT_HIGHER = 31092
DIV_NIL = {2022: 2000, 2023: 1000}


def uk(year):
    return [(0, .20), (37700, .40), (150000 if year < 2023 else 125140, .45)]


def band(scale, start, end):
    total = 0
    for i, (low, rate) in enumerate(scale):
        high = scale[i + 1][0] if i + 1 < len(scale) else math.inf
        total += rate * max(0, min(end, high) - max(start, low))
    return total


def dividend_rates(year):
    return [(0, .0875), (37700, .3375), (150000 if year < 2023 else 125140, .3935)] if year < 2026 else [(0, .1075), (37700, .3575), (125140, .3935)]


def allowance(ani):
    return max(0, math.ceil(round(12570 - max(0, ani - 100000) / 2, 6)))


def tax(i, year, nation, scot, moved=0, received=False):
    """i: earned (pay, pensions, benefits), rent, costs, savings, dividends. Returns tax, its parts and whether only basic rates apply."""
    main = scot if nation == "SCOTLAND" else uk(year)
    ani = i["earned"] + i["rent"] + i["savings"] + i["dividends"]
    pa = allowance(ani) - moved
    best = None
    non = i["earned"] + i["rent"]
    if year >= 2027:
        x = min(pa, i["earned"]); y = min(pa - x, i["rent"]); splits = []
        rest = pa - x - y
        s = min(rest, i["savings"]); splits = [(x + y, s, min(rest - s, i["dividends"]))]
        d = min(rest, i["dividends"]); splits.append((x + y, min(rest - d, i["savings"]), d))
    else:
        splits = []
        low, high = max(0, pa - i["savings"] - i["dividends"]), min(pa, non)
        points = {high, low, *(low + (high - low) * k / 24 for k in range(25))} if high > low else {high}
        for a in points:
            rest = max(0, pa - a)
            s = min(rest, i["savings"]); splits.append((a, s, min(rest - s, i["dividends"])))
            d = min(rest, i["dividends"]); splits.append((a, min(rest - d, i["savings"]), d))
    for a, s, d in splits:
        ns = max(0, non - a); sv = max(0, i["savings"] - s); dv = max(0, i["dividends"] - d)
        if year >= 2027:
            earned = max(0, i["earned"] - a)
            up = [(0, .24), (37700, .44), (125140, .49)]
            t = band(main, 0, earned) + band(main if nation == "SCOTLAND" else up, earned, ns)
            srate = up
        else:
            t = band(main, 0, ns); srate = uk(year)
        total = ns + sv + dv
        top = 150000 if year < 2023 else 125140
        psa = 0 if total > top else 500 if total > 37700 else 1000
        start = max(0, min(sv, 5000 - ns))
        nil = min(max(0, sv - start), psa)
        t += band(srate, ns + start + nil, ns + sv)
        dnil = min(dv, DIV_NIL.get(year, 500))
        t += band(dividend_rates(year), ns + sv + dnil, total)
        # ITTOIA 2005 s. 274A: the least of costs, profits and income above the allowances.
        taxable_ns = max(0, non - pa)
        relief = (.24 if year >= 2027 else .20) * min(i["costs"], i["rent"], taxable_ns)
        basic = ns <= (SCOT_HIGHER if nation == "SCOTLAND" else 37700) and total <= 37700
        after = max(0, t - relief)
        got = min(after, .2 * 1260) if received else 0
        r = (after - got, basic, ns, got, pa)
        if best is None or r[0] < best[0] - 1e-9 or (abs(r[0] - best[0]) <= 1e-9 and basic and not best[1]):
            best = r
    return best


def pta(year, old, total, left):
    """HM Treasury's explainer, 2027-28: £94 less a third of income above £13,036.40."""
    if year != 2027 or not old:
        return 0
    return min(max(0, 94 - max(0, total - 13036.40) / 3), max(0, left))


def couple(incomes, olds, married, year, nation, scot):
    """The least joint tax over the Marriage Allowance elections open to them: s. 55B and s. 55C."""
    plain = [tax(i, year, nation, scot) for i in incomes]
    def finish(rs):
        return [r[0] - pta(year, o, sum(i[k] for k in ("earned", "rent", "savings", "dividends")), r[0]) for r, o, i in zip(rs, olds, incomes)]
    choices = [(finish(plain), None, plain)]
    if married and len(incomes) == 2:
        for giver in (0, 1):
            rs = [tax(i, year, nation, scot, moved=1260 if k == giver else 0, received=k != giver) for k, i in enumerate(incomes)]
            if plain[giver][4] >= 1260 and rs[0][1] and rs[1][1]:
                choices.append((finish(rs), giver, rs))
    return min(choices, key=lambda c: round(sum(c[0]), 2))


def on_counted(counted, incomes, olds, year, nation, scot, giver, taxes):
    """Tax on counted income alone, with the reliefs they have."""
    main = scot if nation == "SCOTLAND" else uk(year)
    total = 0
    for k, (c, i, old) in enumerate(zip(counted, incomes, olds)):
        whole = sum(i[x] for x in ("earned", "rent", "savings", "dividends"))
        pa = allowance(whole) - (1260 if giver == k else 0)
        t = band(main, 0, max(0, c - pa))
        t -= min(t, .2 * 1260) if giver is not None and giver != k else 0
        t -= pta(year, old, whole, t)
        total += min(t, taxes[k])
    return total


def child_charge(benefit, incomes, year):
    """ITEPA 2003 s. 681C: 1% of Child Benefit for each £200 above £60,000 (each £100 above £50,000 before 2024-25)."""
    top = max(incomes)
    start, step = (60000, 200) if year >= 2024 else (50000, 100)
    percent = min(100, math.floor(round(max(0, top - start) / step, 9)))
    return math.floor(round(percent * math.floor(benefit) / 100, 6))
