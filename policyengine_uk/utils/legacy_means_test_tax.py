"""How the legacy means tests split a person's Step 4 tax and Step 6 reductions.

``legacy_means_test_income_tax`` and ``rent_a_room_income_tax_after_reductions``
both read this split, so the two cannot share the reductions differently.
"""

import numpy as np

from policyengine_uk.model_api import add, max_, min_

# Benefits that are taxed (ITEPA 2003 s.660(1) Table A) but that the means
# tests do not count as the claimant's income: Income Support (IS Regs 1987
# Sch 9 paras 81 and 88), income-related ESA (ESA Regs 2008 Sch 8 paras 69 and
# 76), Pension Credit (SPC Regs 2002 reg 15(1)(ra) and (ri)), Housing Benefit
# (HB Regs 2006 Sch 5 paras 68 and 75; HB (SPC) Regs 2006 reg 29(1)(j)(xviib)
# and (xviiha)) and Scottish Council Tax Reduction (SSI 2012/319 reg
# 27(1)(j)(xxi) and (xxib); SSI 2021/249 reg 57(1)(b)(iv)).
TAXED_BUT_NOT_COUNTED_BENEFITS = (
    "carers_allowance_supplement",
    "scottish_carer_supplement",
)


def legacy_means_test_tax_split(person, period, *, earned_income_first=False):
    """Split the Step 4 tax and Step 6 reductions between counted income and
    income from capital.

    Counted income carries the tax on earnings, pensions and taxable benefits
    (``earned_income_tax``) and the tax on taxable rent-a-room income
    (``rent_a_room_income_tax``). Income from capital carries the tax on
    savings, dividends and the rest of property income. The residential
    finance-cost reduction comes off the tax on property income left on the
    capital side, and no further: any excess joins the general reductions,
    which the formula shares in proportion to the Step 4 tax left on each side.
    """
    rent_a_room_tax = person("rent_a_room_income_tax", period)
    property_tax = person("property_income_tax", period)
    earned_tax = person("earned_income_tax", period)
    counted = earned_tax + rent_a_room_tax
    capital_property_tax = max_(0, property_tax - rent_a_room_tax)
    capital = (
        add(person, period, ["savings_income_tax", "dividend_income_tax"])
        + capital_property_tax
    )
    before_reductions = counted + capital
    reductions = min_(person("income_tax_reductions", period), before_reductions)
    finance_cost_relief = min_(
        person("property_finance_cost_relief", period),
        min_(capital_property_tax, reductions),
    )
    general_reductions = reductions - finance_cost_relief
    capital_after_relief = capital - finance_cost_relief
    tax_after_relief = before_reductions - finance_cost_relief

    if earned_income_first:
        # Welsh working-age CTR has already applied reductions to tax on
        # earnings, pensions and benefits. Share only the unused balance
        # between rent and income from capital.
        general_reductions = max_(0, general_reductions - earned_tax)
        tax_after_relief = rent_a_room_tax + capital_after_relief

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
        rent_a_room_after_reductions=rent_a_room_tax
        - general_reductions * share(rent_a_room_tax),
    )
