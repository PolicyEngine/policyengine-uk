from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class diverted_profits_tax(Variable):
    value_type = float
    entity = Firm
    label = "Diverted profits tax"
    documentation = (
        "Diverted profits tax (Finance Act 2015 Part 3): the rate times the "
        "taxable diverted profits HMRC specifies in a charging notice "
        "(firm_diverted_profits), 25% for accounting periods beginning from "
        "1 April 2015 and 31% from 1 April 2023 (s.79(2)(a); Finance Act "
        "2021 s.8). Finance Act 2026 s.46 repeals it for accounting periods "
        "beginning on or after 1 January 2026, whose profits HMRC can "
        "instead assess to corporation tax as unassessed transfer pricing "
        "profits "
        "(unassessed_transfer_pricing_profits_charge). The switch goes by "
        "when the period begins, with no time apportionment, and the model's "
        "periods begin on 1 April: 2025-26 is wholly diverted profits tax "
        "and it is 0 from 2026-27. Companies only, UK resident or not: a "
        "non-UK company avoiding a UK permanent establishment is in scope "
        "(s.86). Not modelled: 55% on ring fence profits and 33% on banking "
        "surcharge profits (s.79(3) and (3A)), interest on the charge "
        "(s.79(2)(b)), the credit for tax already paid on the same profits "
        "(s.100) and how the profits are found (ss.80 to 91, in the input)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2015/11/section/79/2024-04-06",
        "https://www.legislation.gov.uk/ukpga/2021/26/section/8/enacted",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/46",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.diverted_profits_tax
        legal_form = firm("firm_legal_form", period)
        company = legal_form == legal_form.possible_values.COMPANY
        profits = max_(firm("firm_diverted_profits", period), 0)
        return where(company & p.in_force, p.rate * profits, 0)
