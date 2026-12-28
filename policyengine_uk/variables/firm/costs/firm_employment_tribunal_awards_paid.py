from policyengine_uk.model_api import *


class firm_employment_tribunal_awards_paid(Variable):
    value_type = float
    entity = Firm
    label = "Other employment tribunal awards the firm paid"
    documentation = (
        "An amount supplied by the firm, not a computed rule: awards an "
        "employment tribunal ordered the firm to pay workers that no other "
        "row holds: compensatory and additional awards for unfair dismissal, "
        "injury to feelings, breach of contract, and awards for breaches of "
        "the rules on information and consultation, companions at hearings, "
        "flexible working, agency workers, blacklisting and tips. The law "
        "sets the sum case by case or only caps it, so no rate is applied and "
        "a maximum is not used. Leave out the awards with their own rows or "
        "variables (basic, written statement, written reasons, union "
        "inducement and protective awards, the Acas uplift and interest) and "
        "arrears of wages that are earnings, which are in firm_paybill. "
        "firm_termination_awards is only the base for Class 1A and is in no "
        "cost total, so an award may be entered in both. A term of "
        "firm_penalties_and_awards through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = (
        "https://www.legislation.gov.uk/ukpga/1996/18/section/123",
        "https://www.legislation.gov.uk/ukpga/1996/18/section/117",
        "https://www.legislation.gov.uk/ukpga/2010/15/section/124",
    )
