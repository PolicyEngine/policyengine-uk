from policyengine_uk.model_api import *


class firm_ppf_acs_levy_paid(Variable):
    value_type = float
    entity = Firm
    label = "PPF levy on alternative covenant schemes"
    documentation = (
        "An amount supplied by the firm, not a computed rule: the Pension "
        "Protection Fund levy an alternative covenant scheme (superfund) "
        "pays, set scheme by scheme under the PPF levy rules and ACS "
        "appendix for 2026-27; the PPF has paused the ACS levy for 2027-28, "
        "so enter 0 for that year. A term of firm_statutory_levies through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://ppf.co.uk/press-releases/PPF-confirms-zero-levy-202627"
