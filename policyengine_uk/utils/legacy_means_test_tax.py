"""How the legacy means tests split a person's Step 4 tax and Step 6 reductions.

``legacy_means_test_income_tax`` and ``rent_a_room_income_tax_after_reductions``
both read this split, so the two cannot share the reductions differently.
"""

import numpy as np

from policyengine_uk.model_api import add, max_, min_, where


def legacy_means_test_tax_split(person, period):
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
    counted = person("earned_income_tax", period) + rent_a_room_tax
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


def main_band_class_4(profit, scale, assessment_year_fraction=1):
    """Apply the main rate to profit and limits for the same assessment period."""
    lower = scale.components[1].threshold * assessment_year_fraction
    upper = scale.components[2].threshold * assessment_year_fraction
    return scale.components[1].rate * max_(0, min_(profit, upper) - lower)


def legacy_notional_class_4(person, period, parameters, claim_date=None):
    """Price Class 4 on annualised chargeable profit for a legacy means test.

    Councils use the assessment year's scale. Income Support uses the original
    claim's scale when the schedule covers the date. Annualising a short
    assessment’s profit before applying the annual limits gives the same
    annual deduction as
    prorating both limits, calculating the deduction and then annualising it.
    """
    year = period.start.year
    profit = person("self_employment_income", period)
    scale = parameters(period).gov.hmrc.national_insurance.class_4.contribution_scale
    deduction = main_band_class_4(profit, scale)
    if claim_date is not None:
        calendar_year = claim_date.astype("datetime64[Y]")
        april = calendar_year.astype("datetime64[M]") + np.timedelta64(3, "M")
        tax_year_start = april.astype("datetime64[D]") + np.timedelta64(5, "D")
        tax_year = calendar_year.astype(int) + 1970 - (claim_date < tax_year_start)
        earlier_years = tax_year[(tax_year < year) & ~np.isnat(claim_date)]
        for claim_year in np.unique(earlier_years):
            claim_scale = parameters(
                str(claim_year)
            ).gov.hmrc.national_insurance.class_4.contribution_scale
            if claim_scale.components[1].rate is None:
                continue
            deduction = where(
                tax_year == claim_year,
                main_band_class_4(profit, claim_scale),
                deduction,
            )
    return where(person("ni_class_4_liable", period), deduction, 0)


def income_support_class_2(person, period, parameters):
    """Deduct Class 2 from trade profit for assessment years before April 2024."""
    deduct = parameters(period).gov.dwp.income_support.means_test.deduct_class_2
    return where(
        deduct & (person("self_employment_income", period) > 0),
        person("ni_class_2", period),
        0,
    )
