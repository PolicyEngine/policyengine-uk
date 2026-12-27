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
F, SI = dict(f=P(60, 20000), m=P(58)), lambda pay, age, **x: dict(sis=P(age, pay, **PA, **x), n=P(3, **x))
add("28 one family", F | SI(10000, 32) | stu(28))
add("28 sister apart", F | stu(28), SI(10000, 32))
add("28 roles", dict(f=P(60, 20000, **CP), m=P(58, **CP)) | SI(10000, 32, **NO) | stu(28, **NO))
add("20 one family", dads() | SI(5000, 24) | stu(20, 8000))
add("20 sister apart", dads() | stu(20, 8000), SI(5000, 24))
add("20 roles", dads(**CP) | SI(5000, 24, **NO) | stu(20, 8000, **NO))
add("20 sister no income one family", dads() | SI(None, 24) | stu(20, 8000))
add("20 sister no income apart", dads() | stu(20, 8000), SI(None, 24))
b = lambda e: dads() | dict(b=P(21, 6000, **e)) | stu(20, None, e)
add("brother and student LE HOME", b(LE | AT))
add("brother and student in_HE", b(HE))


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
