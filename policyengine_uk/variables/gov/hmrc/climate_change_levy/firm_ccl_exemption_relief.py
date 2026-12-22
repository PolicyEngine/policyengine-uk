from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ccl_exemption_relief(Variable):
    value_type = float
    entity = Firm
    label = "Climate change levy exemptions on the firm's energy (memo)"
    documentation = (
        "Memo line: the climate change levy the firm would bear on the "
        "supplies in the firm_ccl_exempt_ inputs (energy used in transport, "
        "in mineralogical or metallurgical processes, or other than as fuel: "
        "Finance Act 2000 Sch. 6 paras. 12, 12A and 18) if they were taxable: "
        "each quantity times its main rate, gov.hmrc.climate_change_levy.rate, "
        "or the reduced-rate percentage of it for a firm with a climate "
        "change agreement. Those supplies are not in the taxable supply "
        "inputs, so firm_climate_change_levy_borne already leaves them out; "
        "this line is in no total and is not support. Negative inputs count "
        "as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/part/II",
        "https://www.gov.uk/government/publications/excise-notice-ccl13-climate-change-levy-reliefs-and-special-treatments-for-taxable-commodities/excise-notice-ccl13-climate-change-levy-reliefs-and-special-treatments-for-taxable-commodities",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.climate_change_levy
        cca = firm("firm_has_climate_change_agreement", period)
        main = p.rate
        reduced = p.reduced_rate
        quantities_and_rates = [
            ("electricity_kwh", main.electricity, reduced.electricity),
            ("gas_kwh", main.gas, reduced.gas),
            ("lpg_kg", main.lpg, reduced.lpg),
            ("other_kg", main.other, reduced.other),
        ]
        relief = 0
        for commodity, rate, reduced_share in quantities_and_rates:
            quantity = max_(firm(f"firm_ccl_exempt_{commodity}", period), 0)
            relief = relief + quantity * rate * where(cca, reduced_share, 1)
        return relief
