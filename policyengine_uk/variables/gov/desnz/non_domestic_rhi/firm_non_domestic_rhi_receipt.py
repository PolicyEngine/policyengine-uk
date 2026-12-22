from policyengine_uk.model_api import *


class firm_non_domestic_rhi_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Non-domestic Renewable Heat Incentive payments received by the firm"
    documentation = (
        "Non-domestic Renewable Heat Incentive payments in Great Britain, "
        "funded by the Exchequer through DESNZ, so Exchequer support. "
        "Formula (Renewable Heat Incentive Scheme Regulations 2018 reg. 63): "
        "initial heat is installation capacity "
        "(firm_rhi_installation_capacity_kwth) times "
        "gov.desnz.non_domestic_rhi.initial_heat_hours, 1,314 hours or, for "
        "newer and large biomass (firm_rhi_long_initial_heat_hours), 3,066. "
        "Eligible heat (firm_rhi_eligible_heat_kwh) up to the initial heat is "
        "paid at the tier 1 tariff and the rest at the tier 2 tariff, both "
        "supplied by the firm (firm_rhi_tier_1_tariff and "
        "firm_rhi_tier_2_tariff) rather than looked up in Ofgem's table. "
        "Where the tier 2 tariff is 0 (an untiered installation) all heat is "
        "paid at the tier 1 tariff. The law counts the tiers over 12 months "
        "from each anniversary of accreditation; the model uses the year. "
        "Not modelled: biomethane's three tiers by MWh, the 250 GWh cap on "
        "guaranteed tariffs, and shared ground loops with domestic heat "
        "pumps. Use firm_non_domestic_rhi_receipt_supplied for those; when it "
        "is above 0 it replaces the formula. The scheme closed to new "
        "applications on 31 March 2021. The receipt is not netted off any "
        "tax. Northern Ireland's scheme is firm_ni_non_domestic_rhi_receipt."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2018/611/regulation/63"

    def formula(firm, period, parameters):
        hours = parameters(period).gov.desnz.non_domestic_rhi.initial_heat_hours
        heat = max_(firm("firm_rhi_eligible_heat_kwh", period), 0)
        capacity = max_(firm("firm_rhi_installation_capacity_kwth", period), 0)
        long = firm("firm_rhi_long_initial_heat_hours", period)
        initial = capacity * where(long, hours.long, hours.standard)
        tier_1 = max_(firm("firm_rhi_tier_1_tariff", period), 0)
        tier_2 = max_(firm("firm_rhi_tier_2_tariff", period), 0)
        tiered = tier_2 > 0
        tier_1_heat = where(tiered, min_(heat, initial), heat)
        tier_2_heat = heat - tier_1_heat
        computed = tier_1_heat * tier_1 + tier_2_heat * tier_2
        supplied = firm("firm_non_domestic_rhi_receipt_supplied", period)
        return where(supplied > 0, supplied, computed)
