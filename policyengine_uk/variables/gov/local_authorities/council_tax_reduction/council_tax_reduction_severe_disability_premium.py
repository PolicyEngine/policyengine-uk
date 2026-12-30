from policyengine_uk.model_api import *
from policyengine_uk.utils.hospital_carers import stopped_carers
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._hospital_stay import (
    has_listed_carer,
    stated_carer_benefit_counts,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_pensioner import (
    welsh_mixed_age_applicant,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_pensioner_severe_disability_premium import (
    hospital_premium,
)


def working_age_carers(benunit, period, parameters, baseline):
    """SSI 2012/303 Sch 1 para 11, SSI 2021/249 Sch 1 para 13 and Welsh para 11."""
    person = benunit.members
    stopped = stopped_carers(person, period)
    year = period.start.year
    if not stopped.any() or year < 2015:
        return baseline
    country = person.household("country", period)
    scotland = country == country.possible_values.SCOTLAND
    wales = country == country.possible_values.WALES
    # SSI 2016/81 reg 14, WSI 2017/46 reg 6 and SSI 2023/258 reg 8.
    support = scotland & (year >= 2024)
    element = (scotland & (year >= 2016)) | (wales & (year >= 2017))
    members = person("is_claimant_or_partner", period)
    stopped = (
        stopped
        & members
        & (scotland | wales)
        & stated_carer_benefit_counts(
            person, period, support_payment_counts=support, carer_element_counts=element
        )
    )
    if not stopped.any():
        return baseline
    over_age = person("has_attained_state_pension_credit_qualifying_age", period)
    working_age = ~benunit.any(members & over_age)
    # A Scottish mixed-age couple can be on the working-age scheme.
    # The Welsh mixed-age choice is already handled by hospital_premium.
    scottish_older = benunit.any(scotland & stopped) & ~working_age
    if scottish_older.any():
        working_age = working_age | (
            scottish_older & ~benunit("council_tax_reduction_pensioner", period)
        )
    qualifies = person("receives_severe_disability_premium_qualifying_benefit", period)
    applies = (
        benunit("is_couple", period)
        & (benunit.sum(members & qualifies) == 2)
        & working_age
        & benunit.any(stopped)
    )
    stopped = stopped & benunit.project(applies)
    cared_for = stopped | has_listed_carer(
        person,
        period,
        award_stopped=stopped,
        support_payment_counts=support,
        carer_element_counts=element,
    )
    single = parameters(period).gov.dwp.disability_premia.severe_single
    cap = where(benunit.sum(members & cared_for) == 2, 0, single * WEEKS_IN_YEAR)
    return where(applies, min_(baseline, cap), baseline)


class council_tax_reduction_severe_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age CTR severe disability premium"
    documentation = (
        "The shared legacy premium's amount before its non-dependant test, "
        "with the Council Tax Reduction-specific family test applied. This "
        "allows either direction of a difference between the Universal Credit "
        "and Child Benefit young-person definitions. The test retains the "
        "existing classification for looked-after residents and other benefit "
        "units; see has_non_dependant_for_council_tax_reduction_severe_disability_premium. "
        "For two working-age partners in Scotland or Wales, count a listed "
        "carer award stopped by a partner's hospital stay. "
        "Where a younger Welsh applicant's choice puts the couple in the "
        "working-age scheme, count benefits suspended in hospital for the "
        "couple at the single rate. Pension-age Council Tax Reduction "
        "continues to use its separate premium."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/11",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/8",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/13",
    )

    def formula(benunit, period, parameters):
        amount = benunit("severe_disability_premium_before_non_dependant_test", period)
        no_non_dependant = ~benunit(
            "has_non_dependant_for_council_tax_reduction_severe_disability_premium",
            period,
        )
        baseline = working_age_carers(
            benunit, period, parameters, amount * no_non_dependant
        )
        mixed = benunit.any(welsh_mixed_age_applicant(benunit, period))
        if not mixed.any():
            return baseline
        return where(
            mixed,
            hospital_premium(
                benunit, period, parameters, baseline, welsh_working_age=True
            ),
            baseline,
        )
