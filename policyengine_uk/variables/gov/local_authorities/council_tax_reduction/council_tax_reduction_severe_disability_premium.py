from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import (
    _has_counted_resident,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._hospital_stay import (
    has_paid_carer,
    receives_only,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_newham_area,
    is_scotland_scheme,
    is_wales_scheme,
    is_westminster_area,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    hospital_premium_rules_apply,
)


def _amount_in_hospital(
    benunit, period, parameters, amount, benefit_stopped, carer_award_stopped
):
    """The premium before the non-dependant test, for a family with a hospital
    input. ``amount`` is the premium without the hospital rules.

    SSI 2021/249 Sch 1 para 13(5), SSI 2012/303 Sch 1 para 11(5), WSI 2013/3029
    Sch 7 para 11(5) and Sch 3 para 11(5) of the London schemes. For a couple's
    test alone, a patient of more than 28 days is treated as still paid the
    disability benefit, and their carer as still paid the carer benefit. A
    couple who qualify only this way get the single rate, and so do a couple one
    of whom has a carer (para 17 of each). A couple who each have one get none.
    A couple whom these rules reach are always in one of those cases.
    """
    p = parameters(period).gov.dwp.disability_premia
    person = benunit.members
    claimant_or_partner = person("is_claimant_or_partner", period)
    country = person.household("country", period)
    area = person.household("local_authority", period)
    scotland = is_scotland_scheme(country)
    wales = is_wales_scheme(country)
    newham = is_newham_area(area, country)
    westminster = is_westminster_area(area, country)
    # The shared list counts benefits that only Scotland's scheme lists: Adult
    # Disability Payment and Child Disability Payment. Merton, Kingston and
    # Westminster count armed forces independence payment for the couple, but
    # leave it out of the list of residents to disregard (Sch 3 para 11(4)(a)).
    scottish_payments = ["adp_daily_living", "has_middle_or_higher_cdp_care_award"]
    unlisted = ~scotland & receives_only(person, period, parameters, scottish_payments)
    unlisted_for_resident = unlisted | (
        ~(scotland | wales | newham)
        & receives_only(
            person,
            period,
            parameters,
            [*scottish_payments, "armed_forces_independence_payment"],
        )
    )
    paid = (
        person("receives_severe_disability_premium_qualifying_benefit", period)
        & ~unlisted
    )
    # An input that repeats a benefit still in payment changes nothing.
    rules_reach_couple = benunit.any(
        claimant_or_partner & ((benefit_stopped & ~paid) | carer_award_stopped)
    )
    # A single applicant has no such rule. A blind partner treated as paid
    # meets the couple's test, so para 13(3) no longer leaves them out.
    couple_qualifies = benunit("is_couple", period) & (
        benunit.sum(claimant_or_partner & (paid | benefit_stopped)) == 2
    )
    barred_by_resident = _has_counted_resident(
        benunit,
        period,
        unlisted_for_resident
        & (person("age", period) >= p.severe_non_dependant_age)
        & ~person("is_blind", period),
    )
    # Only Scotland lists Carer Support Payment. The schemes of Newham and
    # Westminster don't list Universal Credit's carer element.
    paid_carer = has_paid_carer(
        person,
        period,
        award_stopped=carer_award_stopped,
        support_payment_counts=scotland,
        carer_element_counts=~(newham | westminster),
    )
    both_have_a_carer = (
        benunit.sum(claimant_or_partner & (carer_award_stopped | paid_carer)) == 2
    )
    return where(
        hospital_premium_rules_apply(benunit, period)
        & couple_qualifies
        & rules_reach_couple,
        where(
            barred_by_resident | both_have_a_carer, 0, p.severe_single * WEEKS_IN_YEAR
        ),
        amount,
    )


class council_tax_reduction_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age CTR severe disability premium"
    documentation = (
        "The shared legacy premium's amount before its non-dependant test, "
        "with the Council Tax Reduction-specific family test applied. This "
        "allows either direction of a difference between the Universal Credit "
        "and Child Benefit young-person definitions. The test retains the "
        "existing classification for looked-after residents and other benefit "
        "units; see has_non_dependant_for_council_tax_reduction_severe_disability_premium. "
        "In Scotland, Wales, Merton, Kingston upon Thames, Newham and "
        "Westminster a couple also qualify where a disability benefit stopped "
        "because one or both of them are in hospital, at the single rate. A "
        "carer benefit that stopped for the same reason still counts as paid. "
        "These rules reach only the couple: another adult in the home whose "
        "disability benefit stopped in hospital is still a non-dependant. "
        "For a couple whom these rules reach, a benefit in payment counts only if "
        "the scheme lists it: Scotland alone lists Adult Disability Payment, "
        "Child Disability Payment and Carer Support Payment. The shared premium "
        "does not make that distinction, and everyone else keeps it, including a "
        "couple who do not both have a benefit that their scheme lists. The caller sets a hospital input only "
        "for a benefit that the scheme lists. "
        "The model says whom a paid carer cares for, as "
        "is_cared_for_by_carer_benefit_recipient does, but never gives one to a "
        "patient whose own carer's benefit stopped. "
        "Pension-age Council Tax Reduction continues to use its separate premium."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/8",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/13",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/1/paragraph/11/2022-03-31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/11",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/part/4",
        "https://www.legislation.gov.uk/uksi/2012/2886/appendix/3/regulation/11/made",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
    )

    def formula(benunit, period, parameters):
        amount = benunit("severe_disability_premium_before_non_dependant_test", period)
        no_non_dependant = ~benunit(
            "has_non_dependant_for_council_tax_reduction_severe_disability_premium",
            period,
        )
        person = benunit.members
        benefit_stopped = person(
            "would_receive_aa_or_dla_care_but_for_hospital_stay", period
        ) | person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        carer_award_stopped = person(
            "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
            period,
        )
        if (benefit_stopped | carer_award_stopped).any():
            amount = _amount_in_hospital(
                benunit,
                period,
                parameters,
                amount,
                benefit_stopped,
                carer_award_stopped,
            )
        return amount * no_non_dependant
