"""Throwaway: s. 193A worked out by hand for drawn single people in 2025-26."""
import math
import numpy as np
import pytest
from policyengine_uk import Simulation

Y = 2025
NATIONS = ["LONDON", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]


def bands(x, limits, rates):
    tax, low = 0.0, 0.0
    for top, rate in zip(list(limits) + [math.inf], rates):
        tax += rate * max(0.0, min(x, top) - low)
        low = max(low, top)
    return tax


def allowance(ani):
    return max(0, math.ceil(12570 - max(0.0, ani - 100000) * 0.5))


def tax(earned, div, ani, ext, scot, excess, pa=None):
    """Income tax plus the annual allowance charge; earned is after net pay."""
    pa = allowance(ani) if pa is None else pa
    e = max(0.0, earned - pa)
    d = max(0.0, div - max(0.0, pa - earned))
    uk = [37700 + ext, 125140 + ext]
    if scot:
        lim = [2827, 14921, 31092, 62430, 125140]
        t = bands(e, lim, [0.19, 0.2, 0.21, 0.42, 0.45, 0.48])
        charge_rates, charge_lim = [0.2, 0.2, 0.21, 0.42, 0.45, 0.48], lim
    else:
        t = bands(e, uk, [0.2, 0.4, 0.45])
        charge_rates, charge_lim = [0.2, 0.4, 0.45], uk
    nil = min(500, d)
    t += bands(e + d, uk, [0.0875, 0.3375, 0.3935]) - bands(
        e + nil, uk, [0.0875, 0.3375, 0.3935]
    )
    r = e + d
    c = bands(r + excess, charge_lim, charge_rates) - bands(r, charge_lim, charge_rates)
    return t + c, e


def law(w, c, p, div, region, excess, cb, assume_ras_in_ani):
    scot = region == "SCOTLAND"
    total = w + div

    def liability(net):
        ani = total - net - p
        _, e = tax(w - net, div, ani, 0, scot, 0)
        ext = p if (not scot and e > 37700) else 0
        t, _ = tax(w - net, div, ani, ext, scot, excess)
        pct = min(100, max(0, math.floor((ani - 60000) / 200))) / 100
        return t + math.floor(pct * math.floor(cb))

    saved = max(0, liability(0) - liability(c))
    hyp = 0.2 * c
    if region in ("LONDON", "NORTHERN_IRELAND"):
        pa = allowance(total - p - (c if assume_ras_in_ani else 0))
        _, e = tax(w, div, 0, 0, scot, 0, pa)
        if e > 37700:
            _, e0 = tax(w, div, 0, 0, scot, 0, allowance(total - p))
            ext = p if e0 > 37700 else 0
            hyp += (
                tax(w, div, 0, ext, scot, excess, pa)[0]
                - tax(w, div, 0, ext + c, scot, excess, pa)[0]
            )
    return max(0, hyp - saved)


def run(people, region):
    """Each person alone, or with two children where they have kids."""
    ppl, bus = {}, {}
    for i, x in enumerate(people):
        a = f"a{i}"
        ppl[a] = {
            "age": {Y: 45},
            "employment_income": {Y: x["w"]},
            "employee_pension_contributions": {Y: x["c"]},
            "personal_pension_contributions": {Y: x["p"]},
            "dividend_income": {Y: x["d"]},
            "unused_pension_annual_allowance": {Y: x["u"]},
        }
        bus[f"b{i}"] = {"members": [a]}
        for k in range(x["kids"]):
            ppl[f"k{i}_{k}"] = {"age": {Y: 5 + k}}
            bus[f"b{i}"]["members"].append(f"k{i}_{k}")
    sim = Simulation(
        situation={
            "people": ppl,
            "benunits": bus,
            "households": {
                f"h{i}": {"members": b["members"], "region": {Y: region}}
                for i, b in enumerate(bus.values())
            },
        }
    )
    adult = np.array([n.startswith("a") for n in ppl])
    get = lambda v: np.asarray(sim.calculate(v, Y), dtype=float)
    return (
        get("low_earners_pension_payment")[adult],
        get("pension_annual_allowance_chargeable_amount")[adult],
        get("child_benefit"),
    )


def person(w, c, p=0, d=0, u=0, kids=0):
    return dict(w=w, c=c, p=p, d=d, u=u, kids=kids)


def table(people, region):
    pay, excess, cb = run(people, region)
    rows = []
    for x, m, e, b in zip(people, pay, excess, cb):
        args = (x["w"], x["c"], x["p"], x["d"], region, float(e), float(b))
        rows.append((x, m, law(*args, False), law(*args, True), e, b))
    return rows


def test_a_named_homes():
    people = [
        person(110000, 100000, 10000),
        person(110000, 100000),
        person(110000, 100000, u=60000),
        person(110000, 105000, u=60000),
        person(110000, 110000, u=60000),
        person(110000, 110000),
        person(105000, 105000, u=60000),
        person(104000, 100000, u=60000),
        person(104000, 100000),
        person(115000, 115000, u=60000),
        person(120000, 120000, u=60000),
        person(125000, 125000, u=80000),
        person(130000, 130000, u=80000),
        person(60000, 60000, d=50000),
        person(60000, 60000, d=45000),
        person(60000, 60000, d=80000),
        person(60000, 55000, d=60000),
        person(100000, 100000, u=60000),
        person(100000, 100000),
        person(80000, 75000, u=60000),
        person(80000, 75000),
        person(60000, 50000),
        person(50271, 50271),
        person(65000, 60000, kids=2),
        person(12000, 600),
        person(13000, 600),
    ]
    out = ["wage/net pay/RAS/dividends/unused/kids | model | hand, PA cut | hand, PA whole | AA excess"]
    for x, m, b, a, e, cb in table(people, "LONDON"):
        flag = " FURTHER THAN MAIN" if abs(m - a) > a + 0.05 else ""
        out.append(
            f"{x['w']}/{x['c']}/{x['p']}/{x['d']}/{x['u']}/{x['kids']} | {m:.2f} | {b:.2f} | {a:.2f} | {e:.0f}{flag}"
        )
    pytest.fail("\n".join(out))


@pytest.mark.parametrize("region", NATIONS)
def test_b_drawn(region):
    rng = np.random.default_rng(NATIONS.index(region) + 77)
    people = []
    for i in range(500):
        w = int(rng.choice([rng.integers(0, 16000), rng.integers(0, 60000), rng.integers(50000, 160000)]))
        share = rng.choice([0.05, 0.1, 0.5, 0.9, 1.0])
        p = 0 if region == "SCOTLAND" else int(rng.choice([0, 0, 0, rng.integers(0, 12000)]))
        c = int(w * share)
        c, p = (c, min(p, w - c))
        people.append(
            person(w, c, p, int(rng.choice([0, 0, 400, rng.integers(0, 90000)])),
                   int(rng.choice([0, 80000])), int(rng.choice([0, 0, 2])))
        )
    rows = table(people, region)
    pay = np.array([r[1] for r in rows]); cut = np.array([r[2] for r in rows]); whole = np.array([r[3] for r in rows])
    off = np.abs(pay - cut) > 0.06
    far = np.abs(pay - whole) > whole + 0.06
    out = [f"{region}: {len(rows)} drawn, paid {int((pay > 0.01).sum())}, sum model {pay.sum():.2f}, hand cut {cut.sum():.2f}, hand whole {whole.sum():.2f}; "
           f"differ from hand (PA cut) {int(off.sum())}; differ from hand (PA whole) {int((np.abs(pay - whole) > 0.06).sum())}; further from it than zero is {int(far.sum())}"]
    for i in list(np.flatnonzero(off))[:7] + list(np.flatnonzero(far & ~off))[:4]:
        x, m, b, a, e, cb = rows[i]
        out.append(f"{'cut' if off[i] else 'far'} {x['w']}/{x['c']}/{x['p']}/{x['d']}/{x['u']}/{x['kids']} model {m:.2f} cut {b:.2f} whole {a:.2f} excess {e:.0f}")
    pytest.fail("\n".join(out))
