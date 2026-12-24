import pytest
from policyengine_uk import Simulation

Y = 2026
LON = dict(country="ENGLAND", region="LONDON", brma="INNER_SOUTH_EAST_LONDON")
BEL = dict(country="NORTHERN_IRELAND", region="NORTHERN_IRELAND", brma="BELFAST")
SCO = dict(country="SCOTLAND", region="SCOTLAND", brma="GREATER_GLASGOW")
F = "has_qualifying_site_or_mooring_liability"
L = "is_liable_for_household_rent"
D = "benunit_is_rent_liable"
V = [
    "uc_eligible_rent", "uc_non_dep_deductions", "uc_housing_costs_element", "universal_credit",
    "housing_benefit_eligible", "housing_benefit_non_dep_deductions", "housing_benefit",
]


def sim(people, units, home, year=Y, others=(), reform=None):
    def d(e):
        return {n: {k: v if k == "members" else {year: v} for k, v in x.items()} for n, x in e.items()}
    homes = {"home": dict(tenure_type="OWNED_OUTRIGHT", accommodation_type="MOBILE", members=[p for p in people if p not in others], **home)}
    if others:
        homes["other"] = dict(members=list(others), tenure_type="RENT_FROM_COUNCIL", rent=5200, **LON)
    return Simulation(situation=dict(people=d(people), benunits=d(units), households=d(homes)))


def fam(members, uc=False, hb=False, **k):
    return dict(members=members, would_claim_uc=uc, would_claim_housing_benefit=hb, **k)


ROWS = []


def add(name, s, year=Y, extra=()):
    out = []
    for v in list(V) + list(extra):
        x = s.calculate(v, year)
        out.append(",".join(f"{float(i):.2f}".rstrip("0").rstrip(".") for i in x))
    ROWS.append(f"{name}: " + " | ".join(out))


def test_table():
    H = dict(is_household_head=True)
    N = dict(is_household_head=False)
    for rent in (None, 0, 5200):
        for age, k in ((42, "uc"), (72, "hb")):
            r = {} if rent is None else {"rent": rent}
            s = sim({"a": dict(age=age, state_pension=0, **{L: False})}, {"a": fam(["a"], **{k: True, F: True, D: True, "benunit_rent": 5200})}, {**LON, **r})
            add(f"P1a rent={rent} age={age}", s)
    for rent in (None, 5200):
        for age, k in ((42, "uc"), (72, "hb")):
            for ten in (None, True, False):
                t = {} if ten is None else {L: ten}
                r = {} if rent is None else {"rent": rent}
                u = {k: True, F: True, D: True, "benunit_rent": 5200}
                s = sim({"a": dict(age=age, state_pension=0, **H, **t), "b": dict(age=age, state_pension=0, **N, **t)}, {"a": fam(["a"], **u), "b": fam(["b"], **u)}, {**LON, **r})
                add(f"P1b rent={rent} age={age} ten={ten}", s)
    # second family shares bill but does not claim; mixed ages
    for a1, a2, c1, c2 in ((42, 42, "uc", None), (42, 42, None, "uc"), (72, 42, "hb", None), (72, 42, "hb", "uc"), (42, 72, "uc", "hb")):
        for place, nm in ((LON, "LON"), (BEL, "BEL")):
            u1 = {F: True, "benunit_rent": 5200}; u2 = dict(u1)
            if c1: u1[c1] = True
            if c2: u2[c2] = True
            s = sim({"a": dict(age=a1, state_pension=0, **H), "b": dict(age=a2, state_pension=0, **N)}, {"a": fam(["a"], **u1), "b": fam(["b"], **u2)}, {**place, "rent": 5200})
            add(f"share {nm} {a1}/{a2} {c1}/{c2}", s)
    # both flagged with only household rent supplied, no benunit_rent
    for k, age in (("uc", 42), ("hb", 72)):
        u = {k: True, F: True}
        s = sim({"a": dict(age=age, state_pension=0, **H), "b": dict(age=age, state_pension=0, **N)}, {"a": fam(["a"], **u), "b": fam(["b"], **u)}, {**LON, "rent": 5200})
        add(f"only rent, both flagged {k}", s)
        u = {k: True, F: True, D: True}
        s = sim({"a": dict(age=age, state_pension=0, **H), "b": dict(age=age, state_pension=0, **N)}, {"a": fam(["a"], **u), "b": fam(["b"], **u)}, {**LON, "rent": 5200})
        add(f"only rent, both flagged+declared {k}", s)
    # shares that sum exactly; thirds; three families; negative
    for k, age in (("uc", 42), ("hb", 72)):
        for am, rent in (((5200.37 / 3,) * 3, 5200.37), ((5200.37,) * 3, 5200.37), ((5200, -5200, 0), 5200), ((5200, 5200, 0), 5200), ((0, 5200, 5200), 5200), ((0.01, 5200, 5200), 5200)):
            p = {n: dict(age=age, state_pension=0, is_household_head=n == "a") for n in "abc"}
            un = {n: fam([n], **{k: True, F: True, "benunit_rent": x}) for n, x in zip("abc", am)}
            add(f"three {k} {[round(x, 2) for x in am]} of {rent}", sim(p, un, {**LON, "rent": rent}))
    # a flagged owner beside a true lodger, and with a renter in another household
    s = sim({"a": dict(age=42, **H), "b": dict(age=42, rent_paid_as_lodger=3000, **N), "c": dict(age=42, **{L: True})}, {"a": fam(["a"], uc=True, **{F: True}), "b": fam(["b"], uc=True), "c": fam(["c"], uc=True)}, {**LON, "rent": 5200}, others=("c",))
    add("owner + lodger, other renter liable", s)
    s = sim({"a": dict(age=42, **H, **{L: False}), "b": dict(age=30, **N, **{L: False}), "c": dict(age=42, **{L: False})}, {"a": fam(["a"], uc=True, **{F: True}), "b": fam(["b"]), "c": fam(["c"], uc=True)}, {**LON, "rent": 5200}, others=("c",))
    add("owner + friend, council renter L false", s)
    for yr in (2023, 2025, 2027):
        for place, nm in ((LON, "LON"), (BEL, "BEL"), (SCO, "SCO")):
            s = sim({"a": dict(age=42, **H, **{L: False}), "b": dict(age=30, **N, **{L: False})}, {"a": fam(["a"], uc=True, **{F: True}), "b": fam(["b"])}, {**place, "rent": 5200}, year=yr)
            add(f"{yr} {nm} owner+friend", s, yr)
    # severe disability premium for a pensioner owner, tenancy omitted and false
    for ten in (None, False):
        t = {} if ten is None else {L: ten}
        s = sim({"a": dict(age=72, state_pension=9000, private_pension_income=6000, attendance_allowance=5000, **H, **t), "b": dict(age=30, **N, **t)}, {"a": fam(["a"], hb=True, **{F: True}), "b": fam(["b"])}, {**LON, "rent": 5200})
        add(f"SDP ten={ten}", s, extra=("severe_disability_premium", "housing_benefit_applicable_amount", "council_tax_benefit"))
    # An owner family in which only the adult child is recorded as liable
    s = sim({"a": dict(age=42, **H, **{L: False}), "k": dict(age=17, current_education="UPPER_SECONDARY", **N, **{L: True})}, {"a": fam(["a", "k"], uc=True, **{F: True})}, {**LON, "rent": 5200})
    add("owner L false, 17yo L true", s)
    pytest.fail("\n".join([" | ".join(V)] + ROWS), pytrace=False)
