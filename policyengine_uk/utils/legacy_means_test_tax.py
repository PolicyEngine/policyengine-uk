"""How the legacy means tests split a person's Step 4 tax and Step 6 reductions.

``legacy_means_test_income_tax`` and ``rent_a_room_income_tax_after_reductions``
both read this split, so the two cannot share the reductions differently.
"""

import numpy as np
from policyengine_core import periods

from policyengine_uk.model_api import max_, min_
from policyengine_uk.utils.income_tax_reductions import applied_deficiency_by_source


def legacy_means_test_tax_split(person, period, parameters=None):
    """Split the Step 4 tax and Step 6 reductions between counted income and
    income from capital.

    Counted income carries the tax on earnings, pensions and taxable benefits
    (``earned_income_tax``) and the tax on taxable rent-a-room income
    (``rent_a_room_income_tax``). Income from capital carries the tax on
    savings, dividends and the rest of property income. The residential
    finance-cost reduction comes off the tax on property income left on the
    capital side. Deficiency relief comes off the income sources that generated
    it. The formula then shares general reductions in proportion to the Step 4
    tax left on each side.
    """
    rent_a_room_tax = person("rent_a_room_income_tax", period)
    property_tax = person("property_income_tax", period)
    earned_tax = person("earned_income_tax", period)
    savings_tax = person("savings_income_tax", period)
    dividend_tax = person("dividend_income_tax", period)
    counted = earned_tax + rent_a_room_tax
    capital_property_tax = max_(0, property_tax - rent_a_room_tax)
    capital = savings_tax + dividend_tax + capital_property_tax
    before_reductions = counted + capital
    reductions = min_(person("income_tax_reductions", period), before_reductions)
    finance_cost_relief = min_(
        person("property_finance_cost_relief", period),
        min_(capital_property_tax, reductions),
    )
    capital_deficiency = 0
    earned_deficiency = 0
    rent_deficiency = 0
    period = periods.period(period)
    if parameters is None:
        parameters = person.simulation.tax_benefit_system.get_parameters_at_instant
    income_tax = parameters(period).gov.hmrc.income_tax
    if "deficiency_relief_tax_reduction" in income_tax.step_6_tax_reductions:
        applied = min_(
            person("deficiency_relief_tax_reduction", period),
            max_(0, reductions - finance_cost_relief),
        )
        by_source = applied_deficiency_by_source(person, period, income_tax, applied)
        if by_source:
            # Rent-a-room income takes the same share of property relief
            # as it takes of property tax.
            rent_share = np.divide(
                rent_a_room_tax,
                property_tax,
                out=np.zeros_like(property_tax),
                where=property_tax > 0,
            )
            property_deficiency = by_source["property"]
            rent_deficiency = min_(rent_a_room_tax, property_deficiency * rent_share)
            capital_deficiency = (
                min_(savings_tax, by_source["savings"])
                + min_(dividend_tax, by_source["dividends"])
                + min_(
                    capital_property_tax - finance_cost_relief,
                    property_deficiency - rent_deficiency,
                )
            )
            earned_deficiency = min_(earned_tax, by_source["earned"])

    source_reductions = (
        finance_cost_relief + capital_deficiency + earned_deficiency + rent_deficiency
    )
    general_reductions = max_(0, reductions - source_reductions)
    capital_after_relief = capital - finance_cost_relief - capital_deficiency
    rent_after_relief = rent_a_room_tax - rent_deficiency
    tax_after_relief = before_reductions - source_reductions

    def share(tax):
        return np.divide(
            tax,
            tax_after_relief,
            out=np.zeros_like(tax_after_relief, dtype=float),
            where=tax_after_relief > 0,
        )

    return dict(
        rent_a_room_tax=rent_a_room_tax,
        counted=counted,
        capital=capital,
        before_reductions=before_reductions,
        reductions=reductions,
        finance_cost_relief=finance_cost_relief,
        general_reductions=general_reductions,
        capital_after_relief=capital_after_relief,
        capital_after_reductions=capital_after_relief
        - general_reductions * share(capital_after_relief),
        rent_a_room_after_reductions=rent_after_relief
        - general_reductions * share(rent_after_relief),
    )
