from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_eii_indirect_cost_compensation_receipt(Variable):
    value_type = float
    entity = Firm
    label = "EII compensation for indirect UK ETS and CPS costs received by the firm"
    documentation = (
        "Compensation for energy-intensive industries for the indirect costs "
        "of the UK ETS and the Carbon Price Support mechanism passed through "
        "in electricity prices, paid from Exchequer funds and run by the "
        "Department for Business, Innovation, Science and Trade (BIST). "
        "Formula, for "
        "eligible firms (firm_eii_indirect_compensation_eligible): "
        "electricity E = firm_eii_benchmarked_electricity_mwh + "
        "fallback_benchmark x firm_eii_fallback_baseline_electricity_mwh; "
        "costs = co2_emission_factor x E x (uk_ets_price x "
        "firm_eii_ets_liable_electricity_share + cps_rate x "
        "firm_eii_cps_liable_electricity_share); compensation = max(costs - "
        "gva_share_borne x firm_eii_prior_year_gva, minimum_aid_intensity x "
        "costs), all under gov.desnz.eii_indirect_cost_compensation. The UK "
        "ETS and CPS costs are summed before the 1.5% of GVA is deducted "
        "once, as in the guidance's Annex B worked example. Inputs are "
        "floored at 0. Ct, Pt and the CPS rate are on the guidance only for "
        "2026-27, so earlier years give 0 (not modelled, not a finding that "
        "nothing was paid), and later years carry the 2026-27 values "
        "forward, not a forecast; the guidance sets the scheme terms to "
        "March 2027. Not modelled: the 5% eligibility test and sector list "
        "(taken as the eligibility input), cuts in aid for output "
        "reductions, any cut in aid intensity for budget reasons, and "
        "quarterly payment in arrears. This compensation is separate from "
        "the firm's own allowance cost in firm_uk_ets_cost. It is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/government/publications/uk-emissions-trading-scheme-and-carbon-price-support-apply-for-compensation/compensation-for-the-indirect-costs-of-the-uk-ets-and-the-cps-mechanism-guidance-for-applicants",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.desnz.eii_indirect_cost_compensation
        eligible = firm("firm_eii_indirect_compensation_eligible", period)
        benchmarked = max_(firm("firm_eii_benchmarked_electricity_mwh", period), 0)
        fallback = max_(
            firm("firm_eii_fallback_baseline_electricity_mwh", period), 0
        )
        g_ets = max_(firm("firm_eii_ets_liable_electricity_share", period), 0)
        g_cps = max_(firm("firm_eii_cps_liable_electricity_share", period), 0)
        gva = max_(firm("firm_eii_prior_year_gva", period), 0)
        electricity = benchmarked + p.fallback_benchmark * fallback
        costs = (
            p.co2_emission_factor
            * electricity
            * (p.uk_ets_price * g_ets + p.cps_rate * g_cps)
        )
        compensation = max_(
            costs - p.gva_share_borne * gva, p.minimum_aid_intensity * costs
        )
        return where(eligible, compensation, 0)
