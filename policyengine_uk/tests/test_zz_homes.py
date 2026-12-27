"""Throwaway: made-up homes on main and with the change. Not for merging."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
V = ["maintenance_loan_household_income", "maintenance_loan", "travel_grant", "parents_learning_allowance", "childcare_grant"]
ARR, INC = "maintenance_loan_living_arrangement", "maintenance_loan_household_income"
SP = "maintenance_loan_sponsor_income"
AT, AW = {ARR: "LIVING_WITH_PARENTS"}, {ARR: "AWAY_OUTSIDE_LONDON"}
LE, HE = dict(maintenance_loan_eligible=True), dict(in_HE=True)
PLACE = dict(travel_grant_abroad_placement=True, travel_grant_eligible_expenses=3000)
CP, NO = dict(is_claimant_or_partner=True), dict(is_claimant_or_partner=False)
PA = dict(is_parent=True)


def P(age, pay=None, **x):
    return dict(age=age, **({} if pay is None else dict(employment_income=pay)), **x)


def dads(**x):
    return dict(f=P(48, 30000, **x), m=P(46, 20000, **x))


def gp(**x):
    return dict(g1=P(66, private_pension_income=9000, **x), g2=P(64, **x))


FULL = dict(in_HE=True, is_parent=True, childcare_grant_full_time_student=True)
KID = P(2, childcare_expenses=4000)
H = {}


def add(name, *units, tenure=None):
    H[name] = (units, tenure)


stu = lambda age=19, pay=None, e=HE, **x: dict(s=P(age, pay, **e, **x))
C1, T = "RENT_FROM_COUNCIL", dict
for t in (None, C1):
    for nm, dad, spay in (("father 60 20000, sister 32 10000, student 28", dict(f=P(60, 20000), m=P(58)), dict(sis=P(32, 10000, **PA), n=P(5))),
                          ("parents 48 46 50000, sister 24 no income, student 28", dads(), dict(sis=P(24, **PA), n=P(2)))):
        for pay in (None, 8000):
            add(f"{nm} pay {pay} {t}", dad | spay | stu(28, pay), tenure=t)
            add(f"same, sister apart {pay} {t}", dad | stu(28, pay), spay, tenure=t)
            add(f"same HOME {pay} {t}", dad | spay | stu(28, pay, **AT), tenure=t)
    for nm, par, spay in (("mother 48 20000, sister 24 5000, student 20", dict(m=P(48, 20000)), dict(sis=P(24, 5000, **PA), n=P(2))),
                          ("parents 50000, sister 24 5000, student 20", dads(), dict(sis=P(24, 5000, **PA), n=P(2)))):
        for pay in (None, 8000):
            add(f"{nm} pay {pay} {t}", par | spay | stu(20, pay), tenure=t)
            add(f"same, sister apart {pay} {t}", par | stu(20, pay), spay, tenure=t)
            add(f"same HOME {pay} {t}", par | spay | stu(20, pay, **AT), tenure=t)
old = lambda a={}, b={}: dict(f=P(62, 30000, **a), m=P(40, 20000, **b))
for pay in (None, 8000):
    add(f"parents 62 40 council one family pay {pay}", old() | stu(pay=pay), tenure=C1)
    add(f"same HOME {pay}", old() | stu(pay=pay, **AT), tenure=C1)
    add(f"same roles {pay}", old(CP, CP) | stu(pay=pay, **NO), tenure=C1)
w = lambda a={}, b={}: dict(m=P(57, 30000, **a), f=P(36, 20000, **b))
add("mother 57 stepfather 36 student 24 apart roles", w(CP, CP), stu(24, **CP))
add("same is_parent both", w(PA, PA), stu(24))
add("same one family", w() | stu(24))
for pay in (None, 8000):
    for t in (None, C1):
        add(f"LE 20 one family pay {pay} {t}", dads() | stu(20, pay, LE), tenure=t)


def test_homes(tmp_path):
    import zz_both

    zz_both.OUT = V
    jobs, names = [], []
    for name, (units, tenure) in H.items():
        people = {k: {a: {"2024": b} for a, b in v.items()} for u in units for k, v in u.items()}
        hh = dict(members=list(people), region={"2024": "NORTH_WEST"})
        if tenure:
            hh["tenure_type"] = {"2024": tenure}
        jobs.append(dict(year=2024, situation=dict(people=people, benunits={f"b{i}": dict(members=list(u)) for i, u in enumerate(units)}, households=dict(h=hh))))
        names.append((name, list(people).index("s")))
    # Homes in one simulation, with roles entered for some of them only.
    c = lambda i, r: {f"s{i}": P(30, **HE, **r), f"p{i}": P(32, 45000, **r)}
    for name, r2 in (("roles for one couple only", {}), ("roles for both", CP)):
        u = [c(1, CP), c(2, r2)]
        jobs.append(dict(year=2024, situation=dict(people={k: {a: {"2024": b} for a, b in v.items()} for x in u for k, v in x.items()},
            benunits={f"b{i}": dict(members=list(x)) for i, x in enumerate(u)}, households={f"h{i}": dict(members=list(x), region={"2024": "NORTH_WEST"}) for i, x in enumerate(u)})))
        names.append((name, 2))
    before, after = zz_both.both(jobs, tmp_path)
    show = lambda o, i: "/".join(f"{o[v][i]:.0f}" for v in V)
    text = [f"{n}: {show(a, i)} > {show(b, i)}" for (n, i), a, b in zip(names, before, after)]
    packed = [""]
    for item in text:
        if len(packed[-1]) + len(item) > 370:
            packed.append("")
        packed[-1] += item + " # "
    raise AssertionError("\nincome/loan/travel/PLA/CCG main > new\n" + "\n".join(packed))
