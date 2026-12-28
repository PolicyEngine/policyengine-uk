from policyengine_uk.model_api import *


class firm_other_statutory_compensation_paid(Variable):
    value_type = float
    entity = Firm
    label = "Other statutory compensation the firm paid"
    documentation = (
        "An amount supplied by the firm, not a computed rule: compensation "
        "the law requires that no other row holds: payments to a commercial "
        "agent on termination, an air carrier's liability for baggage, a card "
        "issuer's liability for a supplier's breach, Financial Ombudsman "
        "awards and an employee inventor's share. The law sets the sum case "
        "by case or only caps it, so no rate is applied and a maximum is not "
        "used. Leave out amounts with their own rows, and anything an insurer "
        "pays. A term of firm_penalties_and_awards through the fee table. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/uksi/1993/3053/regulation/17",
        "https://www.legislation.gov.uk/ukpga/1974/39/section/75",
        "https://www.legislation.gov.uk/ukpga/2000/8/section/229",
        "https://www.legislation.gov.uk/ukpga/1977/37/section/40",
    )
