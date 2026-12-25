from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.sda import HALF_PENNY, sda_after_overlap


class sda_overlapping_carer_benefits(Variable):
    value_type = float
    entity = Person
    label = "Severe Disablement Allowance that overlaps with Carer's Allowance"
    documentation = (
        "The Severe Disablement Allowance by which Carer's Allowance is "
        "reduced: the award before other benefits reduce it (regulation 12: "
        '"is, or but for these regulations would be, payable"). Carer '
        "Support Payment takes off the allowance paid. Where an amount of the allowance is entered directly, or a "
        "reform replaces it, it is that amount."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/1979/597/regulation/12"

    def formula(person, period, parameters):
        paid = person("sda", period)
        # An amount other than the award less its overlapping benefits was
        # entered or comes from a reform.
        calculated = sda_after_overlap(person, period, parameters)
        as_calculated = np.abs(paid - calculated) < HALF_PENNY
        return where(as_calculated, person("sda_pre_overlap", period), paid)
