from policyengine_uk.model_api import *


class firm_cqc_fees_other_paid(Variable):
    value_type = float
    entity = Firm
    label = "CQC annual fees not computed by a row"
    documentation = (
        "An amount supplied by the firm, not a computed rule: Care Quality "
        "Commission annual fees other than the care home and community "
        "social care rows of gov.fees.care_quality_commission: other social "
        "care by locations, dental, independent hospital, single "
        "speciality, community healthcare, ambulance, hospice, NHS GP "
        "practice and NHS trust fees. A term of firm_statutory_fees through "
        "the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.cqc.org.uk/guidance-regulation/fees/provider-fees-payable"
