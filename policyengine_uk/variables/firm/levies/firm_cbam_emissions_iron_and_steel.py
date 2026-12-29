from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cbam_emissions_iron_and_steel(Variable):
    value_type = float
    entity = Firm
    label = "Embodied emissions in the firm's CBAM imports of iron and steel goods"
    documentation = (
        "Tonnes of carbon dioxide equivalent embodied in the goods under the "
        '"Iron and steel goods" heading of Schedule 16 to the Finance Act '
        "2026 that the firm imports into the UK in the course of a business "
        "in the whole fiscal year, as the importer liable to the carbon "
        "border adjustment mechanism (s.146), assumed even over the year. "
        "Gross tonnes (default values or verified actual emissions), with no "
        "deduction for carbon prices paid abroad, which go in "
        "firm_cbam_carbon_price_relief. Supply only goods chargeable under "
        "the law in force: leave out goods originating in the UK and returned "
        "goods (s.147(2) and (3)). Goods originating in the EU, the EEA or "
        "Switzerland are chargeable today; a draft clause published on 23 "
        "November 2026, not yet law, would exempt them from 1 January 2027, "
        "and if it is enacted they leave this input. In 2026-27 supply the "
        "whole year's imports, not only those from 1 January 2027. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "tonne CO2e"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2026/11/section/146",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/147",
        "https://www.legislation.gov.uk/ukpga/2026/11/schedule/16",
    )
