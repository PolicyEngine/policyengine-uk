from policyengine_uk.model_api import *


class household_energy_payment(Variable):
    label = "Household Energy Payment"
    documentation = (
        "One-off payment to households in the qualifying council tax bands and "
        "countries, which local authorities pay into bank accounts. Budget "
        "2026 sets £100 for bands A to D in England, and the Welsh Government "
        "pays £100 in Wales to bands A to D and to Council Tax Reduction "
        "recipients in any band, both from January 2027. It goes to the "
        "householder liable for council tax on their main home, including most "
        "households exempt from council tax in England; Wales excludes exempt "
        "dwellings from its main scheme and supports eligible exempt groups "
        "through its discretionary fund. The model pays every household in a "
        "qualifying band: survey data hold only main homes, so second homes "
        "and empty properties do not arise, but the model can't tell which "
        "households have a landlord liable for council tax (council tax in the "
        "rent) or a Welsh council tax exemption, so it pays them, which "
        "slightly overstates recipients. Wales also pays homes receiving a "
        "disabled band reduction in any band; the model has no input for that "
        "reduction, so it pays those homes in bands E to I only when they also "
        "receive Council Tax Reduction. The model omits local authority "
        "discretionary funds and Northern Ireland's Home Heating Oil Support "
        "Scheme (no heating-fuel input). The optional Scottish reform sets its "
        "own amount and maximum Council Tax band, and can also pay Scottish "
        "households that receive Council Tax Reduction in any band. A reform "
        "that abolishes council tax leaves the payment as it is under current "
        "law, by either route. That is a modelling choice: neither scheme says "
        "what would happen."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://assets.publishing.service.gov.uk/media/6ae1ec57bdb574cf1c9b3f12/E03668986_HMT_Budget_2026_ELAY__2_.pdf#page=117",
        "https://www.gov.uk/government/publications/budget-2026-document/budget-2026-html",
        "https://www.gov.uk/government/news/what-the-autumn-budget-2026-means-for-your-energy-bills",
        "https://www.gov.wales/household-energy-payment-scheme-wales-2026",
    ]

    def formula(household, period, parameters):
        gov = parameters(period).gov
        p = gov.treasury.household_energy_payment
        band = household("council_tax_band", period)
        country = household("country", period)
        country_str = country.decode_to_str()
        in_band = np.isin(band.decode_to_str(), list(p.bands))
        in_country = np.isin(country_str, list(p.countries))
        pays_reduction_recipients = in_country & np.isin(
            country_str, list(p.council_tax_reduction_countries)
        )
        eligible = in_country & in_band
        needs_reduction_check = pays_reduction_recipients & ~in_band
        if p.amount and np.any(needs_reduction_check):
            receives_reduction = household("council_tax_reduction", period) > 0
            eligible |= needs_reduction_check & receives_reduction
        payment = eligible * p.amount

        scotland = gov.contrib.scotland.household_energy_payment
        if not scotland.in_effect:
            return payment

        is_scottish = country == country.possible_values.SCOTLAND
        # CouncilTaxBand stores A as index 0, B as 1 and so on.
        scottish_eligible = np.asarray(band) < scotland.maximum_band
        if scotland.include_council_tax_reduction_recipients:
            scottish_eligible |= household("council_tax_reduction", period) > 0
        return where(is_scottish, scottish_eligible * scotland.amount, payment)
