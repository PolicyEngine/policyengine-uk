from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_agricultural_flat_rate_relevant_supplies(Variable):
    label = "Supplies from designated farming activities, for the VAT agricultural flat rate scheme"
    documentation = (
        "The value of the firm's taxable supplies in the year that are "
        "allocated to the relevant part of its business, its designated "
        "activities such as crop and stock farming, forestry and fisheries "
        "(VATA 1994 s.54(2) and (7)). They are a part of its supplies "
        "entered in firm_standard_rated_supplies, "
        "firm_reduced_rated_supplies and firm_zero_rated_supplies, not "
        "additional to them. For a certified farmer they are disregarded "
        "in the registration test (s.54(2)), and its certificate is "
        "cancelled when they are over £230,000 in the year (reg 206(1)(i)). "
        "Used only where firm_agricultural_flat_rate_scheme_certified is "
        "true. Defaults to 0; negative values are read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/54",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/206",
    )
