"""Scalar parameters in allowance aggregates must retain Core's public contract.

The extra or subtracted personal allowance below is a synthetic reform. Core
allows scalar parameter paths alongside variables in literal adds/subtracts
lists, or in parameters holding those lists. The resulting allowance must also
work when the Marriage Allowance rate test reads it.

For the 2026 London couple, the non-earner can transfer 10% of the £12,570
personal allowance, rounded up to £1,260 (ITA 2007 s. 55B(4)-(5)). Section
55B(1) and (3) gives a £252 reduction at the 20% basic rate. With only pay,
there is one income component against which to set deductions (s. 25(2)).
At £30,000 pay, adding another £12,570 leaves £4,860 taxable: £972 less £252
is £720. Subtracting £12,570 from the usual allowance leaves no deduction:
£6,000 less £252 is £5,748. At £70,000 pay, the doubled allowance leaves
£44,860 taxable: £37,700 at 20% plus £7,160 at 40% is £10,404. Higher-rate
liability prevents the Marriage Allowance reduction under s. 55B(2)(b).

The model elects only where giving up £1,260 of allowance lowers the couple's
tax. In three of the reforms and inputs below it would not elect. Subtracting
£12,570 leaves the partner no allowance to give up, so the model taxes them on
the £1,260: the £252 cost cancels the £252 saved. A supplied total, or a sum
without the personal allowance, does not fall when the partner gives allowance
up, so the model cannot weigh the cost. Those cases supply the partner's
election, which needs no tax saving (s. 55C(1)), so that the reduction and the
tax still depend on the aggregate. They also check the recipient's rate test,
which the model does not apply to a supplied election.

Sources:
https://www.legislation.gov.uk/ukpga/2007/3/section/25
https://www.legislation.gov.uk/ukpga/2007/3/section/35
https://www.legislation.gov.uk/ukpga/2007/3/section/55B
https://www.legislation.gov.uk/ukpga/2007/3/section/55C
https://www.gov.uk/income-tax-rates (2026-27 rates and allowances)
"""

import pytest
from policyengine_core.parameters import Parameter
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
PERSONAL_ALLOWANCE_PARAMETER = (
    "gov.hmrc.income_tax.allowances.personal_allowance.amount"
)
MISSING_OPERAND = "test_missing_allowance_operand"


def married_couple(pay=30_000, supplied_allowances=None, partner_elects=False):
    recipient = {
        "age": {YEAR: 40},
        "marital_status": {YEAR: "MARRIED"},
        "employment_income": {YEAR: pay},
        "uses_property_allowance": {YEAR: False},
    }
    if supplied_allowances is not None:
        recipient["allowances"] = {YEAR: supplied_allowances}
    partner = {
        "age": {YEAR: 40},
        "marital_status": {YEAR: "MARRIED"},
        "uses_property_allowance": {YEAR: False},
    }
    if partner_elects:
        partner["makes_marriage_allowance_election"] = {YEAR: True}
    return {
        "people": {"recipient": recipient, "partner": partner},
        "benunits": {
            "couple": {
                "members": ["recipient", "partner"],
                "is_married": {YEAR: True},
            }
        },
        "households": {
            "household": {
                "members": ["recipient", "partner"],
                "region": {YEAR: "LONDON"},
            }
        },
    }


def allowance_aggregate_reform(operation, parameter_held, operand=None):
    if operand is None:
        operand = PERSONAL_ALLOWANCE_PARAMETER

    class change_allowance_aggregate(Reform):
        def apply(self):
            added = list(self.variables["allowances"].adds)
            subtracted = []
            if operation == "add":
                added.append(operand)
            else:
                subtracted.append(operand)

            def operands_attribute(attribute, operands):
                if not parameter_held:
                    return operands
                name = f"test_income_tax_allowance_{attribute}"
                path = f"gov.contrib.{name}"
                self.parameters.gov.contrib.add_child(
                    name,
                    Parameter(path, data={"values": {"2026-01-01": operands}}),
                )
                return path

            plus = operands_attribute("adds", added)
            minus = operands_attribute("subtracts", subtracted)

            class allowances(Variable):
                adds = plus
                subtracts = minus

            self.update_variable(allowances)

    return change_allowance_aggregate


@pytest.mark.parametrize(
    "parameter_held", [False, True], ids=["literal", "parameter-held"]
)
@pytest.mark.parametrize(
    "operation, expected_allowances, expected_tax",
    [("add", 25_140, 720), ("subtract", 0, 5_748)],
)
@pytest.mark.parametrize("output", ["marriage_allowance_tax_reduction", "income_tax"])
def test_scalar_parameter_allowances_reach_tax_outputs(
    parameter_held, operation, expected_allowances, expected_tax, output
):
    simulation = Simulation(
        situation=married_couple(partner_elects=operation == "subtract"),
        reform=allowance_aggregate_reform(operation, parameter_held),
    )
    # Prove Core accepted the aggregate before the rate test reads its parts.
    assert simulation.calculate("allowances", YEAR)[0] == expected_allowances
    expected = 252 if output == "marriage_allowance_tax_reduction" else expected_tax
    assert simulation.calculate(output, YEAR)[0] == pytest.approx(
        expected, rel=0, abs=0.01
    )
    # The rate test reads the same allowances: £4,860 or £30,000 of
    # taxable pay is under the £37,700 basic rate limit.
    assert simulation.calculate("meets_marriage_allowance_income_conditions", YEAR)[0]


@pytest.mark.parametrize(
    "parameter_held", [False, True], ids=["literal", "parameter-held"]
)
def test_scalar_parameter_allowances_keep_higher_rate_recipient_ineligible(
    parameter_held,
):
    simulation = Simulation(
        situation=married_couple(pay=70_000),
        reform=allowance_aggregate_reform("add", parameter_held),
    )
    assert simulation.calculate("allowances", YEAR)[0] == 25_140
    assert simulation.calculate("marriage_allowance_tax_reduction", YEAR)[0] == 0
    assert simulation.calculate("income_tax", YEAR)[0] == pytest.approx(
        10_404, rel=0, abs=0.01
    )


def test_default_allowances_keep_the_marriage_allowance_reduction():
    simulation = Simulation(situation=married_couple())
    assert simulation.calculate("allowances", YEAR)[0] == 12_570
    assert simulation.calculate("marriage_allowance_tax_reduction", YEAR)[0] == 252
    # (£30,000 - £12,570) x 20% - £252 = £3,234.
    assert simulation.calculate("income_tax", YEAR)[0] == pytest.approx(
        3_234, rel=0, abs=0.01
    )


@pytest.mark.parametrize(
    "operation, parameter_held",
    [("add", False), ("subtract", True)],
    ids=["literal-adds", "parameter-held-subtracts"],
)
def test_invalid_allowance_operand_still_raises(operation, parameter_held):
    simulation = Simulation(
        situation=married_couple(),
        reform=allowance_aggregate_reform(operation, parameter_held, MISSING_OPERAND),
    )
    with pytest.raises(ValueError, match=MISSING_OPERAND):
        simulation.calculate("allowances", YEAR)


@pytest.mark.parametrize("input_source", ["situation", "set-input"])
def test_supplied_allowances_override_parameter_containing_aggregate(input_source):
    simulation = Simulation(
        situation=married_couple(
            supplied_allowances=20_000 if input_source == "situation" else None,
            partner_elects=True,
        ),
        reform=allowance_aggregate_reform("add", parameter_held=True),
    )
    if input_source == "set-input":
        simulation.set_input("allowances", YEAR, [20_000, 12_570])
    assert simulation.calculate("allowances", YEAR)[0] == 20_000
    assert simulation.calculate("marriage_allowance_tax_reduction", YEAR)[0] == 252
    # The supplied deduction gives (£30,000 - £20,000) x 20% - £252 = £1,748.
    assert simulation.calculate("income_tax", YEAR)[0] == pytest.approx(
        1_748, rel=0, abs=0.01
    )
    # The rate test reads the same allowances: £10,000 of taxable pay is
    # under the £37,700 basic rate limit.
    assert simulation.calculate("meets_marriage_allowance_income_conditions", YEAR)[0]


@pytest.mark.parametrize(
    "parameter_held", [False, True], ids=["literal", "parameter-held"]
)
def test_sole_scalar_parameter_allowances_keep_person_shape_and_rounding_bound(
    parameter_held,
):
    """A sole scalar broadcasts to both spouses and keeps its own nil bound.

    The synthetic allowance's extra penny leaves a nonzero float32 storage
    error. Its aggregate retains that error while the scalar itself has none.
    """
    import numpy as np
    from policyengine_core import periods

    from policyengine_uk.utils.income_tax_allocation import _held_error

    amount = 12_570.01
    scalar_name = "test_sole_scalar_allowance"
    scalar_path = f"gov.contrib.{scalar_name}"

    class sole_scalar_allowance(Reform):
        def apply(self):
            self.parameters.gov.contrib.add_child(
                scalar_name,
                Parameter(scalar_path, data={"values": {"2026-01-01": amount}}),
            )
            components = [scalar_path]
            if parameter_held:
                list_name = "test_sole_scalar_allowance_components"
                list_path = f"gov.contrib.{list_name}"
                self.parameters.gov.contrib.add_child(
                    list_name,
                    Parameter(list_path, data={"values": {"2026-01-01": components}}),
                )
                components = list_path

            class allowances(Variable):
                adds = components
                subtracts = []

            self.update_variable(allowances)

    simulation = Simulation(
        situation=married_couple(partner_elects=True), reform=sole_scalar_allowance
    )
    held = simulation.calculate("allowances", YEAR)
    assert held.shape == (2,)
    np.testing.assert_array_equal(held, np.full(2, amount, dtype=np.float32))

    period = periods.period(YEAR)
    person = simulation.populations["person"]
    parameters = simulation.tax_benefit_system.parameters(period.start)
    income_tax = parameters.gov.hmrc.income_tax
    known = {}
    bound = _held_error(person, period, income_tax, "allowances", known)
    assert known[scalar_path].shape == ()
    assert known[scalar_path] == 0
    expected_error = np.abs(held.astype(np.float64) - amount)
    assert np.all(expected_error > 0)
    assert bound.shape == (2,)
    np.testing.assert_array_equal(bound, expected_error)

    assert simulation.calculate("marriage_allowance_tax_reduction", YEAR)[0] == 252
    # The synthetic deduction leaves (£30,000 - £12,570.01) x 20% - £252.
    tax = simulation.calculate("income_tax", YEAR)
    assert tax.shape == (2,)
    np.testing.assert_allclose(
        tax, [(30_000 - amount) * 0.2 - 252, 0], rtol=0, atol=0.01
    )
    # The rate test reads the same allowances: £17,429.99 of taxable pay
    # is under the £37,700 basic rate limit.
    assert simulation.calculate("meets_marriage_allowance_income_conditions", YEAR)[0]
