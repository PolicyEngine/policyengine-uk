from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    CPS_SPLIT_ELECTION,
    investment_gift_relief,
    supplied_tax_input,
)


def _pence(amount, *, deduction=False):
    """Highest income or lowest deduction in pence held as this float32."""
    held = np.asarray(amount, dtype=np.float32)
    value = held.astype(np.float64)
    nearest = np.rint(value * 100)
    # The rounding interval ends halfway to the adjacent float. Check the
    # endpoint itself because an exact tie can round to either neighbour.
    direction = np.float32(-np.inf if deduction else np.inf)
    adjacent = np.nextafter(held, direction).astype(np.float64)
    edge = (value + adjacent) * 50
    outer = np.ceil(edge) if deduction else np.floor(edge)
    outside = (outer / 100).astype(np.float32) != held
    outer += outside * (1 if deduction else -1)
    return np.minimum(nearest, outer) if deduction else np.maximum(nearest, outer)


class adjusted_net_income(Variable):
    value_type = float
    entity = Person
    label = "Adjusted net income"
    documentation = (
        "Income after relief for qualifying gifts of investments or property "
        "to charity (ITA 2007 s.431), gross Gift Aid and relieved pension "
        "contributions. The model deducts investment gifts and pension relief "
        "through allowances when calculating income charged to tax."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007, s. 58",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/58",
    )
    unit = GBP

    def formula(person, period, parameters):
        # ITA 2007 ss.23, 25 and 431 limit the gift to income left after
        # employee relief, before s.58 deducts Gift Aid and relief at source.
        income = person("net_income", period)
        relief = investment_gift_relief(person, period, parameters, income)
        aid = person("gift_aid_grossed_up", period)
        pension = person("pension_contributions_relief", period)
        ordinary = income - relief - aid - pension
        if not np.any(relief):
            return ordinary

        # Respect supplied totals and the CPS reform's pooled income. Otherwise
        # sum the components before the engine rounds their total to float32.
        total = _pence(income)
        if (
            CPS_SPLIT_ELECTION not in person.simulation.tax_benefit_system.variables
            and supplied_tax_input(person, "net_income", period) is None
            and supplied_tax_input(
                person, "net_income_before_trade_loss_relief", period
            )
            is None
        ):
            p = parameters(period).gov
            names = p.hmrc.income_tax.adjusted_net_income_components
            total = sum(_pence(person(name, period)) for name in names)
            if p.contrib.ubi_center.basic_income.interactions.include_in_taxable_income:
                total += _pence(person("basic_income", period))
            total = max_(
                0,
                total
                - _pence(person("trade_loss_relief_against_general_income", period)),
            )
        adjusted = (
            max_(0, total - _pence(relief, deduction=True))
            - _pence(aid, deduction=True)
            - _pence(pension, deduction=True)
        )
        adjusted = where(relief > 0, adjusted / 100, ordinary)
        if period.start.year == 2015:
            # Until #3598 brings in the dividend credit and rates of 2015-16.
            held = person("taxable_dividend_income", period) > 0
            adjusted = where(held, income - aid - pension, adjusted)
        return adjusted
