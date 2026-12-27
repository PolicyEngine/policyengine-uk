from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_input_tax(Variable):
    label = "Input tax before the partial exemption restriction"
    documentation = (
        "All the input tax the firm counts before the partial exemption "
        "restriction: firm_input_vat (VAT charged on its purchases), plus "
        "VAT on services received from abroad under the reverse charge "
        "(firm_reverse_charge_vat) and import VAT (firm_import_vat), which "
        "are left out of firm_input_vat. With those at their default of 0 "
        "it equals firm_input_vat."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/24",
        "https://www.legislation.gov.uk/ukpga/1994/23/section/26",
    )
    adds = ["firm_input_vat", "firm_reverse_charge_vat", "firm_import_vat"]
