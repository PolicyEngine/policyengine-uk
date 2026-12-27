from policyengine_uk.model_api import *


class firm_sba_special_tax_site_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of this year's structures cost at the special tax site rate"
    documentation = (
        "Share of firm_capex_structures that is special tax site qualifying "
        "expenditure (CAA 2001 ss.270BNA to 270BNC): construction began, the "
        "spend was incurred and first use was in a special tax site while "
        "designated and by its sunset date, and the allowance statement "
        "elects the 10% rate. It applies on top of "
        "firm_sba_first_year_use_share."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/270AA",
        "https://www.legislation.gov.uk/ukpga/2001/2/part/2A/chapter/2A",
    )
