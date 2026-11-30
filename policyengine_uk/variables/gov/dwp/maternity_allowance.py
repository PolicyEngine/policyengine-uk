from policyengine_uk.model_api import *


class maternity_allowance(Variable):
    label = "Maternity Allowance"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    documentation = "Uses the modelled entitlement when claim inputs are available and the reported amount otherwise."

    def formula(person, period, parameters):
        return person("maternity_allowance_reported", period)

    def formula_2015(person, period, parameters):
        has_leave = person("maternity_allowance_leave_weeks", period) >= 0
        has_work = person("maternity_allowance_employment_weeks", period) >= 0
        has_earnings = (
            person("maternity_allowance_average_weekly_earnings", period) >= 0
        )
        has_class_2 = person("maternity_allowance_class_2_weeks", period) >= 0
        has_assistance = person("maternity_allowance_assisting_weeks", period) >= 0
        has_claim_inputs = has_leave & (
            (has_work & (has_earnings | has_class_2)) | has_assistance
        )
        return where(
            has_claim_inputs,
            person("maternity_allowance_entitlement", period),
            person("maternity_allowance_reported", period),
        )
