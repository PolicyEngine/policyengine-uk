from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cbam_goods_import_value(Variable):
    value_type = float
    entity = Firm
    label = "Value of the firm's CBAM goods imports"
    documentation = (
        "Value of the goods in Schedule 16 to the Finance Act 2026 that the "
        "firm imports into the UK in the course of a business in the whole "
        "fiscal year, as counted for the £50,000 registration test (Schedule "
        "17 para 2(2) and (3)): leave out goods originating in the UK and "
        "returned goods (s.147(2)), and goods under a special customs "
        "procedure later exported. The model applies the test to this "
        "yearly value; an importer below it pays nothing (s.147(1)(a)). "
        "Supply it whenever firm_cbam_emissions_* are supplied: with it at "
        "its default of 0 the charge is 0. On goods originating in the EU, "
        "the EEA or Switzerland, see firm_cbam_emissions_cement."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2026/11/schedule/17",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/147",
    )
