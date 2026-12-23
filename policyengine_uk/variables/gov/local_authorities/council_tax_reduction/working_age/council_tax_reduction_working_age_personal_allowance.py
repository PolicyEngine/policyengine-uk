from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    applicant_family,
    working_age_applicant_or_partner,
    working_age_couple,
    working_age_lone_parent,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
    uses_pre_2022_scottish_ctr,
)


class council_tax_reduction_working_age_personal_allowance(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction personal allowance"
    documentation = (
        "Annual personal allowance in the applicable amount of a working-age "
        "applicant in Scotland or Wales. A couple and a lone parent get one "
        "rate at any age. A single applicant under 25 gets the lower rate "
        "unless entitled to main phase Employment and Support Allowance or, "
        "from 20 June 2022 in Scotland, on Universal Credit with limited "
        "capability for work or for work and work-related activity. The annual "
        "model uses the rules in force on 30 April, so it applies the assessment "
        "rule from model year 2023. Receipt of Employment and Support Allowance "
        "stands in for the main phase."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/ssi/2022/161/regulation/3/made",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/1",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.local_authorities
        country = benunit.household("country", period)
        scotland = is_scotland_scheme(country)
        scotland_working_age = p.scotland.council_tax_reduction.working_age
        scot = scotland_working_age.personal_allowance
        wales = p.wales.council_tax_reduction.working_age.personal_allowance
        couple = working_age_couple(benunit, period)
        lone_parent = working_age_lone_parent(benunit, period)
        person = benunit.members
        claimant_or_partner = working_age_applicant_or_partner(person, period)
        age = benunit.max(where(claimant_or_partner, person("age", period), -np.inf))
        # The applicant's or partner's own ESA: contributory ESA is personal;
        # income-related ESA is the benefit unit's claimant's and partner's,
        # not a household head's who applies alone.
        on_esa = (
            add_for_members(benunit, period, ["esa_contrib"], claimant_or_partner)
            + applicant_family(benunit, period)
            * benunit("claimant_or_partner_esa_income", period)
        ) > 0
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        lcwra = person("uc_limited_capability_for_WRA", period)
        limited_capability = benunit.any(
            claimant_or_partner
            & person("is_uc_single_or_joint_claimant", period)
            & (person("uc_limited_capability_for_work", period) | lcwra)
        )
        qualifies_through_uc = where(
            uses_pre_2022_scottish_ctr(benunit, period, parameters),
            benunit.any(claimant_or_partner & lcwra),
            scotland_working_age.uc_lcw_assessment_counts & limited_capability,
        )
        scotland_higher_single = (
            (age >= scot.age_threshold)
            | on_esa
            | (has_universal_credit & qualifies_through_uc)
        )
        wales_higher_single = (age >= wales.age_threshold) | on_esa
        scotland_single = where(
            scotland_higher_single, scot.single_25_or_over, scot.single_under_25
        )
        wales_single = where(
            wales_higher_single, wales.single_25_or_over, wales.single_under_25
        )
        scotland_amount = select(
            [couple, lone_parent], [scot.couple, scot.lone_parent], scotland_single
        )
        wales_amount = select(
            [couple, lone_parent], [wales.couple, wales.lone_parent], wales_single
        )
        pa = where(scotland, scotland_amount, wales_amount)
        return pa * WEEKS_IN_YEAR
