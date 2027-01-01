import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp._tax_credit_periods import (
    parent_days,
)
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.variables.gov.dwp._tax_credit_rates import element_for_year


def _calendar_days(date_numbers):
    """Convert already validated YYYYMMDD dates to integer calendar days."""
    dates = np.asarray(date_numbers, dtype=np.int64)
    years, months, days = dates // 10000, dates // 100 % 100, dates % 100
    calendar_months = ((years - 1970) * 12 + months - 1).astype("datetime64[M]")
    return (
        calendar_months.astype("datetime64[D]") + (days - 1).astype("timedelta64[D]")
    ).astype(np.int64)


def _union_days_by_benunit(starts, ends, units, count, fiscal_days):
    """Union clipped day intervals per unit, without a persons-by-days grid.

    Inputs use offsets within one fiscal year. Sorting by unit/start lets a
    segmented running maximum identify the new days each interval covers.
    Packing the unit into the maximum resets it at every unit boundary.
    """
    result = np.zeros(count, dtype=np.int64)
    valid = ends > starts
    if not np.any(valid):
        return result
    starts, ends, units = starts[valid], ends[valid], units[valid]
    order = np.lexsort((starts, units))
    starts, ends, units = starts[order], ends[order], units[order]
    stride = fiscal_days + 1
    previous = np.empty(len(ends), dtype=np.int64)
    previous[0] = 0
    previous[1:] = np.maximum.accumulate(ends + units * stride)[:-1]
    same_unit = np.r_[False, units[1:] == units[:-1]]
    previous_end = np.where(same_unit, previous - units * stride, 0)
    newly_covered = np.maximum(0, ends - np.maximum(starts, previous_end))
    np.add.at(result, units, newly_covered)
    return result


def _historical_family_rate(benunit, period, parameters):
    """Unrounded FY-mean maximum component, conditional on annual assessment.

    Keep the model's annual claim/responsibility/qualification snapshot,
    but no child exists before birth. This is not SI 2002/2008 reg 8's
    upward-rounded daily monetary award or its historical family taper.
    """
    year = period.start.year
    if year < 2003:
        return benunit.empty_array()
    # Before 2015 the shared converter retains raw statutory dates. This
    # local component reads the named FY's 6 April law, never 1 January's law.
    p = parameters(f"{year}-04-06").gov.dwp.tax_credits.child_tax_credit
    person = benunit.members
    responsible = person(
        "is_child_or_qualifying_young_person_for_child_tax_credit", period
    )
    dates = np.asarray(birth_day(person, period), dtype=np.int64)
    births = _calendar_days(dates)
    start = np.datetime64(f"{year}-04-06", "D").astype(np.int64)
    end = np.datetime64(f"{year + 1}-04-06", "D").astype(np.int64)
    fiscal_days = int(end - start)
    units = np.asarray(benunit.members_entity_id, dtype=np.int64)[responsible]
    starts = np.maximum(0, births[responsible] - start)
    base_ends = np.full(len(starts), fiscal_days, dtype=np.int64)
    base_days = _union_days_by_benunit(
        starts, base_ends, units, benunit.count, fiscal_days
    )
    amount = p.elements.family_element * base_days
    baby_addition = p.elements.baby_addition
    if baby_addition:
        # Attainment is at the anniversary's start: a 29 February birth
        # attains one on 1 March, not 28 February (HMRC RDRM 22020; Age of
        # Legal Capacity (Scotland) Act 1991 s 6(2)). Do not change the shared
        # month-addition helper, whose programme conventions differ.
        first_birthdays = dates + 10000
        first_birthdays = np.where(
            dates % 10000 == 229, (dates // 10000 + 1) * 10000 + 301, first_birthdays
        )
        baby_ends = np.minimum(
            fiscal_days, _calendar_days(first_birthdays)[responsible] - start
        )
        baby_days = _union_days_by_benunit(
            starts, baby_ends, units, benunit.count, fiscal_days
        )
        amount = amount + baby_addition * baby_days
    rate = amount / fiscal_days
    if p.eligibility.family_element_birth_date_condition_applies:
        # The cutoff qualifies the family, not individual baby intervals.
        # A qualifying older child can unlock the later baby's full uplift.
        family_qualifies = benunit.any(
            responsible & (dates < p.eligibility.family_element_born_before)
        )
        rate = where(family_qualifies, rate, 0)
    return rate


class CTC_family_element(Variable):
    value_type = float
    entity = BenUnit
    label = "CTC maximum family-element contribution"
    documentation = (
        "For newly supported 2003–2014 model years, the unrounded nominal "
        "family rate averaged over the fiscal year beginning 6 April: the "
        "ordinary rate on days after any assessed qualifying child's birth, "
        "plus the pre 2011 baby uplift on the union of under-one intervals. "
        "Annual eligibility, claim and responsibility assessments are held "
        "constant while each child exists. This is not a rounded historical "
        "daily monetary award or a certification of the historical taper. "
        "From 2015 the daily rate is rounded up to the penny and counts "
        "from the first qualifying child's birth until the last qualifying "
        "child leaves the family element."
    )
    definition_period = YEAR
    reference = [
        "https://www.legislation.gov.uk/ukpga/2002/21/section/9",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/7",
        "https://www.legislation.gov.uk/uksi/2002/2007/regulation/1/made",
        "https://www.legislation.gov.uk/uksi/2011/1035/regulation/2/made",
        "https://www.gov.uk/hmrc-internal-manuals/tax-credits-manual/tcm0284260",
        "https://www.gov.uk/hmrc-internal-manuals/residence-domicile-and-remittance-basis/rdrm22020",
    ]
    unit = GBP
    defined_for = "is_CTC_eligible"

    def formula(benunit, period, parameters):
        # Keep the separate historical treatment of births.
        if period.start.year < 2015:
            return _historical_family_rate(benunit, period, parameters)
        p = parameters(period).gov.dwp.tax_credits.child_tax_credit
        if not p.eligibility.family_element_birth_date_condition_applies:
            return element_for_year(
                p.elements.family_element,
                period,
                parent_days(benunit, period, parameters),
            )

        person = benunit.members
        born_before = (
            birth_day(person, period) < p.eligibility.family_element_born_before
        )
        return element_for_year(
            p.elements.family_element,
            period,
            parent_days(benunit, period, parameters, born_before),
        )
