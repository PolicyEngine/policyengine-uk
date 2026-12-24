"""Throwaway: drawn dependent children."""
import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

INC = ["employment_income", "self_employment_income", "property_income", "savings_interest_income", "dividend_income", "private_pension_income", "miscellaneous_income", "statutory_maternity_pay", "jsa_contrib_reported", "tax_free_savings_income", "lump_sum_income", "sublet_income", "rent_from_boarders_and_lodgers", "company_car_benefit"]
SICK = ["esa_contrib_reported", "incapacity_benefit_reported", "statutory_sick_pay"]
OUT = ["childcare_grant", "childcare_grant_estimated_dependants_income", "student_support_child_net_income"]


def draw(rng, n):
    fam = []
    for _ in range(n):
        teen = dict(age=int(rng.integers(16, 26)))
        for k in rng.choice(INC, rng.integers(1, 4), replace=False):
            teen[k] = round(float(rng.uniform(0, 16000)), 2)
        if rng.random() < 0.3:
            teen["employee_pension_contributions"] = round(float(rng.uniform(0, 3000)), 2)
        if rng.random() < 0.4:
            teen["care_hours"] = 40
        for k in rng.choice(SICK, rng.integers(1, 4), replace=False):
            teen[k] = round(float(rng.uniform(1, 9000)), 2)
        st = dict(age=48, is_parent=True, current_education="TERTIARY", childcare_grant_full_time_student=True)
        fam.append([st, dict(age=5, childcare_expenses=20000), teen])
    return fam


def sim(fams, year, **kw):
    people, bu, hh = {}, {}, {}
    for i, ps in enumerate(fams):
        ids = [f"c{i}p{j}" for j in range(3)]
        for n, p in zip(ids, ps):
            people[n] = {k: {year: v} for k, v in p.items()}
        bu[f"b{i}"] = dict(members=ids)
        hh[f"h{i}"] = dict(members=ids, country={year: "ENGLAND"})
    return Simulation(situation=dict(people=people, benunits=bu, households=hh), **kw)


@pytest.mark.parametrize("year", [2024, 2025, 2026, 2027, 2028])
def test_same_as_a_child_given_the_other_benefits_without_the_sick_ones(year):
    fams = draw(np.random.default_rng(year), 80)
    full = sim(fams, year)
    before = np.asarray(full.calculate("income_tax", year)).copy()
    got = {v: np.asarray(full.calculate(v, year)) for v in OUT}
    held = {v: np.asarray(full.calculate(v, year)) for v in ["carers_allowance", "jsa_contrib"]}
    # The same people with the three benefits never entered, and what the
    # others paid held as an input for everyone.
    bare = [[{k: v for k, v in p.items() if k not in SICK} for p in ps] for ps in fams]
    for i, ps in enumerate(bare):
        for j, p in enumerate(ps):
            for v, arr in held.items():
                p[v] = float(arr[3 * i + j])
    ref = sim(bare, year)
    for v in OUT:
        d = np.abs(np.asarray(ref.calculate(v, year)) - got[v])
        i = int(d.argmax())
        assert d[i] <= 0.011, (year, v, d[i], fams[i // 3][2], got[v][i], np.asarray(ref.calculate(v, year))[i])
    assert (np.asarray(full.calculate("income_tax", year)) == before).all()
    assert (got[OUT[2]] > 0).sum() > 40
    for i in (0, 7, 33):
        alone = sim([fams[i]], year)
        for v in OUT:
            assert np.allclose(np.asarray(alone.calculate(v, year)), got[v][3 * i : 3 * i + 3], atol=0.011), (year, i, v)


def test_entered_tax_and_reset():
    fam = draw(np.random.default_rng(1), 1)
    fam[0][2] = dict(age=17, employment_income=15000, esa_contrib_reported=2000, income_tax=700)
    s = sim(fam, 2026)
    # 700 less the 400 that the allowance adds, and 194.40 of National Insurance
    assert abs(s.calculate(OUT[2], 2026)[2] - (15000 - 300 - 194.40)) < 0.011
