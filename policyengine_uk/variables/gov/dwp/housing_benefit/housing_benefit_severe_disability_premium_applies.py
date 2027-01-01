from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_has_non_dependant import (
    has_other_family_non_dependant,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import (
    _working_age_hospital_scope,
    hospital_receipt,
    paid_carer_beside_hospital,
)


class housing_benefit_severe_disability_premium_applies(Variable):
    value_type = bool
    entity = BenUnit
    label = "Severe disability premium conditions met (Housing Benefit)"
    documentation = (
        "Whether the claimant is a severely disabled person for the Housing "
        "Benefit severe disability premium: the claimant (and any partner) "
        "receives a qualifying disability benefit, and no non-dependant aged "
        "18 or over normally resides with them, other than one who receives "
        "a qualifying benefit or is blind. Where the rent is shared, another "
        "family's non-dependant resides with each joint occupier that "
        "non_dependant_normally_resides_with gives, by default every one, "
        "and a joint occupier's own family is never another's "
        "non-dependant, whatever its rent (as for "
        "housing_benefit_has_non_dependant). A hospital patient of more than "
        "52 weeks (is_hospital_patient_for_over_52_weeks) no longer resides "
        "with them. For couples only, qualifying receipt includes payments "
        "suspended in hospital under the Housing Benefit premium's GB and "
        "Northern Ireland working-age rules, unless "
        "both partners have a carer, paid or stopped by the stay. Pension-age "
        "couples need both benefits in payment here: their regulation 13D(2)(a) "
        "can be read to keep the shared rate even beside the premium. A Personal "
        "Independence Payment or Scottish award first made in hospital and never "
        "paid doesn't count (disability_benefit_first_awarded_during_hospital_stay). "
        "An Attendance Allowance or Disability Living Allowance care award "
        "first made there does. A partner whose absence will be much longer "
        "than 52 weeks is no longer a partner: enter the claimant alone. "
        "A partner who is blind and "
        "receives no qualifying benefit is treated as not being the "
        "claimant's partner, so the claimant is tested as a single person. "
        "Not modelled for other claimants: who receives Carer's Allowance, "
        "Carer Support Payment or the UC carer element for caring for them. "
        "The legacy "
        "severe_disability_premium variable uses the tax credit definition of "
        "severe disability, which is narrower."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.severe_disability_premium
        person = benunit.members
        qualifying = add(person, period, p.qualifying_benefits) > 0
        claimant_or_partner = person("is_claimant_or_partner", period)
        blind = person("is_blind", period)
        # Sch 3 para 14(2)(a)(i), (b)(i)-(ii): every claimant or partner
        # receives a qualifying benefit. Para 14(3) (pension age: Sch 3 para
        # 6(3)): a partner who does not, and is blind, is treated as not
        # being the claimant's partner, so the other member is tested as a
        # single claimant under (2)(a) and must receive one.
        all_qualify = benunit.all(
            qualifying | blind | ~claimant_or_partner
        ) & benunit.any(claimant_or_partner & qualifying)
        # Paragraph 14(5) applies only to the couple condition in (2)(b).
        # Keep actual receipt for the single and resident tests.
        _, wa_receipt, ordinary = hospital_receipt(benunit, period, parameters)
        if np.any(wa_receipt & claimant_or_partner & ~qualifying):
            working = benunit.project(
                _working_age_hospital_scope(benunit, period, parameters)
            )
            covered = working & wa_receipt
            # Paragraph 14(5)(c) and (d) speak of a payment "ceasing"; (e) and (f)
            # name only the rule that stops a running award. A PIP or Scottish
            # award first made in hospital was never paid.
            covered &= person(
                "would_receive_aa_or_dla_care_but_for_hospital_stay", period
            ) | ~person("disability_benefit_first_awarded_during_hospital_stay", period)
            # Paragraph 14(2)(b): no carer, or a carer for only one of them.
            # The stopped carer counts as paid (paragraph 14(5)(b)).
            hospital_carer = (
                working
                & ordinary
                & person(
                    "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay",
                    period,
                )
            )
            carer = hospital_carer | paid_carer_beside_hospital(
                benunit, period, hospital_carer
            )
            all_qualify = all_qualify | (
                (benunit.sum(claimant_or_partner & carer) < 2)
                & benunit("is_couple", period)
                & (benunit.sum(claimant_or_partner) == 2)
                & benunit.all(~claimant_or_partner | qualifying | covered)
            )
        # Para 14(2)(a)(ii), (b)(iii) with (4): no non-dependant aged 18 or
        # over, disregarding one who receives a qualifying benefit or is
        # blind. Within the family, an adult who is neither claimant nor
        # partner nor a child or young person; outside it, as for
        # housing_benefit_has_non_dependant.
        age = person("age", period)
        # A patient of more than 52 weeks no longer resides with the claimant.
        patient = person("is_hospital_patient_for_over_52_weeks", period)
        adult_non_dependant = (age >= 18) & ~qualifying & ~blind & ~patient
        # A child or young person placed with the family as a foster child or
        # for adoption is not a non-dependant either (reg 3(2)(c) with reg
        # 21(3)).
        young_person = person(
            "is_child_or_young_person_for_housing_benefit", period
        ) | person("is_child_or_young_person_placed_with_family", period)
        in_unit = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
        within = benunit.any(adult_non_dependant & in_unit & ~young_person)
        outside = has_other_family_non_dependant(benunit, period, adult_non_dependant)
        return all_qualify & ~within & ~outside
