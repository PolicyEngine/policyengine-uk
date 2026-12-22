from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments

SECTORS = ("aluminium", "cement", "fertilisers", "hydrogen", "iron_and_steel")


class firm_carbon_border_adjustment_mechanism(Variable):
    value_type = float
    entity = Firm
    label = "Carbon border adjustment mechanism on the firm"
    documentation = (
        "Carbon border adjustment mechanism (CBAM), which the importer pays "
        "(Finance Act 2026 s.146) on goods imported from 1 January 2027 "
        "(s.158(1)): the embodied emissions in each sector's goods "
        "(firm_cbam_emissions_*) times that sector's rate per tonne of carbon "
        "dioxide equivalent (s.149(1)), less firm_cbam_carbon_price_relief, "
        "floored at 0. Imports are taken as even over the year from 6 April "
        "to 5 April, and each day is charged at the rate for its quarter, "
        "only on days whose rates HM Treasury has published "
        "(gov.hmrc.carbon_border_adjustment_mechanism.rate_published). Only "
        "the rates for 1 January to 31 March 2027 are published, so 2026-27 "
        "charges 90 days and 1 to 5 April 2027 are not charged; 2027-28 gives "
        "0 until the rates for its quarters are loaded. That is a missing "
        "rate, not a forecast of no tax: the rate is reset every quarter from "
        "the previous quarter's UK ETS auction price, and the free allocation "
        "factor falls from 0.975 in 2027 to 0.95 in 2028 (SI 2026/278), so a "
        "rate is never carried forward. A firm whose "
        "firm_cbam_goods_import_value is below the registration threshold "
        "pays nothing (s.147(1)(a); "
        "Schedule 17 para 2). Goods originating in the EU, the EEA or "
        "Switzerland are chargeable under the law in force; a draft clause, "
        "not yet law, would exempt them from 1 January 2027, and if it is "
        "enacted they leave the inputs. Years before 2026-27 give 0. Negative "
        "inputs count as 0. Not modelled: the rolling 12-month and 30-day "
        "forward registration tests (the model applies the threshold to the "
        "year's imports), voluntary registration below the threshold, imports "
        "uneven over the year or across quarters, and the cap on relief good "
        "by good (the relief input is after it). The rate does not read "
        "gov.desnz.uk_ets.carbon_price, so a reform to that price does not "
        "move this."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2026/11/section/146",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/147",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/149",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/150",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/158",
        "https://www.legislation.gov.uk/ukpga/2026/11/schedule/17",
        "https://www.gov.uk/guidance/rates-for-the-carbon-border-adjustment-mechanism-cbam",
    )

    def formula_2026(firm, period, parameters):
        tonnes = {
            sector: max_(firm(f"firm_cbam_emissions_{sector}", period), 0)
            for sector in SECTORS
        }
        relief = max_(firm("firm_cbam_carbon_price_relief", period), 0)
        import_value = max_(firm("firm_cbam_goods_import_value", period), 0)
        cbam = parameters.gov.hmrc.carbon_border_adjustment_mechanism
        schedule = {
            **cbam.rate.children,
            "rate_published": cbam.children["rate_published"],
            "registration_threshold": cbam.children["registration_threshold"],
        }
        total = firm.filled_array(0.0)
        for rates, share in fiscal_year_segments(schedule, period.start.year):
            if not rates.rate_published:
                continue
            charge = sum(tonnes[sector] * getattr(rates, sector) for sector in SECTORS)
            net = max_(charge - relief, 0)
            registrable = import_value >= rates.registration_threshold
            total += where(registrable, net, 0) * share
        return total
