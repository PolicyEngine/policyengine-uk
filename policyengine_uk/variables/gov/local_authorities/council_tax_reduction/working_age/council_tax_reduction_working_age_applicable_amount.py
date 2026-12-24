from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_wales_scheme,
    uses_pre_2022_scottish_ctr,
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
        "give the same annual total). Before April 2022 so did Scotland, "
        "which added a weekly sum for each child or young person in the "
        "family from April 2017 and another for each one whom the two-child "
        "limit leaves out from November 2019 (SSI 2012/303 reg 23). An "
        "award entered as universal_credit counts as one, and its maximum is "
        "uc_maximum_amount, which can be entered too. "
        "Otherwise, and for every Scottish applicant from April 2022, it is "
        "the personal "
        "allowance, the amounts for children, and the adult disability, "
        "severe disability, enhanced disability and carer premiums at each "
        "country's own amounts. The employment and support allowance "
        "components are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/23/2022-03-31",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/35",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/1",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/3",
    )

    def formula(benunit, period, parameters):
        wales = is_wales_scheme(benunit.household("country", period))
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        pre_2022_scotland = uses_pre_2022_scottish_ctr(benunit, period, parameters)
        universal_credit_route = (wales | pre_2022_scotland) & has_universal_credit
        # SSI 2012/303 reg 23(2A)(b) and (c). Universal Credit gives no child
        # element for a child over the two-child limit, whether or not the
        # benefit cap or deductions leave anything to pay.
        additions = parameters(
            period
        ).gov.local_authorities.scotland.council_tax_reduction.working_age.universal_credit_child_additions
        person = benunit.members
        child = working_age_child(person, period)
        over_limit = (
            child
            & person("is_child_or_qualifying_young_person_for_universal_credit", period)
            & (person("uc_individual_child_element", period) == 0)
        )
        child_additions = (
            pre_2022_scotland
            * (
                benunit.sum(child) * additions.each_child
                + benunit.sum(over_limit) * additions.child_over_universal_credit_limit
            )
            * WEEKS_IN_YEAR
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
        return where(
            universal_credit_route,
            benunit("uc_maximum_amount", period) + child_additions,
            own_amount,
        )
