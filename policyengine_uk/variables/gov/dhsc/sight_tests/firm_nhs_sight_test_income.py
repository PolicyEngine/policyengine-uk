from policyengine_uk.model_api import *


class firm_nhs_sight_test_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS sight test fees received"
    documentation = (
        "General ophthalmic services fees the firm received in the year in "
        "England. Formula: NHS sight tests times £24.13, plus domiciliary "
        "patients times £40.80 for the first two at an address and £10.21 "
        "for later ones. Optical vouchers and training payments are not "
        "modelled. Revenue for a service sold to the state, not support: a "
        "term of the firm_public_service_income memo, which is in no total."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/publications/nhs-general-ophthalmic-service-fees-and-payments-from-april-2025/letter-setting-out-general-ophthalmic-services-fees-and-payments-from-1-april-2025"

    def formula(firm, period, parameters):
        p = parameters(period).gov.dhsc.sight_tests
        return (
            max_(firm("firm_nhs_sight_tests", period), 0) * p.fee
            + max_(firm("firm_domiciliary_patients_first_two", period), 0)
            * p.domiciliary_first_two
            + max_(firm("firm_domiciliary_patients_further", period), 0)
            * p.domiciliary_further
        )
