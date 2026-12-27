from policyengine_uk.model_api import *


class firm_port_health_ship_charges_paid(Variable):
    value_type = float
    entity = Firm
    label = "Port health ship sanitation and other ship charges"
    documentation = (
        "An amount supplied by the firm, not a computed rule: port health "
        "charges on ships set by each port health authority's tariff, such "
        "as ship sanitation certificates (the APHA scale adopted by Tyne "
        "for 2026/27 runs from £150 up to 1,000 gross tonnes to £955 for "
        "vessels with over 1,000 persons). Charges on imported food and "
        "animal product consignments are in "
        "firm_port_health_import_check_charges_paid, not here. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.northtyneside.gov.uk/environmental-issues/tyne-port-health-authority/schedule-fees-and-charges-20262027"
