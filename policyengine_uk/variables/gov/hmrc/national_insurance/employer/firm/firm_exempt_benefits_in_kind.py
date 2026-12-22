from policyengine_uk.model_api import *


class firm_exempt_benefits_in_kind(Variable):
    value_type = float
    entity = Firm
    label = "Firm exempt staff benefits and expenses"
    documentation = (
        "The value of benefits and expenses the firm gives its employees "
        "that are exempt from income tax under ITEPA 2003 Part 4, so carry "
        "no Class 1A (SSCBA 1992 s.10(1)(a)), or are disregarded from Class "
        "1 earnings: for example employer-supported childcare and workplace "
        "nurseries, cycle to work, health screening, eye tests for screen "
        "users, welfare counselling, sports facilities on the premises, long "
        "service and suggestion awards, late night taxis, passenger "
        "payments, disabled employees' travel and equipment, relocation up "
        "to £8,000, and the ministers of religion and voluntary office "
        "holder exemptions. Where a benefit runs through salary sacrifice, "
        "enter the value of the benefit. Leave out taxable benefits "
        "(firm_class_1a_benefits), the car benefit reliefs, which lower a "
        "cash equivalent already in firm_class_1a_benefits, and pension "
        "contributions (firm_employer_pension_contributions). An amount "
        "supplied: only the memo line firm_exempt_benefits_employer_ni_relief "
        "reads it. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        dict(
            title="Income Tax (Earnings and Pensions) Act 2003 Part 4",
            href="https://www.legislation.gov.uk/ukpga/2003/1/part/4",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s.10",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/10",
        ),
    ]
