from policyengine_uk.model_api import *
from policyengine_uk.data.economic_assumptions import council_tax_bill_factors
from policyengine_uk.utils.council_tax_projection import band_d_base_years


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
        "2026 are loaded for all three nations, so earlier years are held flat "
        "backwards from 2025. After each authority's last published year, "
        "the model compounds national council tax receipts growth divided by "
        "household weight growth and rounds the result to the nearest penny. "
        "A Scottish freeze or cap applies to each annual increase.\n\n"
        "Authority context: the amount is looked up from the household's "
        "local_authority input, which the dataset must supply. Without it the "
        "household takes the enum default (Maidstone), so a dataset that does "
        "not populate local_authority charges every household Maidstone's "
        "level. Microcosm UK assigns an authority to every household; the "
        "Enhanced FRS does not, and reweights a national sample per authority "
        "instead. Northern Ireland districts (domestic rates) and English "
        "districts abolished in April 2021 or April 2023 have no Band D "
        "amount and return zero. Downstream calibration should not consume "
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
        # Dict lookup rather than bracket indexing: the LocalAuthority enum
        # also carries Northern Ireland districts (domestic rates, not council
        # tax) and historical pre-2023 English districts, neither of which has
        # a Band D amount, so those should return zero rather than raise.
        # Look each authority up once: a traced simulation can record every
        # lookup, so one per household would grow the trace with the number
        # of households.
        children = amounts._children
        names, index = np.unique(la, return_inverse=True)
        found = np.array([children.get(name, 0) for name in names], dtype=float)
        bills = found[index.reshape(-1)]
        base = band_d_base_years(household, period, parameters)
        year = period.start.year
        if np.any(base < year):
            regions, positions = np.unique(
                household("region", period).decode_to_str(), return_inverse=True
            )
            for target in range(int(base.min()) + 1, year + 1):
                factors = council_tax_bill_factors(parameters, target)
                growth = np.array([factors[region] for region in regions])
                bills *= where(base < target, growth[positions.reshape(-1)], 1)
            bills = where(
                base < year, np.floor(np.round(bills * 100, 6) + 0.5) / 100, bills
            )
        return bills
