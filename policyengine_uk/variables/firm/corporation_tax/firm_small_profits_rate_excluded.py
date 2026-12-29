from policyengine_uk.model_api import *


class firm_small_profits_rate_excluded(Variable):
    value_type = bool
    entity = Firm
    label = "Firm excluded from the corporation tax small profits rate"
    documentation = (
        "Whether the company is barred from the small profits rate and "
        "marginal relief because it is a close investment-holding company "
        "(section 18N of the Corporation Tax Act 2010) or is not UK resident "
        "in the accounting period (sections 18A(1) and 18B(1)). Such a "
        "company pays the main rate on all its taxable total profits, and the "
        "main ring fence rate on ring fence profits. Before April 2023 only "
        "ring fence profits had a small rate, and a close investment-holding "
        "company was not barred from it, so for those years set this only "
        "for a company that is not UK resident. "
        "Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18A",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18B",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18N",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/279A",
    )
