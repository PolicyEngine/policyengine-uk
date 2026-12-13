from policyengine_uk.model_api import *


class uc_non_dep_deduction_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from the Universal Credit non-dependent housing costs contributions deduction"
    definition_period = YEAR
    documentation = (
        "DWP deducts no housing cost contribution for a non-dependant who "
        "receives Pension Credit, the middle or highest rate of the DLA care "
        "component, the PIP daily living component, attendance allowance, "
        "Carer's Allowance or Carer Support Payment, or who is responsible "
        "for a child under the child responsibility age limit. For Universal "
        "Credit the Secretary of State defines attendance allowance to include "
        "armed forces independence payment (see "
        "uc_receives_attendance_allowance). "
        "Benefit-unit membership represents the child's normal residence "
        "with the claimant or partner; the existing Universal Credit child "
        "age measure excludes children looked after by a local authority. Underlying "
        "entitlement reduced to nil by overlapping benefits does not qualify "
        "for the carer exemption. For a claimant or partner, read the benefit "
        "unit's cycle-safe Pension Credit calculation. For another adult in "
        "the same survey benefit unit, read their own reported Pension Credit."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/2",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.dwp.universal_credit.elements.housing.non_dep_deduction
        # Sch 4 para 16(2)(i) and reg 4: responsibility belongs to the
        # claimant or partner of the child's own family, independently of
        # whether that family claims Universal Credit.
        claimant_or_partner = person("is_claimant_or_partner", period)
        responsible_for_young_child = claimant_or_partner & (
            person.benunit("uc_youngest_child_age", period)
            < p.child_responsibility_age_limit
        )
        # Read the same independent receipt fact as is_on_pension_credit
        # without evaluating the ordinary Pension Credit award, which can
        # depend on the UC housing costs element (Sch 4 para 16(2)(b)).
        receives_pension_credit = where(
            claimant_or_partner,
            person.benunit("uc_non_dep_receives_pension_credit", period),
            person("pension_credit_reported", period) > 0,
        )
        return (
            receives_pension_credit
            | person("dla_sc_middle_plus", period)
            | (person("pip_dl", period) > 0)
            # Para 16(2)(d) uses "attendance allowance" as reg 2 defines it.
            | person("uc_receives_attendance_allowance", period)
            | person("receives_carer_benefit", period)
            | responsible_for_young_child
        )
