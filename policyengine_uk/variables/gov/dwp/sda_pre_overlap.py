from policyengine_uk.model_api import *
from policyengine_uk.utils.carers_allowance_taper import calculated_by_model
from policyengine_uk.variables.gov.dwp.sda import full_sda_award, sda


class sda_pre_overlap(Variable):
    value_type = float
    entity = Person
    label = "Severe Disablement Allowance before overlapping benefits"
    documentation = (
        "The full award of a person who reports Severe Disablement Allowance, "
        "for rules that look at entitlement, or at what would be paid but for "
        "the overlapping benefits rules. Another benefit can reduce the payment "
        "(sda) to nil and leave this. Where sda is entered, or a reform "
        "calculates it, it is that amount."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/16",
    )

    def formula(person, period, parameters):
        if calculated_by_model(person, period, sda):
            return full_sda_award(person, period, parameters)
        return person("sda", period)
