from policyengine_uk.model_api import *


class simulated_council_tax_less_discounts(Variable):
    value_type = float
    entity = Household
    label = "Simulated council tax after statutory discounts"
    documentation = (
        "Simulated gross council tax less the statutory discount, on a "
        "consistent basis across Great Britain so that a UK aggregate does not "
        "mix a net-of-discount England with a gross Wales and Scotland. The "
        "discount is that of section 11 of the Local Government Finance Act "
        "1992 in England, section 79 in Scotland, and section 11 until 31 "
        "March 2026 and then the regulations under section 11E in Wales; see "
        "council_tax_discount_rate for the citations and for how the "
        "no-resident case differs between the three. Northern Ireland levies "
        "domestic rates rather than council tax and is zero throughout.\n\n"
        "It is zero where is_council_tax_exempt_dwelling is true, because no "
        "tax is due on an exempt dwelling (section 4 of the Act, and section "
        "72 in Scotland). Exemptions outside that test are not modelled. "
        "This figure is before the section 11A and Welsh "
        "equivalent billing-authority determinations, the section 11B and 11C "
        "long-term-empty and second-home premiums and their Welsh "
        "counterparts in sections 12A and 12B, and Council Tax Reduction.\n\n"
        "PARTIAL: this is not the complete net liability. Disregarded-person "
        "categories (students, carers, the severely mentally impaired and "
        "others) are not yet modelled, so every adult counts as a resident "
        "and the discount is understated for households containing "
        "disregarded adults: two adults with one disregarded get no discount "
        "here instead of 25 per cent, and all-disregarded households get none "
        "instead of 50 per cent. Aggregates of this variable are therefore an "
        "upper bound on liability after discounts; see "
        "council_tax_discount_rate."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW

    def formula(household, period, parameters):
        gross = household("simulated_council_tax", period)
        discount_rate = household("council_tax_discount_rate", period)
        exempt = household("is_council_tax_exempt_dwelling", period)
        return where(exempt, 0, gross * (1 - discount_rate))
