"""Periods with constant income under IS Regulations 29, 31 and 32."""

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR
from policyengine_uk.variables.household.demographic.country import Country


def counts_maternity_allowance(family, period):
    """NI SR 1987/459 reg 40 and Sch 9 count MA independently of GB premiums.

    There mixed-age couples keep the earlier means test, and get no pensioner
    premium (Sch 2 para 9), while the model leaves their other payments out."""
    person = family.members
    pensioner = family.any(
        person("is_claimant_or_partner", period)
        & person("has_attained_state_pension_credit_qualifying_age", period)
    )
    return family("income_support_counts_untaxed_benefits", period) | (
        (family.household("country", period) == Country.NORTHERN_IRELAND) & ~pensioner
    )


def statutory_pay_weeks(person, name, period):
    """The entered weeks of a person's statutory pay, or the whole year where
    the person also has wages.

    Statutory pay isn't due for a week with work for the employer (SSCBA 1992
    ss. 165(4) and 171ZE(5)), so the wages belong to other weeks. No entry says
    how many, so the family's income is then compared by the year."""
    weeks = person(name + "_weeks", period)
    return np.where(person("employment_income", period) > 0, WEEKS_IN_YEAR, weeks)


def income_periods(family, period, parameters):
    """Yield start, end and annualised income.

    The adults' spells end together. One person's payments follow one another,
    because nobody gets two of them for the same week. A family has at most
    two claimants, so the first and last start and end of each payment are all
    the points at which its weekly income can change.
    """
    person = family.members
    member = person("is_claimant_or_partner", period)
    income = family("income_support_applicable_income", period)
    spells = []
    taken = person.empty_array().astype(float)
    for name in (
        "statutory_maternity_pay",
        "statutory_paternity_pay",
        "maternity_allowance",
    ):
        maternity = name == "maternity_allowance"
        weeks = (
            person(name + "_weeks", period)
            if maternity
            else statutory_pay_weeks(person, name, period)
        )
        paid = (
            np.maximum(0, person(name if maternity else name + "_received", period))
            * member
        )
        if maternity:
            counted = family.project(counts_maternity_allowance(family, period))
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
            length = np.where(partial, weeks, 0).astype(float) / WEEKS_IN_YEAR
            finish = np.maximum(1 - taken, length)
            taken = taken + length
            spells.append((np.where(partial, paid, 0), partial, length, finish))

    start = family.empty_array()
    end = start + 1
    if not spells:
        yield start, end, income
        return
    boundaries = [end]
    base = income.astype(float)
    for paid, partial, length, finish in spells:
        base -= family.sum(paid)
        # Children and others without the payment have no boundary.
        for point in (finish - length, finish):
            boundaries.append(family.min(np.where(partial, point, 1)))
            boundaries.append(family.max(np.where(partial, point, 0)))
    # If the timed payments alone exceed net assessable income, the
    # deductions belong to their paid weeks. Preserve the annual total.
    gross = income - base
    net_share = np.where(base < 0, income / np.where(gross > 0, gross, 1), 1)
    for stop in np.sort(boundaries, axis=0):
        if (stop > start).any():
            current = np.maximum(0, base)
            middle = family.project((start + stop) / 2)
            for paid, partial, length, finish in spells:
                active = partial & (middle > finish - length) & (middle < finish)
                current = current + net_share * family.sum(
                    active * paid / np.where(partial, length, 1)
                )
            yield start, stop, current
        start = stop
