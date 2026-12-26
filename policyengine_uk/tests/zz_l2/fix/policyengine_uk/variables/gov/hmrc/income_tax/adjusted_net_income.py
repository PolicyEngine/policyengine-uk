from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    CPS_SPLIT_ELECTION,
    investment_gift_relief,
    supplied_tax_input,
)


def _pence(amount, deduction=False):
    """Whole pence. Where several pennies share a float32 value, take the one
    that leaves more income, except that a whole-pound entry stays as it is."""
    held = np.asarray(amount, dtype=np.float32)
    exact = held.astype(np.float64)
    pence = np.rint(exact * 100)
    whole = (exact == np.rint(exact)) & (np.abs(held) >= 262_144)
    step = -1 if deduction else 1
    for _ in range(3):
        further = pence + step
        same = (further / 100).astype(np.float32) == held
        pence = np.where(same & ~whole, further, pence)
    return pence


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
        if period.start.year == 2015:
            # ITTOIA 2005 ss.397-398: income includes the one-ninth dividend credit.
            total = total + np.rint(person("taxable_dividend_income", period).astype(np.float64) * 100 / 9)
        adjusted = max_(0, total - _pence(relief, True)) - _pence(aid, True) - _pence(pension, True)
        return where(relief > 0, adjusted / 100, ordinary)
