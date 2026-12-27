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


old = lambda a={}, b={}, **x: dict(f=P(62, 30000, **a), m=P(40, 20000, **b))
stu = lambda age=19, pay=None, e=HE, **x: dict(s=P(age, pay, **e, **x))
for pay in (None, 8000):
    add(f"A parents 62 40 one family pay {pay}", old() | stu(pay=pay))
    add(f"A same HOME pay {pay}", old() | stu(pay=pay, **AT))
    add(f"A same roles pay {pay}", old(CP, CP) | stu(pay=pay, **NO))
    add(f"A same is_parent both pay {pay}", old(PA, PA) | stu(pay=pay))
    add(f"A two families pay {pay}", old(), stu(pay=pay))
    add(f"A two families council pay {pay}", old(), stu(pay=pay), tenure="RENT_FROM_COUNCIL")
add("A 60 40 one family pay 8000", dict(f=P(60, 30000), m=P(40, 20000)) | stu(pay=8000))
add("A 59 40 one family pay 8000", dict(f=P(59, 30000), m=P(40, 20000)) | stu(pay=8000))
add("A mother 57 30000 stepfather 36 20000 student 24 two families", dict(m=P(57, 30000), f=P(36, 20000)), stu(24))
add("A same council", dict(m=P(57, 30000), f=P(36, 20000)), stu(24), tenure="RENT_FROM_COUNCIL")
add("A mother 57 30000 stepfather 38 20000 student 24 two families", dict(m=P(57, 30000), f=P(38, 20000)), stu(24))
sis = lambda pay=15000, **x: dict(sis=P(24, pay, **PA, **x), n=P(2, **x))
for age in (20, 26):
    for pay in (None, 8000):
        add(f"B mother 50 30000, sister 24 15000 + child, student {age} pay {pay}", dict(m=P(50, 30000)) | sis() | stu(age, pay))
    add(f"B same roles {age} pay 8000", dict(m=P(50, 30000, **CP)) | sis(**NO) | stu(age, 8000, **NO))
    add(f"B same HOME {age} pay 8000", dict(m=P(50, 30000)) | sis() | stu(age, 8000, **AT))
    add(f"B both parents, sister without income, {age} pay 8000", dads() | sis(None) | stu(age, 8000))
    add(f"B sister in a family of her own {age} pay 8000", dads() | stu(age, 8000), sis())
for age in (20, 26):
    for pay in (None, 8000, 15000):
        add(f"C LE {age} one family pay {pay}", dads() | stu(age, pay, LE))
    add(f"C LE HOME {age} one family pay 8000", dads() | stu(age, 8000, LE | AT))
add("C LE lone mother 45000 one family pay 8000", dict(m=P(48, 45000)) | stu(20, 8000, LE))
for n, e in (("LE", LE | AT), ("HE", HE | AT)):
    add(f"D {n} brother 21 pay 6000 both at home", dads() | dict(b=P(21, 6000, **e)) | stu(20, None, e))
    for t in ("OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"):
        add(f"D {n} mother 50 45000 brother 36 {t[:4]}", dict(m=P(50, 45000)), dict(b=P(36, 30000)), stu(20, None, e), tenure=t)
    add(f"D {n} partner studies", dict(s=P(30, **e), p=P(32, 45000, **e)))
for n, e in (("PLACE", PLACE), ("PLACE+HE", PLACE | HE)):
    add(f"D {n} brother 21 pay 6000", dads() | dict(b=P(21, 6000, **e)) | stu(20, None, e))
    add(f"D {n} partner studies", dict(s=P(30, **e), p=P(32, 45000, **e)))
    add(f"D {n} mother 50 45000 brother 36", dict(m=P(50, 45000)), dict(b=P(36, 30000)), stu(20, None, e))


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
