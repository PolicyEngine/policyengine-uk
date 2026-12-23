from policyengine_uk.model_api import *


class firm_ni_building_control_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland building control fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Northern "
        "Ireland building control fees other than the two Schedule 3 rows "
        "for work costing up to £5,000: work above £5,000, charged £150 "
        "plus £10 per £1,000 above £5,000 to £20,000, £300 plus £8 per "
        "£1,000 to £100,000, £940 plus £5 per £1,000 to £1m, £5,440 plus "
        "£3.50 per £1,000 to £10m, and £36,940 plus £3 per £1,000 above "
        "(split 25% plan fee and 75% inspection fee), and the Schedule 1 "
        "and 2 fees for small domestic buildings and extensions (SR "
        "1997/482 as amended by SR 2022/70). A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisr/1997/482/schedule/3"


class firm_taxi_private_hire_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Taxi, private hire vehicle and operator licence fees (England and Wales outside London)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the fees the "
        "council charges the firm for hackney carriage and private hire "
        "vehicle, operator and driver licences outside London. The Act's "
        "defaults of £25 a vehicle and £25 a year for an operator (s70) can "
        "be varied by the council after public notice, and fees must not "
        "exceed the reasonable costs of inspection, administration and "
        "enforcement; driver licences carry a reasonable fee (s53). A term "
        "of firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1976/57/section/70"


class firm_ni_hmo_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland HMO licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: house in "
        "multiple occupation licence fees the firm pays a Northern Ireland "
        "district council, set by the council up to a maximum of £75 per "
        "permitted occupant per year of the licence from 1 August 2025 (£45 "
        "before; SR 2019/34 reg 2 as amended by SR 2025/124). Belfast "
        "charged £62 per person per year when read. The fee is paid up "
        "front for the licence term, usually 5 years. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisr/2025/124/made"


class firm_ni_pavement_cafe_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland pavement cafe licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: pavement cafe "
        "licence fees the firm pays a Northern Ireland district council for "
        "grant, renewal or variation, set by the council at no more than "
        "its reasonable costs taking one year with another (Licensing of "
        "Pavement Cafés Act (NI) 2014 s12). There is no cash maximum. A "
        "term of firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nia/2014/9/section/12"


class firm_ni_street_trading_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Northern Ireland street trading licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: street "
        "trading licence fees the firm pays a Northern Ireland district "
        "council for grant, renewal, temporary licences or variation, set "
        "to cover the council's reasonable costs in aggregate, with any "
        "charges for refuse collection and street cleansing (Street Trading "
        "Act (NI) 2001 s15). There is no cash maximum. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nia/2001/8/section/15"
