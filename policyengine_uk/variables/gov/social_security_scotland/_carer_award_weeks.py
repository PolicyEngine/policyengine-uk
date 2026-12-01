from typing import NamedTuple

import numpy as np

from policyengine_uk.model_api import DAY, max_, where


class CarerAwardWeeks(NamedTuple):
    has_schedule: np.ndarray
    underlying: np.ndarray
    overlap: np.ndarray
    payment: np.ndarray
    payable_weeks: np.ndarray


def carer_award_weeks(person, period):
    """Summarise paired Sunday inputs for each person in the fiscal year."""
    simulation = person.simulation
    branch = simulation.branch_name
    award = person.get_holder("carer_support_payment_pre_overlap_weekly")
    overlap = person.get_holder("carer_support_payment_overlapping_benefits_weekly")
    year = period.start.year
    fiscal_start = (year, 4, 6)
    fiscal_end = (year + 1, 4, 6)
    dates = set(award.get_input_periods(branch)) | set(
        overlap.get_input_periods(branch)
    )
    weeks = sorted(
        week
        for week in dates
        if week.unit == DAY
        and week.size == 1
        and fiscal_start <= week.start < fiscal_end
        and week.start.date.weekday() == 6
    )
    if not weeks:
        return None

    has_pair = np.zeros(person.count, dtype=bool)
    has_unpaired_input = np.zeros(person.count, dtype=bool)
    underlying = np.zeros(person.count)
    overlapping = np.zeros(person.count)
    payment = np.zeros(person.count)
    payable_weeks = np.zeros(person.count, dtype=int)
    for week in weeks:
        award_input = award.get_array(week, branch)
        overlap_input = overlap.get_array(week, branch)
        if award_input is None:
            award_input = award.default_array()
        if overlap_input is None:
            overlap_input = overlap.default_array()

        has_award = award_input >= 0
        has_overlap = overlap_input >= 0
        paired = has_award & has_overlap
        has_pair |= paired
        has_unpaired_input |= has_award ^ has_overlap
        cash = where(paired, max_(award_input - overlap_input, 0), 0)
        underlying += where(paired, award_input, 0)
        overlapping += where(paired, overlap_input, 0)
        payment += cash
        payable_weeks += cash > 0

    return CarerAwardWeeks(
        has_pair & ~has_unpaired_input, underlying, overlapping, payment, payable_weeks
    )
