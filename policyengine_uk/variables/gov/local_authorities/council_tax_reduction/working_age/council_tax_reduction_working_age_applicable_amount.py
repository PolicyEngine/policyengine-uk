from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_wales_scheme,
    is_scotland_scheme,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_child,
)


class council_tax_reduction_working_age_applicable_amount(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction applicable amount"
    documentation = (
        "Annual applicable amount of a working-age applicant in Scotland or "
        "Wales. In Wales, an applicant with an award of Universal Credit uses "
        "the Universal Credit maximum amount, including the housing costs "
        "element (WSI 2013/3029 Sch 6 para 3; monthly amounts times 12/52 "
        "give the same annual total). Before April 2022 Scotland uses the "
        "Universal Credit maximum with the historical adjustments. The "
        "other claims use the personal "
        "allowance, the amounts for children, and the adult disability, "
        "severe disability, enhanced disability and carer premiums at each "
        "country's own amounts. The employment and support allowance "
        "components are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/35",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/23/2022-03-31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/1",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/3",
    )

    def formula(benunit, period, parameters):
        country = benunit.household("country", period)
        wales = is_wales_scheme(country)
        scotland = is_scotland_scheme(country)
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )

        own_amount = add(
            benunit,
            period,
            [
                "council_tax_reduction_working_age_personal_allowance",
                "council_tax_reduction_working_age_child_amounts",
                "council_tax_reduction_working_age_adult_premiums",
            ],
        )
        maximum = benunit("uc_maximum_amount", period)
        # The 2021 scheme retains its own applicable amount for UC claims.
        if period.start.year >= 2022:
            return where(wales & has_universal_credit, maximum, own_amount)

        p = parameters(
            period.start.offset(3, "month")
        ).gov.local_authorities.scotland.council_tax_reduction.working_age.historical_universal_credit
        person = benunit.members
        child = working_age_child(person, period)
        child_limit_affected = person("uc_is_child_limit_affected", period) > 0
        additions = (
            p.child_addition * benunit.sum(child)
            + p.child_limit_addition * benunit.sum(child & child_limit_affected)
        ) * WEEKS_IN_YEAR
        historical_maximum = (
            maximum
            - where(
                p.deducts_housing_costs,
                benunit("uc_housing_costs_element", period),
                0,
            )
            + additions
        )
        return where(
            has_universal_credit,
            where(wales, maximum, where(scotland, historical_maximum, own_amount)),
            own_amount,
        )
