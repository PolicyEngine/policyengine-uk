from policyengine_uk.model_api import *


class household_energy_payment(Variable):
    label = "Household Energy Payment"
    documentation = (
        "One-off payment to households in the qualifying council tax bands and "
        "countries, which local authorities pay into bank accounts. Budget "
        "2026 sets £100 for bands A to D in England, from "
        "January 2027. It goes to the householder liable for council tax on "
        "their main home, including most households exempt from council tax. "
        "The model pays every household in a qualifying band: survey data "
        "hold only main homes, so second homes and empty properties do not "
        "arise, but the model can't tell which households have a landlord "
        "liable for council tax (council tax in the rent), so it pays them, "
        "which slightly overstates recipients. The Scottish reform sets its "
        "own amount and maximum Council Tax band, and can also pay Scottish "
        "households that receive Council Tax Reduction in any band."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://assets.publishing.service.gov.uk/media/6ae1ec57bdb574cf1c9b3f12/E03668986_HMT_Budget_2026_ELAY__2_.pdf#page=117",
        "https://www.gov.uk/government/publications/budget-2026-document/budget-2026-html",
        "https://www.gov.uk/government/news/what-the-autumn-budget-2026-means-for-your-energy-bills",
    ]

    def formula(household, period, parameters):
        gov = parameters(period).gov
        p = gov.treasury.household_energy_payment
        band = household("council_tax_band", period)
        country = household("country", period)
        in_band = np.isin(band.decode_to_str(), list(p.bands))
        in_country = np.isin(country.decode_to_str(), list(p.countries))
        payment = in_band * in_country * p.amount

        scotland = gov.contrib.scotland.household_energy_payment
        if not scotland.in_effect:
            return payment

        is_scottish = country == country.possible_values.SCOTLAND
        # CouncilTaxBand stores A as index 0, B as 1 and so on.
        eligible = np.asarray(band) < scotland.maximum_band
        if scotland.include_council_tax_reduction_recipients:
            eligible |= household("council_tax_reduction", period) > 0
        return where(is_scottish, eligible * scotland.amount, payment)
