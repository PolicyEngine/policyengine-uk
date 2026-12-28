from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.overlapping_benefits import (
    award_after_overlap,
    war_widows_pension_in,
)
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.variables.household.demographic.country import Country

# A war widow's pension can leave nothing to pay in some weeks, and the inputs
# don't say which. Over all positions of an unbroken pension in the year, with
# the dates in the first or second week and 26 weeks later, most leave both
# payments up to 17 weeks, April's alone from 18 to 48 weeks and neither from
# 51. At 49 and 50 weeks it depends on the first date.
WEEKS_FOR_BOTH_PAYMENTS = 35
WEEKS_FOR_ONE_PAYMENT = 3


class carers_allowance_supplement(Variable):
    value_type = float
    entity = Person
    label = "Carer's Allowance Supplement"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Two payments a year to people in Scotland who get Carer's Allowance "
        "on a qualifying date, one in April and one in October. Carer Support "
        "Payment also qualified from April 2024 until 14 March 2026. It "
        "started on 19 November 2023, after the last qualifying date of "
        "2023-24, and an award backdated before that day counts as Carer's "
        "Allowance until then. From 15 March 2026 Carer Support Payment comes "
        "with the weekly Scottish Carer Supplement instead "
        "(scottish_carer_supplement). Only people who still get Carer's "
        "Allowance itself, under a saving for people aged 65 or over in 2002, "
        "keep this payment, so from 2026-27 the model pays it only on "
        "carers_allowance in Scotland with no Carer Support Payment. The "
        "person must have been born on or before 27 October 1937. A few "
        "people whose Carer Support Payment was running on after a death or a "
        "move on 14 March 2026 also keep it. For these saved awards in 2026-27, "
        "enter carers_allowance_supplement and set scottish_carer_supplement "
        "to zero. They do not transfer to the weekly supplement, which the "
        "model would otherwise calculate from Carer Support Payment. "
        "The model has annual amounts and no dates. An award for the whole "
        "year counts as receipt on both qualifying dates: one that the model "
        "works out, or an entered one within 1% (or a halfpenny a week) of 52 "
        "weeks at the weekly rate less any overlapping benefit. War widow's "
        "pension comes off only in the weeks it is paid for "
        "(war_widows_pension_weeks). Where it leaves nothing to pay in some "
        "weeks, the model takes the payments that most positions of those "
        "weeks in the year leave: both for up to 17 weeks, April's alone for "
        "18 to 49, and none beyond. "
        "The dates are 26 weeks apart, so an entered award worth more than 26 full "
        "weeks but less than the year brings October's payment alone, and a "
        "smaller one brings none. Where the award covered only part of the "
        "year or had a break, or a war widow's pension left nothing to pay in "
        "some weeks, enter carers_allowance_supplement: the payment "
        "for the date or dates it covered, or 0 if it covered neither. It "
        "leaves out people who live abroad. The supplement is taxable from "
        "2018-19, and the income-related benefits don't count it."
    )
    reference = (
        "https://www.legislation.gov.uk/asp/2018/9/section/81",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/20/2023-11-19",
        "https://www.legislation.gov.uk/ssi/2025/340/schedule/1/paragraph/2/made",
        "https://www.legislation.gov.uk/ssi/2025/340/regulation/6/made",
        "https://www.legislation.gov.uk/uksi/2002/1457/article/4/made",
        "https://www.legislation.gov.uk/ukpga/2019/1/section/12",
        "https://www.mygov.scot/carers-allowance-supplement",
    )

    def formula_2018(person, period, parameters):
        year = period.start.year
        scotland = person.household("country", period) == Country.SCOTLAND
        # Section 81(2) of the 2018 Act, before and after SSI 2025/340.
        allowance = person("carers_allowance", period)
        support = person("carer_support_payment", period)
        rate = parameters(period).gov.dwp.carers_allowance.rate
        full_rate = WEEKS_IN_YEAR * rate
        full_pence = whole_pence(full_rate)
        lists = {
            "carers_allowance": parameters(period).gov.dwp.carers_allowance,
            "carer_support_payment": parameters(
                period
            ).gov.social_security_scotland.carer_support_payment,
        }

        def payments(paid, benefit):
            """Whether a whole year's award brings both payments, or one."""
            # What a full year's award leaves, week by week, as in the benefit.
            overlapping = max_(person(f"{benefit}_overlapping_benefits", period), 0)
            pension, share = war_widows_pension_in(
                person, period, overlapping, lists[benefit].overlapping_benefits
            )
            left, share_left = award_after_overlap(
                full_rate, overlapping, pension, share, 1
            )
            left = whole_pence(left)
            # Weekly amounts are whole pence, so the margin is at least 26p.
            margin = max_(WEEKS_IN_YEAR * HALF_PENNY * 100, left / 100)
            paid_pence = whole_pence(paid)
            whole_year = (
                (paid_pence > 0) & (left > 0) & (np.abs(paid_pence - left) <= margin)
            )
            weeks = WEEKS_IN_YEAR * share_left + HALF_PENNY
            both = whole_year & (weeks >= WEEKS_FOR_BOTH_PAYMENTS)
            return both, whole_year & ~both & (weeks >= WEEKS_FOR_ONE_PAYMENT)

        # An award that the model works out is always a whole year's.
        both, one = payments(allowance, "carers_allowance")
        paid = allowance
        if year in (2024, 2025):
            paid = allowance + support
            # The second: one benefit and then the other.
            for award in (support, paid):
                more_both, more_one = payments(award, "carer_support_payment")
                both, one = both | more_both, one | more_one
        both |= (whole_pence(paid) > 0) & (
            full_pence - whole_pence(paid) <= full_pence / 100
        )
        one &= ~both
        april = both | one
        # The dates are 26 weeks apart. An unbroken award of more than 26
        # weeks covers October's, but it can start after April's.
        october = both | (~one & (paid - 26 * rate > HALF_PENNY))
        if year >= 2026:
            # SI 2002/1457 art. 4 saved Carer's Allowance only for people who
            # had reached 65 before 28 October 2002 (born by 27 October 1937),
            # and the two benefits aren't paid together.
            kept = ~(support > 0) & (birth_day(person, period) <= 19371027)
            april, october = april & kept, october & kept

        def amount(month):
            return parameters(
                f"{year}-{month:02d}-01"
            ).gov.social_security_scotland.carers_allowance_supplement.amount

        return scotland * (april * amount(4) + october * amount(10))
