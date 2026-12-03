from policyengine_uk.model_api import *


class uc_non_dep_deduction_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Non-dependant exemption from Universal Credit housing cost contributions"
    documentation = (
        "This flag covers the modelled non-dependant exemptions apart from age. "
        "The model checks middle or highest rate Disability Living Allowance "
        "care, the Personal Independence Payment or Adult Disability Payment "
        "daily living component, "
        "attendance payments recognised by uc_receives_attendance_allowance, "
        "and receipt of Carer’s Allowance or Carer Support Payment. The "
        "attendance flag reads Attendance Allowance and Armed Forces "
        "Independence Payment. Separate inputs are absent for the other "
        "statutory heads, including qualifying disablement pension increases, "
        "civilian injury payments and war pension attendance additions. "
        "A nil carer payment fails the carer-benefit receipt condition. Only the "
        "claimant or partner can qualify through the benefit unit’s Pension "
        "Credit receipt flag or responsibility for a child under five. The "
        "model uses uc_youngest_child_age to identify the child, which excludes "
        "children looked after by a local authority. The statutory exemptions "
        "for qualifying payments suspended during a hospital stay, prisoners "
        "and certain children or "
        "stepchildren away on armed forces operations sit outside this formula."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/16",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/15",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/2",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/4",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.dwp.universal_credit.elements.housing.non_dep_deduction
        # Sch 4 para 16(2)(i) and reg 4: responsibility belongs to the
        # claimant or partner of the child's own family, independently of
        # whether that family claims Universal Credit.
        responsible_for_young_child = person("is_claimant_or_partner", period) & (
            person.benunit("uc_youngest_child_age", period)
            < p.child_responsibility_age_limit
        )
        exempt = (
            # Pension Credit is the claimant's and partner's award, not that of
            # another adult in their benefit unit (para 16(2)(b)).
            (
                person("is_claimant_or_partner", period)
                & person.benunit("uc_non_dep_receives_pension_credit", period)
            )
            | person("dla_sc_middle_plus", period)
            | (person("pip_dl", period) > 0)
            # Para 16(2)(d) uses "attendance allowance" as reg 2 defines it.
            | person("uc_receives_attendance_allowance", period)
            | person("receives_carer_benefit", period)
            | responsible_for_young_child
        )
        # The native Scottish award is registered by the Scottish Budget model.
        variables = person.simulation.tax_benefit_system.variables
        if "adp_daily_living" in variables:
            exempt = exempt | (person("adp_daily_living", period) > 0)
        return exempt
