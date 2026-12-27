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


for n, e in (("in_HE", HE), ("LE", LE), ("LE HOME", LE | AT), ("PLACE", PLACE), ("higher", dict(maintenance_loan_in_higher_education=True)),
             ("TERTIARY", dict(current_education="TERTIARY")), ("clinical", dict(travel_grant_clinical_placement=True, travel_grant_income_assessed_support=True, travel_grant_eligible_expenses=3000))):
    add(f"1 {n} one family", dads() | dict(s=P(20, **e)))
    add(f"1 {n} two families", dads(), dict(s=P(20, **e)))
    add(f"1 {n} two families, council", dads(), dict(s=P(20, **e)), tenure="RENT_FROM_COUNCIL")
add("1 LE 26 one", dads() | dict(s=P(26, **LE)))
add("1 LE 20 alone pay 30000", dict(s=P(20, 30000, **LE)))
add("1 LE 20 couple partner 45000", dict(s=P(20, **LE), p=P(22, 45000)))
add("1 LE care leaver one", dads() | dict(s=P(20, maintenance_loan_care_leaver=True, **LE)))
add("1 LE flat mates 24, 26 let", dict(s=P(20, **LE)), dict(a=P(24, 30000)), dict(b=P(26, 30000)), tenure="RENT_PRIVATELY")
add("1 LE mother private let", dict(m=P(46, 45000)), dict(s=P(20, **LE)), tenure="RENT_PRIVATELY")
add("1 LE savings 27000 pension 1000 alone", dict(s=P(20, 9000, savings_interest_income=27000, personal_pension_contributions=1000, **LE)))
add("1 HE savings 27000 pension 1000 alone", dict(s=P(20, 9000, savings_interest_income=27000, personal_pension_contributions=1000, **HE)))
add("1 mother 40000 studies LE both, own families", dict(m=P(48, 40000, **LE)), dict(s=P(20, **LE)))
add("1 mother 40000 studies LE both, one family", dict(m=P(48, 40000, **LE), s=P(20, **LE)))
add("1 same in_HE both", dict(m=P(48, 40000, **HE)), dict(s=P(20, **HE)))
add("1 same LE HOME", dict(m=P(48, 40000, **LE, **AW)), dict(s=P(20, **LE, **AT)))
add("1 brother 21 LE pay 6000", dads() | dict(b=P(21, 6000, **LE), s=P(20, **LE)))
add("1 brother 21 HE pay 6000", dads() | dict(b=P(21, 6000, **HE), s=P(20, **HE)))
couple = lambda pay=45000, a=32, sa=30, **x: dict(s=P(sa, **FULL), p=P(a, pay, **(PA | x)), c=KID)
add("2 couple, gp 66 64", gp() | couple())
add("2 couple, gp 75", dict(g1=P(75, private_pension_income=9000)) | couple())
add("2 couple own family", gp(), couple())
add("2 couple, partner 5000", gp() | couple(5000))
add("2 couple, partner 25000", gp() | couple(25000))
add("2 couple, partner 0", gp() | couple(0))
add("2 couple, partner studies too", gp() | dict(s=P(30, **FULL), p=P(32, 45000, **FULL), c=KID))
add("2 couple student 22 partner 23", dict(g1=P(50, 30000), g2=P(48, 20000)) | couple(25000, 23, 22))
add("2 couple roles", gp(**CP) | dict(s=P(30, **FULL, **NO), p=P(32, 45000, **PA, **NO), c=KID | NO))
add("2 couple two children", gp() | couple() | dict(c2=P(5)))
add("2 couple two children entered", gp() | dict(s=P(30, **FULL, **{INC: 42740}), p=P(32, 45000, **PA), c=KID, c2=P(5)))
add("2 partner no flag", gp() | dict(s=P(30, **FULL), p=P(32, 45000), c=KID))
add("2 partner no flag entered 43870", gp() | dict(s=P(30, **FULL, **{INC: 43870}), p=P(32, 45000), c=KID))
old = dict(g1=P(58, private_pension_income=9000), g2=P(56))
add("2 partner 44, gp 58 56", old | couple(a=44))
add("2 partner 44, one gp 58", dict(g1=P(58, private_pension_income=9000)) | couple(a=44))
add("2 partner 44, gp 58 56 entered", old | dict(s=P(30, **FULL, **{INC: 43870}), p=P(44, 45000, **PA), c=KID))
add("2 couple 30 32, gp 47 45", dict(g1=P(47, 9000), g2=P(45)) | couple())
sis = dict(sis=P(32, 45000, **PA), n=P(4))
add("2 lone student and child, sister and child", gp() | dict(s=P(30, **FULL), c=KID) | sis)
add("2 same entered 0", gp() | dict(s=P(30, **FULL, **{INC: 0}), c=KID) | sis)
add("2 lone student and child", gp() | dict(s=P(30, **FULL), c=KID))
add("2 student 26 no child, sister and child, no roles", gp() | dict(s=P(26, **HE)) | sis)
add("2 student 20 no child, sister and child, no roles", dads() | dict(s=P(20, **HE), sis=P(27, 45000, **PA), n=P(4)))
add("2 student 26 no child, sister, her partner and child", gp() | dict(s=P(26, **HE), sp=P(33, 20000, **PA)) | sis)
add("2 couple with child and childless sister 35 on 40000", gp() | couple() | dict(aunt=P(35, 40000)))
add("2 couple PLA course only", gp() | dict(s=P(30, parents_learning_allowance_course_eligible=True, is_parent=True), p=P(32, 45000, **PA), c=KID))
add("2 couple LE", gp() | dict(s=P(30, is_parent=True, childcare_grant_full_time_student=True, **LE), p=P(32, 45000, **PA), c=KID))
add("2 couple partner 10000, child 500 of interest", gp() | dict(s=P(30, **FULL), p=P(32, 9000, savings_interest_income=1000, **PA), c=KID | dict(savings_interest_income=500)))
two = lambda **x: (dict(m=P(50, 45000)), dict(b=P(36, 30000)), dict(s=P(20, **HE, **x)))
for t in ("RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"):
    for n, x in (("nothing", {}), ("sponsor", {SP: 45000}), ("sponsor HOME", {SP: 45000} | AT), ("income HOME", {INC: 45000} | AT)):
        add(f"3 mother 50 brother 36 {t[:4]} {n}", *two(**x), tenure=t)
sep = lambda **x: (dict(f=P(60, 30000)), dict(m=P(58, 20000)), dict(s=P(20, **HE, **x)))
for n, x in (("nothing", {}), ("sponsor", {SP: 50000}), ("income HOME", {INC: 50000} | AT)):
    add(f"3 father 60 mother 58 apart {n}", *sep(**x))
add("3 parents found, sponsor 30000", dads(), dict(s=P(20, **HE, **{SP: 30000})))
step = lambda a={}, b={}, c={}: dict(m=P(40, 30000, **a), f=P(33, 20000, **b), s=P(19, 8000, **HE, **c))
add("4 stepfather 33", step())
add("4 stepfather 33 HOME", step(c=AT))
add("4 stepfather 33 roles", step(CP, CP, NO))
add("4 stepfather 33 is_parent", step(PA, PA))
for n, x in (("", {}), (" AWAY", AW)):
    add(f"4 mother 60 council student 30{n}", dict(m=P(60)), dict(s=P(30, **HE, **x)), tenure="RENT_FROM_COUNCIL")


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
