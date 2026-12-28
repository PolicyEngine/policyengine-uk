from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_other_public_service_contract_income(Variable):
    value_type = float
    entity = Firm
    label = "Income from other public service contracts and reimbursements"
    documentation = (
        "An amount supplied, not a computed rule: what public bodies paid the "
        "firm in the year for other services or goods. It covers employment "
        "support (contracts with councils or their accountable bodies under "
        "Connect to Work, and the Work and Health Programme, whose support "
        "ran to July 2026), wraparound childcare places a council paid for, "
        "the School Milk Subsidy Scheme and Nursery Milk Scheme (claimed by a "
        "supplier or organisation; a school or council claimant is not a "
        "firm), and fees paid to certifying vets under the Movement "
        "Assistance Scheme, which closed on 30 June 2025. School milk subsidy "
        "must be passed on to pupils, so it replaces part of the price. Leave "
        "out every income that has its own variable, such as early years, "
        "NHS, social care and legal aid income. Each contract or funding "
        "agreement sets its own terms, so the firm enters what it was paid. "
        "It is a sale, already in the firm's turnover, not support: it is a "
        "term of the memo firm_public_service_income and of no other total. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.gov.uk/guidance/school-milk-subsidy-scheme",
        "https://www.gov.uk/government/publications/30-july-2026-connect-to-work-programme-business-case-2-summary/30-july-2026-connect-to-work-programme-business-case-2-summary",
        "https://www.gov.uk/government/publications/work-and-health-programme-statistics-background-information-and-methodology/work-and-health-progamme-statistics-background-information-and-methodology",
    ]
