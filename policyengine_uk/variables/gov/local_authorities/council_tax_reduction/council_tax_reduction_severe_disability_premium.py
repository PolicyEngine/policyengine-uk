from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    hospital_premium_rules_apply,
)


def _amount_in_hospital(benunit, period, parameters, amount, patient, patients_carer):
    """The premium before the non-dependant test, for a family with a hospital
    input. ``amount`` is the premium without the hospital rules.

    SSI 2021/249 Sch 1 para 13(5), SSI 2012/303 Sch 1 para 11(5), WSI 2013/3029
    Sch 7 para 11(5) and Sch 3 para 11(5) of the London schemes. For a couple's
    test alone, a patient of more than 28 days is treated as still paid the
    disability benefit, and their carer as still paid the carer benefit. A
    couple who qualify only this way get the single rate (para 17 of each).
    """
    p = parameters(period).gov.dwp.disability_premia
    person = benunit.members
    claimant_or_partner = person("is_claimant_or_partner", period)
    paid = claimant_or_partner & person(
        "receives_severe_disability_premium_qualifying_benefit", period
    )
    treated_as_paid = paid | (claimant_or_partner & patient)
    # A single applicant has no such rule. A blind partner treated as paid
    # meets the couple's test, so para 13(3) no longer leaves them out.
    couple_qualifies = benunit("is_couple", period) & (
        benunit.sum(treated_as_paid) == 2
    )
    carers = benunit.sum(
        treated_as_paid
        & (person("is_cared_for_by_carer_benefit_recipient", period) | patients_carer)
    )
    most_rates = where(benunit.sum(paid) == 2, 2, 1)
    rates = min_(max_(2 - carers, 0), most_rates)
    couple_amount = (
        select([rates == 2, rates == 1], [p.severe_couple, p.severe_single], default=0)
        * WEEKS_IN_YEAR
    )
    return where(
        couple_qualifies & hospital_premium_rules_apply(benunit, period),
        couple_amount,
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
        patient = person(
            "would_receive_aa_or_dla_care_but_for_hospital_stay", period
        ) | person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
        patients_carer = person(
            "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
            period,
        )
        if (patient | patients_carer).any():
            amount = _amount_in_hospital(
                benunit, period, parameters, amount, patient, patients_carer
            )
        return amount * no_non_dependant
