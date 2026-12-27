from policyengine_uk.model_api import *


class firm_feed_in_tariff_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Feed-in Tariff payments received by the firm"
    documentation = (
        "Feed-in Tariff generation and export payments. They are paid by "
        "electricity suppliers and the cost is shared across suppliers "
        "through levelisation and recovered from bills, so they are "
        "levy-funded support, not Exchequer money. Formula: kWh generated "
        "(firm_fit_generation_kwh) times the generation tariff the firm "
        "supplies (firm_fit_generation_tariff), plus kWh exported or deemed "
        "exported (firm_fit_export_kwh) times the export tariff "
        "(gov.desnz.feed_in_tariffs.export_tariff, legacy or standard by "
        "firm_fit_legacy_export_rate). The generation tariff is computed "
        "from a supplied rate, not looked up in Ofgem's table: one lookup "
        "needs technology, installation type, capacity, energy efficiency "
        "rating and eligibility quarter. The export tariffs are Ofgem's "
        "2026-27 rates, carried forward to later years until Ofgem "
        "publishes them (carried forward, not a forecast), and 0 before "
        "2026-27, which has not been checked against a source. When "
        "firm_feed_in_tariff_receipt_supplied is above 0 it is used "
        "instead; the two are never added. The scheme closed to new "
        "installations on 31 March 2019. The receipt is not netted off any "
        "tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.ofgem.gov.uk/sites/default/files/2026-03/fit_rates_cpi_update_26_27_20260311102855.xlsx"

    def formula(firm, period, parameters):
        p = parameters(period).gov.desnz.feed_in_tariffs.export_tariff
        generation = max_(firm("firm_fit_generation_kwh", period), 0) * max_(
            firm("firm_fit_generation_tariff", period), 0
        )
        export_rate = where(
            firm("firm_fit_legacy_export_rate", period), p.legacy, p.standard
        )
        export = max_(firm("firm_fit_export_kwh", period), 0) * export_rate
        supplied = firm("firm_feed_in_tariff_receipt_supplied", period)
        return where(supplied > 0, supplied, generation + export)
