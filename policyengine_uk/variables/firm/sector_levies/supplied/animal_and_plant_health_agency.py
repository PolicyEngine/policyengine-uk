from policyengine_uk.model_api import *


class firm_apha_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "APHA fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Animal and "
        "Plant Health Agency fees other than the rows of "
        "gov.fees.animal_and_plant_health_agency: the plant health import "
        "fees for commodity lines other than plants for planting and seed "
        "potatoes (Plant Health Portal table), animal by-product travel and "
        "organising time, the plant health monitoring rate and seed potato "
        "labels, ornamental DUS fees, variety name changes, objections, "
        "hearings and DUS reports bought from other authorities, salmonella "
        "and poultry health scheme travel time, and the semen and embryo "
        "centre fees of SI 2018/664 Schedules 3 to 5. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://planthealthportal.defra.gov.uk/trade/imports/imports-from-the-eu-and-row/import-fees/eu-imports-to-england-and-wales-fees"
