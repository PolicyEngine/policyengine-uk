from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age.council_tax_reduction_working_age_student_income import (
    scheme_student_income,
)


class council_tax_reduction_leaves_out_student_income(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Reduction is worked out without some student income"
    documentation = (
        "Whether the applicant or partner has student income that the "
        "working-age Council Tax Reduction of Scotland, Wales, Kingston upon "
        "Thames, Merton, Newham or Westminster leaves out in the model. The "
        "year's reduction is then what the household would have with no "
        "student income, and so it is where this is true of only some "
        "assessment periods. "
        "\n\nWithout an award of Universal Credit the schemes work out "
        "student income by their own rules, and the entries may not say "
        "enough: the weeks (council_tax_reduction_student_income_weeks) "
        "outside Scotland's scheme from April 2022, the grant the scheme "
        "counts for a student with no loan "
        "(council_tax_reduction_student_grant), or a loan that the scheme "
        "does not name (student_loan_counted_for_benefits_type). "
        "\n\nBeside an award, Scotland's scheme before April 2022 added the "
        "award to the Secretary of State's income figure (SSI 2012/303 reg "
        "26(3)(a)), so student income left the sum the same. The model counts "
        "only part of the award there. So a family that would have an award "
        "with no student income keeps that reduction, even where this is "
        "false because student income ends the award."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/61",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/11",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/81",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/26/2022-03-31",
    )

    def formula(benunit, period, parameters):
        _, leaves_out = scheme_student_income(benunit.members, period, parameters)
        return benunit.any(leaves_out)
