from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import (
    award_after_overlap,
    award_share,
    carer_support_payable_weeks,
    war_widows_pension_in,
)


class carer_additional_person_payment(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = GBP
    label = "Carer Additional Person Payment"
    documentation = (
        "From 15 March 2026, each additional qualifying person brings a "
        "tax-exempt payment for each week Carer Support Payment remains "
        "payable after overlap. Supply carer_additional_person_weeks for "
        "known award weeks. Otherwise we use a part-year pre-overlap award "
        "or divide paid CSP by its reduced weekly rate for steady overlap "
        "and by the unreduced rate otherwise. A part-year award gives its own "
        "weeks only where the overlap can be steady: State Pension when paid "
        "CSP is what a steady pension leaves, or other benefits that take at "
        "most half of the award. Otherwise we divide paid CSP by the "
        "unreduced rate. A war widow's pension counts as steady for the weeks "
        "in war_widows_pension_weeks: the award weeks in which it leaves "
        "nothing don't count. "
        "Entered Maternity Allowance weeks take precedence over annual "
        "estimates where the amounts identify the payable weeks, including "
        "separate main-rate ESA weeks confirmed by paid CSP. "
        "Annual amounts cover 52 weeks. "
        "The annual snapshot first includes the payment in "
        "2026-27 and misses the March 2026 start."
    )
    reference = [
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/14B",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
        "https://www.legislation.gov.uk/uksi/2026/93/made",
        "https://www.legislation.gov.uk/uksi/2026/246/made",
    ]

    def formula(person, period, parameters):
        scotland = parameters(period).gov.social_security_scotland
        count = max_(person("carer_additional_people_count", period), 0)
        paid = person("carer_support_payment", period)
        gross = person("carer_support_payment_pre_overlap", period)
        overlap = person("carer_support_payment_overlapping_benefits", period)
        csp = scotland.carer_support_payment
        rate = csp.rate
        # The model calculates a full year or zero before overlap. A smaller
        # positive gross award therefore supplies its own duration.
        full = np.asarray(rate * WEEKS_IN_YEAR, dtype=gross.dtype)
        # Recover pennies before subtraction, especially near full overlap.
        # Compare annual amounts before division: £4,495.40 / 52 can
        # round just below £86.45 and turn one reported week into 52.
        annual_rate = np.round(rate * WEEKS_IN_YEAR, 2)
        annual_net = annual_rate - np.round(overlap.astype(float), 2)
        net_rate = annual_net / WEEKS_IN_YEAR
        safe_rate = where(rate > 0, rate, 1)
        # Allow £1 for rounding when checking whether constant overlap fits.
        # Compare in the stored payment dtype so an exact £1 excess fits.
        limit = np.asarray(annual_net + 1, dtype=paid.dtype)
        state_pension = person(
            "carer_support_payment_overlapping_state_pension", period
        )
        war_pension, war_share = war_widows_pension_in(
            person, period, overlap, csp.overlapping_benefits
        )
        # A war widow's pension paid all year is as steady as State Pension.
        pension = state_pension + where(war_share == 1, war_pension, 0)
        # Compare annual amounts because £2,247.70 / 52 rounds below £43.225.
        # ESA and JSA stop payment in their weeks, and Maternity Allowance lasts at most 39 weeks.
        steady = (overlap <= pension) | (annual_net >= annual_rate / 2)
        constant = steady & (net_rate > 0) & (paid <= limit)
        estimated = paid / where(constant, net_rate, safe_rate)
        full_award = steady & (gross == full) & (paid == gross - overlap)
        # ESA at the rate from age 25 stops payment in its weeks, and so does a
        # full State Pension. Then the paid amount shows how many weeks are left
        # of a part-year award. A pension that is steady all year takes the
        # award's share of the year from it, and a pension that is paid only
        # within the award takes all of its amount. Allow £1 for rounding.
        shared = gross - overlap * gross / where(full > 0, full, 1)
        pension_fits = (abs(paid - shared) <= 1) | (abs(paid - (gross - overlap)) <= 1)
        # Any other benefit that takes at most half of the award leaves at
        # least half of its weeks.
        other_fits = (paid <= shared + 1) & (overlap <= gross / 2)
        whole_award = where(overlap <= pension, pension_fits, other_fits)
        part_year = where(whole_award, gross, min_(paid, gross)) / safe_rate
        estimated = where(
            (gross > 0) & (gross < full),
            part_year,
            where(full_award, WEEKS_IN_YEAR, estimated),
        )
        # The weeks of a war widow's pension are known. Where the payment is what
        # it leaves, count the award weeks with something left (reg. 14B(1)(a)),
        # as scottish_carer_supplement does.
        left, weeks_left = award_after_overlap(
            gross, overlap, war_pension, war_share, award_share(gross, rate)
        )
        war_weeks_known = (
            (war_pension > 0)
            & (gross > 0)
            & (overlap <= state_pension + war_pension)
            & (abs(paid - left) <= 1)
        )
        estimated = where(war_weeks_known, gross / safe_rate * weeks_left, estimated)
        estimated = carer_support_payable_weeks(
            person, period, parameters, gross, paid, overlap, estimated
        )
        supplied = person("carer_additional_person_weeks", period)
        weeks = min_(where(supplied >= 0, supplied, estimated), WEEKS_IN_YEAR)
        return where(
            (paid > 0) & (rate > 0),
            count * weeks * scotland.carer_additional_person_payment.rate,
            0,
        )
