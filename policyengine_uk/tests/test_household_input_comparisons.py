"""Compare the same household alone and next to a single extra input."""

import pytest

from policyengine_uk.tests.test_unrelated_household_inputs import neighbour, simulate
from policyengine_uk.system import system


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def couple(pensioners):
    if pensioners:
        people = {
            "first": {"age": 76, "state_pension": 8000},
            "second": {"age": 74, "state_pension": 7100},
        }
        home = dict(region="WALES", tenure_type="RENT_FROM_COUNCIL", rent=6000)
    else:
        people = {
            "first": {"age": 40, "employment_income": 25000},
            "second": {"age": 39},
            "child": {"age": 11},
        }
        home = dict(region="NORTHERN_IRELAND")
    return dict(people=people, benunits={"family": {}}, household=home)


def beside(name, value):
    entity = system.variables[name].entity.key
    inputs = {name: value}
    other = neighbour(**(inputs if entity == "person" else {entity: inputs}))
    other["household"]["region"] = "EAST_MIDLANDS"
    return other


CASES = [
    ("pension_credit", 1234),
    ("child_benefit", 555),
    ("income_tax", 100),
    ("national_insurance", 200),
    ("universal_credit", 300),
    ("housing_benefit", 400),
    ("state_pension", 500),
    ("winter_fuel_allowance", 100),
    ("esa_contrib", 200),
    ("carers_allowance", 400),
    ("attendance_allowance", 500),
    ("pip_dl", 600),
    ("pip_m", 700),
    ("child_tax_credit", 800),
    ("working_tax_credit", 900),
    ("jsa_contrib", 1000),
    ("adjusted_net_income", 20000),
    ("net_income", 12000),
    ("personal_allowance", 12570),
    ("council_tax", 1500),
]


@pytest.mark.parametrize("year", [2027, 2028])
@pytest.mark.parametrize(
    "name,value,reverse",
    [(name, value, False) for name, value in CASES]
    + [(name, value, True) for name, value in CASES[:2]],
)
def test_neighbour_entry(year, name, value, reverse):
    home = couple(name != "child_benefit")
    other = beside(name, value)
    alone = simulate(year, home)
    together = simulate(year, *((other, home) if reverse else (home, other)))
    for output in (name, "household_net_income"):
        expected = alone.calculate(output, year)
        actual = together.calculate(output, year)
        own = actual[-len(expected) :] if reverse else actual[: len(expected)]
        assert own == pytest.approx(expected, abs=0.01), output


def test_merton_and_camden():
    home = dict(
        people={"adult": dict(age=40, private_pension_income=8000, esa_contrib=4000)},
        benunits={
            "family": dict(would_claim_uc=False, would_claim_council_tax_reduction=True)
        },
        household=dict(region="LONDON", local_authority="MERTON", council_tax=1500),
    )
    other = neighbour(
        household=dict(local_authority="CAMDEN"), esa_includes_support_component=False
    )
    for homes in [(home,), (home, other)]:
        sim = simulate(2026, *homes)
        # Same applicant as the Merton support case in test_council_esa_components.
        assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
            0
        ] == pytest.approx(846.16, abs=0.01)


@pytest.mark.parametrize(
    "region,inputs,extra,output",
    [
        (
            "WALES",
            dict(
                employment_income=99999,
                statutory_sick_pay=0.33,
                statutory_maternity_pay_received=0.67,
            ),
            dict(employment_benefits=1.00395),
            "wales_childcare_offer_parent_condition",
        ),
        (
            "WALES",
            dict(
                employment_income=99999.01,
                statutory_sick_pay=0.33,
                statutory_maternity_pay_received=0.67,
            ),
            dict(statutory_maternity_pay_received=0.01, employment_benefits=1),
            "wales_childcare_offer_parent_condition",
        ),
        (
            "NORTHERN_IRELAND",
            dict(
                pre_transfer_dla_weekly={2025: 90},
                pip_at_reassessment_weekly={2025: 50},
                ni_pip_supplementary_payment_weeks=5,
            ),
            dict(pip_at_reassessment_weekly=0),
            "ni_pip_supplementary_payment",
        ),
        (
            "SCOTLAND",
            dict(is_blind=True, claims_blind_persons_allowance={2025: True}),
            dict(claims_blind_persons_allowance=True),
            "blind_persons_allowance_from_claim",
        ),
        (
            "NORTH_EAST",
            dict(statutory_paternity_pay={2025: 187.18}),
            dict(statutory_paternity_pay_paid_weeks=1),
            "statutory_paternity_pay_received",
        ),
    ],
)
def test_other_readers(region, inputs, extra, output):
    home = dict(
        people={"parent": dict(age=40, **inputs)},
        benunits={"family": {}},
        household=dict(region=region),
    )
    alone = simulate(2026, home)
    beside_other = simulate(2026, home, neighbour(**extra))
    assert beside_other.calculate(output, 2026)[0] == pytest.approx(
        alone.calculate(output, 2026)[0], abs=0.01
    )


def test_joint_charge_roles():
    from policyengine_uk.tests.test_structural_reform_periods import HOUSEHOLD_HICBC

    home = couple(False)
    for name in ("first", "second"):
        home["people"][name]["employment_income"] = 45000
    reform = {HOUSEHOLD_HICBC: {"2026": True}}
    other = neighbour(is_claimant_or_partner=False, is_hbai_dependent_child=False)
    alone = simulate(2026, home, reform=reform)
    mixed = simulate(2026, home, other, reform=reform)
    assert mixed.calculate("CB_HITC", 2026)[:3] == pytest.approx(
        alone.calculate("CB_HITC", 2026), abs=0.01
    )


def test_current_law_council_tax():
    from policyengine_uk.tests.test_council_tax_benefit_moved_by_reform import (
        AWARD,
        before_and_after,
        couple as mixed_age,
    )

    home = mixed_age()
    other = mixed_age(pay=20000)
    other["people"][1]["adjusted_net_income"] = 17000
    alone = before_and_after(home)
    mixed = before_and_after(home, other)
    for expected, actual in zip(alone, mixed):
        assert actual[AWARD][0] == pytest.approx(expected[AWARD][0], abs=0.01)


def test_end_of_input():
    from policyengine_core.reforms import Reform
    from policyengine_uk.model_api import Person, Variable, YEAR

    class care_hours(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Hours of care"
        end = "2025-12-31"

    class CapYears(Reform):
        def apply(self):
            self.update_variable(care_hours)

    home = couple(False)
    home["people"]["first"]["care_hours"] = {2025: 35}
    alone = simulate(2025, home, reform=CapYears)
    mixed = simulate(2025, home, neighbour(care_hours={2026: 20}), reform=CapYears)
    for year in (2025, 2026):
        assert mixed.calculate("care_hours", year)[:3] == pytest.approx(
            alone.calculate("care_hours", year), abs=0.01
        )
