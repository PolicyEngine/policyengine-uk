from policyengine_uk.model_api import *


class household_energy_payment(Variable):
    label = "Household Energy Payment"
    documentation = (
        "One-off payment to households in the qualifying council tax bands and "
        "countries, which local authorities pay into bank accounts or, in "
        "Scotland, credit to council tax accounts. Budget "
        "2026 sets £100 for bands A to D in England, and the Welsh Government "
        "pays £100 in Wales to bands A to D and to Council Tax Reduction "
        "recipients in any band, both from January 2027. The Scottish "
        "Government funds £100 for the same two groups in Scotland, on their "
        "2026-27 council tax accounts. It goes to the "
        "householder liable for council tax on their main home, including most "
        "households exempt from council tax in England; Wales excludes exempt "
        "dwellings from its main scheme and supports eligible exempt groups "
        "through its discretionary fund; Scotland includes some exempt groups, "
        "such as care leavers in any band and students in bands A to D. The "
        "model pays every household in a "
        "qualifying band: survey data hold only main homes, so second homes "
        "and empty properties do not arise, but the model can't tell which "
        "households have a landlord liable for council tax (council tax in the "
        "rent) or an exemption that rules out the payment, so it pays them, which "
        "slightly overstates recipients. When "
        "has_council_tax_disabled_band_reduction is supplied, it pays that "
        "home in any band in Wales, and a band E home charged at band D in "
        "Scotland and England. England's factsheet doesn't say whether homes "
        "in higher bands with the reduction qualify, so the model doesn't "
        "pay them. It also leaves out Scottish exempt "
        "households in bands E to H. Scotland tests receipt of Council Tax "
        "Reduction on 30 November 2026, but the model reads council_tax_reduction "
        "for the whole year, so it also pays a household whose reduction ended "
        "before that date or began after it. That variable includes Scotland's "
        "separate reduction for bands E to H (SSI 2021/249 regulations 14 and "
        "79(2)). It doesn't include second adult rebate, so a Scottish "
        "household in band E or above on that alone misses the payment unless "
        "council_tax_reduction is entered directly. The model omits local authority "
        "discretionary funds and Northern Ireland's Home Heating Oil Support "
        "Scheme (no heating-fuel input). The optional Scottish reform replaces "
        "the current-law payment in Scotland with its "
        "own amount and maximum Council Tax band, and can also pay Scottish "
        "households that receive Council Tax Reduction in any band. A reform "
        "that abolishes council tax leaves the payment as it is under current "
        "law, by either route. That is a modelling choice: none of the schemes "
        "says what would happen."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = [
        "https://assets.publishing.service.gov.uk/media/6ae1ec57bdb574cf1c9b3f12/E03668986_HMT_Budget_2026_ELAY__2_.pdf#page=117",
        "https://www.gov.uk/government/publications/budget-2026-document/budget-2026-html",
        "https://www.gov.uk/government/news/what-the-autumn-budget-2026-means-for-your-energy-bills",
        "https://www.gov.uk/government/news/100-household-energy-payment-factsheet",
        "https://www.gov.wales/household-energy-payment-scheme-wales-2026",
        "https://www.gov.scot/publications/local-government-finance-circular-11-2026-gbp100-energy-payment-guidance-for-local-authorities/",
    ]

    def formula(household, period, parameters):
        gov = parameters(period).gov
        p = gov.treasury.household_energy_payment
        band = household("council_tax_band", period)
        country = household("country", period)
        country_str = country.decode_to_str()
        charged_band = household(
            "council_tax_band_after_disabled_band_reduction", period
        )
        # Outside England the reduction itself has to be entered: a copied
        # dataset gives a home without a charged band the default, band D.
        reduced = household("has_council_tax_disabled_band_reduction", period)
        in_band = np.isin(
            where(
                np.isin(country_str, list(p.disabled_band_reduction_countries))
                & (reduced | (country == country.possible_values.ENGLAND)),
                charged_band.decode_to_str(),
                band.decode_to_str(),
            ),
            list(p.bands),
        )
        in_country = np.isin(country_str, list(p.countries))
        pays_reduction_recipients = in_country & np.isin(
            country_str, list(p.council_tax_reduction_countries)
        )
        reduced_in_any_band = reduced & np.isin(
            country_str, list(p.reduced_in_any_band_countries)
        )
        eligible = in_country & (in_band | reduced_in_any_band)
        needs_reduction_check = pays_reduction_recipients & ~eligible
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
