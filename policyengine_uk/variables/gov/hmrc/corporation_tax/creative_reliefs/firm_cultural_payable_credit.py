from policyengine_uk.model_api import *


class firm_cultural_payable_credit(Variable):
    value_type = float
    entity = Firm
    label = "Firm theatre, orchestra or museums tax credit"
    documentation = (
        "Theatre, orchestra or museums and galleries exhibition tax credit: "
        "the rate for the production type times the loss surrendered (CTA "
        "2009 s.1217K, s.1217RG, s.1218ZCH), with a museums exhibition "
        "capped at £100,000 touring or £80,000 not touring (s.1218ZCK, "
        "which the law applies over the life of the exhibition; the model "
        "applies it to the year, for one exhibition). Paid to the company "
        "and not taxable (s.1217KB(5)). Not modelled: the €50m and €75m "
        "annual caps, and a company with R&D relief as well."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217K",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217RG",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1218ZCH",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1218ZCJ",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1218ZCK",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.corporation_tax.creative_reliefs.cultural
        relief_type = firm("firm_creative_relief_type", period)
        credit = p.payable_credit_rate[relief_type] * firm(
            "firm_cultural_surrenderable_loss", period
        )
        return min_(credit, p.payable_credit_cap[relief_type])
