from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_imports_standard_rated(Variable):
    label = "Value of standard-rated goods imported, for import VAT"
    documentation = (
        "The value for VAT of standard-rated goods the firm imported in the "
        "year as the importer: their customs value plus duties, taxes and "
        "other charges on importation (customs duty included) and "
        "incidental costs such as commission, packing, transport and "
        "insurance to the first destination (VATA 1994 s.21). Import VAT on "
        "it (firm_import_vat) is paid at the border or, by a registered "
        "firm, through postponed VAT accounting on its return; either way "
        "the amount is the same. Leave that VAT out of firm_input_vat. "
        "Leave out consignments of £135 or less, on which the seller or "
        "online marketplace charges VAT at the sale, and goods moving from "
        "the EU into Northern Ireland, which are acquisitions. Defaults to "
        "0; negative values are read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/21",
        "https://www.gov.uk/guidance/check-when-you-can-account-for-import-vat-on-your-vat-return",
    )
