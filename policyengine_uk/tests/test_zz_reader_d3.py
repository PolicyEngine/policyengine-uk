"""Throwaway table: homes with and without the entry, on two commits."""
import collections, datetime, hashlib, json, random
import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_uk import CountryTaxBenefitSystem, Simulation
X = "uc_young_adult_housing_costs_excluded"
HAS = X in CountryTaxBenefitSystem().variables
V = ["uc_housing_costs_element", "uc_maximum_amount", "universal_credit", "housing_benefit", "benefit_cap_reduction", "council_tax_benefit", "child_benefit", "pension_credit", "income_tax", "household_tax", "household_benefits", "household_net_income"]
REG = ["NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
class PA(Reform):
    def apply(self):
        self.parameters.gov.hmrc.income_tax.allowances.personal_allowance.amount.update(period="year:2010:40", value=15000)
def draw(year, n=220):
    r = random.Random(361000 + year); s = {"people": {}, "benunits": {}, "households": {}}; info = []
    for h in range(n):
        reg = r.choice(REG); home = []; ten = r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
        for f in range(r.choice([1, 1, 1, 2])):
            cp = r.random() < .25; a = r.choice([16, 17, 18, 18, 19, 20, 21, 21, 22, 23, 35, 70]) if f == 0 else r.choice([18, 21, 22, 40, 75]); m = [(a, 1)]
            if cp: m.append((r.choice([17, 18, 21, 22, a]), 1))
            if r.random() < .2: m.append((r.choice([0, 3]), 0))
            ns = []
            for i, (g, c) in enumerate(m):
                k = f"p{h}_{f}_{i}"; ns.append(k)
                s["people"][k] = {"age": {year: g}, "is_claimant_or_partner": {year: bool(c)}, "employment_income": {year: r.choice([0, 0, 0, 4_000, 15_000]) if c else 0}, "self_employment_income": {year: r.choice([0, 0, -2_000]) if c else 0}, "current_education": {year: "TERTIARY" if c and r.random() < .1 else "NOT_IN_EDUCATION"}, "private_pension_income": {year: 6_000 if g > 66 else 0}}
            s["benunits"][f"b{h}_{f}"] = {"members": ns, "would_claim_uc": {year: True}}; home += ns
            info.append((h, f, reg, [g for g, c in m if c], sum(1 - c for _, c in m)))
        s["households"][f"h{h}"] = {"members": home, "region": {year: reg}, "tenure_type": {year: ten}, "rent": {year: r.choice([0, 3_000, 5_000, 6_504, 10_800, 15_000]) if ten[0] == "R" else 0}, "council_tax": {year: r.choice([0, 1_200])}}
    return s, info
def calc(s, year):
    S = Simulation(situation=s, **({"reform": PA} if year % 4 == 3 else {}))
    return {v: np.asarray(S.calculate(v, year), float) for v in V}, np.asarray(S.calculate("is_uc_single_or_joint_claimant", year, map_to="benunit"), float), np.asarray(S.calculate("is_responsible_for_child_or_qualifying_young_person_for_universal_credit", year), bool)
def days(year, ni):
    a, b = datetime.date(year, 4, 6), datetime.date(year + 1, 4, 6); s = max(a, datetime.date(2017, 9, 27) if ni else datetime.date(2017, 4, 1)); e = min(b, datetime.date(2018, 12, 31))
    return max(0, (e - s).days) / (b - a).days
@pytest.mark.parametrize("year", range(2015, 2031))
def test_draw(year):
    s, info = draw(year); out, claimants, resp = calc(s, year); T = []
    H = hashlib.sha256(b"".join(np.round(out[v], 4).tobytes() for v in V)).hexdigest()[:14]
    T.append(f"BASE {year} {H} rent {out['uc_housing_costs_element'].sum():.2f} uc {out['universal_credit'].sum():.2f} net {out['household_net_income'].sum():.2f}")
    if HAS:
        for b in s["benunits"].values(): b[X] = {year: False}
        same, *_ = calc(s, year); T.append(f"  False entered: equal {all(np.array_equal(same[v], out[v]) for v in V)}")
        for b in s["benunits"].values(): b[X] = {year: True}
        new, *_ = calc(s, year); bad = []; hit = zero = 0; most = 0; kinds = collections.Counter()
        for i, (h, f, reg, ag, kids) in enumerate(info):
            o, n = out[V[0]][i], new[V[0]][i]; q = claimants[i] == 1 and not resp[i] and any(18 <= g < 22 for g in ag)
            # a couple with one eligible claimant: the claimant must be the one aged 18 to 21
            if len(ag) == 2 and q: q = None
            sh = days(year, reg == "NORTHERN_IRELAND"); w = o * (1 - sh) if q else o
            if q is None: kinds[f"mixed couple {sorted(ag)} {'moved' if abs(n - o) > .01 else 'same'}"] += abs(sh) > 0; continue
            if abs(n - w) > .011: bad.append((reg, ag, kids, claimants[i], o, n, w))
            if abs(n - o) > .01: hit += 1; most = max(most, o - n); zero += n == 0
        d = {v: (round(float((new[v] - out[v]).min()), 2), round(float((new[v] - out[v]).max()), 2)) for v in V if np.abs(new[v] - out[v]).max() > .005}
        T.append(f"  True entered: moved {hit}, to nil {zero}, largest {most:.2f}, off the hand rule {len(bad)} {bad[:3]} {dict(kinds)}"); T.append(f"  spans {d}")
    pytest.fail("\n".join(T), pytrace=False)
def one(year, age, entry, rent=5_400, region="LONDON", calc_year=None, **p):
    ys = [year] if calc_year is None else [year, calc_year]
    fam = {"members": ["a"], "would_claim_uc": {y: True for y in ys}}
    if entry is not None and HAS: fam[X] = {year: entry}
    s = {"people": {"a": {"age": {y: age for y in ys}, **{k: {y: v for y in ys} for k, v in p.items()}}}, "benunits": {"f": fam}, "households": {"h": {"members": ["a"], "region": {y: region for y in ys}, "tenure_type": {y: "RENT_FROM_COUNCIL" for y in ys}, "rent": {y: rent for y in ys}}}}
    S = Simulation(situation=s); y = calc_year or year
    return [round(float(S.calculate(v, y)[0]), 2) for v in ("uc_housing_costs_element", "universal_credit", "household_net_income")]
def test_cases():
    T = []
    for y in (2016, 2017, 2018, 2019):
        for r in ("LONDON", "NORTHERN_IRELAND"):
            T.append(f"CASE {y} {r}: 19 unset {one(y, 19, None, region=r)} True {one(y, 19, True, region=r)} False {one(y, 19, False, region=r)}")
    T.append(f"rent 5000 2017 unset {one(2017, 19, None, 5_000)} True {one(2017, 19, True, 5_000)}")
    T.append(f"earns 4620 in 2017 unset {one(2017, 19, None, employment_income=4_620)} True {one(2017, 19, True, employment_income=4_620)}")
    for y2 in (2018, 2019): T.append(f"entered 2017 only, read {y2}: True {one(2017, 19, True, calc_year=y2)} unset {one(2017, 19, None, calc_year=y2)}")
    T.append(f"age 21.5 {one(2017, 21.5, True)} 22 {one(2017, 22, True)} 17.9 {one(2017, 17.9, True)}")
    pytest.fail("\n".join(T), pytrace=False)
