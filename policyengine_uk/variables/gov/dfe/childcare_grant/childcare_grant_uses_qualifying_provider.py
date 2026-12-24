from policyengine_uk.model_api import *


class childcare_grant_uses_qualifying_provider(Variable):
    value_type = bool
    entity = Person
    label = "Uses a qualifying childcare provider for Childcare Grant"
    documentation = (
        "Whether the student's childcare provider satisfies Childcare Grant rules. "
        "By default the model excludes care by a nanny in academic years "
        "beginning on or after 1 August 2026. Enter true for a student whose "
        "nanny is accepted because of exceptional circumstances. If it is "
        "entered for one student, enter it for every student in the "
        "simulation: anyone left out counts as false."
    )
    definition_period = YEAR
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/45",
        "https://www.legislation.gov.uk/uksi/2026/130/regulation/2",
    )

    def formula(person, period, parameters):
        provider_is_nanny = person("childcare_grant_provider_is_nanny", period)
        start = person("childcare_grant_academic_year_start", period)
        starts = start.possible_values
        year = period.start.year

        def nanny_excluded_on(month_day):
            return parameters(
                f"{year}-{month_day}"
            ).gov.dfe.childcare_grant.nanny_care_excluded

        nanny_excluded = select(
            [
                start == starts.JANUARY,
                start == starts.APRIL,
                start == starts.JULY,
            ],
            [
                nanny_excluded_on("01-01"),
                nanny_excluded_on("04-01"),
                nanny_excluded_on("07-01"),
            ],
            default=nanny_excluded_on("09-01"),
        )
        return ~(nanny_excluded & provider_is_nanny)
