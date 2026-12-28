"""Throwaway: the payment of FA 2004 s. 193A for one person, straight from the Acts. Pure Python."""

PA, BL, HL = 12_570.0, 37_700.0, 125_140.0
INF = float("inf")
DIV = {2024: (0.0875, 0.3375, 0.3935), 2025: (0.0875, 0.3375, 0.3935)}
DIV_LATER = (0.1075, 0.3575, 0.3935)
SCOT = {
    2024: [(0, 0.19), (2_306, 0.20), (13_991, 0.21), (31_092, 0.42), (62_430, 0.45), (125_140, 0.48)],
    2025: [(0, 0.19), (2_827, 0.20), (14_921, 0.21), (31_092, 0.42), (62_430, 0.45), (125_140, 0.48)],
    2026: [(0, 0.19), (3_967, 0.20), (16_956, 0.21), (31_092, 0.42), (62_430, 0.45), (125_140, 0.48)],
}


def slices(low, high, bands):
    """Tax on income from low to high; bands are (from, rate)."""
    out = 0.0
    for i, (start, rate) in enumerate(bands):
        end = bands[i + 1][0] if i + 1 < len(bands) else INF
        out += rate * max(0.0, min(high, end) - max(low, start))
    return out


class Rules:
    def __init__(self, year, nation, scot=None):
        self.year, self.nation = year, nation
        self.scottish = nation == "SCOTLAND"
        self.scot = scot or SCOT.get(year)
        up = 0.04 if year >= 2027 else 0.0
        self.sav = (0.20 + up, 0.40 + up, 0.45 + up)
        self.div = DIV.get(year, DIV_LATER)

    def scot_bands(self, ext):
        # s. 192(4A), ITA 2007 s. 414: the basic limit and those above it.
        return [(t + (ext if i >= 2 else 0), r) for i, (t, r) in enumerate(self.scot)]


def step5(rules, n, p, s, d, ext):
    """Tax at Step 5 on taxable other income n, property p (2027-28 on),
    savings s and dividends d. Also: is any at the higher rate named in
    s. 192(4)/(4A); could a Marriage Allowance election stand."""
    uk = lambda rates: [(0, rates[0]), (BL + ext, rates[1]), (HL + ext, rates[2])]
    total = n + p + s + d
    if rules.scottish:
        bands = rules.scot_bands(ext)
        tax = slices(0, n + p, bands)
        higher = n + p > bands[2][0] + 0.005
        too_high = n + p > bands[3][0] + 0.005
    else:
        tax = slices(0, n, uk((0.20, 0.40, 0.45))) + slices(n, n + p, uk(rules.sav))
        higher = n > BL + ext + 0.005
        too_high = n + p > BL + ext + 0.005
    low = n + p
    # s. 12 starting rate: savings in the first £5,000. s. 12B allowance.
    start = min(s, max(0.0, 5_000 - low))
    allowance = 0 if total > HL + ext + 0.005 else 500 if total > BL + ext + 0.005 else 1_000
    nil = min(s - start, allowance)
    tax += slices(low + start + nil, low + s, uk(rules.sav))
    if s > start + nil and low + s > BL + ext + 0.005:
        too_high = True
    low += s
    tax += slices(low + min(d, 500), low + d, uk(rules.div))
    if d > 0 and total > BL + ext + 0.005:
        too_high = True  # s. 55C(1)(ca)
    return tax, higher, not too_high


def ways(rules, f, a, exts):
    """Every corner at which allowance a can be split over the kinds of income
    (s. 25(2)); from 2027-28 other income comes first (s. 25(3A))."""
    n, p, s, d = f["n"], f["p"], f["s"], f["d"]
    total = n + p + s + d
    a = min(a, total)
    if rules.year >= 2027 or not (s or d):
        x = min(a, n)
        rest = a - x
        if not (s or d) or rest <= 0:
            return [(n - x, p - rest, s, d)]
        n0, fixed = n - x, True
    else:
        n0, rest, fixed = n, a, False
    # Kinds that may take allowance: first (n or p), s, d.
    first = p if fixed else n
    base = 0 if fixed else p
    t = total - a
    k = {0.0, 5_000.0}
    for e in exts:
        k |= {BL + e, HL + e}
        if rules.scottish:
            k |= {b[0] for b in rules.scot_bands(e)}
    lefts = lambda x, spare: [x, 0.0, *(x - v for v in spare)]
    xs = {0.0, s, s - 500, s - 1_000, s - 5_000, s - 5_500, s - 6_000, rest, rest - d, rest - first, rest - first - d}
    xd = {0.0, d, d - 500, rest, rest - s, rest - first, rest - first - s, *(d - (t - v) for v in k), *(d - 500 - (t - v) for v in k)}
    line = {rest - first - base + v for v in k}  # x_s + x_d that leaves v of the first kind
    xs |= line | {v - y for v in line for y in (d, d - 500)}
    pairs = {(u, v) for u in xs for v in xd} | {(u, v - u) for u in xs for v in line} | {(v - w, w) for w in xd for v in line}
    out = set()
    for u, v in pairs:
        u, v = min(max(u, 0.0), s), min(max(v, 0.0), d)
        w = rest - u - v
        if -1e-9 <= w <= first + 1e-9:
            w = min(max(w, 0.0), first)
            out.add((n0, first - w, s - u, d - v) if fixed else (n - w, p, s - u, d - v))
    return out


def best(rules, f, a, gift, ras, extra=0.0, keep=False):
    """Least Step 5 tax over the splits, with the limits raised by gifts and,
    where s. 192(4) lets them, by relief at source."""
    found = None
    for w in ways(rules, f, a, {gift, gift + ras, gift + ras + extra}):
        higher = step5(rules, *w, gift)[1]
        ext = gift + (ras + extra if higher else 0.0)
        tax, _, elect = step5(rules, *w, ext)
        if found is None or tax < found[0] - 1e-7:
            found = (tax, ext, elect, sum(w))
    return found


def allowance(ani):
    return max(0.0, PA - max(0.0, ani - 100_000) / 2)


def liability(rules, f, net_pay, gave, investment=True, assumed=0.0, extra=0.0):
    income = f["n"] + f["p"] + f["s"] + f["d"]
    ani = income - net_pay - f["gift"] - f["ras"] - assumed
    after = {**f, "n": f["n"] - net_pay}
    if after["n"] < 0:
        raise ValueError("net pay above other income")
    a = max(0.0, allowance(ani) - gave)
    tax, ext, clean, taxable = best(rules, after, a, f["gift"], f["ras"], extra)
    credits = f["other"] + (f["cit"] if investment else 0.0) + (0.2 * f["received"] if clean else 0.0)
    tax = max(0.0, tax - credits)
    if f["excess"]:
        main = rules.scot_bands(ext) if rules.scottish else [(0, 0.2), (BL + ext, 0.4), (HL + ext, 0.45)]
        if rules.scottish:
            main = [(0, 0.2)] + main[2:]
        tax += slices(taxable, taxable + f["excess"], main)
    if f["benefit"] and ani > 60_000 and ani > f["partner_ani"]:
        percent = min(100, int((ani - 60_000) / 200 + 1e-6))
        tax += int(percent * int(f["benefit"] + 1e-3) / 100 + 1e-6)
    return tax, clean


def law(year, nation, scot=None, detail=False, **facts):
    f = dict(n=0.0, p=0.0, s=0.0, d=0.0, c=0.0, ras=0.0, gift=0.0, cit=0.0, other=0.0, gave=0.0, received=0.0, excess=0.0, benefit=0.0, partner_ani=0.0)
    f.update(facts)
    rules, c = Rules(year, nation, scot), f["c"]
    if c <= 0:
        return 0.0
    gave = f["gave"]
    if gave and not liability(rules, f, 0.0, gave)[1]:
        gave = 0.0  # s. 55C(1)(c): no election without the relief
    saved = [
        liability(rules, f, 0.0, gave, i)[0] - liability(rules, f, c, f["gave"], i)[0]
        for i in (True, False)
    ]
    hypothetical = 0.2 * c
    if nation not in ("SCOTLAND", "WALES"):  # Step 3 names s. 192(4) alone
        hypothetical += max(0.0, liability(rules, f, 0.0, gave, assumed=c)[0] - liability(rules, f, 0.0, gave, assumed=c, extra=c)[0])
    pay = max(0.0, hypothetical - max(saved))
    return (pay, saved, hypothetical) if detail else pay
