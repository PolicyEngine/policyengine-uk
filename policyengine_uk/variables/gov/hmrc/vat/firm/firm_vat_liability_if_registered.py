from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_vat_liability_if_registered(Variable):
    label = "VAT liability if registered"
    documentation = (
        "VAT the firm would owe if registered: the flat rate liability if it "
        "elects the flat rate scheme and is eligible, otherwise output VAT "
        "less recoverable input VAT plus VAT on sales of capital goods "
        "(firm_vat_on_capital_goods_sales), which the flat rate liability "
        "includes too. A continuing member of the flat rate scheme that "
        "ceases to be eligible in the year owes "
        "firm_flat_rate_share_of_year_before_leaving of the flat rate "
        "liability and the rest of the normal one (all of the normal one "
        "with that share at its default of 0). Bad debt relief "
        "(firm_vat_bad_debt_relief) is deducted in every case. Import VAT "
        "(firm_import_vat) is added in every case: on normal accounting it "
        "is also input tax, so a fully taxable importer nets to 0, while a "
        "flat rate member does not recover it."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/25",
        "https://www.legislation.gov.uk/ukpga/1994/23/section/36",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55M",
    )

    def formula(firm, period, parameters):
        # Keep in step with _vat_under_reform_rules_at_baseline_rates in
        # policyengine_uk/variables/contrib/policyengine/firm/firm_tax_change_total.py.
        uses_frs = firm("firm_uses_flat_rate_scheme", period)
        eligible = firm("firm_flat_rate_scheme_eligible", period)
        continuing = firm("firm_flat_rate_scheme_continuing_member", period)
        flat_rate = firm("firm_vat_flat_rate_liability", period)
        normal = firm("firm_vat_normal_liability", period) + firm(
            "firm_vat_on_capital_goods_sales", period
        )
        share = clip(firm("firm_flat_rate_share_of_year_before_leaving", period), 0, 1)
        leaving = uses_frs & continuing & ~eligible
        part_year = share * flat_rate + (1 - share) * normal
        liability = where(
            uses_frs & eligible, flat_rate, where(leaving, part_year, normal)
        )
        import_vat = firm("firm_import_vat", period)
        bad_debt_relief = firm("firm_vat_bad_debt_relief", period)
        return liability + import_vat - bad_debt_relief
