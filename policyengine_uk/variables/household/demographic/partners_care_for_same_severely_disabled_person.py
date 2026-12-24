import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.carer_support_payment import (
    carer_support_payment_conditions,
)
from policyengine_uk.utils.carers_allowance_taper import calculated_by_model
from policyengine_uk.utils.couple_carer_award import unlimited_carer_benefit_entitlement
from policyengine_uk.variables.gov.social_security_scotland.carer_support_payment_pre_couple_limit import (
    carer_support_payment_pre_couple_limit,
)


class partners_care_for_same_severely_disabled_person(Variable):
    value_type = bool
    entity = BenUnit
    label = "Claimant and partner care for the same severely disabled person"
    documentation = (
        "Whether the claimant and partner who both care are caring for the "
        "same severely disabled person. In law only one of them can then be "
        "entitled to Carer's Allowance (SSCBA 1992 s.70(7ZA)) or Carer "
        "Support Payment (SSI 2023/302 reg 5(3)), so only one satisfies the "
        "legacy carer premium condition, and Scottish working-age council tax "
        "reduction pays one premium (SSI 2021/249 Sch 1 para 5(3)-(4)). "
        "Unless supplied, it is true unless at least two of the claimant and "
        "partner are entitled to a carer benefit (is_entitled_to_carer_benefit, "
        "the condition the premium counts) and have an award: a reported "
        "Carer's Allowance or Carer Support Payment award "
        "(carers_allowance_reported, the model's reported-receipt input for "
        "both), or an entitlement that caring hours do not explain (fewer "
        "than the qualifying hours, care of someone who isn't severely "
        "disabled (cares_for_severely_disabled_person false), or no claim), "
        "which must have been "
        "supplied directly (for example as carers_allowance, "
        "carers_allowance_pre_overlap or is_entitled_to_carer_benefit; supply "
        "it for every member, since members left out take the default). The "
        "qualifying hours are Carer Support Payment's in Scotland from 2025 "
        "and Carer's Allowance's otherwise. Two awards mean two different "
        "people cared for, while caring hours cannot show who is cared for, "
        "so the default doesn't read as an award the entitlement of someone "
        "who cares the qualifying hours for a severely disabled person and "
        "would claim. The education bar on Carer Support Payment "
        "(is_barred_from_carer_support_payment_by_education) never changes the "
        "default, because the bar says nothing about who is cared for. So a "
        "reported award still counts where only that bar ends the "
        "entitlement, and does not where earnings, age, another condition or a "
        "supplied input ends it. "
        "With more than two members supplied as claimant or partner, "
        "two awards make the default false for all of them. The model's "
        "Carer's Allowance and Carer Support Payment candidate amounts follow "
        "a reported award or caring hours for a severely disabled person. "
        "The default uses those candidates "
        "and directly supplied awards before the same-person couple limit, "
        "so it does not depend on the final awards it restricts."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/70",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/5",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/5",
    )

    def formula(benunit, period, parameters):
        claimant_or_partner = benunit.members("is_claimant_or_partner", period)
        # SSI 2023/302 reg 13 ends entitlement for some people under 20 in
        # education or training. It doesn't change who they care for, so this
        # test reads the entitlement they would have without it. A candidate
        # amount that an input supplies, or a reform works out, already says who
        # is entitled, so the bar plays no part in it.
        _, only_education_bars = carer_support_payment_conditions(
            benunit.members, period, parameters
        )
        if not calculated_by_model(
            benunit.members, period, carer_support_payment_pre_couple_limit
        ):
            only_education_bars = np.zeros_like(only_education_bars)
        entitled = unlimited_carer_benefit_entitlement(
            benunit.members, period, only_education_bars
        )
        reported_award = benunit.members("carers_allowance_reported", period) > 0
        # The model makes someone entitled to a carer benefit only on a
        # reported award or the qualifying hours of care for a severely
        # disabled person (cares_for_severely_disabled_person), each for
        # someone who would claim, so an entitlement the hours do not explain
        # comes from a reported award or an input that supplies it directly
        # (an amount in payment, a pre-overlap amount or the entitlement
        # itself). The hours are those of the benefit that applies, as in
        # carers_allowance_pre_overlap.
        gov = parameters(period).gov
        in_scotland = (
            benunit.members.household("country", period).decode_to_str() == "SCOTLAND"
        )
        csp_replaces_ca = in_scotland & (period.start.year >= 2025)
        min_hours = where(
            csp_replaces_ca,
            gov.social_security_scotland.carer_support_payment.min_hours,
            gov.dwp.carers_allowance.min_hours,
        )
        hours = benunit.members("care_hours", period)
        cares_for_severely_disabled = benunit.members(
            "cares_for_severely_disabled_person", period
        )
        would_claim = benunit.members("would_claim_carers_allowance", period)
        explained_by_hours = (
            (hours >= min_hours) & cares_for_severely_disabled & would_claim
        )
        award = reported_award | ~explained_by_hours
        return benunit.sum(claimant_or_partner & entitled & award) < 2
