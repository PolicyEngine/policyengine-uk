import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

DIS = ["esa_contrib_reported", "statutory_sick_pay", "incapacity_benefit_reported"]


def situation(homes, year):
    people, bus, hhs = {}, {}, {}
    for i, teen in enumerate(homes):
        s, c, t = f"s{i}", f"c{i}", f"t{i}"
        people[s] = dict(
            age={year: 40},
            is_parent={year: True},
            current_education={year: "TERTIARY"},
            childcare_grant_full_time_student={year: True},
        )
        people[c] = dict(age={year: 5}, childcare_expenses={year: 15000})
        people[t] = dict(age={year: 17}, current_education={year: "UPPER_SECONDARY"})
        for k, v in teen.items():
            people[t][k] = {year: v}
        bus[f"b{i}"] = dict(members=[s, c, t])
        hhs[f"h{i}"] = dict(members=[s, c, t], country={year: "ENGLAND"})
    return dict(people=people, benunits=bus, households=hhs)


def test_breakdown():
    names = [
        "employment_income", "market_income", "social_security_income", "state_pension",
        "jsa_contrib", "carers_allowance", "esa_contrib_reported", "income_tax",
        "national_insurance", "student_support_child_net_income",
    ]
    out = []
    for teen in [
        dict(employment_income=15000, esa_contrib_reported=-1000),
        dict(employment_income=15000),
        dict(employment_income=15000, esa_contrib_reported=1000),
        dict(employment_income=15000, carers_allowance_reported=4000),
        dict(employment_income=15000, statutory_sick_pay=-1000),
    ]:
        sim = Simulation(situation=situation([teen], 2026))
        out.append(str(teen) + " " + str({n: float(np.round(sim.calculate(n, 2026)[2], 2)) for n in names}))
    raise AssertionError("\n" + "\n".join(out))


def draw(rng, n):
    kinds = [
        "employment_income", "self_employment_income", "savings_interest_income",
        "dividend_income", "property_income", "private_pension_income",
        "miscellaneous_income", "lump_sum_income", "tax_free_savings_income",
        "statutory_maternity_pay", "personal_pension_contributions", "gift_aid",
    ]
    base, more = [], []
    for _ in range(n):
        teen = {}
        for k in rng.choice(kinds, size=rng.integers(1, 5), replace=False):
            top = 3000 if k in ("personal_pension_contributions", "gift_aid") else rng.choice([3000, 20000, 60000])
            teen[str(k)] = float(np.round(rng.uniform(0, top), 2))
        extra = {
            str(k): float(np.round(rng.uniform(0, 9000), 2))
            for k in rng.choice(DIS, size=rng.integers(1, 4), replace=False)
        }
        base.append(teen)
        more.append({**teen, **extra})
    return base, more


@pytest.mark.parametrize("year", [2024, 2025, 2026, 2027, 2028])
def test_disregarded_change_nothing(year):
    rng = np.random.default_rng(year)
    base, more = draw(rng, 60)
    mixed = [t for pair in zip(base, more) for t in pair]
    sim = Simulation(situation=situation(mixed, year))
    v = sim.calculate("student_support_child_net_income", year).reshape(-1, 6)
    g = sim.calculate("childcare_grant", year).reshape(-1, 6)
    gross = sim.calculate("market_income", year).reshape(-1, 6)
    assert np.all(v[:, [0, 1, 3, 4]] == 0)
    bad = np.abs(v[:, 2] - v[:, 5]) > 0.011
    assert not bad.any(), [(base[i], more[i], v[i], g[i]) for i in np.where(bad)[0][:6]]
    assert (gross[:, 2] >= 0).all()
    assert np.allclose(g[:, 0], g[:, 3], atol=0.011)
    for i in (0, 1, 7, 20):
        one = Simulation(situation=situation([mixed[i]], year))
        assert one.calculate("student_support_child_net_income", year)[2] == pytest.approx(
            v[i // 2, 2 + 3 * (i % 2)], abs=0.004
        )


def test_dataset_and_later_year():
    person = pd.DataFrame(
        dict(
            person_id=[1, 2, 3], person_benunit_id=[1, 1, 1], person_household_id=[1, 1, 1],
            age=[40, 5, 17], is_parent=[True, False, False],
            childcare_grant_full_time_student=[True, False, False],
            childcare_grant_student_finance_eligible=[True, False, False],
            would_claim_childcare_grant=[True, False, False],
            childcare_expenses=[0.0, 15000.0, 0.0],
            employment_income=[0.0, 0.0, 12000.0],
            esa_contrib_reported=[0.0, 0.0, 2000.0],
        )
    )
    ds = UKSingleYearDataset(
        person=person,
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            dict(household_id=[1], household_weight=[1.0], region=["LONDON"],
                 tenure_type=["OWNED_OUTRIGHT"], rent=[0.0], council_tax=[0.0])
        ),
        fiscal_year=2026,
    )
    sim = Microsimulation(dataset=ds)
    assert sim.calculate("childcare_grant", 2026).tolist() == pytest.approx([8107.24, 0, 0], abs=0.01)
    wages = sim.calculate("employment_income", 2028).iloc[2]
    tax = Simulation(situation=situation([dict(employment_income=float(wages))], 2028)).calculate(
        "student_support_child_net_income", 2028
    )[2]
    assert sim.calculate("student_support_child_net_income", 2028).iloc[2] == pytest.approx(tax, abs=0.02)
