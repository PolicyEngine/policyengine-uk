"""CTR miscellaneous-income ledgers retain natural income-tested relief facts.

SI 2012/2885 Sch 1 para 17(13) deducts tax on income taken into account;
Sch 6 Part 2 governs the tagged capital receipt below the income threshold.
https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/17
https://www.legislation.gov.uk/uksi/2012/2885/schedule/6/part/2
The baseline's basic-rate/Personal Allowance references are ITA 2007 ss 6, 35
and Finance Act 2023 s 5:
https://www.legislation.gov.uk/ukpga/2007/3/section/6
https://www.legislation.gov.uk/ukpga/2007/3/section/35
https://www.legislation.gov.uk/ukpga/2023/1/section/5/enacted
Actual total income 13,636 also rules out PTA under HM Treasury's explainer:
https://www.gov.uk/government/publications/pension-tax-allowance-explainer/pension-tax-allowance-explainer
"""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2027
CTR_TAX = "council_tax_reduction_income_tax_on_other_counted_income"
NATURAL_FACTS = {
    "taxable_miscellaneous_income": 600,
    "total_income": 13_636,
    "personal_allowance": 12_570,
    "pension_tax_allowance": 0,
    "marriage_allowance": 0,
    "income_tax_before_winter_fuel_payment_charge": 213.20,
}


def pensioner_simulation(*, tagged):
    person = {
        "age": {YEAR: 70},
        "state_pension": {YEAR: 13_036},
        "miscellaneous_income": {YEAR: 600},
    }
    if tagged:
        person.update(
            {
                "part_2_capital_income": {YEAR: 600},
                "part_2_capital_income_source": {YEAR: "MISCELLANEOUS_INCOME"},
                "part_2_capital_value": {YEAR: 10_000},
            }
        )
    return Simulation(
        situation={
            "people": {"pensioner": person},
            "benunits": {"benunit": {"members": ["pensioner"]}},
            "households": {
                "household": {
                    "members": ["pensioner"],
                    "region": {YEAR: "NORTH_WEST"},
                    "council_tax": {YEAR: 2_000},
                }
            },
        }
    )


def natural_relief_facts(simulation):
    return {
        variable: float(simulation.calculate(variable, YEAR)[0])
        for variable in NATURAL_FACTS
    }


def test_ordinary_miscellaneous_income_retains_natural_relief_facts():
    """Ordinary misc is counted: (13,036 + 600 - 12,570) x 20% = 213.20."""
    simulation = pensioner_simulation(tagged=False)
    facts = natural_relief_facts(simulation)
    assert facts == pytest.approx(NATURAL_FACTS, abs=0.01, rel=0)

    assert float(simulation.calculate(CTR_TAX, YEAR)[0]) == pytest.approx(
        213.20, abs=0.01, rel=0
    )
    assert natural_relief_facts(simulation) == pytest.approx(facts, abs=0.01, rel=0)
    assert simulation.branches == {}


def test_excluded_tagged_miscellaneous_income_retains_natural_relief_facts():
    """At 10,000 capital the tag is excluded: (13,036 - 12,570) x 20% = 93.20."""
    simulation = pensioner_simulation(tagged=True)
    facts = natural_relief_facts(simulation)
    assert facts == pytest.approx(NATURAL_FACTS, abs=0.01, rel=0)

    assert float(simulation.calculate(CTR_TAX, YEAR)[0]) == pytest.approx(
        93.20, abs=0.01, rel=0
    )
    assert natural_relief_facts(simulation) == pytest.approx(facts, abs=0.01, rel=0)
    assert simulation.branches == {}


def test_mixed_ordinary_and_tagged_miscellaneous_income_retains_relief_facts():
    """Separate claims price ordinary misc at213.20 and excluded tagged misc at93.20."""
    people = {
        name: {
            "age": {YEAR: 70},
            "state_pension": {YEAR: 13_036},
            "miscellaneous_income": {YEAR: 600},
        }
        for name in ("ordinary", "tagged")
    }
    people["tagged"].update(
        {
            "part_2_capital_income": {YEAR: 600},
            "part_2_capital_income_source": {YEAR: "MISCELLANEOUS_INCOME"},
            "part_2_capital_value": {YEAR: 10_000},
        }
    )
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {name: {"members": [name]} for name in people},
            "households": {
                name: {
                    "members": [name],
                    "region": {YEAR: "NORTH_WEST"},
                    "council_tax": {YEAR: 2_000},
                }
                for name in people
            },
        }
    )
    facts = {
        variable: simulation.calculate(variable, YEAR).tolist()
        for variable in NATURAL_FACTS
    }
    for variable, expected in NATURAL_FACTS.items():
        assert facts[variable] == pytest.approx(
            [expected, expected], abs=0.01, rel=0
        ), (
            variable,
            facts,
        )

    actual = simulation.calculate(CTR_TAX, YEAR).tolist()
    for variable, before in facts.items():
        assert simulation.calculate(variable, YEAR).tolist() == pytest.approx(
            before, abs=0.01, rel=0
        )
    assert simulation.branches == {}
    assert actual == pytest.approx([213.20, 93.20], abs=0.01, rel=0)


def test_tagged_miscellaneous_income_preserves_supplied_native_pc_assessment():
    """Preserve the assessed500, removing only213.20-93.20=120: deduction380."""
    simulation = pensioner_simulation(tagged=True)
    facts = natural_relief_facts(simulation)
    assert facts == pytest.approx(NATURAL_FACTS, abs=0.01, rel=0)

    assessment = "pension_credit_income_tax_without_earnings"
    simulation.set_input(assessment, YEAR, [500.0])
    assert simulation.get_array(assessment, YEAR).tolist() == [500.0]
    assert natural_relief_facts(simulation) == pytest.approx(facts, abs=0.01, rel=0)

    actual = float(simulation.calculate(CTR_TAX, YEAR)[0])
    assert simulation.get_array(assessment, YEAR).tolist() == [500.0]
    assert natural_relief_facts(simulation) == pytest.approx(facts, abs=0.01, rel=0)
    assert simulation.branches == {}
    assert actual == pytest.approx(380.0, abs=0.01, rel=0)
