"""Periods with constant income under IS Regulations 29, 31 and 32."""

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR


def income_periods(family, period, parameters):
    """Yield start, end and annualised income. Spells end together.

    A family has at most two claimants. Only the shortest and longest
    duration of each payment can therefore change its weekly income.
    """
    person = family.members
    member = person("is_claimant_or_partner", period)
    income = family("income_support_applicable_income", period)
    spells = []
    for name in (
        "statutory_maternity_pay",
        "statutory_paternity_pay",
        "maternity_allowance",
    ):
        weeks = person(name + "_weeks", period)
        maternity = name == "maternity_allowance"
        paid = (
            np.maximum(0, person(name if maternity else name + "_received", period))
            * member
        )
        if maternity:
            counted = family.project(
                family("income_support_counts_untaxed_benefits", period)
            )
            paid = paid * counted
            if not (paid > 0).any():
                continue
            if period.start.year >= 2015:
                rate = parameters(
                    period
                ).gov.dwp.tax_credits.means_test.statutory_parental_pay.weekly_rate
                weeks = np.where(weeks == -1, paid / max(rate, 0.01), weeks)
            # Move the displaced carer payment back to the weeks without
            # MA. Only the net increase in income belongs in the MA spell.
            if (
                "maternity_allowance"
                in parameters(period).gov.dwp.carers_allowance.overlapping_benefits
            ):
                explicit = (person("maternity_allowance_weeks", period) > 0) & (
                    person("carers_allowance_pre_overlap", period) > 0
                )
                carer = person("carers_allowance", period)
                fraction = weeks / WEEKS_IN_YEAR
                displaced = carer * fraction / np.where(fraction < 1, 1 - fraction, 1)
                paid = np.where(explicit, np.maximum(0, paid - displaced), paid)
        partial = (paid > 0) & (weeks > 0) & (weeks < WEEKS_IN_YEAR)
        if partial.any():
            spells.append(
                (
                    np.where(partial, paid, 0),
                    np.where(partial, weeks, WEEKS_IN_YEAR).astype(float),
                )
            )

    start = family.empty_array()
    end = start + 1
    if not spells:
        yield start, end, income
        return
    boundaries = [end]
    base = income.astype(float)
    for paid, weeks in spells:
        base -= family.sum(paid)
        boundaries.extend(
            [
                1 - family.min(weeks) / WEEKS_IN_YEAR,
                1 - family.max(weeks) / WEEKS_IN_YEAR,
            ]
        )
    # If the timed payments alone exceed net assessable income, the
    # deductions belong to their paid weeks. Preserve the annual total.
    gross = income - base
    net_share = np.where(base < 0, income / np.where(gross > 0, gross, 1), 1)
    for stop in np.sort(boundaries, axis=0):
        if (stop > start).any():
            current = np.maximum(0, base)
            for paid, weeks in spells:
                active = family.project(start) >= 1 - weeks / WEEKS_IN_YEAR
                current = current + net_share * family.sum(
                    active * paid * WEEKS_IN_YEAR / weeks
                )
            yield start, stop, current
        start = stop
