from policyengine_uk.model_api import *


class firm_citb_paye_payroll(Variable):
    value_type = float
    entity = Firm
    label = "Firm PAYE pay for the CITB levy"
    documentation = (
        "The emoluments of the firm's employees on which the CITB levy is "
        "charged. The Orders take the pay of a named base tax year, usually "
        "the last complete one before the levy period; the model takes the "
        "model year's pay, firm_paybill_after_minimum_wage, unless this is "
        "supplied. Fees of directors paid only by fees and pension "
        "contributions are not emoluments; supply the amount where they "
        "matter."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="The Industrial Training Levy (Construction Industry Training Board) Order 2026 (SI 2026/349), arts 2 and 7",
            href="https://www.legislation.gov.uk/uksi/2026/349/made",
        ),
    ]

    def formula(firm, period, parameters):
        return firm("firm_paybill_after_minimum_wage", period)
