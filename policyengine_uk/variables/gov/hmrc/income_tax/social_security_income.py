from policyengine_uk.model_api import *


class social_security_income(Variable):
    value_type = float
    entity = Person
    label = "Social security income counted for Income Tax"
    documentation = (
        "Adds the State Pension, the full reported Incapacity Benefit, reported "
        "contributory Jobseeker’s Allowance and Employment and Support Allowance, "
        "Carer’s Allowance, Carer Support Payment, Scottish Carer Supplement and "
        "Widowed Parent’s Allowance. The sum uses the supplied amounts without "
        "applying the exemptions for some Incapacity Benefit, the taxable maximum for "
        "contributory Jobseeker’s Allowance or the child increase exemption for "
        "Widowed Parent’s Allowance."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 577",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/577",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 578",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/578",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 645",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/645",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 658",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/658",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 660",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/660",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 661",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/661",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 663",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/663",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 664",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/664",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 671",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/671",
        ),
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 s. 674",
            href="https://www.legislation.gov.uk/ukpga/2003/1/section/674",
        ),
    ]
    unit = GBP

    adds = [
        "state_pension",
        "incapacity_benefit",
        "jsa_contrib_reported",
        "esa_contrib_reported",
        "carers_allowance",
        "carer_support_payment",
        "scottish_carer_supplement",
        # ITEPA 2003 s.577(1).
        "widowed_parents_allowance",
    ]
