"""Throwaway: named homes on main and with a change. Not for merging."""

from policyengine_uk.tests.test_zz_chk import both, situation, Home

Y = 2024
HOME = dict(maintenance_loan_living_arrangement="LIVING_WITH_PARENTS")
TRIP = dict(travel_grant_abroad_placement=True, travel_grant_eligible_expenses=3000)


def P(age, pay=0, **x):
    return dict(age=age, **({"employment_income": pay} if pay else {}), **x)


def S(age, pay=0, **x):
    return P(age, pay, in_HE=True, **x)


F, M = P(48, 30_000), P(46, 20_000)
PAR = dict(is_parent=True)
CG = dict(childcare_grant_full_time_student=True)
CARE = dict(childcare_expenses=4000)

C, R, O = "RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"
AWAY = dict(maintenance_loan_living_arrangement="AWAY_OUTSIDE_LONDON")
YES, NO = dict(is_claimant_or_partner=True), dict(is_claimant_or_partner=False)
OLD = P(60, 45_000)


def INC(x):
    return dict(maintenance_loan_household_income=x)


# name: (units, tenure, by law). In brackets: BODY.md before, after.
CASES = {
    "E1 council [10227,4993]": ([dict(f=F, m=M), dict(s=S(19, 8000))], C, 4993),
    "E2 sister 10 [5403,5156]": ([dict(f=F, m=M, s=S(19, 8000), k=P(10))], None, 5156),
    "E3 s26 no pay [6573,8610]": ([dict(f=F, m=M, s=S(26))], None, 8610),
    "E4 s30 2105 partner 25k [9920,10227]": ([dict(s=S(30, 2105), p=P(30, 25_000))], None, 10227),
    "E5 parent 60 45k owns [10227,5716]": ([dict(m=OLD), dict(s=S(20))], O, 5716),
    "E6 mother 26k studies [10227,8610]": ([dict(m=S(45, 26_000)), dict(s=S(20))], None, 8610),
    "E6 same, one family": ([dict(m=S(45, 26_000), s=S(20))], None, 8610),
    "E7 deficiency [6134,5842]": ([dict(s=S(30, 8000), p=P(30, 45_000, dividend_income=10_000, deficiency_relief=10_000))], None, 5842),
    "E8 grandparents 50k, s20+kid [PLA 2024, CG 3400]": ([dict(f=F, m=M, s=S(20, **PAR, **CG), k=P(1, **CARE))], None, 10158),
    "L1 lone private 45k [10227]": ([dict(m=P(48, 45_000)), dict(s=S(20))], R, 5716),
    "L1 pay 30k [9497,10227]": ([dict(m=P(48, 45_000)), dict(s=S(20, 30_000))], R, 5716),
    "L1 entry HOME": ([dict(m=P(48, 45_000)), dict(s=S(20, 30_000, **HOME))], R, 5716),
    "L2 release 15k, partner 25k [8035,10227]": ([dict(s=S(30, 15_000), p=P(30, 25_000))], None, 8035),
    "L2 entry income 40k": ([dict(s=S(30, 15_000, **INC(40_000)), p=P(30, 25_000))], None, 8035),
    "L3 s23 parent 60 50k council [10227,4993]": ([dict(m=P(60, 50_000)), dict(s=S(23))], C, 8610),
    "L3 entry self_supported": ([dict(m=P(60, 50_000)), dict(s=S(23, maintenance_loan_self_supported=True))], C, 8610),
    "L4 baby no flag [6573,5156]": ([dict(f=F, m=M, s=S(20), k=P(1))], None, 10158),
    "L4 entry is_parent": ([dict(f=F, m=M, s=S(20, **PAR), k=P(1))], None, 10158),
    "L5 couple+older couple [10227,8610]": ([dict(f=F, m=M), dict(s=S(22), p=P(23))], None, 10227),
    "L5 entry AWAY": ([dict(f=F, m=M), dict(s=S(22, **AWAY), p=P(23))], None, 10227),
    "L6 s28 couple, own fam, at parents": ([dict(f=F, m=M), dict(s=S(28), p=P(28))], None, 8610),
    "L6 entry HOME": ([dict(f=F, m=M), dict(s=S(28, **HOME), p=P(28))], None, 8610),
    "L7 landlord 60 45k [10227,5716]": ([dict(m=OLD), dict(s=S(20))], O, 10227),
    "L7 entry lodger": ([dict(m=OLD), dict(s=S(20, rent_paid_as_lodger=5000))], O, 10227),
    "L8 lone 38 30k [8327,9497]": ([dict(m=P(38, 30_000), s=S(20, 8000))], None, 7887),
    "L8 entry is_parent": ([dict(m=P(38, 30_000, **PAR), s=S(20, 8000))], None, 7887),
    "L8 entry roles": ([dict(m=P(38, 30_000, **YES), s=S(20, 8000, **NO))], None, 7887),
    "L9 partner 46 of 26 [5716,8610]": ([dict(s=S(26), p=P(46, 45_000))], None, 7304),
    "L9 entry roles": ([dict(s=S(26, **YES), p=P(46, 45_000, **YES))], None, 7304),
    "L10 s head 30k own fam [9497,10227]": ([dict(f=F, m=M), dict(s=S(20, 30_000, is_household_head=True))], None, 4993),
    "L10 entry HOME": ([dict(f=F, m=M), dict(s=S(20, 30_000, is_household_head=True, **HOME))], None, 4993),
    "L10 s head one fam": ([dict(f=F, m=M, s=S(20, 30_000, is_household_head=True))], None, 4993),
    "L11 council 2 fams, income 45k+HOME": ([dict(m=P(50, 45_000)), dict(b=P(36, 20_000)), dict(s=S(20, 5000, **INC(45_000), **HOME))], C, 5716),
    "L11 council 2 fams, sponsor 45k+HOME": ([dict(m=P(50, 45_000)), dict(b=P(36, 20_000)), dict(s=S(20, 5000, maintenance_loan_sponsor_income=45_000, **HOME))], C, 5716),
    "L11 parents apart 60+58, income 50k+HOME": ([dict(f=P(60, 30_000)), dict(m=P(58, 20_000)), dict(s=S(20, 5000, **INC(50_000), **HOME))], O, 4993),
    "L11 parents apart 48+46 no entry": ([dict(f=F), dict(m=M), dict(s=S(20, 5000))], O, 4993),
    "L11 parents apart 48+46 sponsor 50k": ([dict(f=F), dict(m=M), dict(s=S(20, 5000, maintenance_loan_sponsor_income=50_000))], O, 4993),
    "L12 sister 20 studies own money": ([dict(f=F, m=M, s=S(19), x=S(21, 9000))], None, 4993),
    "L13 alone 30k [9497,10227]": ([dict(s=S(20, 30_000))], None, None),
    "L13 parent 52 older, own fam, 30k pay": ([dict(m=P(72, 45_000)), dict(s=S(20, 30_000))], O, 5716),
    "L14 profits 6000 partner 25k [9350]": ([dict(s=S(30, self_employment_income=6000), p=P(30, 25_000))], None, 10227),
    "A s26 alone, council, mother 60 moved in": ([dict(m=P(60, 20_000)), dict(s=S(30, 5000))], C, 10227),
    "A same, entry AWAY": ([dict(m=P(60, 20_000)), dict(s=S(30, 5000, **AWAY))], C, 10227),
    "A stepfather 33 mother 40 s19 8k, is_parent both": ([dict(m=P(40, 30_000, **PAR), f=P(33, 20_000, **PAR), s=S(19, 8000))], None, 4993),
    "A stepfather 33 as in L8 no pay": ([dict(m=P(40, 30_000), f=P(33, 20_000), s=S(19))], None, 4993),
}


def exact():
    """Incomes exactly on a step and a penny below it, in whole pence."""
    import random

    r, jobs, law = random.Random(5), [], []
    step = {2024: 691, 2026: 654}
    top = {2024: 8610, 2026: None}
    for _ in range(1):
        n, kids = r.randrange(1, 3500), r.randrange(0, 3)
        for less in (0, 1):
            total = 2_500_000 + n * step[2024] - less + kids * 113_000
            a = r.randrange(0, total)
            home = [dict(f=P(48, a / 100), m=P(46, (total - a) / 100), s=S(19, r.randrange(0, 1_500_000) / 100), **{f"k{i}": P(9 - i) for i in range(kids)})]
            if r.random() < 0.5:
                home = [{k: v for k, v in home[0].items() if k != "s"}, dict(s=home[0]["s"])]
            jobs.append(home)
            law.append(top[2024] - n + less)
    return jobs, law


def test_named(tmp_path):
    jobs = []
    for units, tenure, _ in CASES.values():
        h = Home("x", None, Y, "NORTH_WEST")
        h.units, h.tenure = units, tenure
        jobs.append(dict(year=Y, situation=situation([h], False)))
    steps, step_law = exact()
    for units in steps:
        h = Home("x", None, Y, "NORTH_WEST")
        h.units = units
        jobs.append(dict(year=Y, situation=situation([h], False)))
    old, new = both(jobs, tmp_path)
    k = len(CASES)
    miss = [
        (law, b["maintenance_loan"][list(n for u in units for n in u).index("s")], str(units)[:200])
        for units, law, b in zip(steps, step_law, new[k:])
    ]
    miss = [m for m in miss if m[0] != m[1]]
    lines = [f"exact steps {len(steps)}, off the law: {len(miss)} {miss[:2]}", "name: law | main loan inc cat tg pla cg | new"]
    for (name, (units, _, law)), a, b in zip(CASES.items(), old, new):
        i = list(n for u in units for n in u).index("s")

        def f(d):
            return " ".join(
                [f"{d['maintenance_loan'][i]:.0f}", f"{d['maintenance_loan_household_income'][i]:.0f}", d["maintenance_loan_living_arrangement"][i].split(".")[-1][:9]]
                + [f"{d[g][i]:.0f}" for g in ("travel_grant", "parents_learning_allowance", "childcare_grant")]
            )

        lines.append(f"{name}: {law} | {f(a)} | {f(b)}")
    raise AssertionError("\n" + "\n".join(lines))
