from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import (
    HALF_PENNY,
    award_after_overlap,
    in_northern_ireland,
    total_above_nil,
    war_widows_pension_in,
)


def full_sda_award(person, period, parameters):
    """The year's award of a person who reports the allowance, before
    overlapping benefits."""
    reported = person("sda_reported", period) > 0
    # SDA recipients receive a basic rate, and potentially
    # an age-related addition. We assume they receive the highest
    # age-related addition.
    rate = parameters(period).gov.dwp.sda.maximum
    return reported * rate * WEEKS_IN_YEAR


class sda(Variable):
    value_type = float
    entity = Person
    label = "Severe Disablement Allowance"
    documentation = (
        "Severe Disablement Allowance payable after the overlapping benefits "
        "rules: State Pension, other contributory benefits and a war widow's or "
        "widower's pension come off it, and only the balance is paid. The model "
        "compares annual amounts, which gives the weekly rule's result where "
        "each benefit is paid at one rate all year. A State Pension that starts "
        "during the year takes nothing off the time before State Pension age. "
        "A full-year war pension reduces the balance on both sides of that "
        "date. The overlap assumes a qualifying service pension under SI "
        "1979/597 regulation 2 and Schedule 1. A survivor's pension based on "
        "length of service does not qualify, but the gross input cannot "
        "separate it. "
        "war_widows_pension_weeks and sda_overlapping_benefit_weeks give the "
        "weeks of other benefits paid for part of the year. A war widow's "
        "pension does not come off in Northern Ireland, whose own rule is still "
        "to be read. sda_pre_overlap is the entitlement."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/6",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/2",
        "https://www.legislation.gov.uk/uksi/1979/597/schedule/1",
    )

    def formula(person, period, parameters):
        if period.start.year < 2015:
            # No SDA rate in the model before 2015.
            return person.empty_array()
        award = full_sda_award(person, period, parameters)
        benefits = parameters(period).gov.dwp.sda.overlapping_benefits
        overlapping = total_above_nil(person, period, benefits)
        if "overlapping_state_pension" in benefits:
            # Months of the year from State Pension age, which is measured
            # from the middle of the year.
            months = (
                person("months_since_state_pension_age", period) + MONTHS_IN_YEAR / 2
            )
            starts = (months > 0) & (months < MONTHS_IN_YEAR)
            # Regs 4 and 6: only the balance for the months from pension
            # age can be lost. A year-round war pension takes the same
            # amount per week on both sides of that date. Two partial
            # periods have no dates to establish when they coincide.
            war, duration = war_widows_pension_in(person, period, overlapping, benefits)
            steady = starts & (duration == 1) & ~in_northern_ireland(person, period)
            balance = max_(award - where(steady, war, 0), 0)
            most = balance * where(starts, months / MONTHS_IN_YEAR, 1)
            pension = max_(person("overlapping_state_pension", period), 0)
            overlapping = overlapping - max_(pension - most, 0)
        war_pension, share = war_widows_pension_in(
            person, period, overlapping, benefits
        )
        left_out = where(in_northern_ireland(person, period), war_pension, 0)
        paid, _ = award_after_overlap(
            award, overlapping - left_out, war_pension - left_out, share, award_year=1
        )
        # The weeks without any of these benefits keep the whole award.
        weeks = np.clip(
            person("sda_overlapping_benefit_weeks", period), 0, WEEKS_IN_YEAR
        )
        paid = max_(paid, award * (1 - weeks / WEEKS_IN_YEAR))
        return where(paid < HALF_PENNY, 0, paid)
