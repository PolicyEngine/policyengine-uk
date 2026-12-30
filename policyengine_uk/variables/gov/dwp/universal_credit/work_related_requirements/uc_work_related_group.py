from policyengine_uk.model_api import *


class UCFinalWorkRelatedGroup(Enum):
    NO_REQUIREMENTS = "No work-related requirements"
    INTERVIEW_ONLY = "Work-focused interviews only"
    WORK_PREPARATION = "Work preparation"
    LIGHT_TOUCH = "All work-related requirements, without work search (light touch)"
    ALL_REQUIREMENTS = "All work-related requirements"
    NO_AWARD = "Not a claimant with a Universal Credit award"


class uc_work_related_group(Variable):
    value_type = Enum
    possible_values = UCFinalWorkRelatedGroup
    default_value = UCFinalWorkRelatedGroup.NO_AWARD
    entity = Person
    label = "What Universal Credit asks of the claimant"
    documentation = (
        "The work-related group of a claimant with a Universal Credit award, "
        "after the earnings thresholds. A claimant whose earnings reach their "
        "threshold is subject to no work-related requirements. One who is "
        "subject to all of them, but whose employed earnings (or the "
        "couple's) reach the administrative earnings threshold, cannot be "
        "made to search for work, or to be ready to start a job at once; DWP "
        "calls that the light touch regime. The model does not cover the "
        "other circumstances in which work search is lifted for a time, such "
        "as a short illness or a bereavement, or "
        "what a work coach agrees with the claimant. It leaves a claimant in "
        "a self-employment start-up period in the group the Act gives. This "
        "variable is an output: no amount in the model reads it."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Welfare Reform Act 2012 ss. 19 to 22",
            href="https://www.legislation.gov.uk/ukpga/2012/5/part/1/chapter/2/crossheading/application-of-workrelated-requirements",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 90",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/90",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 99(6)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/99",
        ),
    ]

    def formula(person, period, parameters):
        group = person("uc_work_related_group_apart_from_earnings", period)
        groups = group.possible_values
        return select(
            [
                (group == groups.NOT_A_CLAIMANT)
                | ~person.benunit("is_uc_entitled", period),
                # s. 19, for a reason other than earnings or by reg. 90.
                (group == groups.NO_REQUIREMENTS)
                | person("uc_meets_earnings_threshold", period),
                group == groups.INTERVIEW_ONLY,
                group == groups.WORK_PREPARATION,
                # s. 22(2): work search is imposed "except in prescribed
                # circumstances", which reg. 99(6) prescribes.
                person("uc_meets_administrative_earnings_threshold", period),
            ],
            [
                UCFinalWorkRelatedGroup.NO_AWARD,
                UCFinalWorkRelatedGroup.NO_REQUIREMENTS,
                UCFinalWorkRelatedGroup.INTERVIEW_ONLY,
                UCFinalWorkRelatedGroup.WORK_PREPARATION,
                UCFinalWorkRelatedGroup.LIGHT_TOUCH,
            ],
            default=UCFinalWorkRelatedGroup.ALL_REQUIREMENTS,
        )
