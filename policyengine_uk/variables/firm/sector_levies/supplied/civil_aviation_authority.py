from policyengine_uk.model_api import *


class firm_caa_charges_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "CAA charges not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Civil "
        "Aviation Authority charges under its Schemes of Charges (ORS5 Nos "
        "444 to 458) other than the five rate rows of "
        "gov.fees.civil_aviation_authority (passenger-km and cargo "
        "tonne-km, aerodrome and air traffic control Work Load Units, "
        "directed aerodrome passengers) and the ATOL renewal and orbital "
        "operator rows: about 1,550 amounts, most per approval, aircraft "
        "type, licence or hour, including the £5,000 charge for smaller "
        "directed aerodromes, ATOL per-passenger charges of 16.35 pence, "
        "the en route charge, Heathrow and Gatwick cost recovery, scheme "
        "453 fixed charges and every charge in schemes 444, 445, 446, 448, "
        "449, 451, 452, 457 and 458. The ATOL Protection Contribution, paid "
        "to the Air Travel Trust, is not part of it. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.caa.co.uk/data-and-publications/publications/publication-series/ors-5-schemes-of-charges/"
