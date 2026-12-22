from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_tour_operators_margin_scheme_vat(Variable):
    label = "VAT under the tour operators' margin scheme"
    documentation = (
        "Output VAT on the standard-rated part of the tour operator's "
        "margin, worked out for the year as in VAT Notice 709/5 section 9: "
        "the total margin (firm_tour_operators_margin_scheme_margin) is "
        "shared between travel enjoyed in and outside the UK by their "
        "costs (step 12), and the UK part bears the VAT fraction of the "
        "standard rate (step 20); the margin on travel enjoyed outside the "
        "UK is zero-rated (para 4.8). A negative total margin gives 0: the "
        "notice does not say how a negative margin is treated, so this, "
        "and not carrying it forward, is a model assumption. Where there "
        "are no costs, the whole margin is taken as standard-rated. No "
        "input VAT is recovered on the bought-in travel. It is part of the "
        "liability under normal accounting (firm_vat_normal_liability). The "
        "provisional percentage applied in each VAT period (section 10) is "
        "trued up to this figure at the year end, so is not modelled. With "
        "the inputs at their default of 0 it is 0."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/53",
        "https://www.gov.uk/government/publications/vat-notice-7095-tour-operators-margin-scheme/vat-notice-7095-tour-operators-margin-scheme",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.vat.standard_rate
        margin = max_(firm("firm_tour_operators_margin_scheme_margin", period), 0)
        uk = max_(firm("firm_tour_operators_margin_scheme_uk_costs", period), 0)
        non_uk = max_(firm("firm_tour_operators_margin_scheme_non_uk_costs", period), 0)
        costs = uk + non_uk
        uk_share = np.divide(uk, costs, out=np.ones_like(costs), where=costs > 0)
        return margin * uk_share * rate / (1 + rate)
