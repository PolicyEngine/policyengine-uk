from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import (
    HALF_PENNY,
    assessed_jsa_overlap,
    award_after_overlap,
    award_share,
    war_widows_pension_in,
)


class carer_support_payment(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment"
    documentation = (
        "The Carer Support Payment component of Carer Support, which replaces "
        "Carer's Allowance for eligible carers living in Scotland, after the "
        "overlapping-benefit reduction: it is reduced by any overlapping "
        "benefit, such as State Pension, and is £0 where that benefit is at "
        "least as much. The Scottish Carer Supplement paid with it from 15 "
        "March 2026 is a separate component: see scottish_carer_supplement. "
        "The comparison is made on annual amounts, which equals the weekly "
        "rule when the overlapping benefit is paid at a constant rate all year. "
        "Where the overlapping benefit is above the carer rate in some weeks "
        "and lower or absent in others, for example when it is paid for part "
        "of the year, the annual comparison pays less than the weekly rule "
        "would. The model places assessed contribution-based JSA in whole "
        "weeks when the entries allow it. Counting back from year end, JSA "
        "starts at zero, or beyond the weeks of Maternity Allowance, with "
        "which it cannot share weeks. Beside a war widow's pension for part "
        "of the year the annual comparison stands for care that lasted all "
        "year, unless the number of payable weeks is entered. Entering carer_support_payment_weeks can "
        "change the main payment and both supplements. The model uses the "
        "nearest JSA start consistent with that count. If a count within "
        "the award cannot be matched, the annual comparison stands. "
        "Counts above the award length do not move JSA. For a war widow's "
        "pension, war_widows_pension_weeks gives the weeks "
        "it was paid for. A full-year pension comes off for the award weeks "
        "only, inferred from whole multiples of the weekly rate. Where the "
        "duration is unknown the model leaves the pension out. For two "
        "partial periods it deducts the pension for the minimum overlap "
        "their lengths require in 52 weeks, unless another overlapping "
        "benefit comes off too. An annual balance below half "
        "a penny is nil."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.mygov.scot/carer-support-payment",
        "https://www.legislation.gov.uk/asp/2018/9/part/4",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/3",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/16",
    )

    def formula(person, period, parameters):
        pre_overlap = person("carer_support_payment_pre_overlap", period)
        # A negative input never raises the payment.
        overlapping = max_(
            person("carer_support_payment_overlapping_benefits", period), 0
        )
        csp = parameters(period).gov.social_security_scotland.carer_support_payment
        pension, share = war_widows_pension_in(
            person, period, overlapping, csp.overlapping_benefits
        )
        rate = csp.rate if period.start.year >= 2025 else 0
        duration = award_share(pre_overlap, rate)
        assessed = assessed_jsa_overlap(
            person,
            period,
            parameters,
            csp.overlapping_benefits,
            pre_overlap,
            overlapping,
            pension,
            share,
            duration,
            support_weeks=person("carer_support_payment_weeks", period),
        )
        paid, _ = award_after_overlap(
            pre_overlap, overlapping, pension, share, duration
        )
        if assessed is not None:
            active, amount, _ = assessed
            paid = where(active, amount, paid)
        return where(paid < HALF_PENNY, 0, paid)
