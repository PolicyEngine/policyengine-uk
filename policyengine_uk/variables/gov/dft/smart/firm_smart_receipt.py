from policyengine_uk.model_api import *


class firm_smart_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Support for Maritime Training received"
    documentation = (
        "The Support for Maritime Training payments the firm received in "
        "the year as a sponsoring company, funded by the Maritime and "
        "Coastguard Agency: cadet weeks in year 1 times £170, cadet weeks "
        "in years 2 and 3 times £210, certificates of competency times "
        "£4,500, and officer and SMarT Plus milestones times £2,000 each. "
        "Each officer milestone pays up to £2,000, so the officer term is "
        "an upper bound; three milestones make the £6,000 officer cap. Not "
        "modelled: the balancing claim that keeps support within 50% of "
        "average training cost, so the cadet terms are an upper bound where "
        "it applies. Funding the firm draws down for self-funded junior "
        "officers is held for them and is left out. Rates from 1 September "
        "2022; claims for cadets at these rates were backdated to 28 March "
        "2022, which is not modelled. The notice covers April 2022 to March "
        "2027, and 2027-28 carries the rates forward, not a forecast. "
        "Exchequer support: a term of firm_exchequer_support_received. It "
        "is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers",
        "https://www.gov.uk/government/news/uk-seafarer-training-funds-secured-for-another-year",
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.dft.smart
        return (
            max_(firm("firm_smart_cadet_weeks_year_1", period), 0) * p.cadet_week_year_1
            + max_(firm("firm_smart_cadet_weeks_years_2_and_3", period), 0)
            * p.cadet_week_years_2_and_3
            + max_(firm("firm_smart_cadet_certificates_of_competency", period), 0)
            * p.cadet_certificate_payment
            + max_(firm("firm_smart_officer_training_milestones", period), 0)
            * p.officer_milestone_payment
            + max_(firm("firm_smart_plus_milestones", period), 0)
            * p.smart_plus_milestone_payment
        )
