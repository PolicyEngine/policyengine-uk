"""FA 2004 s.192 relief after allowing for the tax already saved."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

SHORTFALL = "personal_pension_relief_shortfall"


def households(rows, year=2025, **options):
    people, families, homes = {}, {}, {}
    for region, adults in rows:
        members = []
        for pay, gross, extra in adults:
            name = str(len(people))
            members.append(name)
            facts = dict(
                age=40,
                employment_income=pay,
                personal_pension_contributions=gross,
                employee_pension_contributions=0,
            )
            facts.update(extra)
            people[name] = {key: {year: value} for key, value in facts.items()}
        families[name] = {"members": members}
        homes[name] = {"members": members, "region": {year: region}}
    return Simulation(
        situation=dict(people=people, benunits=families, households=homes), **options
    )


@pytest.mark.parametrize("year", [2024, 2025])
def test_no_personal_allowance(year):
    # With no allowance the whole deduction saves 20%, including
    # £6,000 - £2,000 = £4,000 on a £20,000 contribution.
    rows = [
        ("LONDON", [(pay, gross, {"personal_allowance": 0})])
        for pay, gross in [(12000, 3600), (30000, 3600), (30000, 20000), (3600, 3600)]
    ]
    sim = households(rows, year)
    tax = sim.calculate("income_tax", year)
    relief = sim.calculate(SHORTFALL, year)
    assert 12000 - tax[0] - 3600 + relief[0] == 6720.0000
    np.testing.assert_array_equal(relief, 0.0000)


def test_allowances_by_person():
    zero = {"personal_allowance": 0}
    standard = {"personal_allowance": 12570}
    blind = {**standard, "blind_persons_allowance": 3130}
    sim = households(
        [
            ("WALES", [(12000, 3600, zero)]),
            ("SCOTLAND", [(3600, 3600, zero)]),
            ("LONDON", [(14000, 3600, standard)]),
            ("LONDON", [(17130, 3600, blind)]),
            ("LONDON", [(12000, 3600, zero), (0, 3600, {})]),
        ]
    )
    # Scotland saves 19% on £2,827 and 20% on the rest. Both
    # London singles save £1,430 × 20%. The partner saves nothing.
    np.testing.assert_allclose(
        sim.calculate(SHORTFALL, 2025),
        [0.0000, 28.2700, 434.0000, 434.0000, 0.0000, 720.0000],
        atol=0.001,
        rtol=0,
    )


def test_entered_totals():
    sim = households(
        [
            ("LONDON", [(12000, 3600, {"allowances": 3600})]),
            ("LONDON", [(14000, 3600, {"allowances": 16670})]),
        ]
    )
    # The second total leaves £13,070. £720 less £930 × 20%.
    np.testing.assert_array_equal(sim.calculate(SHORTFALL, 2025), [0.0000, 534.0000])


def test_conflicting_bill():
    # £286 would be the bill without the pension. With it the bill is nil.
    sim = households([("LONDON", [(14000, 3600, {"income_tax_pre_charges": 286})])])
    assert sim.calculate(SHORTFALL, 2025)[0] == 0.0000


def test_zero_scottish_basic_rate():
    def zero_basic(sim):
        system = sim.tax_benefit_system
        system.reset_parameters()
        scale = system.parameters.gov.hmrc.income_tax.rates.scotland.rates
        scale.brackets[1].rate.update(period="year:2025-01-01:1", value=0)
        system.process_parameters()

    sim = households(
        [("SCOTLAND", [(pay, 3600, {})]) for pay in (0, 14000, 30000)],
        scenario=Scenario(
            simulation_modifier=zero_basic, applied_before_data_load=True
        ),
    )
    np.testing.assert_array_equal(sim.calculate(SHORTFALL, 2025), 0.0000)


def test_2015_dividends_and_interest():
    sim = households(
        [
            ("LONDON", [(0, 3600, {"dividend_income": 30000})]),
            ("LONDON", [(0, 3600, {"savings_interest_income": 16170})]),
        ],
        2015,
    )
    # Step 6 precedes the dividend credit, so the model counts £360
    # of dividend tax. Interest saves (16,170 - 10,600 - 5,000) × 20%.
    np.testing.assert_array_equal(sim.calculate(SHORTFALL, 2015), [360.0000, 606.0000])


def test_contract_and_poverty_measure_limits():
    sim = households(
        [
            ("LONDON", [(8000, 3600, {"age": 63})]),
            ("LONDON", [(0, 3600, {})]),
            ("LONDON", [(0, 0, {})]),
        ]
    )
    # The input assumes relief at source, even for an older saver.
    np.testing.assert_array_equal(sim.calculate(SHORTFALL, 2025), [720, 720, 0])
    for name, cost in (
        ("hbai_household_net_income", 3600.0000),
        ("household_net_income", 2880.0000),
    ):
        values = sim.calculate(name, 2025)
        assert values[2] - values[1] == pytest.approx(cost, abs=0.001)


def test_check_tax_results_against_entered_allowance():
    # The entered allowance leaves £1,000 taxable without the pension.
    # £720 less £200 is due only when the supplied bill agrees.
    sim = households(
        [
            (
                "LONDON",
                [
                    (
                        1000,
                        3600,
                        {"personal_allowance": 0, "income_tax_pre_charges": tax},
                    )
                ],
            )
            for tax in (0, 200)
        ]
    )
    np.testing.assert_array_equal(sim.calculate(SHORTFALL, 2025), [520.0000, 0.0000])
