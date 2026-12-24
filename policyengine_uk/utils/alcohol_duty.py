"""Alcohol duty as charged before 1 August 2023.

The Alcoholic Liquor Duties Act 1979 charged beer and spirits on the alcohol in
them, and cider and wine on their volume, in steps of strength. Finance (No. 2)
Act 2023 replaced it. Each function returns pounds per litre of drink.

What counts as beer, cider, wine or spirits comes from section 44 and Schedule 6
of the 2023 Act, which HMRC's paper on the reform says replaced the 1979 Act's
definitions without amending them: nothing is charged at 1.2% or less, and cider
ends below 8.5%.
"""

from policyengine_core.model_api import select, where

from policyengine_uk.utils.excise import fiscal_year_segments

LITRES_PER_HECTOLITRE = 100


def alcohol_duty_segments(parameters, year):
    """Yield (rates under both Acts, share of the fiscal year)."""
    duty = parameters.gov.hmrc.alcohol_duty
    return fiscal_year_segments(
        {
            **duty.rates.children,
            **duty.rates_before_august_2023.children,
            "charged_on_strength": duty.charged_on_strength,
        },
        year,
    )


def old_beer_duty(rates, p, abv):
    """Sections 36 and 37. Beer above 22% was charged as spirits are."""
    limits = p.strength_limits_before_august_2023
    rate = select(
        [
            abv <= p.taxable_abv,
            abv <= limits.lower_strength_beer,
            abv <= limits.high_strength_beer,
            abv <= p.spirits_abv,
        ],
        [
            0,
            rates.lower_strength_beer,
            rates.general_beer,
            rates.general_beer + rates.high_strength_beer,
        ],
        default=rates.spirits_and_wine_above_22,
    )
    return abv * rate


def old_spirits_duty(rates, p, abv):
    """Section 5."""
    return where(abv <= p.taxable_abv, 0, abv * rates.spirits_and_wine_above_22)


def old_wine_duty(rates, p, abv, sparkling_share):
    """Schedule 1, for wine and made-wine."""
    limits = p.strength_limits_before_august_2023
    sparkling = where(
        abv < limits.sparkling_wine,
        rates.sparkling_wine_5_5_to_8_5,
        rates.sparkling_wine_8_5_to_15,
    )
    per_hectolitre = select(
        [
            abv <= p.taxable_abv,
            abv <= limits.wine_lower,
            abv <= limits.wine_middle,
            abv <= limits.wine_upper,
            abv <= limits.fortified_wine,
        ],
        [
            0,
            rates.wine_up_to_4,
            rates.wine_4_to_5_5,
            rates.still_wine_5_5_to_15 * (1 - sparkling_share)
            + sparkling * sparkling_share,
            rates.wine_15_to_22,
        ],
        default=0,
    )
    return where(
        abv > limits.fortified_wine,
        abv * rates.spirits_and_wine_above_22,
        per_hectolitre / LITRES_PER_HECTOLITRE,
    )


def old_cider_duty(rates, p, abv, sparkling):
    """Section 62(1A). From 8.5% the drink is not cider but a fermented drink of
    another kind (2023 Act, Schedule 6, paragraphs 5(d) and 12), then called
    made-wine."""
    limits = p.strength_limits_before_august_2023
    if sparkling:
        per_hectolitre = where(
            abv <= limits.strong_sparkling_cider,
            rates.ordinary_cider,
            rates.strong_sparkling_cider,
        )
    else:
        per_hectolitre = select(
            [abv < limits.middle_strength_cider, abv <= limits.high_strength_cider],
            [rates.ordinary_cider, rates.middle_strength_still_cider],
            default=rates.high_strength_still_cider,
        )
    return select(
        [abv <= p.taxable_abv, abv < limits.cider],
        [0, per_hectolitre / LITRES_PER_HECTOLITRE],
        default=old_wine_duty(rates, p, abv, 1 if sparkling else 0),
    )
