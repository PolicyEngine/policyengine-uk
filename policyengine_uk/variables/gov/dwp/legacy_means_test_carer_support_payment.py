from policyengine_uk.model_api import *


class legacy_means_test_carer_support_payment(Variable):
    value_type = float
    entity = Person
    label = "Carer Support Payment counted in legacy means tests"
    documentation = (
        "Pension Credit, Housing Benefit and Income Support count Carer Support "
        "Payment up to the equivalent payable Carer's Allowance. The model "
        "compares annual payments after the overlapping-benefit adjustment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/IV",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/74",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/25",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/9/paragraph/87",
        "https://www.legislation.gov.uk/uksi/2023/1218/made",
    )

    def formula(person, period, parameters):
        paid = person("carer_support_payment", period)
        if not (paid > 0).any():
            return person.empty_array()
        rate = parameters(period).gov.dwp.carers_allowance.rate
        overlapping = person("carers_allowance_overlapping_benefits", period)
        return min_(paid, max_(0, rate * WEEKS_IN_YEAR - overlapping))
