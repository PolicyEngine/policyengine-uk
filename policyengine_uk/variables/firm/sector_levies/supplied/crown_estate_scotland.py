from policyengine_uk.model_api import *


class firm_crown_estate_scotland_option_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Crown Estate Scotland offshore wind option fees (ScotWind and INTOG)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: option "
        "payments the firm makes to Crown Estate Scotland under ScotWind or "
        "INTOG offshore wind option agreements, set by the developer's bid. "
        "Largely one-off payments made in 2022; a commercial payment under "
        "contract, not a statutory rate. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.crownestatescotland.com/scotlands-property/offshore-wind/scotwind-leasing-round"


class firm_crown_estate_scotland_seabed_rents_paid(Variable):
    value_type = float
    entity = Firm
    label = "Crown Estate Scotland offshore wind seabed rents"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the rent the "
        "firm pays Crown Estate Scotland under offshore wind seabed leases, "
        "based on the wind farm's power generation at the rate set in each "
        "lease. A commercial payment under contract, not a statutory rate. "
        "A term of firm_statutory_fees through the fee table. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.crownestatescotland.com/scotlands-property/offshore-wind/scotwind-leasing-round"


class firm_crown_estate_scotland_aquaculture_rent_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Crown Estate Scotland aquaculture rents not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Crown Estate "
        "Scotland fish, shellfish and seaweed farm rents other than the "
        "production rent and per-metre rows of "
        "gov.fees.crown_estate_scotland: the salmon minimum rent where "
        "higher or with no harvest (£1,500 a year per 500-tonne tranche of "
        "consented biomass, doubling after 4 years of nil production), the "
        "trout minimum (50%), nursery site rent (3 times the minimum), the "
        "shellfish and seaweed yearly minimum rents, and mixed-use or "
        "non-standard lease terms. A term of firm_statutory_fees through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.crownestatescotland.com/scotlands-property/aquaculture/rents-and-charges"
