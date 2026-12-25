from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)
from policyengine_uk.variables.gov.dwp.universal_credit.work_related_requirements.uc_youngest_child_age import (
    children_responsible_for,
)


class uc_non_dep_deduction_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from the Universal Credit non-dependent housing costs contributions deduction"
    definition_period = YEAR
    documentation = (
        "DWP deducts no housing cost contribution for a non-dependant who "
        "receives Pension Credit, the middle or highest rate of the DLA care "
        "component, the PIP or Adult Disability Payment daily living "
        "component, attendance allowance, "
        "Carer's Allowance or Carer Support Payment, who is responsible "
        "for a child under the child responsibility age limit, or who is the "
        "renter's son, daughter or step-child away on armed forces operations "
        "(is_away_on_armed_forces_operations). For Universal "
        "Credit the Secretary of State defines attendance allowance to include "
        "armed forces independence payment (see "
        "uc_receives_attendance_allowance). "
        "Benefit-unit membership represents the child's normal residence "
        "with the claimant or partner; the existing Universal Credit child "
        "age measure excludes children looked after by a local authority. Underlying "
        "entitlement reduced to nil by overlapping benefits does not qualify "
        "for the carer exemption. Pension Credit is awarded to a benefit unit's claimant and partner, "
        "so another adult needs their own reported award."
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
        youngest = person.benunit("uc_youngest_child_age", period)
        # Reg 4(7): responsibility ends once the child's absence is expected to
        # last, or lasts, more than six months. So a patient of more than 52
        # weeks brings no exemption.
        child = children_responsible_for(person, period)
        away = lives_elsewhere(person, period)
        if (child & away).any():
            at_home = person.benunit.min(
                where(child & ~away, person("age", period), np.inf)
            )
            youngest = where(person.benunit.any(child & away), at_home, youngest)
        responsible_for_young_child = person("is_claimant_or_partner", period) & (
            youngest < p.child_responsibility_age_limit
        )
        return (
            # Para 16(2)(b). A person's own award counts even when the
            # survey family also contains a tenant who claims UC.
            (person("pension_credit_reported", period) > 0)
            | (
                person("is_claimant_or_partner", period)
                & person.benunit("uc_non_dep_receives_pension_credit", period)
            )
            | person("dla_sc_middle_plus", period)
            | (person("pip_dl", period) > 0)
            | (person("adp_daily_living", period) > 0)
            # Para 16(2)(d) uses "attendance allowance" as reg 2 defines it.
            | person("uc_receives_attendance_allowance", period)
            | person("receives_carer_benefit", period)
            | responsible_for_young_child
            # Para 16(2)(j).
            | person("is_away_on_armed_forces_operations", period)
        )
