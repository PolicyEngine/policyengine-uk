from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_stamp_duty_on_bearer_instruments(Variable):
    value_type = float
    entity = Firm
    label = "Stamp duty on bearer instruments paid by the firm"
    documentation = (
        "Stamp duty on stock the firm transfers in the UK by a bearer "
        "instrument (Finance Act 1999 Sch 15 para 2): 1.5% of market value "
        "(firm_bearer_instrument_transfers), or 0.2% for certain instruments "
        "of non-UK companies (firm_non_uk_bearer_instrument_transfers). The "
        "firm supplies the values after the exemptions. Modelled from "
        "2024-25, the first whole year after the charge on the issue of an "
        "instrument was repealed (Finance Act 2024 Sch 11); earlier years "
        "give 0. Not modelled: the Securities Transfer Tax (draft clauses, "
        "not yet law)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/15/paragraph/2",
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/15/paragraph/4",
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/15/paragraph/5",
    )

    def formula_2024(firm, period, parameters):
        p = parameters(period).gov.hmrc.stamp_taxes_on_shares.bearer_instruments
        main = max_(firm("firm_bearer_instrument_transfers", period), 0)
        non_uk = max_(firm("firm_non_uk_bearer_instrument_transfers", period), 0)
        return p.rate * main + p.non_uk_company_rate * non_uk
