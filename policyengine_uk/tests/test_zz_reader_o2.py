import pytest
from policyengine_uk import Simulation, CountryTaxBenefitSystem

Y = 2025
P = "low_earners_pension_payment"
C = "employee_pension_contributions"


def w(wages, paid, **k):
    return {"employment_income": wages, C: paid, **k}


def sim(people, regions):
    return Simulation(
        situation={
            "people": {
                f"p{i}": {"age": {Y: p.get("age", 40)}, **{k: {Y: v} for k, v in p.items() if k != "age"}}
                for i, p in enumerate(people)
            },
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(len(people))},
            "households": {
                f"h{i}": {"members": [f"p{i}"], "region": {Y: r}} for i, r in enumerate(regions)
            },
        }
    )


def pay(s):
    if P not in s.tax_benefit_system.variables:
        return [0.0] * 50
    return list(s.calculate(P, Y))


CASES = [
    ("Wales 60000/50000", "WALES", w(60_000, 50_000)),
    ("50270/37700", "LONDON", w(50_270, 37_700)),
    ("13170/600", "LONDON", w(13_170, 600)),
    ("13000/600", "LONDON", w(13_000, 600)),
    ("12000/600", "LONDON", w(12_000, 600)),
    ("600/600 only", "LONDON", w(600, 600)),
    ("600/600 SE30000", "LONDON", w(600, 600, self_employment_income=30_000)),
    ("5000/5000 pension40000", "LONDON", w(5_000, 5_000, private_pension_income=40_000)),
    ("5000/5000 pension40000 WALES", "WALES", w(5_000, 5_000, private_pension_income=40_000)),
    ("5000/5000 pension40000 SCOT", "SCOTLAND", w(5_000, 5_000, private_pension_income=40_000)),
    ("8000/8000 age68 pension20000", "LONDON", w(8_000, 8_000, age=68, private_pension_income=20_000)),
    ("12570/12570 property30000", "LONDON", w(12_570, 12_570, property_income=30_000)),
    ("10000/10000 interest60000", "LONDON", w(10_000, 10_000, savings_interest_income=60_000)),
    ("5000/6000 SE30000", "LONDON", w(5_000, 6_000, self_employment_income=30_000)),
    ("0/3000 SE30000", "LONDON", w(0, 3_000, self_employment_income=30_000)),
    ("60000/60000", "LONDON", w(60_000, 60_000)),
    ("60000/60000 div45000", "LONDON", w(60_000, 60_000, dividend_income=45_000)),
    ("12000/600 loss", "LONDON", w(12_000, 600, trading_loss=20_000)),
]


def test_entries():
    regions = [c[1] for c in CASES]
    people = [c[2] for c in CASES]
    a = sim(people, regions)
    ani = [float(x) for x in a.calculate("adjusted_net_income", Y)]
    b = sim(people + [w(20_000, 0, adjusted_net_income=20_000)], regions + ["LONDON"])
    own = sim([{**p, "adjusted_net_income": x} for p, x in zip(people, ani)], regions)
    zero = sim([{**p, "adjusted_net_income": 0} for p in people] + [w(20_000, 0, adjusted_net_income=20_000)], regions + ["LONDON"])
    rows = ["case | ANI | pay none | pay other | pay own | pay own0 | tax none | tax other | hni none | hni other"]
    col = [pay(a), pay(b), pay(own), pay(zero)]
    col += [list(s.calculate("income_tax", Y)) for s in (a, b)]
    col += [list(s.calculate("household_net_income", Y)) for s in (a, b)]
    for i, c in enumerate(CASES):
        rows.append(f"{c[0]} | {ani[i]:.0f} | " + " | ".join(f"{float(x[i]):.2f}" for x in col))
    pytest.fail("\n" + "\n".join(rows))


FAMS = [
    ("LONDON", [w(30_000, 600)]),
    ("WALES", [w(60_000, 50_000)]),
    ("LONDON", [w(13_170, 600)]),
    ("LONDON", [w(5_000, 5_000, private_pension_income=40_000)]),
    ("SCOTLAND", [w(40_000, 3_000)]),
    ("LONDON", [w(13_000, 600)]),
    ("LONDON", [w(0, 3_000, self_employment_income=30_000)]),
    ("LONDON", [w(8_000, 8_000, age=68, private_pension_income=20_000)]),
    ("LONDON", [w(12_570, 12_570, property_income=30_000)]),
    ("LONDON", [w(60_000, 60_000, dividend_income=45_000)]),
    ("SCOTLAND", [w(13_000, 600)]),
    ("LONDON", [w(9_000, 0), w(30_000, 2_000)]),
    ("LONDON", [w(9_000, 500), w(13_800, 600)]),
    ("LONDON", [w(65_000, 60_000), {"age": 5}]),
    ("NORTHERN_IRELAND", [w(52_000, 48_000, personal_pension_contributions=3_000)]),
    ("LONDON", [w(35_001, 25_001, age=70)]),
    ("LONDON", [w(20_000, 5_000, savings_interest_income=9_000, gift_aid=800)]),
]
B = ("LONDON", [w(35_000, 2_000, personal_pension_contributions=500, savings_interest_income=2_000, dividend_income=3_000), {"age": 7}])


def fsim(entry=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (r, fam) in enumerate(FAMS + [B]):
        m = [f"p{i}_{j}" for j in range(len(fam))]
        for n, p in zip(m, fam):
            s["people"][n] = {k: {Y: v} for k, v in {"age": 40, **p}.items()}
        s["benunits"][f"b{i}"] = {"members": m}
        s["households"][f"h{i}"] = {"members": m, "region": {Y: r}}
    if entry:
        n, group, x = entry
        i = len(FAMS)
        s[group][{"people": f"p{i}_0", "benunits": f"b{i}", "households": f"h{i}"}[group]][n] = {Y: x}
    return Simulation(situation=s)


@pytest.mark.parametrize("chunk", range(16))
def test_sweep(chunk):
    base = fsim()
    law = [float(q) for q in base.calculate(P, Y)]
    names = []
    for n, v in sorted(base.tax_benefit_system.variables.items()):
        if n in (P, "age", "region") or v.definition_period != "year" or v.is_input_variable():
            continue
        if v.value_type not in (float, bool, int):
            continue
        x = base.get_array(n, Y)
        if x is None:
            continue
        g = {"person": "people", "benunit": "benunits", "household": "households"}.get(v.entity.key)
        if g:
            names.append((n, g, x[-2 if g == "people" else -1].item()))
    out = [f"{len(names)} variables; law {law}"] if chunk == 0 else []
    for e in names[chunk::16]:
        try:
            r = [float(q) for q in fsim(e).calculate(P, Y)]
        except Exception as z:
            out.append(f"{e}: {type(z).__name__} {str(z)[:80]}")
            continue
        far = {i: (round(q, 2), round(l, 2)) for i, (q, l) in enumerate(zip(r[:-2], law)) if abs(q - l) > l + 0.05}
        if far:
            out.append(f"FURTHER {e[0]}={e[2]}: {far}")
    pytest.fail("\n" + "\n".join(out), pytrace=False)
