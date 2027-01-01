from policyengine_core.enums import EnumArray

from policyengine_uk.model_api import *
from policyengine_uk.utils.state_pension import explicitly_false_rows
from policyengine_uk.variables.input.council_tax_band import CouncilTaxBand


def exclude_nonliable_scottish_residents(household, period, eligible, country):
    """Circulars 2/2022 paras 12–15 and 11/2026 paras 13–15: band route only."""
    candidates = eligible & (country == country.possible_values.SCOTLAND)
    if not candidates.any():
        return eligible
    people = household.members
    # Keep omissions distinct even between two adults in the same home.
    denied = explicitly_false_rows(
        people, "council_tax_reduction_liable_person", period
    )
    if not denied.any():
        return eligible
    adult = people("age", period) >= 18  # LGFA 1992 s.99(1)
    excluded = candidates & household.any(adult) & ~household.any(adult & ~denied)
    if not excluded.any():
        return eligible
    return eligible & (~excluded | household("is_council_tax_exempt_dwelling", period))


def band_after_reduction(household, period):
    """The valuation band, or the one below it with the disabled band reduction."""
    band = household("council_tax_band", period)
    reduced = household("has_council_tax_disabled_band_reduction", period)
    country = household("country", period).decode_to_str()
    # CouncilTaxBand stores A as index 0, B as 1 and so on.
    index = np.asarray(band)
    last = select(
        [country == "WALES", np.isin(country, ["ENGLAND", "SCOTLAND"])],
        [CouncilTaxBand.I.index, CouncilTaxBand.H.index],
        default=-1,
    )
    steps_down = reduced & (index > CouncilTaxBand.A.index) & (index <= last)
    return EnumArray(index - steps_down, CouncilTaxBand)


def band_for_rebates(household, period, countries):
    """The band that decides on a payment by council tax band.

    In the listed countries it is the band after the reduction. Outside England
    it is worked out from the valuation band and the reduction, because a copied
    dataset gives a home without a charged band the default, band D.
    """
    country = household("country", period)
    charged = household("council_tax_band_after_disabled_band_reduction", period)
    return select(
        [
            ~np.isin(country.decode_to_str(), list(countries)),
            country == country.possible_values.ENGLAND,
        ],
        [
            household("council_tax_band", period).decode_to_str(),
            charged.decode_to_str(),
        ],
        default=band_after_reduction(household, period).decode_to_str(),
    )


class council_tax_band_after_disabled_band_reduction(Variable):
    value_type = Enum
    possible_values = CouncilTaxBand
    default_value = CouncilTaxBand.D
    entity = Household
    label = "Council tax band after the disabled band reduction"
    documentation = (
        "The band whose amount the council charges. It is council_tax_band, "
        "or the band below it where the home qualifies for the disabled band "
        "reduction: the alternative valuation band of regulation 4 of SI "
        "1992/554 (England and Wales) and regulation 4(1) of SI 1992/1335 "
        "(Scotland). A band A home stays in band A here, and "
        "simulated_council_tax charges it a lower proportion instead. Band I "
        "exists in Wales only, so band I elsewhere is left alone, as is every "
        "home in Northern Ireland, which has no council tax."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1992/554/regulation/4",
        "https://www.legislation.gov.uk/uksi/1992/1335/regulation/4",
    )

    def formula(household, period, parameters):
        return band_after_reduction(household, period)
