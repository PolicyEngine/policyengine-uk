import pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def home(
    adult,
    others=None,
    claim=False,
    second_cost=0,
    *,
    couple=False,
    together=False,
    rent=0,
    cost=150,
    year=2026,
):
    people = {
        "owner": {
            "age": 74 if couple else 70,
            "state_pension": (150 if couple else 200) * 52,
        },
        **({"spouse": {"age": 72, "state_pension": 150 * 52}} if couple else {}),
        "adult": adult,
        **(others or {}),
    }
    split = 2 if couple else 1
    return Simulation(
        situation={
            "people": {
                name: {k: {year: v} for k, v in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "owner_family": {
                    "members": list(people) if together else list(people)[:split],
                    "claims_all_entitled_benefits": {year: True},
                    "pension_credit_eligible_housing_costs": {year: cost * 52},
                },
                **(
                    {}
                    if together
                    else {
                        "other_family": {
                            "members": list(people)[split:],
                            "claims_all_entitled_benefits": {year: claim},
                            "pension_credit_eligible_housing_costs": {
                                year: second_cost * 52
                            },
                        }
                    }
                ),
            },
            "households": {
                "flat": {
                    "members": list(people),
                    "rent": {year: rent * 52},
                    "tenure_type": {year: "RENT_FROM_HA" if rent else "OWNED_OUTRIGHT"},
                }
            },
        }
    )


def addition(sim):
    return sim.calculate("housing_costs_minimum_guarantee_addition", 2026) / 52


def test_maternity_pay_in_joint_income():
    sim = home(
        {"age": 45, "weekly_hours": 35, "employment_income": 250 * 52},
        {"partner": {"age": 40, "statutory_maternity_pay": 194 * 52}},
    )
    # £444 is in the £365 to £485 band.
    assert addition(sim)[0] == pytest.approx(150 - 105.20)


def test_older_brother():
    sim = home({"age": 72, "state_pension": 300 * 52})
    assert addition(sim)[0] == pytest.approx(150 - 20.40)


def test_working_head():
    sim = home(
        {
            "age": 45,
            "weekly_hours": 35,
            "employment_income": 700 * 52,
            "is_household_head": True,
        }
    )
    assert addition(sim)[0] == pytest.approx(150 - 131.45)


def test_joint_owners_do_not_count_each_other():
    sim = home({"age": 72, "state_pension": 300 * 52}, second_cost=50)
    assert addition(sim) == pytest.approx([150, 50])


def test_commercial_lodger():
    sim = home({"age": 45, "pays_rent_to_householder": True})
    assert addition(sim)[0] == pytest.approx(150)


def test_projected_scale():
    dwp = home({"age": 45}).tax_benefit_system.parameters(2030).gov.dwp
    pc = dwp.pension_credit.guarantee_credit.non_dependant_deduction.amount
    hb = dwp.housing_benefit.non_dep_deduction.amount
    assert pc.amounts == pytest.approx(hb.amounts)
    assert pc.thresholds == pytest.approx(hb.thresholds)


def test_family_awards():
    sim = home(
        {"age": 45, "weekly_hours": 35, "employment_income": 250 * 52},
        {"child": {"age": 6}, "younger": {"age": 4}},
        claim=True,
    )
    # £250 + £192.22 UC + £44.95 Child Benefit exceeds £485.
    assert addition(sim)[0] == pytest.approx(150 - 119.85)


@pytest.mark.parametrize(
    "age, award", [(24, "universal_credit"), (75, "pension_credit")]
)
def test_calculated_exemption(age, award):
    sim = home({"age": age}, claim=True)
    sim.set_input("is_household_head", 2026, [True, False])
    assert sim.calculate(award, 2026)[1] > 0
    assert addition(sim)[0] == pytest.approx(150)


def test_fractional_cost_without_non_dependants():
    sim = home({"age": 45, "pays_rent_to_householder": True})
    sim.set_input("pension_credit_eligible_housing_costs", 2026, [7801, 0])
    assert addition(sim)[0] == pytest.approx(150.02)


def test_fractional_weekly_cost():
    sim = home({"age": 45})
    sim.set_input("pension_credit_eligible_housing_costs", 2026, [7801, 0])
    assert addition(sim)[0] == pytest.approx(150.02 - 20.40)


@pytest.mark.parametrize("benefit", ["pension_credit", "housing_benefit"])
@pytest.mark.parametrize(
    "name,value,age,hours,before,after",
    [
        ("age_threshold", 21, 20, 16, 46.85, 0),
        ("remunerative_work_hours", 20, 45, 18, 46.85, 20.40),
        ("income_related_benefit_age_limit", 27, 26, 0, 20.40, 0),
    ],
)
def test_limits_are_pension_credits_own(
    benefit, name, value, age, hours, before, after
):
    # A reform of Housing Benefit's limits alone doesn't move Pension Credit.
    sim = home(
        {
            "age": age,
            "weekly_hours": hours,
            "employment_income": 250 * 52 if hours else 0,
            "universal_credit_reported": 0 if hours else 520,
            "current_education": "NOT_IN_EDUCATION",
        }
    )
    dwp = sim.tax_benefit_system.parameters.gov.dwp
    limits = {
        "pension_credit": dwp.pension_credit.guarantee_credit.non_dependant_deduction,
        "housing_benefit": dwp.housing_benefit.non_dep_deduction,
    }[benefit]
    getattr(limits, name).update(period="2026", value=value)
    expected = after if benefit == "pension_credit" else before
    assert addition(sim)[0] == pytest.approx(150 - expected)


SON = {"age": 45, "weekly_hours": 35, "employment_income": 700 * 52}


def test_rent_paying_son():
    sim = home(
        dict(
            SON, householder_relationship="CLOSE_RELATIVE", rent_paid_as_lodger=80 * 52
        )
    )
    assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(0)
    assert addition(sim)[0] == pytest.approx(150 - 131.45)


@pytest.mark.parametrize("together", [True, False])
def test_adult_son_of_couple(together):
    sim = home(SON, couple=True, together=together, cost=60)
    assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(363.25 - 300)


@pytest.mark.parametrize(
    "first", ["housing_benefit", "pension_credit", "council_tax_reduction"]
)
@pytest.mark.parametrize(
    "adult,rent,cost,deduction",
    [({"age": 45}, 100, 30, 20.40), (SON, 200, 150, 131.45)],
)
def test_shared_owner(first, adult, rent, cost, deduction):
    sim = home(adult, rent=rent, cost=cost)
    sim.calculate(first, 2026)
    assert sim.calculate("housing_benefit", 2026)[0] / 52 == pytest.approx(
        rent - deduction
    )
    assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(38 + cost)


def test_joint_pension_credit_income():
    sim = home(
        {"age": 75},
        {"worker": {"age": 72, "employment_income": 150 * 52, "weekly_hours": 20}},
        claim=True,
    )
    # The £363.25 guarantee plus the £10 earnings disregard exceeds £365.
    assert sim.calculate("pension_credit", 2026)[1] > 0
    assert addition(sim)[0] == pytest.approx(150 - 105.20)


def test_joint_tax_credit_income():
    sim = home(
        {
            "age": 45,
            "working_tax_credit_reported": 10 * 52,
            "employment_income": 140 * 52,
            "weekly_hours": 35,
        },
        {"partner": {"age": 42}},
        claim=False,
        year=2015,
    )
    sim.set_input("claims_universal_credit", 2015, [False, False])
    # WTC basic, couple and 30-hour elements less the income taper
    # lift £140 into the £189 to £246 band.
    assert sim.calculate("working_tax_credit", 2015)[1] > 0
    assert sim.calculate("housing_costs_minimum_guarantee_addition", 2015)[
        0
    ] / 52 == pytest.approx(150 - 45.85)


def test_housing_benefit_deducts_for_only_one_adult():
    sim = home(SON, {"other": {"age": 40}}, rent=200)
    sim.set_input("is_claimant_or_partner", 2026, [True, True, False])
    # Only the worker attracts a Housing Benefit deduction. The other
    # adult still attracts the minimum Pension Credit deduction.
    sim.set_input(
        "housing_benefit_non_dep_deduction_exempt", 2026, [False, False, True]
    )
    assert sim.calculate("housing_benefit", 2026)[0] / 52 == pytest.approx(200 - 131.45)
    assert addition(sim)[0] == pytest.approx(150 - 20.40)
