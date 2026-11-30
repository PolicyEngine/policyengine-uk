from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import benunit_lha


class housing_benefit_LHA_rate(Variable):
    value_type = float
    entity = BenUnit
    label = "Annual LHA rate for Housing Benefit"
    documentation = (
        "The Local Housing Allowance for the Housing Benefit category of "
        "dwelling: the weekly rate determined for the Broad Rental Market "
        "Area and category, annualised over 52 weeks."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/14D",
        "https://www.legislation.gov.uk/uksi/1997/1984/schedule/3B",
        "https://www.legislation.gov.uk/uksi/1997/1995/schedule/3B",
        "https://www.legislation.gov.uk/nisr/2008/100/schedule",
        "https://www.gov.uk/government/collections/local-housing-allowance-lha-rates",
    )

    def formula(benunit, period, parameters):
        return (
            benunit_lha(
                benunit,
                period,
                "rate",
                category_variable="housing_benefit_LHA_category",
            )
            * WEEKS_IN_YEAR
        )
