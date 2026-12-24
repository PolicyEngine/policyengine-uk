from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)


class council_tax_reduction_applicant_has_non_dep_exemption(Variable):
    value_type = bool
    entity = BenUnit
    label = "No non-dependant deductions from this family's Council Tax Reduction"
    documentation = (
        "Whether the council makes no deduction for any non-dependant from this family's "
        "Council Tax Reduction because the applicant or partner is blind, or "
        "receives in respect of themselves Attendance Allowance, the care "
        "component of Disability Living Allowance, the daily living component "
        "of Personal Independence Payment or Armed Forces Independence Payment. "
        "Outside Scotland the model also counts benefits covered by the "
        "hospital-stay inputs and treats lower-rate DLA care with a reported "
        "zero payment as suspended. The Scottish schemes exempt only someone "
        "receiving the benefit, so the exemption ends when a hospital stay "
        "stops the payment. "
        "There is no input for suspended Armed Forces Independence Payment. "
        "The model also counts Adult Disability Payment daily living and "
        "Child Disability Payment care in Scotland. "
        "The exemption belongs to each applicant: where families share the "
        "rent and each claims, one family's disability does not exempt "
        "another's claim. The model applies it in the national schemes and the "
        "English working-age local schemes."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/30",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/90",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/48",
    )

    def formula(benunit, period, parameters):
        # SI 2012/2885 Sch 1 para 8(6): "No deduction is to be made in respect
        # of any non-dependants occupying an applicant's dwelling if the
        # applicant or his partner is" blind or receiving one of the listed
        # benefits "in respect of himself", or who "would be receiving" it but
        # for a hospital stay. SSI 2012/319 reg 48(6) and SSI 2021/249 reg
        # 90(6) stop at "receiving". A Scottish payment cut to nil in hospital
        # keeps its entitlement but is not received: SSI 2021/249 Sch 1 para
        # 12(1)(a)(iiia) and SI 2012/2885 Sch 1 para 8(6)(b)(iiia) both add the
        # patient as someone who "would be" receiving it.
        person = benunit.members
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        # Merton para 30(6)(b)(ii) covers all care rates. The hospital
        # flag covers only middle and highest rates. A lower award with an
        # explicit zero payment is the available proxy for suspension.
        care = person("dla_sc", period)
        category = person("dla_sc_category", period)
        suspended_lower_care = (
            (category == category.possible_values.LOWER)
            & (care == 0)
            & is_supplied_input(person, "dla_sc", period, care)
            & ~person("uses_cdp", period)
        )
        stopped_in_hospital = (
            suspended_lower_care
            | person("would_receive_aa_or_dla_care_but_for_hospital_stay", period)
            | person(
                "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
                period,
            )
        )
        scotland = is_scotland_scheme(person.household("country", period))
        exempting = (
            person("is_blind", period)
            | (person("attendance_allowance", period) > 0)
            | (person("pip_dl", period) > 0)
            | (care > 0)
            | (person("adp_daily_living", period) > 0)
            | (person("cdp_care", period) > 0)
            | (person("armed_forces_independence_payment", period) > 0)
            | (stopped_in_hospital & ~scotland)
        )
        return benunit.any(applicant_or_partner & exempting)
