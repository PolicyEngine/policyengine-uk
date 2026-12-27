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
# name: (units, tenure, by law)
CASES = {
    "one fam pay 8k": ([dict(f=F, m=M, s=S(19, 8000))], None, 4993),
    "loan_eligible only, one fam": ([dict(f=F, m=M, s=P(20, maintenance_loan_eligible=True))], None, 4993),
    "loan_eligible only, own fam": ([dict(f=F, m=M), dict(s=P(20, maintenance_loan_eligible=True))], None, 4993),
    "loan_eligible+HOME, one fam": ([dict(f=F, m=M, s=P(20, maintenance_loan_eligible=True, **HOME))], None, 4993),
    "loan_eligible+HOME, own fam": ([dict(f=F, m=M), dict(s=P(20, maintenance_loan_eligible=True, **HOME))], None, 4993),
    "trip only, one fam (tg law 1529)": ([dict(f=F, m=M, s=P(20, **TRIP))], None, None),
    "trip only, own fam (tg law 1529)": ([dict(f=F, m=M), dict(s=P(20, **TRIP))], None, None),
    "TERTIARY only": ([dict(f=F, m=M, s=P(20, 8000, current_education="TERTIARY"))], None, 4993),
    "grandpa75+couple(s stud,m 45k)+kid PLA0": ([dict(g=P(75, private_pension_income=6000), s=S(40, **PAR), p=P(38, 45_000, **PAR), k=P(8))], None, 11658 - 4244 - 0),
    "same, PLA/CG": ([dict(g=P(75, private_pension_income=6000), s=S(40, **PAR, **CG), p=P(38, 45_000, **PAR), k=P(3, **CARE))], None, None),
    "same, roles entered": ([dict(g=P(75, private_pension_income=6000, is_claimant_or_partner=False), s=S(40, is_claimant_or_partner=True, **PAR), p=P(38, 45_000, is_claimant_or_partner=True, **PAR), k=P(8, is_claimant_or_partner=False))], None, None),
    "gparents+young couple+baby one fam": ([dict(g=P(66, private_pension_income=9000), h=P(64), s=S(30, **PAR, **CG), p=P(32, 45_000, **PAR), k=P(2, **CARE))], None, None),
    "gparents working+young couple+baby": ([dict(g=P(50, 30_000), h=P(48, 20_000), s=S(22, **PAR, **CG), p=P(24, 25_000, **PAR), k=P(1, **CARE))], None, None),
    "stepfather 33, mother 40, pay 8k": ([dict(m=P(40, 30_000), f=P(33, 20_000), s=S(19, 8000))], None, 4993),
    "stepfather 33, own fam, pay 8k": ([dict(m=P(40, 30_000), f=P(33, 20_000)), dict(s=S(19, 8000))], None, 4993),
    "brother 36 in one fam, pay 8k": ([dict(f=P(62, 30_000), m=P(60, 20_000), b=P(36, 25_000), s=S(20, 8000))], None, 4993),
    "gran 72 in one fam, lone mum": ([dict(g=P(72, private_pension_income=6000), m=P(45, 45_000), s=S(20, 8000))], None, 5716),
    "gran 72 own fam, mum own, s own": ([dict(g=P(72, private_pension_income=6000)), dict(m=P(45, 45_000)), dict(s=S(20, 8000))], None, 5716),
    "gran 68 own fam, parents own, s own": ([dict(g=P(68, private_pension_income=6000)), dict(f=F, m=M), dict(s=S(20, 8000))], None, 4993),
    "gran 68 own fam, parents+s": ([dict(g=P(68, private_pension_income=6000)), dict(f=F, m=M, s=S(20, 8000))], None, 4993),
    "gran 68 own, mum own 45k, s own, owned": ([dict(g=P(68, private_pension_income=6000)), dict(m=P(45, 45_000)), dict(s=S(20, 8000))], "OWNED_OUTRIGHT", 5716),
    "aunt 40 own, parents own, s own 8k": ([dict(a=P(40, 25_000)), dict(f=F, m=M), dict(s=S(20, 8000))], None, 4993),
    "aunt 40 own, parents+s 8k": ([dict(a=P(40, 25_000)), dict(f=F, m=M, s=S(20, 8000))], None, 4993),
    "lone mum 38, s 20, 8k": ([dict(m=P(38, 30_000), s=S(20, 8000))], None, 7887),
    "lone mum 38, s 19, 8k": ([dict(m=P(38, 30_000), s=S(19, 8000))], None, 7887),
    "lone mum 38 kid 10, s 20 8k": ([dict(m=P(38, 30_000), k=P(10), s=S(20, 8000))], None, 8610 - 560),
    "lone mum 38 flagged kid 10, s 20 8k": ([dict(m=P(38, 30_000, **PAR), k=P(10), s=S(20, 8000))], None, 8610 - 560),
    "lone mum 38 own fam, s 20 8k": ([dict(m=P(38, 30_000)), dict(s=S(20, 8000))], None, 7887),
    "s19 partner 36 45k": ([dict(s=S(19, 8000), p=P(36, 45_000))], None, 7304),
    "s22 couple in parents one fam": ([dict(f=F, m=M, s=S(22, 8000), p=P(23, 15_000))], None, None),
    "s 45 mother 75 s owns": ([dict(m=P(75, private_pension_income=8000)), dict(s=S(45, 10_000))], "OWNED_OUTRIGHT", None),
    "s 45 mother 85 s owns": ([dict(m=P(85, private_pension_income=8000)), dict(s=S(45, 10_000))], "OWNED_OUTRIGHT", None),
    "landlord couple, private": ([dict(f=F, m=M), dict(s=S(20, 5000))], "RENT_PRIVATELY", None),
    "personal_rent paid to head": ([dict(f=F, m=M), dict(s=S(20, 5000, personal_rent=5000))], "OWNED_OUTRIGHT", 10227),
    "PLA lone s 20 with kid, gparents, sib 8": ([dict(f=F, m=M, s=S(20, **PAR, **CG), k=P(1, **CARE), b=P(8))], None, 10158),
    "mum HE + s, own pay both": ([dict(m=S(45, 40_000), s=S(20, 5000))], None, 8610 - 2007),
    "sister 24 no income own fam": ([dict(f=F, m=M), dict(x=P(24)), dict(s=S(20))], None, 5156),
    "gran 70 no income own fam + mum": ([dict(m=P(45, 45_000), s=S(20)), dict(g=P(70))], None, 5716),
    "uncle 28 no income own fam": ([dict(m=P(45, 45_000), s=S(20)), dict(u=P(28))], None, 5716),
    "care leaver one fam pay 8k": ([dict(f=F, m=M, s=S(19, 8000, maintenance_loan_care_leaver=True))], None, 8610),
}


def test_named(tmp_path):
    jobs = []
    for units, tenure, _ in CASES.values():
        h = Home("x", None, Y, "NORTH_WEST")
        h.units, h.tenure = units, tenure
        jobs.append(dict(year=Y, situation=situation([h], False)))
    old, new = both(jobs, tmp_path)
    lines = ["name: law | main loan inc cat tg pla cg | new"]
    for (name, (units, _, law)), a, b in zip(CASES.items(), old, new):
        i = list(n for u in units for n in u).index("s")

        def f(d):
            return " ".join(
                [f"{d['maintenance_loan'][i]:.0f}", f"{d['maintenance_loan_household_income'][i]:.0f}", d["maintenance_loan_living_arrangement"][i].split(".")[-1][:9]]
                + [f"{d[g][i]:.0f}" for g in ("travel_grant", "parents_learning_allowance", "childcare_grant")]
            )

        lines.append(f"{name}: {law} | {f(a)} | {f(b)}")
    raise AssertionError("\n" + "\n".join(lines))
