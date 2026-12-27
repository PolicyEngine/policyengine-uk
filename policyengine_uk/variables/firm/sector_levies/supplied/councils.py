from policyengine_uk.model_api import *


class firm_part_b_permit_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "Part B permit charges not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Local "
        "authority Part B (LAPPC) permit charges in England other than the "
        "rows of gov.fees.councils: annual subsistence for the first and "
        "second mobile plant permits (sources disagree) and other charges "
        "in the Defra scheme, such as other substantial change and transfer "
        "categories. A term of firm_statutory_fees through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.herefordshire.gov.uk/directories/licences-and-permissions/environmental-permits/"


class firm_pavement_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Pavement licence fees (England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: pavement "
        "licence fees the firm pays its council in England, set by each "
        "council within the maximum of £500 an application (£350 where the "
        "applicant already holds a licence for the premises); a licence "
        "lasts up to 2 years. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2020/16/section/2"


class firm_scrap_metal_dealer_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Scrap metal dealer licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: scrap metal "
        "dealer site or collector licence fees (3-year licences) set by "
        "each council in England or Wales, having regard to Home Office "
        "guidance; no national maximum. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2013/10/schedule/1"


class firm_animal_activity_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Animal activity licence fees (England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: animal "
        "activity licence fees (pet sales, boarding, dog breeding, horse "
        "hire, exhibiting) set by each council in England at the reasonable "
        "cost of considering and inspecting, plus compliance costs. A term "
        "of firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2018/486/regulation/13"


class firm_sex_establishment_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Sex establishment licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: sex "
        "establishment licence fees for grant, variation, renewal or "
        "transfer, set by councils in England and Wales that have adopted "
        "Schedule 3 of the 1982 Act. A term of firm_statutory_fees through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1982/30/schedule/3/paragraph/19"


class firm_skin_piercing_registration_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Skin piercing and tattooing registration fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: one-off "
        "registration fees for skin piercing, tattooing, acupuncture or "
        "electrolysis (person and premises) set by each council in England "
        "outside London. A term of firm_statutory_fees through the fee "
        "table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1982/30/part/VIII"


class firm_street_trading_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Street trading licence fees (England and Wales)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: street "
        "trading licence or consent fees, and refuse and street cleansing "
        "charges, set by councils in England and Wales that have adopted "
        "Schedule 4 of the 1982 Act. Northern Ireland street trading fees "
        "are in firm_ni_street_trading_licence_fees_paid. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1982/30/schedule/4/paragraph/9"


class firm_food_hygiene_rerating_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Food hygiene re-rating visit fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: fees for a "
        "food hygiene re-rating visit the firm requests: £150 in Northern "
        "Ireland (SR 2016/425), the authority's reasonable costs in Wales, "
        "and an optional cost-recovery fee set by some councils in England. "
        "A term of firm_statutory_fees through the fee table. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/nisr/2016/425/made"


class firm_mobile_home_site_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Mobile home site licence and annual fees (England)"
    documentation = (
        "An amount supplied by the firm, not a computed rule: application, "
        "transfer and annual fees for a licensed relevant protected mobile "
        "home site, fixed by each council in England. A term of "
        "firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1960/62/section/5A"


class firm_marriage_venue_approval_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Marriage and civil partnership venue approval fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: fees for "
        "approval or renewal of premises for marriages and civil "
        "partnerships, set by each authority in England and Wales at no "
        "more than its reasonable costs. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2005/3168/regulation/12"


class firm_sports_ground_certificate_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Sports ground safety certificate fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: fees for "
        "issue, amendment, replacement or transfer of a sports ground "
        "safety certificate, set by each council in England and Wales at no "
        "more than the work reasonably done. A term of firm_statutory_fees "
        "through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/1987/1941/made"


class firm_zoo_licence_fees_paid(Variable):
    value_type = float
    entity = Firm
    label = "Zoo licence fees"
    documentation = (
        "An amount supplied by the firm, not a computed rule: zoo licence "
        "fees for application, grant, renewal, alteration or transfer, and "
        "inspection costs, set by each council in England and Wales. A term "
        "of firm_statutory_fees through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1981/37/section/15/2024-01-01"
