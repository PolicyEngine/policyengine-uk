from policyengine_uk.model_api import *


class firm_ea_abstraction_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Environment Agency water abstraction charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the "
        "Environment Agency water abstraction charges the firm paid in the "
        "year: subsistence charges for each licence (Charging Scheme 2022 "
        "Tables 4.1 to 4.6, picked by loss class, tidal or not, volume, "
        "model tier and restricted water), the water undertaker and "
        "supported source additional charges (Chapter 4 Tables 1 and 2), "
        "and abstraction application charges (Tables 3.1 to 3.11). It "
        "excludes environmental permit charges and every other Environment "
        "Agency row. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/environmental-permits-and-abstraction-licences-tables-of-charges"


class firm_ea_environmental_permit_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Environment Agency environmental permit charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the "
        "Environment Agency environmental permit application and yearly "
        "subsistence charges the firm paid in the year (Charging Scheme "
        "2022 Tables 1.1 to 1.19 and 2.1 to 2.18, times the compliance "
        "rating adjustment for waste operations and installations, Box 1), "
        "including the radioactive substances application, variation, "
        "transfer and surrender charges (Table 1.2) and time and materials "
        "for specified radioactive substances activities. It excludes "
        "abstraction charges and the rows coded separately: the water "
        "industry enforcement levy, waste exemption charges, "
        "decarbonisation readiness charges and the six radioactive "
        "substances subsistence rows. A term of firm_statutory_fees through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/environmental-permits-and-abstraction-licences-tables-of-charges"


class firm_ea_boat_registration_paid(Variable):
    value_type = float
    entity = Firm
    label = "Environment Agency boat registration charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the "
        "Environment Agency boat registration charges for the firm's boats "
        "on the River Thames, the Medway navigation and the Anglian "
        "waterways, which depend on each boat's area or length, waterway "
        "and type (for example £26.31 per square metre up to 80 square "
        "metres on the Thames, with a minimum). It excludes the business, "
        "goods-only and trade exemption charges, which are their own rows. "
        "A term of firm_statutory_fees through the fee table. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/the-environment-agency-national-navigation-boat-registration-charging-schemes/national-navigation-boat-charging-scheme-from-2025"
