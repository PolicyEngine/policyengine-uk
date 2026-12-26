"""Throwaway table: sums and fingerprints of drawn homes, to compare commits."""
import hashlib
import numpy as np, pytest
from policyengine_uk import Simulation
PAY = "low_earners_pension_payment"
OUT = "income_tax national_insurance universal_credit pension_credit housing_benefit child_benefit CB_HITC council_tax_benefit personal_pension_contributions_tax capital_gains_tax marginal_tax_rate hbai_household_net_income household_tax household_benefits gov_spending household_net_income".split()
REG = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]
def home(rng, k, pay, Y):
    people, ben, hh = {}, {}, {}
    for h in range(k):
        m = []
        for b in range(1 + (rng.random() < .2)):
            bm = []
            for a in range(1 + (rng.random() < .5)):
                n = f"p{len(people)}"; bm.append(n)
                w = int(rng.choice([0, 12569, 12570, 12571, 50270, 100000, rng.integers(0, 30000), rng.integers(0, 130000)]))
                q = dict(age=int(rng.choice([19, 30, 45, 66, 74, 75, 80])), employment_income=w,
                    self_employment_income=int(rng.choice([0, 0, -4000, rng.integers(0, 40000)])),
                    savings_interest_income=int(rng.choice([0, 0, 900, 9000])), dividend_income=int(rng.choice([0, 0, 400, 20000])),
                    property_income=int(rng.choice([0, 0, 0, 7000])), private_pension_income=int(rng.choice([0, 0, 0, 9000])),
                    personal_pension_contributions=int(rng.choice([0, 0, 1000, 6000])), gift_aid=int(rng.choice([0, 0, 0, 500])))
                if pay: q["employee_pension_contributions"] = int(rng.choice([0, 600, -100, max(0, w), int(w * rng.random())]))
                people[n] = {x: {Y: y} for x, y in q.items()}
            for c in range(int(rng.choice([0, 0, 1, 3]))):
                n = f"p{len(people)}"; bm.append(n); people[n] = {"age": {Y: int(rng.integers(0, 16))}}
            ben[f"b{len(ben)}"] = dict(members=bm, would_claim_uc={Y: True}); m += bm
        hh[f"h{h}"] = dict(members=m, region={Y: str(rng.choice(REG))}, rent={Y: int(rng.choice([0, 9000]))})
    return dict(people=people, benunits=ben, households=hh)
@pytest.mark.parametrize("part", range(4))
def test_part(part):
    lines = []
    for Y in list(range(2015, 2031))[part::4]:
        for pay in (0, 1):
            sit = home(np.random.default_rng(100 * Y + pay), 60, pay, Y)
            for ref in ((None, {"gov.hmrc.income_tax.rates.uk[0].rate": {str(Y): .25}}) if Y in (2017, 2025, 2028) else (None,)):
                s = Simulation(situation=sit, reform=ref) if ref else Simulation(situation=sit)
                paid = np.zeros(len(sit["households"]))
                try:
                    v = s.calculate(PAY, Y); paid = np.asarray(s.map_result(np.asarray(v), "person", "household"))
                except Exception: pass
                res = []
                for o in OUT:
                    a = np.asarray(s.calculate(o, Y), dtype=np.float64)
                    if o in ("household_benefits", "gov_spending", "household_net_income") : a = np.round(a - paid, 1) if pay else a
                    if o == "marginal_tax_rate" and pay: continue
                    res.append(f"{a.sum():.0f}" if pay and o in ("household_benefits", "gov_spending", "household_net_income") else hashlib.sha1(a.tobytes()).hexdigest()[:3])
                lines.append(f"{Y} pay{pay} {'25%' if ref else '-'} {' '.join(res)} | paid {paid.sum():.2f} n{int((paid > 0).sum())}")
    pytest.fail("\n".join(lines))
