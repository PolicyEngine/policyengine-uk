"""Which creative industry relief a firm's production type falls under."""

from policyengine_uk.variables.firm.creative.firm_creative_relief_type import (
    FirmCreativeReliefType as T,
)


def is_expenditure_credit_type(relief_type):
    """Audio-Visual or Video Games Expenditure Credit (CTA 2009 Part 14A)."""
    return (
        (relief_type == T.FILM_OR_HIGH_END_TV)
        | (relief_type == T.ANIMATION_OR_CHILDRENS_TV)
        | (relief_type == T.INDEPENDENT_FILM)
        | (relief_type == T.VIDEO_GAME)
    )


def is_cultural_type(relief_type):
    """Theatre, orchestra or museums and galleries exhibition tax relief
    (CTA 2009 Parts 15C to 15E)."""
    return (
        (relief_type == T.THEATRE_TOURING)
        | (relief_type == T.THEATRE_NON_TOURING)
        | (relief_type == T.ORCHESTRA)
        | (relief_type == T.MUSEUM_TOURING)
        | (relief_type == T.MUSEUM_NON_TOURING)
    )
