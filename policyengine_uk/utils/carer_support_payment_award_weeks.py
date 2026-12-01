from datetime import date, timedelta

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR, max_, where


WEEKLY_OVERLAP = "carer_support_payment_award_week_overlap"
WEEK = timedelta(weeks=1)


def annual_csp_parameters(parameters, period):
    # Annual situations use the rates in force on 30 April of the model year.
    return parameters(
        f"{period.start.year}-04-30"
    ).gov.social_security_scotland.carer_support_payment


def first_award_week(year):
    april = date(year, 4, 1)
    return april + timedelta(days=(6 - april.weekday()) % 7)


def dated_overlaps(person, period):
    known_periods = person.get_holder(WEEKLY_OVERLAP).get_known_periods()
    if not known_periods:
        return {}
    first = first_award_week(period.start.year)
    end = first_award_week(period.start.year + 1)
    return {
        day: person(WEEKLY_OVERLAP, input_period)
        for input_period in set(known_periods)
        if first <= (day := input_period.start.date) < end and day.weekday() == 6
    }


def dated_awards(person, period, parameters, pre_overlap):
    overlaps = dated_overlaps(person, period)
    if not overlaps:
        return None

    # Keep the existing gross eligibility and scale any supplied annual
    # pre-deduction amount over the award weeks at the applicable rates.
    annual_rate = annual_csp_parameters(parameters, period).rate * WEEKS_IN_YEAR
    full_year = np.asarray(annual_rate, dtype=pre_overlap.dtype)
    share = where(full_year > 0, pre_overlap / where(full_year > 0, full_year, 1), 0)
    dated = np.any([amount >= 0 for amount in overlaps.values()], axis=0)
    paid_total = person.empty_array()
    supplement_total = person.empty_array()
    sunday = first_award_week(period.start.year)
    end = first_award_week(period.start.year + 1)
    while sunday < end:
        csp = parameters(str(sunday)).gov.social_security_scotland.carer_support_payment
        paid = max_(share * csp.rate - max_(overlaps.get(sunday, 0), 0), 0)
        paid_total += paid
        supplement_total += where(paid > 0, csp.supplement, 0)
        sunday += WEEK
    return dated, paid_total, supplement_total
