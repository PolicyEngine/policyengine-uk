from policyengine_uk.model_api import *


class MaternityAllowanceBasis(Enum):
    AVERAGE_EARNINGS = "Average weekly earnings, as entered"
    SELF_EMPLOYED_CLASS_2 = (
        "Self-employed, with Class 2 contributions for at least 13 weeks"
    )
    SELF_EMPLOYED_NO_CLASS_2 = "Self-employed, with no Class 2 contributions"
    PARTNERS_BUSINESS = (
        "Unpaid work in the business of a self-employed spouse or civil partner"
    )


class maternity_allowance_assessed_basis(Variable):
    value_type = Enum
    possible_values = MaternityAllowanceBasis
    default_value = MaternityAllowanceBasis.AVERAGE_EARNINGS
    entity = Person
    definition_period = YEAR
    label = "What the Maternity Allowance award is based on"
    documentation = (
        "AVERAGE_EARNINGS: an employee, or anyone whose average weekly "
        "earnings are entered. SELF_EMPLOYED_CLASS_2: she paid Class 2 "
        "National Insurance contributions, or is treated as having paid them, "
        "for at least 13 of the 66 weeks before the week the baby is due, "
        "whether or not she also had a job. SELF_EMPLOYED_NO_CLASS_2: she was "
        "only self-employed and could have paid Class 2 contributions but "
        "paid none. With 1 to 12 weeks of contributions, or with a job and "
        "fewer than 13 weeks, choose AVERAGE_EARNINGS. PARTNERS_BUSINESS: she "
        "worked unpaid in the business of a self-employed spouse or civil "
        "partner."
    )
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35A",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/35B",
        "https://www.legislation.gov.uk/uksi/2000/688",
    )
