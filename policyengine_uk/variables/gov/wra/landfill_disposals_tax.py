from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class landfill_disposals_tax(Variable):
    value_type = float
    entity = Firm
    label = "Landfill disposals tax"
    documentation = (
        "Welsh landfill disposals tax on the firm's taxable disposals at "
        "authorised landfill sites, for which the site operator is liable "
        "(Landfill Disposals Tax (Wales) Act 2017 s.13): the standard rate "
        "per tonne, and the lower rate per tonne of qualifying material or "
        "qualifying mixtures (s.14). It is charged from 1 April 2018 on a "
        "firm whose firm_region is Wales, where UK landfill tax "
        "(landfill_tax) stopped on that day. Rates are read at 30 April, so "
        "the rates from 1 April apply to the whole year. The 2027-28 rates "
        "are announced, not yet law. This formula does not read "
        "gov.hmrc.landfill_tax.charged_in.wales: a reform that switches that "
        "flag back on must also set these rates to 0, or both taxes are "
        "charged. firm_region is where the firm is based, while the tax "
        "follows the site, so a firm with sites in several nations needs one "
        "firm record per nation. Not modelled: the tax at the unauthorised "
        "disposals rate (s.46), which falls on a person issued with a "
        "charging notice; the exemptions, reliefs and water discount "
        "(ss.9-11, 21 and 26-32; supply tonnes after them); credits; and any "
        "difference between the nations' lists of qualifying material (not "
        "compared)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/anaw/2017/3/section/13",
        "https://www.legislation.gov.uk/anaw/2017/3/section/14",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.wra.landfill_disposals_tax.rate
        region = firm("firm_region", period)
        standard = max_(firm("firm_landfill_tonnes_standard_rate", period), 0)
        lower = max_(firm("firm_landfill_tonnes_lower_rate", period), 0)
        tax = standard * rate.standard + lower * rate.lower
        return where(region == region.possible_values.WALES, tax, 0)
