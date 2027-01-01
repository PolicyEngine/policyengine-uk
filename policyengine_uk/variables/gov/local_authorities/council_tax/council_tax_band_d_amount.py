from policyengine_uk.model_api import *


class council_tax_band_d_amount(Variable):
    value_type = float
    entity = Household
    label = "Band D council tax amount"
    documentation = (
        "The Band D council tax amount set by the household's local authority, "
        "before discounts, exemptions or Council Tax Reduction. For England "
        "and Wales this is the area figure, which includes the county, police, "
        "fire, combined authority and parish or community council precepts as "
        "well as the billing authority's own charge; for Scotland it excludes "
        "the separately billed water and waste water charges. Fiscal 2025 and "
        "2026 are loaded for all three nations, and Scotland's charges from "
        "2022. Earlier years hold the charge of 2025. After each authority's last published year, "
        "the model compounds national council tax receipts growth divided by "
        "household weight growth and rounds the result to the nearest penny. "
        "A Scottish freeze or cap applies to each annual increase.\n\n"
        "Authority context: the amount is looked up from the household's "
        "local_authority input, which the dataset must supply. Without it the "
        "household takes the enum default (Maidstone), so a dataset that does "
        "not populate local_authority charges every household in Great Britain Maidstone's "
        "level. Microcosm UK assigns an authority to every household; the "
        "Enhanced FRS does not, and reweights a national sample per authority "
        "instead. Homes in Northern Ireland (domestic rates) and English "
        "districts abolished in April 2021 or April 2023 have no Band D "
        "amount and return zero, in Northern Ireland also without a "
        "district. Downstream calibration should not consume "
        "this variable as a national total until the dataset supplies "
        "local_authority; "
        "policyengine-uk-data's Band D level target needs "
        "PolicyEngine/policyengine-uk-data#484 (issue #483) first."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW

    def formula(household, period, parameters):
        la = household("local_authority", period).decode_to_str()
        amounts = parameters(period).gov.local_authorities.council_tax.band_d.amounts
        # Trace each council once. Northern Ireland and abolished districts
        # have no published amount.
        names, index = np.unique(la, return_inverse=True)
        children = amounts._children
        found = np.array([children.get(name, 0) for name in names], dtype=float)
        # A home that names no district would take the default council's.
        in_northern_ireland = (
            household("country", period).decode_to_str() == "NORTHERN_IRELAND"
        )
        return np.where(in_northern_ireland, 0, found[index.reshape(-1)])
