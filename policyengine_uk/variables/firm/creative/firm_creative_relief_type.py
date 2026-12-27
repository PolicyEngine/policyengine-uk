from policyengine_uk.model_api import *


class FirmCreativeReliefType(Enum):
    NONE = "No creative relief"
    FILM_OR_HIGH_END_TV = "Film or high-end television programme"
    ANIMATION_OR_CHILDRENS_TV = "Animation or children's television programme"
    INDEPENDENT_FILM = "Certified low-budget (independent) film"
    VIDEO_GAME = "Video game"
    THEATRE_TOURING = "Touring theatrical production"
    THEATRE_NON_TOURING = "Non-touring theatrical production"
    ORCHESTRA = "Orchestral concert or concert series"
    MUSEUM_TOURING = "Touring museum or gallery exhibition"
    MUSEUM_NON_TOURING = "Non-touring museum or gallery exhibition"


class firm_creative_relief_type(Variable):
    value_type = Enum
    entity = Firm
    label = "Firm creative relief type"
    documentation = (
        "The kind of production for which the firm claims a creative "
        "industry relief, as the production or development company. "
        "Production companies are usually set up for one production, so the "
        "model takes one kind for the firm and treats its trading profit as "
        "the production's (each production is a separate trade in law). A "
        "film or high-end television programme must be British-certified "
        "(CTA 2009 s.1179DJ) and a high-end programme must cost at least "
        "£1m an hour (s.1179DI); a game must be certified (s.1179FC); an "
        "independent film must hold a low-budget certificate, which needs "
        "total core expenditure of no more than £23.5m (s.1179DJA, SI "
        "2024/1009). The model does not test these: set the type only for a "
        "production that qualifies. Expenditure on which the company could "
        "claim R&D relief does not qualify (s.1179DT, s.1179FL)."
    )
    definition_period = YEAR
    hidden_input = True
    possible_values = FirmCreativeReliefType
    default_value = FirmCreativeReliefType.NONE
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/part/14A",
        "https://www.legislation.gov.uk/ukpga/2009/4/part/15C",
        "https://www.legislation.gov.uk/ukpga/2009/4/part/15D",
        "https://www.legislation.gov.uk/ukpga/2009/4/part/15E",
    )
